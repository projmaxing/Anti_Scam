import { AlertTriangle, ArrowRight, CheckCircle2, Database, Download, FileDown, FileSpreadsheet, Image as ImageIcon, RefreshCw, Upload } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { EmptyState, LoadingBlock, Panel } from "../components/Ui";
import { formatDateTime, formatNumber } from "../format";
import { useWorkspace } from "../state";
import type { DatasetOut } from "../types";

export default function DatasetsPage() {
  const { datasets, datasetsLoading, activeDatasetId, selectDataset, openUpload, refreshDatasets, toast } = useWorkspace();
  const navigate = useNavigate();
  const [exporting, setExporting] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const openDashboard = (dataset: DatasetOut) => {
    selectDataset(dataset.id);
    navigate("/");
  };

  const downloadFile = async (dataset: DatasetOut, kind: "listings" | "reviews" | "report") => {
    setExporting(`${dataset.id}-${kind}`);
    try {
      const filename =
        kind === "listings"
          ? `trustlens_dataset_${dataset.id}_listings.csv`
          : kind === "reviews"
            ? `trustlens_dataset_${dataset.id}_reviews.csv`
            : `trustlens_dataset_${dataset.id}_report.pdf`;
      await api.download(`/api/datasets/${dataset.id}/export/${kind === "report" ? "report.pdf" : `${kind}.csv`}`, filename);
      toast(kind === "report" ? "Investigation brief downloaded." : "CSV export downloaded.");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Export failed.", "error");
    } finally {
      setExporting(null);
    }
  };

  const refresh = async () => {
    setRefreshing(true);
    await refreshDatasets();
    setRefreshing(false);
  };

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="eyebrow">System</div>
          <h1>Datasets</h1>
          <p className="page-sub">Every dataset keeps its source CSV, matched images, model outputs and analyst decisions. Switch datasets to change the active investigation workspace.</p>
        </div>
        <div className="page-actions">
          <button type="button" className="btn btn-secondary" onClick={refresh} disabled={refreshing || datasetsLoading}>
            <RefreshCw size={15} className={refreshing ? "spin" : ""} /> Refresh
          </button>
          <button type="button" className="btn btn-primary" onClick={openUpload}>
            <Upload size={15} /> Upload dataset
          </button>
        </div>
      </div>

      {datasetsLoading && datasets.length === 0 && (
        <Panel>
          <LoadingBlock label="Loading datasets…" />
        </Panel>
      )}

      {!datasetsLoading && datasets.length === 0 && (
        <Panel>
          <EmptyState
            icon={Database}
            title="No datasets yet"
            text="Upload a marketplace CSV and product images to start the first analysis."
            action={
              <button type="button" className="btn btn-primary" onClick={openUpload}>
                <Upload size={15} /> Upload dataset
              </button>
            }
          />
        </Panel>
      )}

      <div className="dataset-grid">
        {datasets.map((dataset) => {
          const isActive = dataset.id === activeDatasetId;
          const complete = dataset.status === "completed";
          return (
            <article className={`dataset-card ${isActive ? "active" : ""}`} key={dataset.id}>
              <div className="dataset-card-head">
                <div className="dataset-title">
                  <span className="dataset-icon">
                    <Database size={19} />
                  </span>
                  <div>
                    <div className="dataset-name-row">
                      <h3>{dataset.name}</h3>
                      {isActive && <span className="active-pill">Active</span>}
                    </div>
                    <span className="dataset-file">
                      <FileSpreadsheet size={13} /> {dataset.original_filename} · uploaded by {dataset.uploaded_by}
                    </span>
                  </div>
                </div>
                <span className={`dataset-status status-${dataset.status}`}>
                  {complete ? <CheckCircle2 size={13} /> : dataset.status === "failed" ? <AlertTriangle size={13} /> : <RefreshCw size={13} className="spin" />}
                  {dataset.status}
                </span>
              </div>

              <div className="dataset-dates">
                <span>Analysed {formatDateTime(dataset.completed_at ?? dataset.created_at)}</span>
                <span className="mono">DATASET #{dataset.id}</span>
              </div>

              {complete ? (
                <div className="dataset-stats">
                  <div>
                    <strong>{formatNumber(dataset.listing_count)}</strong>
                    <span>listings</span>
                  </div>
                  <div>
                    <strong>{formatNumber(dataset.review_count)}</strong>
                    <span>reviews</span>
                  </div>
                  <div>
                    <strong className="text-danger">{formatNumber(dataset.flagged_listing_count)}</strong>
                    <span>High + Critical</span>
                  </div>
                  <div>
                    <strong>{formatNumber(dataset.coordinated_account_count)}</strong>
                    <span>coordinated accounts</span>
                  </div>
                  <div>
                    <strong>
                      {dataset.listing_count > 0 ? `${Math.round((dataset.image_count / dataset.listing_count) * 100)}%` : "—"}
                    </strong>
                    <span>image coverage</span>
                  </div>
                </div>
              ) : dataset.status === "failed" ? (
                <div className="alert alert-error dataset-error">
                  <AlertTriangle size={17} />
                  <div>
                    <strong>Processing failed</strong>
                    <span>{dataset.error_message ?? "The dataset could not be analysed."}</span>
                  </div>
                </div>
              ) : (
                <div className="dataset-processing">This dataset is being analysed.</div>
              )}

              {dataset.warnings.length > 0 && complete && (
                <div className="dataset-warning">
                  <AlertTriangle size={14} />
                  <span>{dataset.warnings[0]}</span>
                </div>
              )}

              <div className="dataset-card-foot">
                <button type="button" className="btn btn-primary btn-sm" onClick={() => openDashboard(dataset)} disabled={!complete}>
                  Open dashboard <ArrowRight size={14} />
                </button>
                <div className="dataset-downloads">
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => downloadFile(dataset, "listings")} disabled={!complete || exporting !== null}>
                    <Download size={14} /> {exporting === `${dataset.id}-listings` ? "…" : "Listings CSV"}
                  </button>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => downloadFile(dataset, "reviews")} disabled={!complete || exporting !== null}>
                    <Download size={14} /> {exporting === `${dataset.id}-reviews` ? "…" : "Reviews CSV"}
                  </button>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => downloadFile(dataset, "report")} disabled={!complete || exporting !== null}>
                    <FileDown size={14} /> {exporting === `${dataset.id}-report` ? "…" : "PDF brief"}
                  </button>
                </div>
              </div>
            </article>
          );
        })}
      </div>

      <div className="dataset-info-grid">
        <Panel eyebrow="Input contract" title="What a dataset needs">
          <div className="info-block">
            <div className="info-row">
              <span className="info-num">01</span>
              <div>
                <strong>One CSV, one row per review</strong>
                <p>Required columns: <code>listing_id</code>, <code>product_title</code>, <code>image_file</code>, <code>review_id</code>, <code>reviewer_id</code>, <code>rating</code>, <code>review_text</code>, <code>review_timestamp</code>.</p>
              </div>
            </div>
            <div className="info-row">
              <span className="info-num">02</span>
              <div>
                <strong>Optional context</strong>
                <p><code>category</code>, <code>price</code>, <code>seller_id</code>, <code>reviewer_name</code> and <code>verified_purchase</code> improve the evidence shown to analysts. Leave review fields blank for a listing with no reviews.</p>
              </div>
            </div>
            <div className="info-row">
              <span className="info-num">03</span>
              <div>
                <strong>Product images matched by filename</strong>
                <p><code>image_file</code> must match an uploaded image filename. JPG, PNG, WebP, BMP and GIF are supported. Missing images produce a warning; they are never treated as fraud evidence.</p>
              </div>
            </div>
          </div>
          <button type="button" className="link-btn info-download" onClick={() => api.download("/api/datasets/template.csv", "trustlens_dataset_template.csv").catch((err) => toast(err.message, "error"))}>
            <Download size={14} /> Download the CSV template
          </button>
        </Panel>
        <Panel eyebrow="MVP limits" title="Current processing envelope">
          <div className="limit-list">
            <div>
              <FileSpreadsheet size={16} />
              <span>CSV size</span>
              <strong>20 MB</strong>
            </div>
            <div>
              <Database size={16} />
              <span>Listings per upload</span>
              <strong>2,000</strong>
            </div>
            <div>
              <ImageIcon size={16} />
              <span>Images per upload</span>
              <strong>2,000 · 15 MB each</strong>
            </div>
            <div>
              <RefreshCw size={16} />
              <span>Reviews per upload</span>
              <strong>5,000</strong>
            </div>
          </div>
          <p className="module-footnote">
            Analysis runs synchronously for the MVP. Duplicate image files and repeated image hashes are cached, so a typical 50-listing dataset finishes in under a minute on CPU. Larger production volumes would move to a background job queue.
          </p>
        </Panel>
      </div>
    </div>
  );
}
