import { useCallback, useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import type {
  ChatCompletionResponse,
  ChatMessage,
  Model,
  PrivacyPreviewResponse,
} from "../../api/types";
import { useSession } from "../../session";
import { providerName } from "../shared/providers";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import { CategoryChips, DecisionBadge, categoryEntries, categoryList } from "./DecisionSummary";
import { PlaceholderText, countPlaceholders } from "./PlaceholderText";
import { listModels, previewText, sendChat } from "./endpoints";
import { classifyFailure } from "./errors";
import type { BlockedView, ErrorView } from "./errors";
import "./playground.css";

const t = de.playground;

type PrivacySummary = NonNullable<ChatCompletionResponse["privacy"]>;

interface HistoryEntry {
  role: "user" | "assistant";
  content: string;
  label: string;
}

interface PreviewState {
  model: string;
  text: string;
  result: PrivacyPreviewResponse;
}

type Phase = "idle" | "checking" | "processing" | "answer" | "blocked" | "error";
type Stale = "text" | "model" | null;
type ModelsState =
  | { status: "loading" }
  | { status: "failed" }
  | { status: "ready"; models: Model[] };

function timeLabel(): string {
  return new Date().toLocaleTimeString("de-CH", { hour: "2-digit", minute: "2-digit" });
}

/** Route hint under the model select: provider-specific text where the alias is known. */
function modelHint(entry: { id: string; route_kind?: "external" | "local" | null }): string {
  if (entry.id === "demo") {
    return t.model.demoProvider;
  }
  const known = Object.prototype.hasOwnProperty.call(de.providers.names, entry.id);
  if (entry.route_kind === "external") {
    return known ? fmt(t.model.externalProvider, { provider: providerName(entry.id) }) : t.model.routeExternal;
  }
  return entry.route_kind === "local" ? t.model.routeLocal : "";
}

/** Playground: input, preview "Das geht an den Anbieter", decision and answer. */
export default function PlaygroundPage() {
  const { expire } = useSession();
  const [models, setModels] = useState<ModelsState>({ status: "loading" });
  const [model, setModel] = useState("");
  const [text, setText] = useState("");
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [preview, setPreview] = useState<PreviewState | null>(null);
  const [stale, setStale] = useState<Stale>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [notice, setNotice] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [failure, setFailure] = useState<ErrorView | null>(null);
  const [blocked, setBlocked] = useState<BlockedView | null>(null);
  const [summary, setSummary] = useState<PrivacySummary | null>(null);
  const [pendingModel, setPendingModel] = useState<string | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);
  const [reloadCount, setReloadCount] = useState(0);
  const controller = useRef<AbortController | null>(null);
  const runId = useRef(0);

  const busy = phase === "checking" || phase === "processing";

  useEffect(() => {
    const abort = new AbortController();
    setModels({ status: "loading" });
    listModels(abort.signal)
      .then((list) => {
        setModels({ status: "ready", models: list.data });
        setModel((current) => (current === "" ? (list.data[0]?.id ?? "") : current));
      })
      .catch((error: unknown) => {
        if (abort.signal.aborted) {
          return;
        }
        if (classifyFailure(error).kind === "expired") {
          expire();
          return;
        }
        setModels({ status: "failed" });
      });
    return () => abort.abort();
  }, [reloadCount, expire]);

  useEffect(() => () => controller.current?.abort(), []);

  const resetOutcome = useCallback(() => {
    setFailure(null);
    setBlocked(null);
    setNotice(null);
    setFieldError(null);
  }, []);

  const handleFailure = useCallback(
    (error: unknown) => {
      const result = classifyFailure(error);
      if (result.kind === "expired") {
        expire();
        return;
      }
      if (result.kind === "blocked") {
        setBlocked(result.view);
        setPhase("blocked");
        return;
      }
      setFailure(result.view);
      setPhase("error");
    },
    [expire],
  );

  function begin(next: Phase): { id: number; signal: AbortSignal } {
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    runId.current += 1;
    resetOutcome();
    setPhase(next);
    return { id: runId.current, signal: abort.signal };
  }

  function validate(): boolean {
    if (model === "") {
      setFieldError(t.model.required);
      return false;
    }
    if (text.trim() === "") {
      setFieldError(t.input.empty);
      return false;
    }
    return true;
  }

  async function onPreview() {
    if (busy) {
      return;
    }
    if (!validate()) {
      return;
    }
    const { id, signal } = begin("checking");
    const sentText = text;
    const sentModel = model;
    try {
      const result = await previewText(sentModel, sentText, signal);
      if (id !== runId.current) {
        return;
      }
      setPreview({ model: sentModel, text: sentText, result });
      setStale(null);
      setPhase("idle");
    } catch (error) {
      if (id !== runId.current) {
        return;
      }
      if (signal.aborted) {
        setPhase("idle");
        setNotice(t.preview.stopped);
        return;
      }
      handleFailure(error);
    }
  }

  async function onSend() {
    if (busy || blockedPreview) {
      return;
    }
    if (!validate()) {
      return;
    }
    const { id, signal } = begin("processing");
    const sentText = text;
    // The original text is sent. The server checks it again; the preview text is never sent.
    const messages: ChatMessage[] = [
      ...history.map(({ role, content }) => ({ role, content })),
      { role: "user", content: sentText },
    ];
    try {
      const response = await sendChat(model, messages, signal);
      if (id !== runId.current) {
        return;
      }
      const answer = response.choices[0]?.message.content;
      if (answer === undefined) {
        setFailure({ ...de.errors.client.unknown, extra: null, requestId: response.id });
        setPhase("error");
        return;
      }
      const time = timeLabel();
      setHistory((current) => [
        ...current,
        { role: "user", content: sentText, label: fmt(t.response.ownLabel, { time }) },
        {
          role: "assistant",
          content: answer,
          label: fmt(t.response.label, { model: response.model, time }),
        },
      ]);
      setSummary(response.privacy ?? null);
      setText("");
      setPreview(null);
      setStale(null);
      setPhase("answer");
    } catch (error) {
      if (id !== runId.current) {
        return;
      }
      if (signal.aborted) {
        setPhase("idle");
        setNotice(t.status.stopped);
        return;
      }
      handleFailure(error);
    }
  }

  function onStop() {
    controller.current?.abort();
  }

  function onTextChange(value: string) {
    setText(value);
    setFieldError(null);
    if (preview !== null) {
      setPreview(null);
      setStale("text");
    }
  }

  function applyModel(value: string) {
    setModel(value);
    setFieldError(null);
    if (preview !== null) {
      setPreview(null);
      setStale("model");
    }
  }

  function onModelChange(value: string) {
    if (value === model) {
      return;
    }
    if (history.length > 0) {
      setPendingModel(value);
      return;
    }
    applyModel(value);
  }

  /** Abort any in-flight request and invalidate its late result. */
  function cancelInFlight() {
    controller.current?.abort();
    runId.current += 1;
  }

  function confirmModelSwitch() {
    if (pendingModel !== null) {
      cancelInFlight();
      setHistory([]);
      setSummary(null);
      setPhase("idle");
      applyModel(pendingModel);
    }
    setPendingModel(null);
  }

  function clearHistory() {
    cancelInFlight();
    setHistory([]);
    setSummary(null);
    setConfirmClear(false);
    resetOutcome();
    setPhase("idle");
    setNotice(t.history.cleared);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      void onSend();
    }
  }

  const blockedPreview = preview !== null && preview.result.decision === "block";
  const selectedModel =
    models.status === "ready" ? models.models.find((entry) => entry.id === model) : undefined;
  const noModels = models.status === "ready" && models.models.length === 0;

  const statusText = (() => {
    switch (phase) {
      case "checking":
        return t.status.checking.body;
      case "processing":
        return t.status.checkingProcessing;
      case "answer":
        return t.status.response.body;
      case "blocked":
        return blocked?.stage === "output" ? t.withheld.statusAnnouncement : t.blocked.statusAnnouncement;
      case "error":
        return t.status.error.body;
      default:
        return notice ?? (preview !== null ? t.preview.done : "");
    }
  })();

  return (
    <div className="page">
      <p className="page-intro">{t.intro}</p>

      <div className="status-line" role="status" aria-live="polite" data-testid="status">
        {busy && <span className="spinner" aria-hidden="true" />}
        <span>{statusText}</span>
        {busy && (
          <button type="button" className="btn btn--quiet" onClick={onStop}>
            {t.actions.stopWaiting}
          </button>
        )}
      </div>

      <div className="pg-layout pg-layout--wide">
        <section className="section" aria-label={t.title}>

          <div className="field">
            <label htmlFor="pg-model">{t.model.label}</label>
            {models.status === "loading" && <p className="field__hint">{t.model.loading}</p>}
            {models.status === "failed" && (
              <>
                <p className="field__error" role="alert">
                  {t.model.loadFailed}
                </p>
                <button
                  type="button"
                  className="btn btn--secondary"
                  onClick={() => setReloadCount((n) => n + 1)}
                >
                  {t.model.reload}
                </button>
              </>
            )}
            {noModels && (
              <div className="empty-state">
                <h3>{t.model.noneTitle}</h3>
                <p>{t.model.noneBody}</p>
                <button
                  type="button"
                  className="btn btn--secondary"
                  onClick={() => setReloadCount((n) => n + 1)}
                >
                  {t.model.reload}
                </button>
              </div>
            )}
            {models.status === "ready" && !noModels && (
              <div className="select">
                <select
                  id="pg-model"
                  value={model}
                  disabled={busy}
                  aria-describedby="pg-model-hint"
                  onChange={(event) => onModelChange(event.target.value)}
                >
                  <option value="">{t.model.emptyOption}</option>
                  {models.models.map((entry) => (
                    <option key={entry.id} value={entry.id}>
                      {providerName(entry.id)}
                    </option>
                  ))}
                </select>
              </div>
            )}
            <p className="field__hint" id="pg-model-hint">
              {selectedModel !== undefined && modelHint(selectedModel)}
              {busy && ` ${t.input.busy}`}
            </p>
          </div>

          {pendingModel !== null && (
            <div className="banner banner--info" role="group" aria-labelledby="pg-switch-title">
              <p className="banner__title" id="pg-switch-title">
                {t.model.switchTitle}
              </p>
              <p>{t.model.switchBody}</p>
              <div className="actions">
                <button type="button" className="btn btn--primary" onClick={confirmModelSwitch}>
                  {t.model.switchAction}
                </button>
                <button type="button" className="btn btn--secondary" onClick={() => setPendingModel(null)}>
                  {t.model.switchKeep}
                </button>
              </div>
            </div>
          )}

          <div className="field">
            <label htmlFor="pg-text">{t.input.label}</label>
            <p className="field__hint" id="pg-text-hint">
              {t.input.hint} {t.input.keyboardHint}
            </p>
            <textarea
              id="pg-text"
              name="text"
              value={text}
              readOnly={busy}
              autoComplete="off"
              spellCheck={false}
              aria-invalid={fieldError !== null}
              aria-describedby={fieldError !== null ? "pg-text-hint pg-text-error" : "pg-text-hint"}
              onChange={(event) => onTextChange(event.target.value)}
              onKeyDown={onKeyDown}
            />
            {busy && <p className="field__hint">{t.input.readonlyWhileRunning}</p>}
            {fieldError !== null && (
              <p className="field__error" id="pg-text-error" role="alert">
                {fieldError}
              </p>
            )}
          </div>

          <div className="actions">
            <button
              type="button"
              className="btn btn--secondary"
              aria-busy={phase === "checking"}
              aria-disabled={busy}
              onClick={() => void onPreview()}
            >
              {phase === "checking" ? t.actions.previewLoading : t.actions.preview}
            </button>
            <button
              type="button"
              className="btn btn--primary"
              aria-busy={phase === "processing"}
              aria-disabled={busy || blockedPreview}
              onClick={() => void onSend()}
            >
              {phase === "processing" ? t.actions.sendLoading : t.actions.send}
            </button>
          </div>
          <p className="field__hint">{t.actions.previewHint}</p>
        </section>

        <section className="section" aria-labelledby="pg-preview-title">
          <h2 id="pg-preview-title">{t.preview.title}</h2>
          <PreviewPanel preview={preview} stale={stale} />
        </section>
      </div>

      {phase === "blocked" && blocked !== null && <BlockedCard view={blocked} />}
      {phase === "error" && failure !== null && <ErrorCard view={failure} />}

      <section className="section" aria-labelledby="pg-history-title">
        <h2 id="pg-history-title">{t.history.title}</h2>
        <div className="banner banner--info" role="note" aria-label={t.history.noticeLabel}>
          <p>{t.history.memoryOnly}</p>
          <details>
            <summary>{de.common.button.showDetails}</summary>
            <p>{t.history.reloadClears}</p>
            <p>{t.history.deviceOriginals}</p>
          </details>
        </div>
        {history.length === 0 ? (
          <div className="empty-state">
            <h3>{t.history.emptyTitle}</h3>
            <p>{t.history.emptyBody}</p>
          </div>
        ) : (
          <>
            <ol className="pg-messages">
              {history.map((entry, index) => (
                <li key={index} className="pg-message">
                  <p className="pg-message__label">{entry.label}</p>
                  <p className={entry.role === "assistant" ? "text-output" : "text-output text-output--user"}>
                    <PlaceholderText text={entry.content} />
                  </p>
                </li>
              ))}
            </ol>
            <p className="field__hint">{t.response.plainText}</p>
            {summary !== null && <SummaryCard summary={summary} />}
            <div className="actions">
              {!confirmClear && (
                <button type="button" className="btn" onClick={() => setConfirmClear(true)}>
                  {t.history.clear}
                </button>
              )}
            </div>
            {confirmClear && (
              <div className="banner banner--warning" role="group" aria-labelledby="pg-clear-title">
                <p className="banner__title" id="pg-clear-title">
                  {t.history.clearTitle}
                </p>
                <p>{t.history.clearBody}</p>
                <div className="actions">
                  <button type="button" className="btn" onClick={() => setConfirmClear(false)}>
                    {de.errors.retryConfirm.cancel}
                  </button>
                  <button type="button" className="btn btn--destructive" onClick={clearHistory}>
                    {t.history.clearAction}
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}

function PlaceholderExplanation() {
  const p = de.placeholders;
  return (
    <details className="pg-details">
      <summary>{p.explainButton}</summary>
      <div className="stack">
        <p>{p.what}</p>
        <p>{p.numbering}</p>
        <p>{p.perRequest}</p>
        <p>
          <strong>{p.noRestore}</strong> {p.noRestoreDetail}
        </p>
        <p>{p.redacted}</p>
        <p>{p.unknown}</p>
      </div>
    </details>
  );
}

function PreviewPanel({ preview, stale }: { preview: PreviewState | null; stale: Stale }) {
  if (preview === null) {
    return (
      <div className="empty-state">
        {stale !== null ? (
          <p role="status">{stale === "text" ? t.preview.staleText : t.preview.staleModel}</p>
        ) : (
          <>
            <h3>{t.preview.emptyTitle}</h3>
            <p>{t.preview.emptyBody}</p>
          </>
        )}
      </div>
    );
  }
  const { result } = preview;
  const entries = categoryEntries(result.category_counts);
  const transformed = result.transformed_text;
  const counts = transformed !== undefined ? countPlaceholders(transformed) : null;
  return (
    <div className="stack">
      <p className="section-hint">{t.preview.lead}</p>
      <p className="kv">
        <span className="kv__label">{de.decisions.heading}:</span>
        <DecisionBadge decision={result.decision} />
      </p>
      <CategoryChips counts={result.category_counts} />
      {result.decision === "block" || transformed === undefined ? (
        <div className="banner banner--danger">
          <p>
            {entries.length > 0
              ? fmt(t.preview.blocked, { categories: categoryList(result.category_counts) })
              : t.preview.blockedNoCategories}
          </p>
          <p>{t.preview.blockedAction}</p>
          <p className="muted">{t.preview.blockedHint}</p>
        </div>
      ) : (
        <>
          <p className="text-output text-output--sent" data-testid="sent-text">
            <PlaceholderText text={transformed} />
          </p>
          {counts !== null && counts.numbered + counts.redacted > 0 ? (
            <>
              <p>{t.preview.transformed}</p>
              <ul className="pg-legend">
                <li>{fmt(t.preview.legendReplaced, { count: counts.numbered })}</li>
                <li>{fmt(t.preview.legendRedacted, { count: counts.redacted })}</li>
              </ul>
              <PlaceholderExplanation />
            </>
          ) : (
            <>
              <p>{t.preview.noHits}</p>
              <p className="muted">{t.preview.noHitsHint}</p>
            </>
          )}
        </>
      )}
      <p className="section-hint">{t.preview.recheck}</p>
      <p className="section-hint">{t.preview.detectionLimit}</p>
    </div>
  );
}

function BlockedCard({ view }: { view: BlockedView }) {
  const output = view.stage === "output";
  const categories = categoryList(view.counts);
  return (
    <section className="banner banner--danger" aria-labelledby="pg-blocked-title">
      <h2 className="banner__title" id="pg-blocked-title">
        {t.blocked.heading}
      </h2>
      <p>
        <strong>{output ? t.withheld.title : t.blocked.title}</strong>
      </p>
      {output ? (
        <p>
          {categories !== ""
            ? fmt(t.withheld.body, { categories })
            : t.withheld.bodyNoCategories}
        </p>
      ) : (
        <p>{fmt(t.blocked.body, { categories: categories !== "" ? categories : de.categories.noneReported })}</p>
      )}
      <p>{output ? t.withheld.action : t.blocked.action}</p>
      {categories !== "" && (
        <>
          <p className="label">{t.blocked.categoriesTitle}</p>
          <CategoryChips counts={view.counts} />
        </>
      )}
      <p className="muted">{t.blocked.noValues}</p>
      {!output && <p className="muted">{t.blocked.draftKept}</p>}
      {!output && <p className="muted">{t.blocked.notInHistory}</p>}
      {!output && <p className="muted">{t.blocked.detectionLimit}</p>}
      {view.requestId !== null && (
        <p className="muted">{fmt(t.result.reference, { request_id: view.requestId })}</p>
      )}
    </section>
  );
}

function ErrorCard({ view }: { view: ErrorView }) {
  return (
    <section className="banner banner--danger" role="alert" aria-labelledby="pg-error-title">
      <h2 className="banner__title" id="pg-error-title">
        {view.title}
      </h2>
      <p>{view.body}</p>
      <p>{view.action}</p>
      {view.extra !== null && <p>{view.extra}</p>}
      <p className="muted">
        {view.requestId !== null
          ? fmt(de.errors.reference, { request_id: view.requestId })
          : de.errors.noReference}
      </p>
      {view.requestId !== null && <p className="muted">{de.errors.referenceHint}</p>}
    </section>
  );
}

function SummaryCard({ summary }: { summary: PrivacySummary }) {
  const rows: Array<[string, PrivacySummary["input"]]> = [
    [t.summary.input, summary.input],
    [t.summary.output, summary.output],
  ];
  return (
    <section className="pg-summary" aria-labelledby="pg-summary-title">
      <h3 id="pg-summary-title">{t.summary.title}</h3>
      <div className="group">
        {rows.map(([label, stage]) => (
          <div key={label} className="group__row group__row--stack">
            <div className="pg-summary__row">
              <span className="label">{label}</span>
              <DecisionBadge decision={stage.decision} />
            </div>
            {categoryEntries(stage.category_counts).length > 0 ? (
              <CategoryChips counts={stage.category_counts} />
            ) : (
              <p className="muted">{t.summary.none}</p>
            )}
          </div>
        ))}
        <div className="group__row group__row--stack">
          <p>{t.summary.outputNote}</p>
          <p>{t.response.placeholdersHint}</p>
          <PlaceholderExplanation />
        </div>
      </div>
    </section>
  );
}
