import type { LucideIcon } from "lucide-react";
import { AlertCircle, CheckCircle2, ChevronLeft, ChevronRight, ImageOff, Info, Loader2, X } from "lucide-react";
import type { ReactNode } from "react";
import { clampPercent, initials, RISK_COLORS, riskClass, scoreTone, STATUS_LABELS, statusClass } from "../format";
import { useWorkspace } from "../state";
import type { ListingItem } from "../types";

export function RiskBadge({ category, subtle = false }: { category: string; subtle?: boolean }) {
  return <span className={`badge ${riskClass(category)} ${subtle ? "badge-subtle" : ""}`}>{category}</span>;
}

export function StatusBadge({ status }: { status: string }) {
  return <span className={`badge badge-status ${statusClass(status)}`}>{STATUS_LABELS[status] ?? status}</span>;
}

export function PriorityBadge({ priority }: { priority: string }) {
  return <span className={`priority priority-${priority.toLowerCase()}`}>{priority}</span>;
}

export function ScoreBar({ score, height = 6 }: { score: number; height?: number }) {
  const width = clampPercent(score);
  return (
    <div className={`score-bar ${scoreTone(score)}`} style={{ height }}>
      <div className="score-bar-fill" style={{ width: `${width}%` }} />
    </div>
  );
}

export function Stars({ rating }: { rating: number }) {
  return (
    <span className="stars" aria-label={`${rating} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((value) => (
        <span key={value} className={value <= rating ? "star filled" : "star"}>
          ★
        </span>
      ))}
    </span>
  );
}

export function Avatar({ name, tone = "green", size = "md" }: { name: string; tone?: "green" | "amber" | "slate" | "red"; size?: "sm" | "md" | "lg" }) {
  return <span className={`avatar avatar-${tone} avatar-${size}`}>{initials(name)}</span>;
}

export function ListingThumb({ listing, size = "md" }: { listing: Pick<ListingItem, "image_url" | "title">; size?: "sm" | "md" | "lg" }) {
  if (!listing.image_url) {
    return (
      <span className={`listing-thumb listing-thumb-${size} listing-thumb-empty`} aria-label="No image">
        <ImageOff size={size === "sm" ? 14 : 18} />
      </span>
    );
  }
  return <img className={`listing-thumb listing-thumb-${size}`} src={listing.image_url} alt="" />;
}

export function ModuleIcon({ module, size = 16 }: { module: string; size?: number }) {
  const emoji = module === "image" ? "◈" : module === "review" ? "✦" : "◎";
  return (
    <span className={`module-glyph module-glyph-${module}`} style={{ fontSize: size }} aria-hidden="true">
      {emoji}
    </span>
  );
}

export function Panel({
  title,
  eyebrow,
  action,
  children,
  className = "",
  noPadding = false,
}: {
  title?: string;
  eyebrow?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  noPadding?: boolean;
}) {
  return (
    <section className={`panel ${noPadding ? "panel-flush" : ""} ${className}`}>
      {(title || eyebrow || action) && (
        <header className="panel-head">
          <div>
            {eyebrow && <div className="eyebrow">{eyebrow}</div>}
            {title && <h2>{title}</h2>}
          </div>
          {action && <div className="panel-head-action">{action}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

export function LoadingBlock({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="state-block">
      <Loader2 className="spin" size={22} />
      <span>{label}</span>
    </div>
  );
}

export function ErrorBlock({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="state-block state-error">
      <AlertCircle size={22} />
      <span>{message}</span>
      {onRetry && (
        <button type="button" className="btn btn-secondary btn-sm" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  text,
  action,
  compact = false,
}: {
  icon: LucideIcon;
  title: string;
  text?: string;
  action?: ReactNode;
  compact?: boolean;
}) {
  return (
    <div className={`empty-state ${compact ? "empty-compact" : ""}`}>
      <span className="empty-icon">
        <Icon size={20} />
      </span>
      <div>
        <strong>{title}</strong>
        {text && <p>{text}</p>}
      </div>
      {action}
    </div>
  );
}

export function Pagination({
  page,
  pages,
  total,
  onChange,
}: {
  page: number;
  pages: number;
  total: number;
  onChange: (page: number) => void;
}) {
  if (pages <= 1) return null;
  return (
    <div className="pagination">
      <span className="pagination-info">
        Page {page} of {pages} · {total} results
      </span>
      <div className="pagination-buttons">
        <button type="button" className="icon-btn" onClick={() => onChange(Math.max(1, page - 1))} disabled={page <= 1} aria-label="Previous page">
          <ChevronLeft size={16} />
        </button>
        {Array.from({ length: pages }, (_, index) => index + 1)
          .filter((number) => number === 1 || number === pages || Math.abs(number - page) <= 1)
          .map((number, index, list) => (
            <span key={number} className="pagination-item">
              {index > 0 && number - list[index - 1] > 1 && <span className="pagination-gap">…</span>}
              <button type="button" className={`page-btn ${number === page ? "active" : ""}`} onClick={() => onChange(number)}>
                {number}
              </button>
            </span>
          ))}
        <button type="button" className="icon-btn" onClick={() => onChange(Math.min(pages, page + 1))} disabled={page >= pages} aria-label="Next page">
          <ChevronRight size={16} />
        </button>
      </div>
    </div>
  );
}

export function Toasts() {
  const { toasts, dismissToast } = useWorkspace();
  if (toasts.length === 0) return null;
  return (
    <div className="toast-stack" role="status" aria-live="polite">
      {toasts.map((toast) => (
        <div key={toast.id} className={`toast toast-${toast.tone}`}>
          {toast.tone === "success" ? <CheckCircle2 size={17} /> : toast.tone === "error" ? <AlertCircle size={17} /> : <Info size={17} />}
          <span>{toast.message}</span>
          <button type="button" onClick={() => dismissToast(toast.id)} aria-label="Dismiss notification">
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}

export function RiskLegend({ category, count, percentage, color }: { category: string; count: number; percentage: number; color?: string }) {
  return (
    <div className="risk-legend-row">
      <span className="legend-dot" style={{ background: color ?? RISK_COLORS[category as keyof typeof RISK_COLORS] }} />
      <span className="legend-label">{category}</span>
      <span className="legend-count">{count}</span>
      <span className="legend-pct">{percentage.toFixed(1)}%</span>
    </div>
  );
}
