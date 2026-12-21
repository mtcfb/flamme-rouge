import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../api/auth";
import { fetchHealth, healthLabel, type Health } from "../health";

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const home = useLocation().pathname === "/";
  const [health, setHealth] = useState<Health | null | undefined>(undefined);
  useEffect(() => {
    fetchHealth().then(setHealth);
  }, []);
  const staff = (user?.memberships.length ?? 0) > 0;

  return (
    <div className={home ? "shell home-shell" : "shell"}>
      <header className="top">
        <Link to="/" className="brand" aria-label="Flamme Rouge, home">
          <span className="flag" aria-hidden="true" />
          Flamme <span>Rouge</span>
        </Link>
        <nav className="nav">
          <NavLink to="/" end>
            Races
          </NavLink>
          {staff && <NavLink to="/staff">Race office</NavLink>}
          {user ? (
            <button
              type="button"
              className="linklike"
              onClick={() => {
                logout();
                navigate("/");
              }}
            >
              Sign out {user.display_name.split(" ")[0]}
            </button>
          ) : (
            <NavLink to="/login">Staff sign-in</NavLink>
          )}
        </nav>
      </header>
      <main className={home ? "page-wide" : "page"}>
        <Outlet />
      </main>
      <footer className="foot">
        <span>Flamme Rouge · run, publish and follow bicycle races</span>
        <span role="status">{health === undefined ? "Checking…" : healthLabel(health)}</span>
        <a href="/api/docs">API docs</a>
      </footer>
    </div>
  );
}

export function Loading({ what = "Loading" }: { what?: string }) {
  return (
    <p className="muted" role="status" aria-live="polite">
      {what}…
    </p>
  );
}

export function ErrorBox({ error, children }: { error?: unknown; children?: ReactNode }) {
  const message = error instanceof Error ? error.message : children;
  return (
    <div className="error" role="alert">
      {message}
    </div>
  );
}
