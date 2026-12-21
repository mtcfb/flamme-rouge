import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../api/auth";
import { errorText } from "../api/client";

const DEMO = [
  ["organiser@taurus.test", "Organiser, Taurus Cycling"],
  ["timekeeper@taurus.test", "Timekeeper, Taurus Cycling"],
  ["jury@taurus.test", "Jury, Taurus Cycling"],
  ["organiser@anatolia.test", "Organiser, Anatolia Racing (a second organisation)"],
];

export function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
      const back = (location.state as { from?: string } | null)?.from;
      navigate(back ?? "/staff");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="narrow">
      <h1>Staff sign-in</h1>
      <p className="lede">For organisers, timekeepers and the jury. Following a race needs no account.</p>
      <form onSubmit={submit} className="form">
        <label>
          Email
          <input
            type="email"
            autoComplete="username"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="primary" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
      <div className="demo">
        <h2>Demo accounts</h2>
        <p className="muted">
          Demo only: every account's password is <code>demo1234</code>. Pick one to fill the form.
        </p>
        <ul>
          {DEMO.map(([address, label]) => (
            <li key={address}>
              <button
                type="button"
                className="linklike"
                onClick={() => {
                  setEmail(address);
                  setPassword("demo1234");
                }}
              >
                {address}
              </button>{" "}
              <span className="muted">{label}</span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
