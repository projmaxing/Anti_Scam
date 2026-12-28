import { Bot, Flag, Network, Search, Users } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { Avatar, EmptyState, ErrorBlock, LoadingBlock, Pagination, Panel, ScoreBar } from "../components/Ui";
import { formatDuration, formatNumber } from "../format";
import { useWorkspace } from "../state";
import type { AccountsResponse, CampaignOut } from "../types";

const PAGE_SIZE = 12;

function CampaignCard({ campaign }: { campaign: CampaignOut }) {
  const evidence = campaign.evidence as Record<string, unknown>;
  const possiblePairs = typeof evidence.possible_account_pairs === "number" ? evidence.possible_account_pairs : 0;
  const duplicatePairs = typeof evidence.duplicate_account_pairs === "number" ? evidence.duplicate_account_pairs : 0;
  const burstPairs = typeof evidence.burst_account_pairs === "number" ? evidence.burst_account_pairs : 0;
  const exampleText = typeof evidence.example_text === "string" ? evidence.example_text : "";
  return (
    <article className="campaign-card">
      <div className="campaign-card-head">
        <div className="campaign-label">
          <span className="campaign-icon">
            <Network size={18} />
          </span>
          <div>
            <div className="eyebrow">Coordinated cluster</div>
            <h3>{campaign.label}</h3>
          </div>
        </div>
        <span className="campaign-confidence">{Math.round(campaign.confidence * 100)}% confidence</span>
      </div>
      <p className="campaign-summary">{campaign.summary}</p>
      <div className="campaign-stats">
        <div>
          <strong>{campaign.account_count}</strong>
          <span>accounts</span>
        </div>
        <div>
          <strong>{campaign.review_count}</strong>
          <span>reviews</span>
        </div>
        <div>
          <strong>{campaign.listing_count}</strong>
          <span>listings</span>
        </div>
        <div>
          <strong>{typeof evidence.time_span_minutes === "number" ? formatDuration(evidence.time_span_minutes) : "—"}</strong>
          <span>active span</span>
        </div>
      </div>
      <div className="campaign-evidence">
        <div className="campaign-evidence-row">
          <span>Near-identical text pairs</span>
          <strong>
            {duplicatePairs} of {possiblePairs} possible pairs
          </strong>
        </div>
        <div className="campaign-evidence-row">
          <span>Burst co-review pairs (≤ 30 min)</span>
          <strong>{burstPairs}</strong>
        </div>
        {exampleText && (
          <blockquote className="campaign-quote">
            “{exampleText}
            {exampleText.length >= 219 ? "…" : ""}”
          </blockquote>
        )}
      </div>
      <div className="campaign-accounts">
        <span className="campaign-accounts-label">Accounts in this cluster</span>
        <div className="cluster-accounts">
          {campaign.account_ids.map((account) => (
            <span key={account}>{account}</span>
          ))}
        </div>
      </div>
    </article>
  );
}

