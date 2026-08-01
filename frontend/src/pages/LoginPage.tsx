import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getApiHealth } from "../api/client";

type ApiState = "checking" | "online" | "offline";

export function LoginPage() {
  const [apiState, setApiState] = useState<ApiState>("checking");

  useEffect(() => {
    const controller = new AbortController();
    getApiHealth(controller.signal)
      .then(() => setApiState("online"))
      .catch(() => setApiState("offline"));
    return () => controller.abort();
  }, []);

  return (
    <section className="hero-grid">
      <div className="hero-copy">
        <span className="eyebrow">IT support, intelligently triaged</span>
        <h1>Get unstuck faster. Keep every request accountable.</h1>
        <p>
          Describe the problem in your own words, review practical AI-assisted steps,
          and submit a trackable support ticket whenever you still need help.
        </p>
        <div className="feature-row">
          <span>Guided troubleshooting</span>
          <span>Clear ticket status</span>
          <span>Human agent support</span>
        </div>
      </div>

      <div className="panel login-card">
        <div className={`status-pill ${apiState}`}>
          <span /> API {apiState}
        </div>
        <h2>Welcome back</h2>
        <p className="muted">Authentication will be connected in Phase 2.</p>
        <form onSubmit={(event) => event.preventDefault()}>
          <label>
            Email address
            <input type="email" placeholder="you@example.com" disabled />
          </label>
          <label>
            Password
            <input type="password" placeholder="••••••••" disabled />
          </label>
          <button type="submit" disabled>Sign in</button>
        </form>
        <p className="form-footer">
          Need an account? <Link to="/register">Create one</Link>
        </p>
      </div>
    </section>
  );
}

