import { useId, useState } from "react";
import { de } from "../../texts/de";
import { fmt, plural } from "../../texts/format";
import { TERMS_MAX, TERM_MAX, TERM_MIN, checkTerm } from "./model";

/** Custom terms: add, remove, client-side checks. Values appear only here, never in messages. */
export function TermsEditor({
  terms,
  serverErrors,
  onChange,
}: {
  terms: string[];
  /** Index of a term to message, set when the server rejected that position. */
  serverErrors: Record<number, string>;
  onChange: (terms: string[]) => void;
}) {
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const inputId = useId();
  const errorId = `${inputId}-error`;
  const t = de.policy.terms;

  function add() {
    const problem = checkTerm(value, terms);
    if (problem !== null) {
      setError(fmt(t[problem], { min: TERM_MIN, max: problem === "errorTooMany" ? TERMS_MAX : TERM_MAX }));
      return;
    }
    setError(null);
    onChange([...terms, value.trim()]);
    setValue("");
  }

  return (
    <div className="stack">
      <div className="section-note">
        <p className="section-hint">{t.intro}</p>
        <details>
          <summary>{de.common.button.showDetails}</summary>
          <p>{t.action}</p>
          <p>{fmt(t.limitHint, { max: TERMS_MAX })}</p>
          <p>{t.privacyNote}</p>
        </details>
      </div>
      <div className="group">
        <div className="group__row">
          <div className="group__label">
            <label htmlFor={inputId}>{t.fieldLabel}</label>
            <p className="field__hint" id={`${inputId}-hint`}>
              {fmt(t.fieldHint, { min: TERM_MIN, max: TERM_MAX })}
            </p>
          </div>
          <div className="group__control">
            {/* Terms can be client or project names: no translation, spell check, writing
                suggestions or autofill (LP-11). */}
            <input
              id={inputId}
              type="text"
              className="notranslate"
              translate="no"
              autoComplete="off"
              autoCorrect="off"
              autoCapitalize="off"
              spellCheck={false}
              writingsuggestions="false"
              value={value}
              aria-invalid={error !== null}
              aria-describedby={error !== null ? `${inputId}-hint ${errorId}` : `${inputId}-hint`}
              onChange={(event) => setValue(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  add();
                }
              }}
            />
            <button type="button" className="btn" onClick={add}>
              {t.add}
            </button>
          </div>
        </div>
        {error !== null && (
          <div className="group__row">
            <p className="field__error" id={errorId} role="alert">
              {error}
            </p>
          </div>
        )}
      </div>
      {terms.length === 0 ? (
        <p className="muted">{t.empty}</p>
      ) : (
        <ul className="group terms-list notranslate" translate="no" aria-label={t.listLabel}>
          {terms.map((term, index) => (
            <li key={`${term}-${index}`} className="group__row">
              <span className="mono">{term}</span>
              <button
                type="button"
                className="btn btn--quiet"
                aria-label={fmt(t.removeLabel, { name: term })}
                onClick={() => onChange(terms.filter((_, i) => i !== index))}
              >
                {t.remove}
              </button>
              {serverErrors[index] !== undefined && (
                <p className="field__error terms-list__error" role="alert">
                  {serverErrors[index]}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
      {/* Live count; empty while the list is empty, the empty text above says it. */}
      <p className="field__hint" aria-live="polite">
        {terms.length > 0 && plural({ one: t.count_one, other: t.count_other }, terms.length)}
      </p>
    </div>
  );
}
