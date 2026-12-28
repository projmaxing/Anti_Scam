import {
  ChevronDown,
  Database,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Network,
  ShieldAlert,
  Upload,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { initials } from "../format";
import { useAuth, useWorkspace } from "../state";
import { Toasts } from "./Ui";
import { UploadModal } from "./UploadModal";

const NAV_GROUPS = [
  {
    label: "Workspace",
    items: [
      { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
      { to: "/listings", label: "Investigations", icon: ShieldAlert },
      { to: "/reviews", label: "Review signals", icon: MessageSquare },
      { to: "/accounts", label: "Accounts & rings", icon: Network },
    ],
  },
  {
    label: "System",
    items: [
      { to: "/datasets", label: "Datasets", icon: Database },
      { to: "/model", label: "Model lab", icon: FlaskConical },
    ],
  },
];

function crumbFor(pathname: string): string {
  if (pathname === "/") return "Overview";
  if (pathname.startsWith("/listings/")) return "Investigation file";
  if (pathname.startsWith("/listings")) return "Investigations";
  if (pathname.startsWith("/reviews")) return "Review signals";
  if (pathname.startsWith("/accounts")) return "Accounts & rings";
  if (pathname.startsWith("/datasets")) return "Datasets";
  if (pathname.startsWith("/model")) return "Model lab";
  return "Workspace";
}

export function BrandMark({ size = 36 }: { size?: number }) {
  return (
    <span className="brand-mark" style={{ width: size, height: size }} aria-hidden="true">
      <svg viewBox="0 0 40 40" width={size} height={size} fill="none">
        <rect width="40" height="40" rx="11" fill="#C7F26B" />
        <circle cx="20" cy="20" r="10.5" stroke="#0B1D19" strokeWidth="2.4" />
        <circle cx="20" cy="20" r="4.6" stroke="#0B1D19" strokeWidth="2.4" />
        <path d="M27.5 27.5L33 33" stroke="#0B1D19" strokeWidth="3" strokeLinecap="round" />
      </svg>
    </span>
  );
}

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { user, logout } = useAuth();
  const location = useLocation();
  useEffect(() => {
    onClose();
  }, [location.pathname, onClose]);

  return (
    <>
      <div className={`sidebar-scrim ${open ? "show" : ""}`} onClick={onClose} aria-hidden="true" />
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <div className="sidebar-top">
          <div className="sidebar-brand">
            <BrandMark size={36} />
            <div className="sidebar-brand-text">
              <span className="brand-name">TrustLens</span>
              <span className="brand-sub">Content integrity</span>
            </div>
          </div>
          <button type="button" className="sidebar-close" onClick={onClose} aria-label="Close navigation">
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav" aria-label="Main navigation">
          {NAV_GROUPS.map((group) => (
            <div className="nav-group" key={group.label}>
              <div className="nav-label">{group.label}</div>
              {group.items.map((item) => (
                <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
                  <item.icon size={17} strokeWidth={2} />
                  <span>{item.label}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="engine-status">
            <span className="pulse-dot" />
            <div>
              <strong>4 engines online</strong>
              <span>Vision · NLP · Behaviour · Risk</span>
            </div>
          </div>
          <div className="sidebar-user">
            <span className="avatar avatar-lime avatar-md">{initials(user?.name ?? "TL")}</span>
            <div className="sidebar-user-text">
              <strong>{user?.name}</strong>
              <span>{user?.role}</span>
            </div>
            <button type="button" className="sidebar-logout" onClick={logout} title="Sign out" aria-label="Sign out">
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}

export function Layout() {
  const { user } = useAuth();
  const { datasets, activeDatasetId, activeDataset, selectDataset, openUpload, datasetsLoading } = useWorkspace();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const location = useLocation();

  return (
    <div className="app-shell">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="app-main">
        <header className="topbar">
          <div className="topbar-left">
            <button type="button" className="icon-btn menu-btn" onClick={() => setSidebarOpen(true)} aria-label="Open navigation">
              <Menu size={19} />
            </button>
            <div className="topbar-crumb">
              <span className="topbar-workspace">Trust &amp; Safety workspace</span>
              <span className="topbar-separator">/</span>
              <span className="topbar-current">{crumbFor(location.pathname)}</span>
            </div>
          </div>
          <div className="topbar-right">
            <label className="dataset-picker">
              <Database size={15} />
              <span className="dataset-picker-label">Dataset</span>
              <div className="dataset-picker-select">
                <select
                  value={activeDatasetId ?? ""}
                  onChange={(event) => selectDataset(Number(event.target.value))}
                  disabled={datasets.length === 0 || datasetsLoading}
                  aria-label="Active dataset"
                >
                  {datasets.length === 0 && <option value="">{datasetsLoading ? "Loading…" : "No datasets yet"}</option>}
                  {datasets.map((dataset) => (
                    <option key={dataset.id} value={dataset.id}>
                      {dataset.name}
                    </option>
                  ))}
                </select>
                <ChevronDown size={14} />
              </div>
            </label>
            <button type="button" className="btn btn-accent topbar-upload" onClick={openUpload}>
              <Upload size={15} />
              <span>Upload dataset</span>
            </button>
          </div>
        </header>

        <main className="page-content">
          <Outlet />
        </main>
        <footer className="app-footer">
          <span>TrustLens MVP v1.0 · Scores support analyst decisions; they are not proof of fraud.</span>
          <span>{activeDataset ? `Viewing ${activeDataset.name}` : user ? "No dataset selected" : ""}</span>
        </footer>
      </div>
      <UploadModal />
      <Toasts />
    </div>
  );
}
