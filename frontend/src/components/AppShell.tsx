import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/auth-context";

export function AppShell() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await signOut();
    navigate("/");
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <NavLink to={user ? "/dashboard" : "/"} className="brand" aria-label="AI Help Desk home">
          <span className="brand-mark">HD</span>
          <span>
            <strong>AI Help Desk</strong>
            <small>Smart IT support</small>
          </span>
        </NavLink>
        {user ? (
          <div className="navigation-group">
            <nav aria-label="Main navigation">
              <NavLink to="/dashboard">My tickets</NavLink>
              <NavLink to="/tickets/new">New ticket</NavLink>
              {user.role === "administrator" ? (
                <NavLink to="/admin">Admin queue</NavLink>
              ) : null}
            </nav>
            <span className="user-chip">{user.full_name}</span>
            <button className="text-button" type="button" onClick={handleLogout}>
              Sign out
            </button>
          </div>
        ) : null}
      </header>
      <main>
        <Outlet />
      </main>
      <footer>Secure, trackable IT support from request to resolution.</footer>
    </div>
  );
}