export default function AccountsPage() {
  const { activeDatasetId, activeDataset, datasetsLoading } = useWorkspace();
  const [data, setData] = useState<AccountsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [search, setSearch] = useState("");
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [page, setPage] = useState(1);

  const load = useCallback(async () => {
    if (!activeDatasetId) {
      setData(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const result = await api.accounts(activeDatasetId);
      setData(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load accounts.");
    } finally {
      setLoading(false);
    }
  }, [activeDatasetId]);

  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  useEffect(() => {
    setPage(1);
  }, [search, flaggedOnly, activeDatasetId]);

  const filtered = useMemo(() => {
    const rows = data?.items ?? [];
    const needle = search.trim().toLowerCase();
    return rows.filter((account) => {
      if (flaggedOnly && !account.is_flagged) return false;
      if (!needle) return true;
      return (
        account.external_id.toLowerCase().includes(needle) ||
        account.display_name.toLowerCase().includes(needle) ||
        (account.cluster_label ?? "").toLowerCase().includes(needle) ||
        account.top_signals.some((signal) => signal.label.toLowerCase().includes(needle))
      );
    });
  }, [data, search, flaggedOnly]);

  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const pageItems = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  if (!activeDatasetId && !loading && !datasetsLoading) {
    return (
      <div className="page">
        <div className="page-head">
          <div>
            <div className="eyebrow">Accounts &amp; rings</div>
            <h1>Accounts &amp; coordination rings</h1>
            <p className="page-sub">Upload a dataset to analyse reviewer behaviour.</p>
          </div>
        </div>
        <Panel>
          <EmptyState icon={Users} title="No dataset selected" text="Account anomaly scores and coordination clusters appear here after a dataset is analysed." />
        </Panel>
      </div>
    );
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="eyebrow">Accounts &amp; rings</div>
          <h1>Accounts &amp; coordination rings</h1>
          <p className="page-sub">
            {activeDataset ? `${activeDataset.name} · ` : ""}Behaviour scores come from an Isolation Forest model; clusters come from a graph of repeated text and timed co-review bursts. Neither reads review meaning.
          </p>
        </div>
      </div>

      {error && (
        <Panel>
          <ErrorBlock message={error} onRetry={() => setReloadKey((value) => value + 1)} />
        </Panel>
      )}

      {!error && loading && !data && (
        <Panel>
          <LoadingBlock label="Loading accounts and coordination graph…" />
        </Panel>
      )}

      {!error && data && (
        <>
          <div className="mini-stats">
            <div className="mini-stat">
              <span className="mini-stat-icon ink">
                <Users size={17} />
              </span>
              <div>
                <strong>{formatNumber(data.summary.account_count)}</strong>
                <span>accounts analysed</span>
              </div>
            </div>
            <div className="mini-stat">
              <span className="mini-stat-icon teal">
                <Network size={17} />
              </span>
              <div>
                <strong>{formatNumber(data.summary.coordinated_count)}</strong>
                <span>accounts in {data.summary.campaign_count} coordinated cluster{data.summary.campaign_count === 1 ? "" : "s"}</span>
              </div>
            </div>
            <div className="mini-stat">
              <span className="mini-stat-icon amber">
                <Flag size={17} />
              </span>
              <div>
                <strong>{formatNumber(data.summary.behavior_flagged_count)}</strong>
                <span>accounts with behaviour score ≥ 60</span>
              </div>
            </div>
          </div>

          <div className="section-heading">
            <div>
              <div className="eyebrow">Coordination graph</div>
              <h2>Detected clusters</h2>
            </div>
            <p>
              A cluster needs repeated wording <b>and</b> burst co-review on at least two listings. Shared templates alone are shown as repeated text, not as a ring.
            </p>
          </div>

          {data.campaigns.length === 0 ? (
            <Panel>
              <EmptyState icon={Network} title="No coordinated clusters detected" text="No account group met the cluster rule in this dataset. Accounts can still have high anomaly scores in the table below." compact />
            </Panel>
          ) : (
            <div className={`campaign-grid ${data.campaigns.length === 1 ? "single" : ""}`}>
              {data.campaigns.map((campaign) => (
                <CampaignCard campaign={campaign} key={campaign.id} />
              ))}
            </div>
          )}

          <Panel
            eyebrow="Account-level model"
            title="Reviewer accounts"
            noPadding
            className="table-panel accounts-panel"
            action={<span className="count-pill">{formatNumber(filtered.length)} accounts</span>}
          >
            <div className="filter-bar">
              <div className="input-wrap">
                <Search size={15} />
                <input
                  type="search"
                  className="input input-with-icon input-sm"
                  placeholder="Search account, cluster or signal"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  aria-label="Search accounts"
                />
              </div>
              <button type="button" className={`filter-chip ${flaggedOnly ? "active" : ""}`} onClick={() => setFlaggedOnly((current) => !current)}>
                <Flag size={13} /> Flagged or clustered only
              </button>
            </div>

            {pageItems.length === 0 ? (
              <div className="panel-pad">
                <EmptyState
                  icon={Users}
                  title="No accounts match these filters"
                  text="Clear the search or include accounts with lower behaviour scores."
                  action={
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => {
                        setSearch("");
                        setFlaggedOnly(false);
                      }}
                    >
                      Clear filters
                    </button>
                  }
                  compact
                />
              </div>
            ) : (
              <>
                <div className="table-scroll">
                  <table className="data-table accounts-table">
                    <thead>
                      <tr>
                        <th>Account</th>
                        <th>Behaviour score</th>
                        <th>Bot anomaly</th>
                        <th>Reviews</th>
                        <th>Cluster</th>
                        <th>Strongest account signals</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pageItems.map((account) => (
                        <tr key={account.id} className={account.is_flagged ? "row-flagged" : ""}>
                          <td>
                            <div className="reviewer-cell">
                              <Avatar name={account.display_name || account.external_id} tone={account.is_flagged ? "amber" : "slate"} size="sm" />
                              <div>
                                <strong>{account.display_name || account.external_id}</strong>
                                <span className="mono">
                                  {account.external_id} · {account.listing_count} listing{account.listing_count === 1 ? "" : "s"} · avg {account.avg_rating.toFixed(1)}★
                                </span>
                              </div>
                            </div>
                          </td>
                          <td>
                            <div className="account-behaviour-cell">
                              <div>
                                <strong>{account.behavior_score.toFixed(0)}</strong>
                                {account.is_flagged && <span className="flag-chip">Flag</span>}
                              </div>
                              <ScoreBar score={account.behavior_score} />
                            </div>
                          </td>
                          <td>
                            <span className="bot-score">
                              <Bot size={13} /> {account.bot_score.toFixed(0)}
                            </span>
                          </td>
                          <td>
                            <div className="metric-inline">
                              <strong className={account.suspicious_review_count > 0 ? "text-danger" : ""}>{account.suspicious_review_count}</strong>
                              <span>/ {account.review_count}</span>
                            </div>
                          </td>
                          <td>{account.cluster_label ? <span className="cluster-chip">{account.cluster_label}</span> : <span className="muted">—</span>}</td>
                          <td className="account-signals-cell">
                            {account.top_signals.length === 0 ? (
                              <span className="muted">No strong outlier signal</span>
                            ) : (
                              <div className="account-signals">
                                {account.top_signals.slice(0, 2).map((signal) => (
                                  <span className="account-signal" key={signal.feature} title={signal.detail}>
                                    <strong>{signal.label}</strong>
                                    <span>z={signal.strength.toFixed(1)}</span>
                                  </span>
                                ))}
                              </div>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="panel-pad pagination-wrap">
                  <Pagination page={page} pages={pages} total={filtered.length} onChange={setPage} />
                </div>
              </>
            )}
          </Panel>
        </>
      )}
    </div>
  );
}
