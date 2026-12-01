import { clsx } from "clsx";
import { useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../../hooks/useAuth";
import { roleLabels } from "../../lib/format";

const BASE_NAV = [
  { to: "/", label: "Trafic FAI", icon: "M3 17l5-6 4 4 5-8 4 5" },
  { to: "/top/urls", label: "URL visitées", icon: "M10 13a5 5 0 007 0l3-3a5 5 0 00-7-7l-1 1M14 11a5 5 0 00-7 0l-3 3a5 5 0 007 7l1-1" },
  { to: "/top", label: "Top consommateurs", icon: "M4 19h16M7 16V9M12 16V5M17 16v-4" },
];

const BACKOFFICE_NAV = {
  to: "/backoffice",
  label: "Backoffice",
  icon: "M12 15a3 3 0 100-6 3 3 0 000 6zM19.4 15a1.7 1.7 0 00.3 1.9l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.9-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1-1.6 1.7 1.7 0 00-1.9.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.9 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.6-1 1.7 1.7 0 00-.3-1.9l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.9.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.9-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.9V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z",
};

const USERS_NAV = {
  to: "/utilisateurs",
  label: "Utilisateurs",
  icon: "M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2M9 11a4 4 0 100-8 4 4 0 000 8zM22 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75",
};

function NavIcon({ path }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="h-4 w-4 shrink-0"
      aria-hidden="true"
    >
      <path d={path} />
    </svg>
  );
}

export function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const navItems =
    user?.role === "admin" ? [...BASE_NAV, USERS_NAV, BACKOFFICE_NAV] : BASE_NAV;

  // `/top` est un préfixe de `/top/urls` : sans test explicite, les deux liens
  // s'allument en même temps. On décide donc nous-mêmes du lien actif.
  function isActive(item) {
    const path = location.pathname;
    if (item.to === "/") return path === "/";
    if (item.to === "/top") {
      return path === "/top" || path.startsWith("/top/filiales");
    }
    return path === item.to;
  }

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="flex min-h-full bg-canvas">
      <aside
        className={clsx(
          "fixed inset-y-0 left-0 z-40 w-60 border-r border-line bg-surface transition-transform lg:static lg:translate-x-0",
          menuOpen ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-16 items-center gap-2 border-b border-line px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-700 text-sm font-bold text-white shadow-lg shadow-brand-700/30">
            F
          </div>
          <div className="leading-tight">
            <p className="text-sm font-semibold text-ink">FAI Monitoring</p>
            <p className="text-[11px] text-muted">GT</p>
          </div>
        </div>

        <nav className="flex flex-col gap-1 p-3">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setMenuOpen(false)}
              className={clsx(
                "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                isActive(item)
                  ? "bg-brand-100 text-brand-500 ring-1 ring-inset ring-brand-200"
                  : "text-muted hover:bg-surface-hover hover:text-ink",
              )}
            >
              <NavIcon path={item.icon} />
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="absolute bottom-0 left-0 right-0 border-t border-line p-3 text-[11px] text-muted">
          <p>Source : Elasticsearch</p>
          <p className="mt-0.5">Aucun historique en base</p>
        </div>
      </aside>

      {menuOpen ? (
        <button
          type="button"
          aria-label="Fermer le menu"
          className="fixed inset-0 z-30 bg-black/50 backdrop-blur-sm lg:hidden"
          onClick={() => setMenuOpen(false)}
        />
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-4 border-b border-line bg-canvas/85 px-4 backdrop-blur-lg lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="btn-ghost px-2 py-1.5 lg:hidden"
              onClick={() => setMenuOpen((open) => !open)}
              aria-label="Ouvrir le menu"
            >
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8">
                <path d="M4 6h16M4 12h16M4 18h16" strokeLinecap="round" />
              </svg>
            </button>
          </div>

          <div className="flex items-center gap-3">
            <div className="text-right">
              <p className="text-xs font-semibold leading-tight text-ink">{user?.full_name}</p>
              <p className="text-[11px] leading-tight text-muted">
                {user ? roleLabels[user.role] : ""}
              </p>
            </div>
            <button type="button" className="btn-ghost" onClick={handleLogout}>
              Déconnexion
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1500px] flex-1 px-4 py-6 lg:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
