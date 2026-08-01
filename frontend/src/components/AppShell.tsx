import { NavLink, Outlet } from "react-router-dom";

export function AppShell() {
  return (
    <div className="app-shell">
      <header className="topbar">
        <NavLink to="/" className="brand" aria-label="AI Help Desk home">
          <span className="brand-mark">HD</span>
          <span>
            <strong>AI Help Desk</strong>
            <small>Smart IT support</small>
          </span>
        </NavLink>
        <nav aria-label="Main navigation">
          <NavLink to="/dashboard">My tickets</NavLink>
          <NavLink to="/tickets/new">New ticket</NavLink>
          <NavLink to="/agent">Agent view</NavLink>
        </nav>
      </header>
      <main>
        <Outlet />
      </main>
      <footer>AI suggestions support—not replace—human troubleshooting decisions.</footer>
    </div>
  );
}

