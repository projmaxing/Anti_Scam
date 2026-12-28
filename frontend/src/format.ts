import type { ListingStatus, RiskCategory } from "./types";

export const RISK_COLORS: Record<RiskCategory, string> = {
  Critical: "#c63a2c",
  High: "#d96a28",
  Medium: "#b8911c",
  Low: "#207b5d",
};

export const MODULE_META: Record<string, { label: string; short: string; color: string; soft: string }> = {
  image: { label: "Image authenticity", short: "Image", color: "#3a78a8", soft: "#eaf2f9" },
  review: { label: "Review language", short: "Review", color: "#0f8f6f", soft: "#e6f5f0" },
  behavior: { label: "Reviewer behaviour", short: "Behaviour", color: "#c57712", soft: "#fbf1e1" },
};

export const STATUS_LABELS: Record<string, string> = {
  open: "Open",
  reviewed: "Reviewed",
  cleared: "Cleared",
  escalated: "Escalated",
  reopened: "Reopened",
};

export function riskClass(category: string): string {
  return `risk-${category.toLowerCase()}`;
}

export function statusClass(status: ListingStatus | string): string {
  return `status-${status.toLowerCase()}`;
}

export function scoreTone(score: number): string {
  if (score >= 75) return "score-critical";
  if (score >= 55) return "score-high";
  if (score >= 30) return "score-medium";
  return "score-low";
}

export function formatPercent(value: number, digits = 0): string {
  return `${(value * 100).toFixed(digits)}%`;
}

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("en-US").format(value);
}

export function formatPrice(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: value % 1 === 0 ? 0 : 2 }).format(value);
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric" }).format(date);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }).format(date);
}

export function formatDateCompact(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }).format(date);
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export function titleCase(value: string): string {
  return value.replace(/(^|\s)\S/g, (letter) => letter.toUpperCase());
}

export function clampPercent(value: number): number {
  return Math.max(0, Math.min(100, value));
}

export function formatDuration(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined || !Number.isFinite(minutes)) return "—";
  const value = Math.max(0, minutes);
  if (value >= 1440) return `${(value / 1440).toFixed(1)}d`;
  if (value >= 60) return `${(value / 60).toFixed(1)}h`;
  return `${Math.round(value)}m`;
}
