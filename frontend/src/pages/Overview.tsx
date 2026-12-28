import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  Database,
  Download,
  FileDown,
  Layers,
  MessageSquare,
  Network,
  ShieldAlert,
  Sparkles,
  Upload,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Cell, Pie, PieChart, ResponsiveContainer } from "recharts";
import { api } from "../api";
import { EmptyState, ErrorBlock, ListingThumb, LoadingBlock, ModuleIcon, Panel, RiskBadge, RiskLegend, ScoreBar } from "../components/Ui";
import { formatDateCompact, formatNumber, MODULE_META, RISK_COLORS, STATUS_LABELS } from "../format";
import { useWorkspace } from "../state";
import type { Overview } from "../types";

function KpiCard({
  icon: Icon,
  tone,
  value,
  label,
  meta,
  tag,
}: {
  icon: typeof Layers;
  tone: "ink" | "red" | "teal" | "amber";
  value: string;
  label: string;
  meta: string;
  tag?: string;
}) {
  return (
    <article className={`kpi-card kpi-${tone}`}>
      <div className="kpi-top">
        <span className="kpi-icon">
          <Icon size={18} />
        </span>
        {tag && <span className="kpi-tag">{tag}</span>}
      </div>
      <div className="kpi-value">{value}</div>
      <div className="kpi-label">{label}</div>
      <div className="kpi-meta">{meta}</div>
    </article>
  );
}

