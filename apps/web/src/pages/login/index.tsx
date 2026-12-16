import { useState } from "react";
import type { FormEvent } from "react";
import { ApiError } from "../../api/client";
import { LoginFooter } from "../../components/About";
import { DemoBanner } from "../../components/DemoBanner";
import { AppMark } from "../../components/Icon";
import { useSession } from "../../session";
import { de } from "../../texts/de";
import { plural } from "../../texts/format";

/**
 * Login: small native sign-in panel (D1-15). Local demo access, no SSO. The footer line names
 * the maker and links to lelu.one.
 */
export default function LoginPage() {
  const { signIn, signedOutReason } = useSession();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) {
      return;
    }
    if (password === "") {
      setError(de.login.passwordEmpty);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await signIn(password);
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 429) {
        const seconds = caught.retryAfterSeconds ?? 60;
        setError(
          plural(
            { one: de.login.tooManyAttempts_one, other: de.login.tooManyAttempts_other },
            seconds,
          ),
        );
      } else {
        setError(de.login.failed);
      }
    } finally {
      setPassword("");
      setBusy(false);
    }
  }

  const describedBy = error !== null ? "password-hint password-error" : "password-hint";
  return (
    <div className="login-window">
      <DemoBanner />
      <main className="login" id="main">
        <div className="login__panel">
          <AppMark className="app-mark login__mark" />
          <h1>{de.login.heading}</h1>
          <p className="login__sub">{de.login.demoAccess}</p>
          {signedOutReason === "signed-out" && (
            <p className="notice" role="status">
              {de.login.signedOut}
            </p>
          )}
          {signedOutReason === "expired" && (
            <p className="notice notice--warning" role="status">
              {de.login.sessionExpired}
            </p>
          )}
          <form onSubmit={(event) => void onSubmit(event)} noValidate>
            <div className="field">
              <label htmlFor="password">{de.login.passwordLabel}</label>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                aria-invalid={error !== null}
                aria-describedby={describedBy}
              />
              <p className="field__hint" id="password-hint">
                {de.login.intro}
              </p>
              {error !== null && (
                <p className="field__error" id="password-error" role="alert">
                  {error}
                </p>
              )}
            </div>
            <div className="actions actions--end">
              <button type="submit" className="btn btn--primary" aria-busy={busy}>
                {busy ? de.login.submitLoading : de.login.submit}
              </button>
            </div>
          </form>
        </div>
        <details className="login__about">
          <summary>{de.login.aboutTitle}</summary>
          <p>{de.login.aboutBody}</p>
          <p>{de.login.aboutCoverage}</p>
        </details>
      </main>
      <LoginFooter />
    </div>
  );
}
