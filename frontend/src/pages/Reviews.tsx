import { Download, MessageSquare, PauseCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { Avatar, EmptyState, ErrorBlock, LoadingBlock, Pagination, Panel, RiskBadge, Stars } from "../components/Ui";
import { formatDateTime, formatNumber } from "../format";
import { useWorkspace } from "../state";
import type { ReviewsResponse } from "../types";

const PAGE_SIZE = 25;

export default function ReviewsPage() {
  const { activeDatasetId, activeDataset, datasetsLoading, toast } = useWorkspace();
  const navigate = useNavigate();
  const [flaggedOnly, setFlaggedOnly] = useState(true);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<ReviewsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    setPage(1);
  }, [flaggedOnly, activeDatasetId]);

  const load = useCallback(async () => {
    if (!activeDatasetId) {
      setData(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const result = await api.reviews(activeDatasetId, flaggedOnly, PAGE_SIZE, (page - 1) * PAGE_SIZE);
      setData(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load reviews.");
    } finally {
      setLoading(false);
    }
  }, [activeDatasetId, flaggedOnly, page]);

  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  const exportReviews = async () => {
    if (!activeDatasetId) return;
    setExporting(true);
    try {
      await api.download(`/api/datasets/${activeDatasetId}/export/reviews.csv`, `trustlens_dataset_${activeDatasetId}_reviews.csv`);
      toast("Review evidence table downloaded.");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Export failed.", "error");
    } finally {
      setExporting(false);
    }
  };

  if (!activeDatasetId && !loading && !datasetsLoading) {
    return (
      <div className="page">
        <div className="page-head">
          <div>
            <div className="eyebrow">Review signals</div>
            <h1>Review fraud signals</h1>
            <p className="page-sub">Upload a dataset to score review text.</p>
          </div>
        </div>
        <Panel>
          <EmptyState icon={MessageSquare} title="No dataset selected" text="Review-language evidence appears here after a dataset is analysed." />
        </Panel>
      </div>
    );
  }

  const total = data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="eyebrow">Review signals</div>
          <h1>Review fraud signals</h1>
          <p className="page-sub">
            {activeDataset ? `${activeDataset.name} · ` : ""}Text-level evidence from the review classifier. A high score means the wording resembles labelled deceptive reviews; it is not proof of intent.
          </p>
        </div>
        <div className="page-actions">
          <button type="button" className="btn btn-secondary" onClick={exportReviews} disabled={exporting}>
            <Download size={15} /> {exporting ? "Preparing…" : "Export reviews CSV"}
          </button>
        </div>
      </div>

      <Panel noPadding className="table-panel">
        <div className="filter-bar">
          <div className="segmented" role="tablist" aria-label="Review filter">
            <button type="button" role="tab" aria-selected={flaggedOnly} className={flaggedOnly ? "active" : ""} onClick={() => setFlaggedOnly(true)}>
              Flagged reviews {data && <span>{formatNumber(data.flagged_count)}</span>}
            </button>
            <button type="button" role="tab" aria-selected={!flaggedOnly} className={!flaggedOnly ? "active" : ""} onClick={() => setFlaggedOnly(false)}>
              All reviews {data && <span>{formatNumber(data.all_count)}</span>}
            </button>
          </div>
          <span className="filter-note">
            {flaggedOnly ? "Sorted by suspicion score. Threshold is applied from validation." : "Every scored review, including those below the flag threshold."}
          </span>
        </div>

        {error && (
          <div className="panel-pad">
            <ErrorBlock message={error} onRetry={() => setReloadKey((value) => value + 1)} />
          </div>
        )}

        {!error && loading && !data && <LoadingBlock label="Loading review evidence…" />}

        {!error && data && data.items.length === 0 && (
          <div className="panel-pad">
            <EmptyState
              icon={PauseCircle}
              title={flaggedOnly ? "No reviews crossed the threshold" : "No reviews in this dataset"}
              text={flaggedOnly ? "Switch to All reviews to inspect the full distribution of scores." : "This dataset contained listings without any review rows."}
            />
          </div>
        )}

        {!error && data && data.items.length > 0 && (
          <>
            <div className={`table-scroll ${loading ? "table-loading" : ""}`}>
              <table className="data-table review-table">
                <thead>
                  <tr>
                    <th>Review</th>
                    <th>Listing</th>
                    <th>Reviewer</th>
                    <th>Rating</th>
                    <th>Suspicion</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((review) => (
                    <tr key={review.id} className="clickable-row review-row" onClick={() => review.listing_id && navigate(`/listings/${review.listing_id}`)}>
                      <td className="review-text-cell">
                        <p className="review-snippet">{review.text}</p>
                        <div className="review-tags">
                          {review.signals.slice(0, 3).map((signal, index) => (
                            <span key={`${signal.code}-${index}`} className={`signal-chip signal-${signal.severity}`} title={signal.detail}>
                              {signal.label}
                            </span>
                          ))}
                          {review.signals.length > 3 && <span className="more-chip">+{review.signals.length - 3} signals</span>}
                          {review.top_tokens.slice(0, 2).map((token) => (
                            <span className="token-chip token-chip-mini" key={token.token} title={`Language feature that pushed the score up (+${token.weight.toFixed(2)})`}>
                              ↑ {token.token}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td>
                        <div className="listing-ref">
                          <strong>{review.listing_title}</strong>
                          <span>
                            <span className="mono">{review.listing_external_id}</span>
                            {review.listing_risk_category && <RiskBadge category={review.listing_risk_category} subtle />}
                          </span>
                        </div>
                      </td>
                      <td>
                        <div className="reviewer-cell">
                          <Avatar name={review.reviewer_name || review.reviewer_external_id} tone={review.is_suspicious ? "red" : "slate"} size="sm" />
                          <div>
                            <strong>{review.reviewer_name}</strong>
                            <span className="mono">{review.reviewer_external_id}</span>
                          </div>
                        </div>
                      </td>
                      <td>
                        <div className="rating-cell">
                          <Stars rating={review.rating} />
                          <span>{formatDateTime(review.reviewed_at)}</span>
                          {review.verified_purchase === false && <span className="unverified-chip">Unverified</span>}
                        </div>
                      </td>
                      <td>
                        <div className={`review-score-pill ${review.is_suspicious ? "flagged" : "clean"}`}>
                          <strong>{Math.round(review.suspicion_score * 100)}%</strong>
                          <span>{review.is_suspicious ? "flagged" : "below threshold"}</span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="panel-pad pagination-wrap">
              <Pagination page={page} pages={pages} total={total} onChange={setPage} />
            </div>
          </>
        )}
      </Panel>
    </div>
  );
}
