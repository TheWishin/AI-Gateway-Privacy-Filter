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
      <p>{t.intro}</p>
      <p className="field__hint">{t.testDataHint}</p>
      <div className="field">
        <label htmlFor={inputId}>{t.fieldLabel}</label>
        <p className="field__hint">{fmt(t.fieldHint, { min: TERM_MIN, max: TERM_MAX })}</p>
        <div className="cluster">
          <input
            id={inputId}
            type="text"
            autoComplete="off"
            value={value}
            aria-invalid={error !== null}
            aria-describedby={error !== null ? errorId : undefined}
            onChange={(event) => setValue(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                add();
              }
            }}
          />
          <button type="button" className="btn btn--secondary" onClick={add}>
            {t.add}
          </button>
        </div>
        {error !== null && (
          <p className="field__error" id={errorId} role="alert">
            {error}
          </p>
        )}
        <p className="field__hint">{fmt(t.limitHint, { max: TERMS_MAX })}</p>
      </div>
      <p aria-live="polite">{plural({ one: t.count_one, other: t.count_other }, terms.length)}</p>
      {terms.length === 0 ? (
        <p className="muted">{t.empty}</p>
      ) : (
        <ul className="terms-list" aria-label={t.listLabel}>
          {terms.map((term, index) => (
            <li key={`${term}-${index}`}>
              <span className="terms-list__item">
                <span className="mono">{term}</span>
                <button
                  type="button"
                  className="btn btn--quiet"
                  aria-label={fmt(t.removeLabel, { name: term })}
                  onClick={() => onChange(terms.filter((_, i) => i !== index))}
                >
                  {t.remove}
                </button>
              </span>
              {serverErrors[index] !== undefined && (
                <p className="field__error" role="alert">
                  {serverErrors[index]}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
      <p className="field__hint">{t.privacyNote}</p>
    </div>
  );
}
