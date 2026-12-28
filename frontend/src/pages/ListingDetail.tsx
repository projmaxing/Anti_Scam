import {
  AlertCircle,
  ArrowLeft,
  BadgeCheck,
  CheckCircle2,
  Clock,
  Eye,
  Flag,
  ImageOff,
  Info,
  Loader2,
  MessageSquare,
  Network,
  RotateCcw,
  ShieldAlert,
  Users,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { Avatar, EmptyState, ErrorBlock, LoadingBlock, ModuleIcon, Panel, PriorityBadge, RiskBadge, ScoreBar, Stars, StatusBadge } from "../components/Ui";
import { clampPercent, formatDateTime, formatDuration, formatPrice, MODULE_META, scoreTone, STATUS_LABELS } from "../format";
import { useWorkspace } from "../state";
import type { ListingDetail, ListingStatus, ModuleScore } from "../types";

const ACTION_ICONS: Record<string, typeof Flag> = {
  escalated: Flag,
  cleared: CheckCircle2,
  reviewed: Eye,
  reopened: RotateCcw,
};

function imageLevelClass(level: string): string {
  if (level === "high") return "high";
  if (level === "elevated") return "elevated";
  if (level === "inconclusive") return "inconclusive";
  if (level === "informational") return "info";
  return "low";
}

function RiskGauge({ score }: { score: number }) {
  return (
    <div className="risk-gauge">
      <div className="risk-gauge-track">
        <span className="risk-gauge-marker" style={{ left: `${clampPercent(score)}%` }} />
      </div>
      <div className="risk-gauge-labels">
        <span>0</span>
        <span>30</span>
        <span>55</span>
        <span>75</span>
        <span>100</span>
      </div>
    </div>
  );
}

function ModuleContribution({ moduleKey, module }: { moduleKey: string; module: ModuleScore }) {
  const meta = MODULE_META[moduleKey] ?? { label: moduleKey, short: moduleKey, color: "#64736e", soft: "#eef2ef" };
  if (!module.available) {
    return (
      <div className="contribution-row unavailable">
        <div className="contribution-head">
          <span className="contribution-name">
            <span className="module-icon-chip" style={{ background: meta.soft, color: meta.color }}>
              <ModuleIcon module={moduleKey} />
            </span>
            {meta.label}
          </span>
          <span className="contribution-points">No input</span>
        </div>
        <div className="contribution-meta">Weight kept at {Math.round((module.base_weight ?? module.weight) * 100)}% · 0 pts added</div>
      </div>
    );
  }
  return (
    <div className="contribution-row">
      <div className="contribution-head">
        <span className="contribution-name">
          <span className="module-icon-chip" style={{ background: meta.soft, color: meta.color }}>
            <ModuleIcon module={moduleKey} />
          </span>
          {meta.label}
        </span>
        <span className="contribution-points">+{module.contribution.toFixed(1)} pts</span>
      </div>
      <div className="contribution-bar">
        <div style={{ width: `${clampPercent(module.score)}%`, background: meta.color }} />
      </div>
      <div className="contribution-meta">
        <span>
          module score <b>{module.score.toFixed(1)}</b>/100
        </span>
        <span>× {Math.round(module.weight * 100)}% weight</span>
      </div>
    </div>
  );
}

export default function ListingDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { toast } = useWorkspace();
  const [data, setData] = useState<ListingDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState<ListingStatus | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const listingId = Number(id);

  const load = useCallback(async () => {
    if (!Number.isFinite(listingId) || listingId <= 0) {
      setError("This investigation link is not valid.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const detail = await api.listing(listingId);
      setData(detail);
      setNote("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load this listing.");
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [listingId]);

  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  const applyStatus = async (nextStatus: ListingStatus) => {
    if (!data || saving) return;
    setSaving(nextStatus);
    setActionError(null);
    try {
      const updated = await api.updateStatus(data.id, nextStatus, note);
      setData(updated);
      setNote("");
      toast(`Listing ${updated.external_id} marked as ${STATUS_LABELS[nextStatus].toLowerCase()}.`);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Could not update the listing.";
      setActionError(message);
      toast(message, "error");
    } finally {
      setSaving(null);
    }
  };

  if (loading && !data) {
    return (
      <div className="page">
        <button type="button" className="back-link" onClick={() => navigate("/listings")}>
          <ArrowLeft size={15} /> Back to investigations
        </button>
        <Panel>
          <LoadingBlock label="Loading the investigation file…" />
        </Panel>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="page">
        <button type="button" className="back-link" onClick={() => navigate("/listings")}>
          <ArrowLeft size={15} /> Back to investigations
        </button>
        <Panel>
          <ErrorBlock message={error ?? "Listing not found."} onRetry={() => setReloadKey((value) => value + 1)} />
        </Panel>
      </div>
    );
  }

  const image = data.image_analysis;
  const modules = data.module_scores;
  const flaggedCount = data.flagged_review_count;
  const reviewers = [...data.reviewers].sort((a, b) => b.behavior_score - a.behavior_score);

  return (
    <div className="page detail-page">
      <button type="button" className="back-link" onClick={() => navigate("/listings")}>
        <ArrowLeft size={15} /> Back to investigations
      </button>

      <div className="detail-head">
        <div className="detail-head-main">
          <div className="detail-kicker">
            <span className="mono">{data.external_id}</span>
            <span className="dot-sep">·</span>
            <span>{data.category}</span>
            <span className="dot-sep">·</span>
            <span>Seller {data.seller_id}</span>
            {data.price !== null && (
              <>
                <span className="dot-sep">·</span>
                <span>{formatPrice(data.price)}</span>
              </>
            )}
          </div>
          <h1>{data.title}</h1>
          <div className="detail-badges">
            <RiskBadge category={data.risk_category} />
            <PriorityBadge priority={data.priority} />
            <StatusBadge status={data.status} />
            <span className="detail-updated">Updated {formatDateTime(data.updated_at)}</span>
          </div>
        </div>
      </div>

      <div className="detail-grid">
        {/* ---- Image module ------------------------------------------------ */}
        <Panel
          eyebrow="Module 01 · Computer vision"
          title="Product image"
          className="evidence-panel"
          action={<span className="model-chip">Swin · int8 ONNX</span>}
        >
          {image.available && data.image_url ? (
            <>
              <div className="evidence-image-wrap">
                <img src={data.image_url} alt={`Product image for ${data.title}`} />
                <span className={`image-verdict ${image.ai_probability >= 0.6 ? "high" : image.ai_probability >= 0.35 ? "mid" : "low"}`}>
                  {image.ai_probability >= 0.6 ? "Synthetic signal" : image.ai_probability >= 0.35 ? "Uncertain" : "No strong signal"}
                </span>
              </div>
              <div className="likelihood-block">
                <div className="likelihood-head">
                  <span>AI-generated likelihood</span>
                  <strong>{Math.round(image.ai_probability * 100)}%</strong>
                </div>
                <div className="likelihood-bar">
                  <div
                    className={image.ai_probability >= 0.6 ? "high" : image.ai_probability >= 0.35 ? "mid" : "low"}
                    style={{ width: `${clampPercent(image.ai_probability * 100)}%` }}
                  />
                  <span className="threshold-marker" style={{ left: "50%" }} title="Model decision boundary (50%)" />
                </div>
                <div className="likelihood-scale">
                  <span>Likely authentic</span>
                  <span>Uncertain</span>
                  <span>Likely synthetic</span>
                </div>
              </div>
              <div className="indicator-list">
                {image.indicators.map((indicator, index) => (
                  <details className="indicator-row" key={indicator.name} open={index === 0}>
                    <summary>
                      <span className={`indicator-dot ${imageLevelClass(indicator.level)}`} />
                      <strong>{indicator.name}</strong>
                      <span className={`level-tag level-${imageLevelClass(indicator.level)}`}>{indicator.level}</span>
                    </summary>
                    <p>{indicator.detail}</p>
                  </details>
                ))}
              </div>
              <div className="forensics-grid">
                <div>
                  <span>ELA peak</span>
                  <strong>{typeof image.forensics.ela_peak_ratio === "number" ? image.forensics.ela_peak_ratio.toFixed(2) : "—"}</strong>
                </div>
                <div>
                  <span>Noise var.</span>
                  <strong>{typeof image.forensics.noise_variation === "number" ? image.forensics.noise_variation.toFixed(2) : "—"}</strong>
                </div>
                <div>
                  <span>EXIF</span>
                  <strong>{image.forensics.exif_present ? "Present" : "Absent"}</strong>
                </div>
                <div>
                  <span>Pixels</span>
                  <strong>{image.forensics.width && image.forensics.height ? `${image.forensics.width}×${image.forensics.height}` : "—"}</strong>
                </div>
              </div>
              <p className="module-footnote">
                Forensic checks provide context only. The classifier score drives image risk. The model evaluates the whole image and cannot localise small edits.
              </p>
            </>
          ) : (
            <div className="evidence-missing">
              <span className="evidence-missing-icon">
                <ImageOff size={24} />
              </span>
              <strong>Image module did not run</strong>
              <p>{image.summary || "No image was available for this listing."}</p>
              <span className="module-footnote">
                {data.image_filename ? `Expected filename: ${data.image_filename}` : "No image_file value was supplied in the CSV."} The missing module keeps its weight and adds 0 points.
              </span>
            </div>
          )}
        </Panel>

        {/* ---- Risk engine -------------------------------------------------- */}
        <Panel eyebrow="Module 04 · Trust Intelligence Engine" title="Risk assessment" className="risk-panel">
          <div className="risk-hero">
            <div className={`risk-score-big ${scoreTone(data.risk_score)}`}>
              {data.risk_score.toFixed(1)}
              <span>/100</span>
            </div>
            <div className="risk-hero-side">
              <div className="risk-hero-badges">
                <RiskBadge category={data.risk_category} />
                <PriorityBadge priority={data.priority} />
              </div>
              <span className="confidence-note">Evidence confidence {Math.round(data.confidence * 100)}%</span>
            </div>
          </div>
          <RiskGauge score={data.risk_score} />
          <p className="risk-summary">{data.summary}</p>
          <div className="contribution-list">
            {(["image", "review", "behavior"] as const).map((moduleKey) =>
              modules[moduleKey] ? <ModuleContribution key={moduleKey} moduleKey={moduleKey} module={modules[moduleKey]} /> : null,
            )}
          </div>
          <p className="module-footnote">
            Points = module score × weight. Missing modules keep their weight and add 0, so weak evidence cannot be amplified into a Critical score.
          </p>
        </Panel>

        {/* ---- Analyst decision --------------------------------------------- */}
        <Panel eyebrow="Analyst workflow" title="Decision & audit trail" className="decision-panel">
          <div className="recommend-box">
            <span className="recommend-icon">
              <ShieldAlert size={17} />
            </span>
            <div>
              <span className="eyebrow">Recommended next step</span>
              <p>{data.recommended_action}</p>
            </div>
          </div>

          <div className="decision-field">
            <label htmlFor="decision-note">Investigator note</label>
            <textarea
              id="decision-note"
              className="textarea"
              rows={3}
              maxLength={4000}
              placeholder="Add context for your team (optional)…"
              value={note}
              onChange={(event) => setNote(event.target.value)}
              disabled={saving !== null}
            />
          </div>

          {actionError && (
            <div className="inline-error" role="alert">
              <AlertCircle size={15} /> {actionError}
            </div>
          )}

          <div className="decision-buttons">
            <button type="button" className="btn btn-danger" onClick={() => applyStatus("escalated")} disabled={saving !== null || data.status === "escalated"}>
              {saving === "escalated" ? <Loader2 size={15} className="spin" /> : <Flag size={15} />} Escalate
            </button>
            <button type="button" className="btn btn-success-outline" onClick={() => applyStatus("cleared")} disabled={saving !== null || data.status === "cleared"}>
              {saving === "cleared" ? <Loader2 size={15} className="spin" /> : <CheckCircle2 size={15} />} Clear listing
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => applyStatus("reviewed")} disabled={saving !== null || data.status === "reviewed"}>
              {saving === "reviewed" ? <Loader2 size={15} className="spin" /> : <Eye size={15} />} Mark reviewed
            </button>
          </div>
          {data.status !== "open" && (
            <button type="button" className="btn btn-ghost btn-sm reopen-btn" onClick={() => applyStatus("open")} disabled={saving !== null}>
              {saving === "open" ? <Loader2 size={14} className="spin" /> : <RotateCcw size={14} />} Reopen as open
            </button>
          )}

          <div className="timeline">
            <div className="eyebrow">Audit trail</div>
            {data.actions.length === 0 ? (
              <p className="timeline-empty">No decisions recorded yet. Your first decision will start the trail.</p>
            ) : (
              data.actions.map((action) => {
                const Icon = ACTION_ICONS[action.action] ?? Clock;
                return (
                  <div className="timeline-item" key={action.id}>
                    <span className={`timeline-dot action-${action.action}`}>
                      <Icon size={12} />
                    </span>
                    <div>
                      <p>
                        <strong>{action.user_name}</strong> {action.action === "reopened" ? "reopened the investigation" : `marked as ${STATUS_LABELS[action.action]?.toLowerCase() ?? action.action}`}
                      </p>
                      {action.note && <span className="timeline-note">“{action.note}”</span>}
                      <time>{formatDateTime(action.created_at)}</time>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </Panel>
      </div>

      {/* ---- Reasons --------------------------------------------------------- */}
      <Panel
        eyebrow="Explainability"
        title="Why this listing was flagged"
        className="reasons-panel"
        action={<span className="count-pill">{data.reasons.length} evidence item{data.reasons.length === 1 ? "" : "s"}</span>}
      >
        {data.reasons.length === 0 ? (
          <EmptyState icon={Info} title="No evidence reasons" text="No module raised an evidence reason for this listing." compact />
        ) : (
          <div className="reason-grid">
            {data.reasons.map((reason, index) => {
              const meta = MODULE_META[reason.module] ?? { label: reason.module, short: reason.module, color: "#64736e", soft: "#eef2ef" };
              return (
                <article className={`reason-card severity-${reason.severity}`} key={`${reason.code}-${index}`}>
                  <div className="reason-icon" style={{ background: meta.soft, color: meta.color }}>
                    <ModuleIcon module={reason.module} size={18} />
                  </div>
                  <div className="reason-body">
                    <div className="reason-title-row">
                      <h3>{reason.title}</h3>
                      <div className="reason-tags">
                        {reason.contribution > 0 && <span className="points-tag">+{reason.contribution.toFixed(1)} pts</span>}
                        <span className={`severity-tag severity-${reason.severity}`}>{reason.severity}</span>
                      </div>
                    </div>
                    <p>{reason.detail}</p>
                    <span className="reason-module">{meta.label}</span>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </Panel>

      {/* ---- Reviews + behaviour -------------------------------------------- */}
      <div className="detail-bottom">
        <Panel
          eyebrow="Module 02 · Natural language processing"
          title="Review evidence"
          className="reviews-panel"
          noPadding
          action={
            <span className={`count-pill ${flaggedCount > 0 ? "danger" : ""}`}>
              {flaggedCount} of {data.review_count} flagged
            </span>
          }
        >
          {data.reviews.length === 0 ? (
            <div className="panel-pad">
              <EmptyState icon={MessageSquare} title="No reviews on this listing" text="The review module had no text to score. The listing was assessed with the image and behaviour modules only." compact />
            </div>
          ) : (
            <div className="review-list">
              {data.reviews.map((review, index) => {
                const hasAnalysis = review.signals.length > 0 || review.top_tokens.length > 0;
                return (
                  <article className={`review-card ${review.is_suspicious ? "review-suspicious" : ""}`} key={review.id}>
                    <div className="review-head">
                      <div className="review-author">
                        <Avatar name={review.reviewer_name || review.reviewer_external_id} tone={review.is_suspicious ? "red" : "slate"} size="sm" />
                        <div>
                          <div className="review-author-line">
                            <strong>{review.reviewer_name}</strong>
                            <span className="mono review-id">{review.reviewer_external_id}</span>
                          </div>
                          <div className="review-meta-line">
                            <Stars rating={review.rating} />
                            {review.verified_purchase === true && (
                              <span className="verified-chip">
                                <BadgeCheck size={12} /> Verified purchase
                              </span>
                            )}
                            {review.verified_purchase === false && <span className="unverified-chip">Unverified</span>}
                            {review.duplicate_group && <span className="duplicate-chip">{review.duplicate_group}</span>}
                            <span className="review-date">{formatDateTime(review.reviewed_at)}</span>
                          </div>
                        </div>
                      </div>
                      <div className={`review-score ${review.is_suspicious ? "flagged" : "clean"}`}>
                        <strong>{Math.round(review.suspicion_score * 100)}%</strong>
                        <span>{review.is_suspicious ? "suspicious" : "below threshold"}</span>
                      </div>
                    </div>

                    <p className="review-text">{review.text}</p>

                    {review.signals.length > 0 && (
                      <div className="signal-chips">
                        {review.signals.map((signal, signalIndex) => (
                          <span key={`${signal.code}-${signalIndex}`} className={`signal-chip signal-${signal.severity}`} title={signal.detail}>
                            {signal.label}
                          </span>
                        ))}
                      </div>
                    )}

                    {hasAnalysis && (
                      <details className="review-analysis" open={index === 0 && review.is_suspicious}>
                        <summary>Signals &amp; model drivers</summary>
                        {review.signals.length > 0 && (
                          <ul className="signal-details">
                            {review.signals.map((signal, signalIndex) => (
                              <li key={`${signal.code}-${signalIndex}`} className={`signal-detail signal-${signal.severity}`}>
                                <strong>{signal.label}:</strong> {signal.detail}
                              </li>
                            ))}
                          </ul>
                        )}
                        {review.top_tokens.length > 0 && (
                          <div className="token-row">
                            <span>Language features that increased the score:</span>
                            <div className="token-chips">
                              {review.top_tokens.map((token) => (
                                <span className="token-chip" key={token.token} title={`TF-IDF contribution × coefficient: ${token.weight.toFixed(3)}`}>
                                  {token.token} <b>+{token.weight.toFixed(2)}</b>
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                      </details>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </Panel>

        <div className="detail-side">
          <Panel eyebrow="Module 03 · Behavioural ML" title="Coordination & accounts" className="coordination-panel">
            {data.campaigns.length > 0 && (
              <div className="linked-campaigns">
                {data.campaigns.map((campaign) => {
                  const evidence = campaign.evidence as Record<string, unknown>;
                  return (
                    <div className="linked-campaign" key={campaign.id}>
                      <div className="linked-campaign-head">
                        <div>
                          <span className="eyebrow eyebrow-light">Linked cluster</span>
                          <strong>{campaign.label}</strong>
                        </div>
                        <span className="campaign-confidence">{Math.round(campaign.confidence * 100)}% confidence</span>
                      </div>
                      <p>{campaign.summary}</p>
                      <div className="campaign-evidence-chips">
                        <span>{campaign.account_count} accounts</span>
                        <span>{campaign.review_count} cluster reviews</span>
                        <span>{campaign.listing_count} linked listings</span>
                        {typeof evidence.time_span_minutes === "number" && <span>{formatDuration(evidence.time_span_minutes)} active span</span>}
                      </div>
                      <div className="cluster-accounts">
                        {campaign.account_ids.slice(0, 8).map((account) => (
                          <span key={account}>{account}</span>
                        ))}
                        {campaign.account_ids.length > 8 && <span className="more-chip">+{campaign.account_ids.length - 8}</span>}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {reviewers.length === 0 ? (
              <EmptyState
                icon={Users}
                title="No reviewer accounts"
                text="This listing has no reviews, so there are no account behaviour signals to show."
                compact
              />
            ) : (
              <div className="reviewer-list">
                <div className="reviewer-list-label">
                  <Users size={14} /> Reviewers on this listing
                </div>
                {reviewers.map((account) => (
                  <article className={`reviewer-row ${account.is_flagged ? "flagged" : ""}`} key={account.external_id}>
                    <div className="reviewer-top">
                      <div className="reviewer-identity">
                        <Avatar name={account.display_name || account.external_id} tone={account.is_flagged ? "amber" : "slate"} size="sm" />
                        <div>
                          <strong>{account.display_name || account.external_id}</strong>
                          <span className="mono">{account.external_id} · {account.review_count} review{account.review_count === 1 ? "" : "s"}</span>
                        </div>
                      </div>
                      {account.cluster_label ? <span className="cluster-chip">{account.cluster_label}</span> : account.is_flagged ? <span className="flag-chip">Flagged</span> : null}
                    </div>
                    <div className="reviewer-scores">
                      <div>
                        <span>Behaviour</span>
                        <strong>{account.behavior_score.toFixed(0)}</strong>
                        <ScoreBar score={account.behavior_score} height={5} />
                      </div>
                      <div>
                        <span>Bot anomaly</span>
                        <strong>{account.bot_score.toFixed(0)}</strong>
                        <ScoreBar score={account.bot_score} height={5} />
                      </div>
                    </div>
                    {account.top_signals.length > 0 && (
                      <p className="reviewer-signal">
                        <b>{account.top_signals[0].label}:</b> {account.top_signals[0].detail}
                      </p>
                    )}
                  </article>
                ))}
              </div>
            )}
            <p className="module-footnote">
              Behaviour analysis does not read review meaning. It combines an Isolation Forest anomaly score with coordination-graph evidence: near-identical text and co-review bursts on the same listing.
            </p>
          </Panel>

          <Panel eyebrow="Risk breakdown" title="Signal coverage" className="coverage-panel">
            <div className="coverage-grid">
              <div>
                <span className="coverage-label">
                  <span className="module-icon-chip" style={{ background: MODULE_META.image.soft, color: MODULE_META.image.color }}>
                    <ModuleIcon module="image" />
                  </span>
                  Image
                </span>
                <strong>{image.available ? `${Math.round((image.ai_probability ?? 0) * 100)}%` : "No input"}</strong>
                <span>{image.available ? "synthetic probability" : "module unavailable"}</span>
              </div>
              <div>
                <span className="coverage-label">
                  <span className="module-icon-chip" style={{ background: MODULE_META.review.soft, color: MODULE_META.review.color }}>
                    <ModuleIcon module="review" />
                  </span>
                  Review
                </span>
                <strong>{data.review_count > 0 ? `${flaggedCount}/${data.review_count}` : "No input"}</strong>
                <span>{data.review_count > 0 ? "reviews flagged" : "no reviews"}</span>
              </div>
              <div>
                <span className="coverage-label">
                  <span className="module-icon-chip" style={{ background: MODULE_META.behavior.soft, color: MODULE_META.behavior.color }}>
                    <ModuleIcon module="behavior" />
                  </span>
                  Behaviour
                </span>
                <strong>{reviewers.length > 0 ? Math.max(...reviewers.map((account) => account.behavior_score)).toFixed(0) : "No input"}</strong>
                <span>{reviewers.length > 0 ? "highest account score" : "no accounts"}</span>
              </div>
            </div>
            {data.decision_note && (
              <div className="latest-note">
                <span className="eyebrow">Latest investigator note</span>
                <p>“{data.decision_note}”</p>
              </div>
            )}
            <div className="coverage-links">
              <Network size={14} /> <span>{data.campaigns.length ? `${data.campaigns.length} linked coordination cluster${data.campaigns.length === 1 ? "" : "s"}` : "No linked coordination cluster"}</span>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}
