import {
  Activity,
  Bell,
  Building2,
  Database,
  FileDown,
  HeartPulse,
  IndianRupee,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  Settings,
  Wallet,
  X,
} from "lucide-react";
import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/funds", label: "Fund allocation", icon: IndianRupee },
  { to: "/expenditure", label: "Expenditure & utilization", icon: Wallet },
  { to: "/facilities", label: "Health facilities", icon: Building2 },
  { to: "/health-impact", label: "Health impact", icon: HeartPulse },
  { to: "/alerts", label: "Alerts", icon: Bell },
  { to: "/reports", label: "Reports", icon: FileDown },
  { to: "/data-sources", label: "Data sources", icon: Database },
];

function NavItems({ onNavigate }: { onNavigate?: () => void }) {
  const { user } = useAuth();
  const items = user ? [...NAV, { to: "/settings", label: "Settings", icon: Settings }] : NAV;
  return (
    <ul className="space-y-0.5">
      {items.map(({ to, label, icon: Icon, end }) => (
        <li key={to}>
          <NavLink to={to} end={end} onClick={onNavigate}
                   className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${
                     isActive ? "bg-brand/10 font-medium text-brand" : "text-ink-secondary hover:bg-plane hover:text-ink"}`}>
            <Icon className="h-4 w-4" aria-hidden /> {label}
          </NavLink>
        </li>
      ))}
    </ul>
  );
}

export function AppLayout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);

  const brand = (
    <Link to="/" className="flex items-center gap-2 px-3 py-4" aria-label="CivicHealth home">
      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand text-white"><Activity className="h-4 w-4" aria-hidden /></span>
      <span>
        <span className="block text-sm font-semibold text-ink">CivicHealth</span>
        <span className="block text-[11px] text-ink-secondary">Funds → public health impact</span>
      </span>
    </Link>
  );

  const account = (
    <div className="border-t border-line p-3 text-sm">
      {user ? (
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="truncate font-medium text-ink">{user.name}</p>
            <p className="truncate text-xs capitalize text-ink-secondary">{user.role}</p>
          </div>
          <button type="button" onClick={logout} className="btn-secondary px-2 py-1.5" aria-label="Sign out">
            <LogOut className="h-4 w-4" aria-hidden />
          </button>
        </div>
      ) : (
        <Link to="/login" className="btn-secondary w-full"><LogIn className="h-4 w-4" aria-hidden /> Staff sign in</Link>
      )}
    </div>
  );

  return (
    <div className="min-h-screen lg:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2">
        Skip to content
      </a>
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-line bg-surface lg:flex lg:min-h-screen">
        {brand}
        <nav className="flex-1 px-2" aria-label="Main"><NavItems /></nav>
        {account}
      </aside>
      {/* Mobile top bar */}
      <div className="flex items-center justify-between border-b border-line bg-surface px-2 lg:hidden">
        {brand}
        <button type="button" className="btn-secondary mr-2 px-2" onClick={() => setOpen(true)} aria-label="Open menu" aria-expanded={open}>
          <Menu className="h-5 w-5" aria-hidden />
        </button>
      </div>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <button type="button" className="absolute inset-0 bg-black/40" aria-label="Close menu" onClick={() => setOpen(false)} />
          <div className="absolute left-0 top-0 flex h-full w-72 flex-col bg-surface">
            <div className="flex items-center justify-between pr-2">
              {brand}
              <button type="button" className="btn-secondary px-2" onClick={() => setOpen(false)} aria-label="Close menu"><X className="h-5 w-5" aria-hidden /></button>
            </div>
            <nav className="flex-1 px-2" aria-label="Main"><NavItems onNavigate={() => setOpen(false)} /></nav>
            {account}
          </div>
        </div>
      )}
      <main id="main" className="min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-10">
        <div className="mx-auto max-w-7xl"><Outlet /></div>
        <footer className="mx-auto mt-12 max-w-7xl border-t border-line pt-4 text-xs text-ink-secondary">
          Data: Open Government Data (OGD) Platform India —{" "}
          <a className="underline" href="https://data.gov.in" target="_blank" rel="noopener noreferrer">data.gov.in</a>{" "}
          (Government Open Data License – India). Comparisons are descriptive; alerts are signals for verification, not findings of wrongdoing.
        </footer>
      </main>
    </div>
  );
}
