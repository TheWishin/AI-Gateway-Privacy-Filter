import { useMemo, useRef, useState } from "react";
import { ApiError, api } from "../../api/client";
import type { Policy, PolicyEntity } from "../../api/types";
import { ToolbarActions } from "../../components/Toolbar";
import { de } from "../../texts/de";
import { fmt, plural } from "../../texts/format";
import { describeError, errorReason } from "../shared/errors";
import { InfoBar } from "../shared/InfoBar";
import { useAuthGuard } from "../shared/useLoad";
import { ActionTable, actionFieldId } from "./ActionTable";
import { TermsEditor } from "./TermsEditor";
import { buildDefinition, changeOf, draftFromDefinition, isDirty, missingEntities, parsePointer } from "./model";
import type { Draft } from "./model";

interface Saved {
  id: string;
  version: number;
  key: string;
}

function draftKey(draft: Draft): string {
  return JSON.stringify([draft.actions, draft.terms]);
}

/** Form id: the save button sits in the window toolbar, outside the form element. */
const FORM_ID = "policy-editor";

/** Editor for a new policy version based on the active one. Saving never activates. */
export function PolicyEditor({
  active,
  onSaved,
  onActivate,
}: {
  active: Policy;
  /** Called after a version was stored, so the version list can refresh. */
  onSaved: () => void;
  onActivate: (target: { id: string; version: number }) => void;
}) {
  const guard = useAuthGuard();
  const [draft, setDraft] = useState<Draft>(() => draftFromDefinition(active.definition));
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<PolicyEntity, string>>>({});
  const [termErrors, setTermErrors] = useState<Record<number, string>>({});
  const [summary, setSummary] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState<Saved | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const summaryRef = useRef<HTMLDivElement>(null);
  const p = de.policy;

  const dirty = isDirty(active.definition, draft);
  const alreadySaved = saved !== null && saved.key === draftKey(draft);
  const relaxed = useMemo(
    () =>
      Object.values(
        Object.fromEntries(
          (Object.keys(draft.actions) as PolicyEntity[]).map((entity) => [
            entity,
            changeOf(active.definition, entity, draft.actions[entity]) === "relaxed",
          ]),
        ),
      ).filter(Boolean).length,
    [active.definition, draft],
  );

  function showSummary(text: string) {
    setSummary(text);
    window.setTimeout(() => summaryRef.current?.focus(), 0);
  }

  function edit(next: Draft) {
    setDraft(next);
    setFieldErrors({});
    setTermErrors({});
    setSummary(null);
    setNotice(null);
  }

  async function save() {
    if (saving || alreadySaved) {
      return;
    }
    setNotice(null);
    const missing = missingEntities(draft);
    if (missing.length > 0) {
      const errors: Partial<Record<PolicyEntity, string>> = {};
      for (const entity of missing) {
        errors[entity] = fmt(p.errors.missingAction, { name: de.entities[entity].label });
      }
      setFieldErrors(errors);
      showSummary(p.errors.saveSummary);
      return;
    }
    if (!dirty) {
      showSummary(fmt(p.draft.noChange, { version: active.version }));
      return;
    }
    const { definition, order } = buildDefinition(active.definition, draft);
    setSaving(true);
    setFieldErrors({});
    setTermErrors({});
    setSummary(null);
    try {
      const { data } = await api<Policy>("POST", "/api/v1/policies", { definition });
      setSaved({ id: data.id, version: data.version, key: draftKey(draft) });
      onSaved();
    } catch (error) {
      if (guard(error)) {
        return;
      }
      mapSaveError(error, order);
    } finally {
      setSaving(false);
    }
  }

  function mapSaveError(error: unknown, order: PolicyEntity[]) {
    if (!(error instanceof ApiError)) {
      showSummary(describeError(error).title);
      return;
    }
    if (error.code === "NETWORK_ERROR") {
      showSummary(p.errors.networkOnSave);
      return;
    }
    const target = parsePointer(error.details?.param);
    const entity = target.kind === "rule" ? order[target.index] : undefined;
    if (errorReason(error) === "PLATFORM_MINIMUM_VIOLATION" && entity !== undefined) {
      setDraft((current) => ({ ...current, actions: { ...current.actions, [entity]: "block" } }));
      showSummary(fmt(p.errors.minimumViolation, { name: de.entities[entity].label }));
      return;
    }
    if (entity !== undefined) {
      setFieldErrors({ [entity]: p.errors.fieldInvalid });
      showSummary(p.errors.saveSummary);
      return;
    }
    if (target.kind === "term") {
      setTermErrors({ [target.index]: p.errors.termInvalid });
      showSummary(p.errors.saveSummary);
      return;
    }
    const text = describeError(error);
    showSummary(`${text.title} ${text.action}`);
  }

  const errorEntities = Object.keys(fieldErrors) as PolicyEntity[];

  return (
    <form
      id={FORM_ID}
      className="stack"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <ToolbarActions>
        {dirty && !alreadySaved && <p className="toolbar-note">{p.draft.unsaved}</p>}
        <button
          type="button"
          className="btn"
          onClick={() => {
            edit(draftFromDefinition(active.definition));
            setSaved(null);
          }}
        >
          {p.draft.discard}
        </button>
        <button
          type="submit"
          form={FORM_ID}
          className="btn btn--primary"
          aria-busy={saving}
          aria-disabled={alreadySaved}
        >
          {saving ? p.draft.saveLoading : p.draft.save}
        </button>
      </ToolbarActions>

      {summary !== null && (
        <div className="error-summary" role="alert" tabIndex={-1} ref={summaryRef}>
          <p>{summary}</p>
          {errorEntities.length > 0 && (
            <ul>
              {errorEntities.map((entity) => (
                <li key={entity}>
                  <a
                    href={`#${actionFieldId(entity)}`}
                    onClick={(event) => {
                      event.preventDefault();
                      document.getElementById(actionFieldId(entity))?.focus();
                    }}
                  >
                    {de.entities[entity].label}
                  </a>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <section className="section" aria-labelledby="policy-classes">
        <h2 id="policy-classes">{p.classes.title}</h2>
        <p className="section-hint section-hint--top">{p.classes.intro}</p>
        <InfoBar
          title={p.minimum.label}
          details={
            <>
              <p>{p.minimum.help}</p>
              <p>{p.unknownFixed}</p>
              <p>{p.order}</p>
            </>
          }
        >
          {p.minimum.summary}
        </InfoBar>
        <ActionTable
          active={active.definition}
          draft={draft}
          errors={fieldErrors}
          onChange={(entity, action) =>
            edit({ ...draft, actions: { ...draft.actions, [entity]: action } })
          }
        />
        {relaxed > 0 && (
          <p role="status">{plural({ one: p.relaxedNote_one, other: p.relaxedNote_other }, relaxed)}</p>
        )}
      </section>

      <section className="section" aria-labelledby="policy-terms">
        <h2 id="policy-terms">{p.terms.title}</h2>
        <TermsEditor
          terms={draft.terms}
          serverErrors={termErrors}
          onChange={(terms) => edit({ ...draft, terms })}
        />
      </section>

      {notice !== null && <p role="status">{notice}</p>}
      {saved !== null && (
        <InfoBar
          severity="success"
          role="status"
          action={
            <button
              type="button"
              className="btn"
              onClick={() => onActivate({ id: saved.id, version: saved.version })}
            >
              {p.versions.activate}
            </button>
          }
        >
          {fmt(p.draft.saved, { version: saved.version })}
        </InfoBar>
      )}
    </form>
  );
}
