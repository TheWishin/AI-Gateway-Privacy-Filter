import { useState } from "react";
import type { FormEvent } from "react";
import { ApiError } from "../../api/client";
import { DemoBanner } from "../../components/DemoBanner";
import { useSession } from "../../session";
import { de } from "../../texts/de";
import { plural } from "../../texts/format";

/** Login (foundation version; ticket D1-12 may refine). Local demo access, no SSO. */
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

  return (
    <div className="app">
      <DemoBanner />
      <main className="app-main login" id="main">
        <h1>{de.login.heading}</h1>
        <p className="lead">{de.login.demoAccess}</p>
        {signedOutReason === "signed-out" && <p role="status">{de.login.signedOut}</p>}
        {signedOutReason === "expired" && <p role="status">{de.login.sessionExpired}</p>}
        <p>{de.login.intro}</p>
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
              aria-describedby={error !== null ? "password-error" : undefined}
            />
            {error !== null && (
              <p className="field__error" id="password-error" role="alert">
                {error}
              </p>
            )}
          </div>
          <button type="submit" className="btn btn--primary" aria-busy={busy}>
            {busy ? de.login.submitLoading : de.login.submit}
          </button>
        </form>
        <section className="section">
          <h2>{de.login.aboutTitle}</h2>
          <p>{de.login.aboutBody}</p>
          <p>{de.login.aboutCoverage}</p>
        </section>
      </main>
    </div>
  );
}