export default function OverviewPage() {
  const { activeDatasetId, activeDataset, datasetsLoading, openUpload, toast } = useWorkspace();
  const navigate = useNavigate();
  const [data, setData] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [exporting, setExporting] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeDatasetId) {
      setData(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const overview = await api.overview(activeDatasetId);
      setData(overview);
    } catch (err) {
      setData(null);
      setError(err instanceof Error ? err.message : "Could not load the overview.");
    } finally {
      setLoading(false);
    }
  }, [activeDatasetId]);

  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  const exportFile = async (kind: "listings" | "report") => {
    if (!activeDatasetId) return;
    setExporting(kind);
    try {
      const path = kind === "report" ? `/api/datasets/${activeDatasetId}/export/report.pdf` : `/api/datasets/${activeDatasetId}/export/listings.csv`;
      const filename = `trustlens_dataset_${activeDatasetId}_${kind === "report" ? "report.pdf" : "listings.csv"}`;
      await api.download(path, filename);
      toast(kind === "report" ? "Investigation brief downloaded." : "Listing risk report downloaded.");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Export failed.", "error");
    } finally {
      setExporting(null);
    }
  };

  if (!activeDatasetId && !loading && !datasetsLoading) {
    return (
      <div className="page">
        <div className="page-head">
          <div>
            <div className="eyebrow">Overview</div>
            <h1>Start with a marketplace dataset</h1>
            <p className="page-sub">Upload a CSV of listings and reviews, add product images, and TrustLens will build your investigation queue.</p>
          </div>
        </div>
        <Panel>
          <EmptyState
            icon={Database}
            title="No datasets yet"
            text="The workspace needs one dataset before it can score listings. You can start with a small CSV and a folder of product images."
            action={
              <button type="button" className="btn btn-primary" onClick={openUpload}>
                <Upload size={15} /> Upload dataset
              </button>
            }
          />
        </Panel>
      </div>
    );
  }

  if (loading && !data) {
    return (
      <div className="page">
        <div className="page-head">
          <div>
            <div className="eyebrow">Overview</div>
            <h1>Investigation overview</h1>
            <p className="page-sub">Loading the latest dataset analysis…</p>
          </div>
        </div>
        <Panel>
          <LoadingBlock label="Loading risk overview…" />
        </Panel>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="page">
        <div className="page-head">
          <div>
            <div className="eyebrow">Overview</div>
            <h1>Investigation overview</h1>
          </div>
        </div>
        <Panel>
          <ErrorBlock message={error ?? "No overview data is available for this dataset."} onRetry={() => setReloadKey((value) => value + 1)} />
        </Panel>
      </div>
    );
  }

  const { kpis, dataset, risk_distribution, module_summary, signal_summary, priority_queue, top_campaigns, recent_activity } = data;
  const chartData = risk_distribution.filter((item) => item.count > 0);
  const topCampaign = top_campaigns[0];
  const dateLabel = formatDateCompact(dataset.completed_at ?? dataset.created_at);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="eyebrow">Overview</div>
          <h1>Investigation overview</h1>
          <p className="page-sub">
            {dataset.name} · {formatNumber(kpis.total_listings)} listings and {formatNumber(kpis.total_reviews)} reviews analysed {dateLabel !== "—" ? `on ${dateLabel}` : ""}.
          </p>
        </div>
        <div className="page-actions">
          <button type="button" className="btn btn-secondary" onClick={() => exportFile("listings")} disabled={exporting !== null}>
            <Download size={15} /> {exporting === "listings" ? "Preparing…" : "Export CSV"}
          </button>
          <button type="button" className="btn btn-primary" onClick={() => exportFile("report")} disabled={exporting !== null}>
            <FileDown size={15} /> {exporting === "report" ? "Building PDF…" : "Export PDF brief"}
          </button>
        </div>
      </div>

      {dataset.warnings.length > 0 && (
        <div className="notice notice-warning">
          <AlertTriangle size={17} />
          <div>
            <strong>Dataset note</strong>
            <span>{dataset.warnings[0]}</span>
          </div>
        </div>
      )}

      <div className="kpi-grid">
        <KpiCard
          icon={Layers}
          tone="ink"
          value={formatNumber(kpis.total_listings)}
          label="Listings analysed"
          meta={`${formatNumber(dataset.image_count)} with images · mean risk ${kpis.mean_risk.toFixed(1)}/100`}
        />
        <KpiCard
          icon={ShieldAlert}
          tone="red"
          tag="High + Critical"
          value={formatNumber(kpis.suspicious_listings)}
          label="Suspicious listings"
          meta={`${kpis.suspicious_share.toFixed(1)}% of listings · ${formatNumber(kpis.open_investigations)} still open`}
        />
        <KpiCard
          icon={MessageSquare}
          tone="teal"
          tag="NLP classifier"
          value={formatNumber(kpis.flagged_reviews)}
          label="Suspicious reviews"
          meta={`of ${formatNumber(kpis.total_reviews)} reviews · ${((kpis.flagged_reviews / Math.max(1, kpis.total_reviews)) * 100).toFixed(1)}% crossed the flag threshold`}
        />
        <KpiCard
          icon={Network}
          tone="amber"
          tag={`${dataset.campaign_count} cluster${dataset.campaign_count === 1 ? "" : "s"}`}
          value={formatNumber(kpis.coordinated_accounts)}
          label="Coordinated accounts"
          meta={`${formatNumber(kpis.behavior_flagged_accounts)} behaviour-flagged of ${formatNumber(kpis.total_accounts)} reviewer accounts`}
        />
      </div>

      <div className="dash-grid">
        <Panel
          eyebrow="Listing exposure"
          title="Risk distribution"
          action={
            <button type="button" className="link-btn" onClick={() => navigate("/listings")}>
              View all listings <ArrowUpRight size={14} />
            </button>
          }
        >
          <div className="risk-chart-layout">
            <div className="donut-wrap">
              <ResponsiveContainer width="100%" height={224}>
                <PieChart>
                  <Pie
                    data={chartData.length ? chartData : [{ category: "Low", count: 1, percentage: 100 }]}
                    dataKey="count"
                    nameKey="category"
                    cx="50%"
                    cy="50%"
                    innerRadius={68}
                    outerRadius={96}
                    paddingAngle={chartData.length > 1 ? 3 : 0}
                    startAngle={90}
                    endAngle={-270}
                    stroke="none"
                    isAnimationActive={false}
                  >
                    {(chartData.length ? chartData : [{ category: "Low" }]).map((entry) => (
                      <Cell key={entry.category} fill={RISK_COLORS[entry.category as keyof typeof RISK_COLORS] ?? "#d7ded9"} />
                    ))}
                  </Pie>
                </PieChart>
              </ResponsiveContainer>
              <div className="donut-center">
                <strong>{formatNumber(kpis.total_listings)}</strong>
                <span>listings</span>
              </div>
            </div>
            <div className="risk-legend">
              {risk_distribution.map((row) => (
                <RiskLegend key={row.category} category={row.category} count={row.count} percentage={row.percentage} />
              ))}
              <div className="risk-legend-foot">
                <span>Critical</span> ≥ 75 <span className="dot-sep">·</span> <span>High</span> 55–74.9 <span className="dot-sep">·</span> <span>Medium</span> 30–54.9
              </div>
            </div>
          </div>
        </Panel>

        <Panel eyebrow="Module averages" title="How the signals break down">
          <div className="module-list">
            {module_summary.map((module) => {
              const meta = MODULE_META[module.key] ?? { label: module.label, short: module.label, color: "#0f8f6f", soft: "#e6f5f0" };
              return (
                <div className="module-row" key={module.key}>
                  <div className="module-row-head">
                    <div className="module-name">
                      <span className="module-icon-chip" style={{ background: meta.soft, color: meta.color }}>
                        <ModuleIcon module={module.key} />
                      </span>
                      <div>
                        <strong>{module.label}</strong>
                        <span>
                          average score <b>{module.average_score.toFixed(1)}</b>/100 across {module.listings_covered} listings
                        </span>
                      </div>
                    </div>
                    <div className="module-score">
                      <strong>{module.average_score.toFixed(0)}</strong>
                      <span>{Math.round(module.weight * 100)}% weight</span>
                    </div>
                  </div>
                  <div className="module-bar">
                    <div className="module-bar-fill" style={{ width: `${Math.min(100, module.average_score)}%`, background: meta.color }} />
                  </div>
                  <div className="module-row-foot">
                    <span>
                      <b>{module.signal_count}</b> listing{module.signal_count === 1 ? "" : "s"} with a signal
                    </span>
                    <span className="module-bar-note">{module.listings_covered > 0 ? "available for scoring" : "no inputs in this dataset"}</span>
                  </div>
                </div>
              );
            })}
          </div>
          <div className="signal-callout">
            <Sparkles size={17} />
            <p>
              <strong>{signal_summary.multi_signal_listings} listings</strong> show signals in two or more modules. The risk engine reserves Critical for corroborated evidence across image, text and behaviour.
            </p>
          </div>
        </Panel>
      </div>

      <div className="dash-lower">
        <Panel
          eyebrow="Open High & Critical listings"
          title="Priority queue"
          noPadding
          className="queue-panel"
          action={
            <button type="button" className="link-btn" onClick={() => navigate("/listings")}>
              All investigations <ArrowToRight />
            </button>
          }
        >
          {priority_queue.length === 0 ? (
            <div className="panel-pad">
              <EmptyState icon={CheckCircle2} title="Nothing in the priority queue" text="No listing is currently rated High or Critical in this dataset." compact />
            </div>
          ) : (
            <div className="table-scroll">
              <table className="data-table queue-table">
                <thead>
                  <tr>
                    <th>Listing</th>
                    <th>Risk</th>
                    <th>Category</th>
                    <th>Primary signal</th>
                    <th>Reviews</th>
                    <th aria-label="Open" />
                  </tr>
                </thead>
                <tbody>
                  {priority_queue.map((listing) => (
                    <tr key={listing.id} className="clickable-row" onClick={() => navigate(`/listings/${listing.id}`)}>
                      <td>
                        <div className="listing-cell">
                          <ListingThumb listing={listing} size="sm" />
                          <div>
                            <strong>{listing.title}</strong>
                            <span>
                              {listing.external_id} · {listing.category}
                            </span>
                          </div>
                        </div>
                      </td>
                      <td>
                        <div className="score-cell">
                          <strong>{listing.risk_score.toFixed(0)}</strong>
                          <ScoreBar score={listing.risk_score} />
                        </div>
                      </td>
                      <td>
                        <RiskBadge category={listing.risk_category} />
                      </td>
                      <td className="reason-cell">{listing.top_reason ?? "Multiple signals"}</td>
                      <td className="nowrap">
                        <span className={listing.flagged_review_count > 0 ? "review-count flagged" : "review-count"}>
                          {listing.flagged_review_count}
                        </span>
                        <span className="muted"> / {listing.review_count}</span>
                      </td>
                      <td className="chevron-cell">
                        <ArrowUpRight size={16} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <div className="dash-side">
          {topCampaign ? (
            <section className="cluster-card">
              <div className="cluster-card-top">
                <div>
                  <div className="eyebrow eyebrow-light">Top coordination cluster</div>
                  <h2>{topCampaign.label}</h2>
                </div>
                <div className="cluster-confidence">
                  <strong>{Math.round(topCampaign.confidence * 100)}%</strong>
                  <span>confidence</span>
                </div>
              </div>
              <p>{topCampaign.summary}</p>
              <div className="cluster-stats">
                <div>
                  <strong>{topCampaign.account_count}</strong>
                  <span>accounts</span>
                </div>
                <div>
                  <strong>{topCampaign.review_count}</strong>
                  <span>reviews</span>
                </div>
                <div>
                  <strong>{topCampaign.listing_count}</strong>
                  <span>listings</span>
                </div>
              </div>
              <div className="cluster-accounts">
                {topCampaign.account_ids.slice(0, 5).map((account) => (
                  <span key={account}>{account}</span>
                ))}
                {topCampaign.account_ids.length > 5 && <span className="more-chip">+{topCampaign.account_ids.length - 5}</span>}
              </div>
              <button type="button" className="cluster-link" onClick={() => navigate("/accounts")}>
                Inspect accounts &amp; rings <ArrowRight size={15} />
              </button>
            </section>
          ) : (
            <Panel eyebrow="Coordination graph" title="Top coordination cluster">
              <EmptyState icon={Network} title="No coordinated clusters" text="No group met the rule of repeated text plus burst co-review on at least two listings." compact />
            </Panel>
          )}

          <Panel eyebrow="Audit trail" title="Recent analyst activity">
            {recent_activity.length === 0 ? (
              <EmptyState
                icon={ShieldAlert}
                title="No analyst decisions yet"
                text="Open a priority listing to mark it reviewed, clear it or escalate it. Every decision will appear here."
                compact
              />
            ) : (
              <div className="activity-list">
                {recent_activity.map((activity) => (
                  <button type="button" key={activity.id} className="activity-row" onClick={() => navigate(`/listings/${activity.listing_id}`)}>
                    <span className={`activity-dot ${activity.action === "escalated" ? "red" : activity.action === "cleared" ? "green" : "amber"}`} />
                    <div>
                      <p>
                        <strong>{activity.user_name}</strong> marked <b>{activity.listing_external_id}</b> as {STATUS_LABELS[activity.action]?.toLowerCase() ?? activity.action}.
                      </p>
                      {activity.note && <span className="activity-note">“{activity.note}”</span>}
                      <time>{formatDateCompact(activity.created_at)}</time>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
}

function ArrowToRight() {
  return <ArrowRight size={14} />;
}
