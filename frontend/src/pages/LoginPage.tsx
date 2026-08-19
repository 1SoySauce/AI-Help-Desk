import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { getApiHealth } from "../api/client";
import { useAuth } from "../auth/auth-context";
import { publicRegistrationEnabled } from "../config";

type ApiState = "checking" | "online" | "offline";

export function LoginPage() {
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [apiState, setApiState] = useState<ApiState>("checking");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const registrationMessage = (location.state as { registered?: boolean } | null)?.registered;

  useEffect(() => {
    const controller = new AbortController();
    getApiHealth(controller.signal)
      .then(() => setApiState("online"))
      .catch(() => setApiState("offline"));
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (user) navigate(user.role === "administrator" ? "/admin" : "/dashboard", { replace: true });
  }, [navigate, user]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const currentUser = await signIn(email, password);
      navigate(currentUser.role === "administrator" ? "/admin" : "/dashboard", {
        replace: true,
      });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Sign in failed. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="hero-grid">
      <div className="hero-copy">
        <span className="eyebrow">IT support, clearly tracked</span>
        <h1>Get help faster. Keep every request accountable.</h1>
        <p>
          Describe the issue, follow its status, and continue the conversation with your
          help desk team in one secure place.
        </p>
        <div className="feature-row">
          <span>Secure account access</span>
          <span>Clear ticket status</span>
          <span>Human support</span>
        </div>
      </div>

      <div className="panel login-card">
        <div className={`status-pill ${apiState}`}>
          <span /> API {apiState}
        </div>
        <h2>Welcome back</h2>
        <p className="muted">Sign in to view and manage your support requests.</p>
        {registrationMessage ? (
          <div className="success-message">Account created. You can sign in now.</div>
        ) : null}
        {error ? <div className="error-message" role="alert">{error}</div> : null}
        <form onSubmit={handleSubmit}>
          <label>
            Email address
            <input
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </label>
          <label>
            Password
            <input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </label>
          <button type="submit" disabled={submitting}>
            {submitting ? "Signing in…" : "Sign in"}
          </button>
        </form>
        {publicRegistrationEnabled ? (
          <p className="form-footer">
            Need an account? <Link to="/register">Create one</Link>
          </p>
        ) : (
          <p className="form-footer">This portfolio demo uses the documented demo accounts.</p>
        )}
      </div>
    </section>
  );
}
