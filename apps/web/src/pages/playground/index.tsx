import { useCallback, useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import type {
  ChatCompletionResponse,
  ChatMessage,
  Model,
  PrivacyPreviewResponse,
} from "../../api/types";
import { ToolbarActions } from "../../components/Toolbar";
import { useSession } from "../../session";
import { ConfirmDialog } from "../shared/ConfirmDialog";
import { InfoBar } from "../shared/InfoBar";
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
  /** The answer reached the output limit (finish_reason "length"). */
  truncated: boolean;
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
      const choice = response.choices[0];
      const answer = choice?.message.content;
      if (answer === undefined) {
        setFailure({ ...de.errors.client.unknown, extra: null, requestId: response.id });
        setPhase("error");
        return;
      }
      const time = timeLabel();
      setHistory((current) => [
        ...current,
        { role: "user", content: sentText, label: fmt(t.response.ownLabel, { time }), truncated: false },
        {
          role: "assistant",
          content: answer,
          label: fmt(t.response.label, { model: response.model, time }),
          truncated: choice?.finish_reason === "length",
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

      {/* Blocked and error outcomes repeat this text in their info bar: announce only. */}
      <div
        className={phase === "blocked" || phase === "error" ? "status-line vh" : "status-line"}
        role="status"
        aria-live="polite"
        data-testid="status"
      >
        {busy && <span className="spinner" aria-hidden="true" />}
        <span>{statusText}</span>
        {busy && (
          <button type="button" className="btn btn--quiet" onClick={onStop}>
            {t.actions.stopWaiting}
          </button>
        )}
      </div>

      <ToolbarActions>
        {history.length > 0 && !confirmClear && (
          <button type="button" className="btn" onClick={() => setConfirmClear(true)}>
            {t.history.clear}
          </button>
        )}
      </ToolbarActions>

      <div className="pg-layout pg-layout--wide">
        <section className="section" aria-label={t.title}>
          <div className="group">
            <div className="group__row">
              <div className="group__label">
                <label htmlFor="pg-model">{t.model.label}</label>
                <p className="field__hint" id="pg-model-hint">
                  {selectedModel !== undefined && modelHint(selectedModel)}
                  {busy && ` ${t.input.busy}`}
                </p>
              </div>
              <div className="group__control">
                {models.status === "loading" && <p className="field__hint">{t.model.loading}</p>}
                {models.status === "failed" && (
                  <>
                    <p className="field__error" role="alert">
                      {t.model.loadFailed}
                    </p>
                    <button type="button" className="btn" onClick={() => setReloadCount((n) => n + 1)}>
                      {t.model.reload}
                    </button>
                  </>
                )}
                {models.status === "ready" && !noModels && (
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
                )}
              </div>
            </div>
            {noModels && (
              <div className="group__row group__row--stack">
                <div className="empty-state">
                  <h3>{t.model.noneTitle}</h3>
                  <p>{t.model.noneBody}</p>
                  <button type="button" className="btn" onClick={() => setReloadCount((n) => n + 1)}>
                    {t.model.reload}
                  </button>
                </div>
              </div>
            )}
            <div className="group__row group__row--stack pg-compose">
              <div className="group__label">
                <label htmlFor="pg-text">{t.input.label}</label>
                <p className="field__hint" id="pg-text-hint">
                  {t.input.keyboardHint}
                </p>
              </div>
              {/* LP-11, F-37: no translation, spell check, writing suggestions, autofill or name
                  for the raw text. */}
              <textarea
                id="pg-text"
                className="notranslate"
                translate="no"
                value={text}
                readOnly={busy}
                autoComplete="off"
                autoCorrect="off"
                autoCapitalize="off"
                spellCheck={false}
                writingsuggestions="false"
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
              <div className="actions actions--end">
                <button
                  type="button"
                  className="btn"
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
            </div>
          </div>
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
        <div className="section-note" role="note" aria-label={t.history.noticeLabel}>
          <p className="section-hint">{t.history.memoryOnly}</p>
          <details>
            <summary>{de.common.button.showDetails}</summary>
            <p>{t.history.reloadClears}</p>
            <p>{t.history.deviceOriginals}</p>
            <p>{t.response.plainText}</p>
            <p>{t.summary.outputNote}</p>
          </details>
        </div>
        {history.length === 0 ? (
          <div className="empty-state">
            <h3>{t.history.emptyTitle}</h3>
            <p>{t.history.emptyBody}</p>
          </div>
        ) : (
          <>
            {/* The own entries hold the original text: closed to page translation (LP-11). */}
            <ol className="pg-messages notranslate" translate="no">
              {history.map((entry, index) => (
                <li key={index} className="pg-message">
                  <p className="pg-message__label">{entry.label}</p>
                  <p className={entry.role === "assistant" ? "text-output" : "text-output text-output--user"}>
                    <PlaceholderText text={entry.content} />
                  </p>
                  {entry.truncated && (
                    <InfoBar severity="warning" role="note">
                      {t.response.truncated}
                    </InfoBar>
                  )}
                </li>
              ))}
            </ol>
            {summary !== null && <SummaryCard summary={summary} />}
          </>
        )}
      </section>

      {pendingModel !== null && (
        <ConfirmDialog
          title={t.model.switchTitle}
          body={t.model.switchBody}
          confirmLabel={t.model.switchAction}
          cancelLabel={t.model.switchKeep}
          onConfirm={confirmModelSwitch}
          onCancel={() => setPendingModel(null)}
        />
      )}
      {confirmClear && (
        <ConfirmDialog
          title={t.history.clearTitle}
          body={t.history.clearBody}
          confirmLabel={t.history.clearAction}
          cancelLabel={de.errors.retryConfirm.cancel}
          danger
          onConfirm={clearHistory}
          onCancel={() => setConfirmClear(false)}
        />
      )}
    </div>
  );
}

function PlaceholderExplanation() {
  const p = de.placeholders;
  return (
    <details className="pg-details">
      <summary>{p.explainButton}</summary>
      <p>{p.what}</p>
      <p>{p.numbering}</p>
      <p>{p.perRequest}</p>
      <p>
        <strong>{p.noRestore}</strong> {p.noRestoreDetail}
      </p>
      <p>{p.redacted}</p>
      <p>{p.unknown}</p>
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
      <div className="group">
        <div className="group__row">
          <span className="label">{de.decisions.heading}</span>
          <DecisionBadge decision={result.decision} />
        </div>
        <div className="group__row group__row--top">
          <span className="label">{t.preview.categoriesTitle}</span>
          <CategoryChips counts={result.category_counts} />
        </div>
      </div>
      {result.decision === "block" || transformed === undefined ? (
        <InfoBar
          severity="danger"
          details={
            <>
              <p>{entries.length > 0 ? t.preview.blockedAction : t.preview.blockedNoCategoriesAction}</p>
              <p>{t.preview.blockedHint}</p>
            </>
          }
        >
          {entries.length > 0
            ? fmt(t.preview.blocked, { categories: categoryList(result.category_counts) })
            : t.preview.blockedNoCategories}
        </InfoBar>
      ) : (
        <>
          <p className="text-output text-output--sent notranslate" translate="no" data-testid="sent-text">
            <PlaceholderText text={transformed} />
          </p>
          {counts !== null && counts.numbered + counts.redacted > 0 ? (
            <>
              <p className="pg-legend">
                <span>{fmt(t.preview.legendReplaced, { count: counts.numbered })}</span>
                <span>{fmt(t.preview.legendRedacted, { count: counts.redacted })}</span>
              </p>
              <PlaceholderExplanation />
            </>
          ) : (
            <p>{t.preview.noHits}</p>
          )}
        </>
      )}
      <p className="section-hint">{t.preview.recheck}</p>
    </div>
  );
}

function BlockedCard({ view }: { view: BlockedView }) {
  const output = view.stage === "output";
  const categories = categoryList(view.counts);
  // NOT_ANALYZABLE: hidden or unusual characters, no categories (ADR-015 E6).
  const notAnalyzable = de.errors.reasons.NOT_ANALYZABLE;
  let title: string;
  let body: string;
  let action: string;
  if (output) {
    title = view.notAnalyzable ? t.withheld.notAnalyzableTitle : t.withheld.title;
    body = categories !== "" ? fmt(t.withheld.body, { categories }) : t.withheld.bodyNoCategories;
    action = t.withheld.action;
  } else if (view.notAnalyzable) {
    ({ title, body, action } = notAnalyzable);
  } else {
    title = t.blocked.title;
    body = fmt(t.blocked.body, { categories: categories !== "" ? categories : de.categories.noneReported });
    action = t.blocked.action;
  }
  return (
    <section className="pg-outcome" aria-labelledby="pg-blocked-title">
      <h2 className="vh" id="pg-blocked-title">
        {t.blocked.heading}
      </h2>
      <InfoBar
        severity="danger"
        title={title}
        details={
          <>
            <p>{action}</p>
            {!view.notAnalyzable && <p>{t.blocked.noValues}</p>}
            {!output && <p>{t.blocked.draftKept}</p>}
            {!output && <p>{t.blocked.notInHistory}</p>}
            {view.requestId !== null && <p>{fmt(t.result.reference, { request_id: view.requestId })}</p>}
          </>
        }
      >
        {body}
      </InfoBar>
    </section>
  );
}

function ErrorCard({ view }: { view: ErrorView }) {
  return (
    <InfoBar
      as="section"
      severity="danger"
      role="alert"
      labelledBy="pg-error-title"
      title={view.title}
      titleId="pg-error-title"
      details={
        <>
          <p>{view.action}</p>
          <p>
            {view.requestId !== null
              ? fmt(de.errors.reference, { request_id: view.requestId })
              : de.errors.noReference}
          </p>
          {view.requestId !== null && <p>{de.errors.referenceHint}</p>}
        </>
      }
    >
      {view.extra !== null ? `${view.body} ${view.extra}` : view.body}
    </InfoBar>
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
              <p className="field__hint">{t.summary.none}</p>
            )}
          </div>
        ))}
      </div>
      <p className="section-hint">{t.response.placeholdersHint}</p>
      <PlaceholderExplanation />
    </section>
  );
}
