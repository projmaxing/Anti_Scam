import { ArrowUpRight, Download, FileDown, Filter, Image as ImageIcon, Search, ShieldAlert } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { EmptyState, ErrorBlock, ListingThumb, LoadingBlock, Pagination, Panel, RiskBadge, ScoreBar, StatusBadge } from "../components/Ui";
import { formatNumber, MODULE_META } from "../format";
import { useWorkspace } from "../state";
import type { ListingItem, Paged } from "../types";

const RISK_FILTERS = [
  { value: "all", label: "All risk" },
  { value: "critical", label: "Critical" },
  { value: "high", label: "High" },
  { value: "medium", label: "Medium" },
  { value: "low", label: "Low" },
];

export default function ListingsPage() {
  const { activeDatasetId, activeDataset, datasetsLoading, toast } = useWorkspace();
  const navigate = useNavigate();
  const [risk, setRisk] = useState("all");
  const [status, setStatus] = useState("all");
  const [sort, setSort] = useState("risk");
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Paged<ListingItem> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [exporting, setExporting] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setSearch(searchInput.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    setPage(1);
  }, [risk, status, sort, search, activeDatasetId]);

  const load = useCallback(async () => {
    if (!activeDatasetId) {
      setData(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const result = await api.listings(activeDatasetId, {
        risk,
        status,
        sort,
        search,
        page,
        page_size: 10,
      });
      setData(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load listings.");
    } finally {
      setLoading(false);
    }
  }, [activeDatasetId, risk, status, sort, search, page]);

  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  const clearFilters = () => {
    setRisk("all");
    setStatus("all");
    setSort("risk");
    setSearchInput("");
    setSearch("");
    setPage(1);
  };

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

  const hasActiveFilters = risk !== "all" || status !== "all" || sort !== "risk" || search.length > 0;

  if (!activeDatasetId && !loading && !datasetsLoading) {
    return (
      <div className="page">
        <div className="page-head">
          <div>
            <div className="eyebrow">Investigations</div>
            <h1>Flagged listings</h1>
            <p className="page-sub">Upload a dataset to populate the investigation queue.</p>
          </div>
        </div>
        <Panel>
          <EmptyState icon={ShieldAlert} title="No dataset selected" text="Add a dataset first. TrustLens will score each listing and list the highest-risk ones here." />
        </Panel>
      </div>
    );
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="eyebrow">Investigations</div>
          <h1>Flagged listings</h1>
          <p className="page-sub">
            {activeDataset ? `${activeDataset.name} · ` : ""}
            {data ? `${formatNumber(data.total)} listing${data.total === 1 ? "" : "s"} match the current view.` : "Loading the investigation queue."} Click any row to open its evidence file.
          </p>
        </div>
        <div className="page-actions">
          <button type="button" className="btn btn-secondary" onClick={() => exportFile("listings")} disabled={exporting !== null}>
            <Download size={15} /> {exporting === "listings" ? "Preparing…" : "CSV"}
          </button>
          <button type="button" className="btn btn-secondary" onClick={() => exportFile("report")} disabled={exporting !== null}>
            <FileDown size={15} /> {exporting === "report" ? "Building…" : "PDF brief"}
          </button>
        </div>
      </div>

      <Panel noPadding className="table-panel">
        <div className="filter-bar">
          <div className="risk-tabs" role="tablist" aria-label="Filter by risk category">
            {RISK_FILTERS.map((filter) => (
              <button key={filter.value} type="button" role="tab" aria-selected={risk === filter.value} className={`filter-chip ${risk === filter.value ? "active" : ""}`} onClick={() => setRisk(filter.value)}>
                {filter.label}
              </button>
            ))}
          </div>
          <div className="filter-controls">
            <div className="input-wrap">
              <Search size={15} />
              <input
                type="search"
                className="input input-with-icon input-sm"
                placeholder="Search listing, seller or category"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                aria-label="Search listings"
              />
            </div>
            <div className="select-wrap">
              <select className="input input-sm select-input" value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Filter by status">
                <option value="all">All statuses</option>
                <option value="flagged">Flagged (High + Critical)</option>
                <option value="open">Open</option>
                <option value="reviewed">Reviewed</option>
                <option value="cleared">Cleared</option>
                <option value="escalated">Escalated</option>
              </select>
            </div>
            <div className="select-wrap">
              <select className="input input-sm select-input" value={sort} onChange={(event) => setSort(event.target.value)} aria-label="Sort listings">
                <option value="risk">Highest risk first</option>
                <option value="risk_asc">Lowest risk first</option>
                <option value="reviews">Most flagged reviews</option>
                <option value="recent">Recently updated</option>
              </select>
            </div>
          </div>
        </div>

        {error && (
          <div className="panel-pad">
            <ErrorBlock message={error} onRetry={() => setReloadKey((value) => value + 1)} />
          </div>
        )}

        {!error && loading && !data && (
          <LoadingBlock label="Loading listings…" />
        )}

        {!error && data && data.items.length === 0 && (
          <div className="panel-pad">
            <EmptyState
              icon={Filter}
              title="No listings match these filters"
              text="Try a different risk band, status or search term."
              action={
                hasActiveFilters ? (
                  <button type="button" className="btn btn-secondary btn-sm" onClick={clearFilters}>
                    Clear filters
                  </button>
                ) : undefined
              }
            />
          </div>
        )}

        {!error && data && data.items.length > 0 && (
          <>
            <div className={`table-scroll ${loading ? "table-loading" : ""}`}>
              <table className="data-table listings-table">
                <thead>
                  <tr>
                    <th>Listing</th>
                    <th>Image AI</th>
                    <th>Reviews</th>
                    <th>Behaviour</th>
                    <th>Risk score</th>
                    <th>Category</th>
                    <th>Status</th>
                    <th aria-label="Open" />
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((listing) => {
                    const imageHigh = listing.image_probability >= 0.6;
                    const imageMid = listing.image_probability >= 0.35 && !imageHigh;
                    return (
                      <tr key={listing.id} className="clickable-row" onClick={() => navigate(`/listings/${listing.id}`)}>
                        <td>
                          <div className="listing-cell listing-cell-wide">
                            <ListingThumb listing={listing} size="md" />
                            <div>
                              <strong>{listing.title}</strong>
                              <span>
                                {listing.external_id} · {listing.category} · {listing.seller_id}
                              </span>
                            </div>
                          </div>
                        </td>
                        <td>
                          {listing.has_image ? (
                            <span className={`signal-pill ${imageHigh ? "signal-high" : imageMid ? "signal-mid" : "signal-soft"}`}>
                              <ImageIcon size={12} /> {Math.round(listing.image_probability * 100)}%
                            </span>
                          ) : (
                            <span className="muted">No image</span>
                          )}
                        </td>
                        <td>
                          <div className="metric-inline">
                            <strong className={listing.flagged_review_count > 0 ? "text-danger" : ""}>{listing.flagged_review_count}</strong>
                            <span>/ {listing.review_count}</span>
                          </div>
                        </td>
                        <td>
                          <div className="metric-inline">
                            <strong>{Math.round(listing.behavior_score)}</strong>
                            <div className="mini-bar">
                              <div style={{ width: `${Math.min(100, listing.behavior_score)}%`, background: listing.behavior_score >= 60 ? MODULE_META.behavior.color : "#c8d3ce" }} />
                            </div>
                          </div>
                        </td>
                        <td>
                          <div className="risk-score-cell">
                            <div className="risk-score-line">
                              <strong>{listing.risk_score.toFixed(1)}</strong>
                              <span>/100</span>
                            </div>
                            <ScoreBar score={listing.risk_score} />
                          </div>
                        </td>
                        <td>
                          <RiskBadge category={listing.risk_category} />
                        </td>
                        <td>
                          <StatusBadge status={listing.status} />
                        </td>
                        <td className="chevron-cell">
                          <ArrowUpRight size={16} />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="panel-pad pagination-wrap">
              <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
            </div>
          </>
        )}
      </Panel>
    </div>
  );
}
