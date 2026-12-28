import { AlertTriangle, ExternalLink, FlaskConical, Gauge, Info, MessageSquare, Network, Scan } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { ErrorBlock, LoadingBlock, ModuleIcon, Panel } from "../components/Ui";
import { MODULE_META } from "../format";
import type { ModelCards } from "../types";

function pct(value: number, digits = 1): string {
  return `${(value * 100).toFixed(digits)}%`;
}

function MetricTile({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="lab-metric">
      <span>{label}</span>
      <strong>{value}</strong>
      {note && <small>{note}</small>}
    </div>
  );
}

export default function ModelLabPage() {
  const [data, setData] = useState<ModelCards | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await api.modelCards());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load model cards.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load, reloadKey]);

  if (loading && !data) {
    return (
      <div className="page">
        <div className="page-head">
          <div>
            <div className="eyebrow">System</div>
            <h1>Model lab</h1>
            <p className="page-sub">Loading model cards and held-out evaluation results…</p>
          </div>
        </div>
        <Panel>
          <LoadingBlock label="Loading model cards…" />
        </Panel>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="page">
        <div className="page-head">
          <div>
            <div className="eyebrow">System</div>
            <h1>Model lab</h1>
          </div>
        </div>
        <Panel>
          <ErrorBlock message={error ?? "Model cards are not available."} onRetry={() => setReloadKey((value) => value + 1)} />
        </Panel>
      </div>
    );
  }

  const { image, review, behavior, engine } = data;
  const reviewTest = review.test;
  const reviewVal = review.validation;
  const cm = reviewTest.confusion_matrix;
  const imageDomain = image.reported_metrics.in_domain_test;
  const bandLabels = engine.risk_bands.map((band, index) => {
    const upper = index === 0 ? 100 : engine.risk_bands[index - 1].floor;
    return { ...band, range: index === 0 ? `${band.floor}–100` : `${band.floor}–${(upper - 0.1).toFixed(1)}` };
  });

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="eyebrow">System</div>
          <h1>Model lab</h1>
          <p className="page-sub">Model cards, held-out metrics and the exact scoring logic behind every TrustLens result. Nothing on this page is a decorative percentage.</p>
        </div>
      </div>

      <section className="model-hero">
        <div className="model-hero-copy">
          <span className="hero-pill">
            <FlaskConical size={13} /> Model transparency
          </span>
          <h2>Three different questions. Three separate models.</h2>
          <p>
            AI-generated text, paid fake reviews and automated accounts are not the same thing. A human can write a fake review. An AI can write a genuine one. A bot can copy human-written text. TrustLens therefore scores image content, review language and account behaviour independently, then combines them with fixed, visible weights.
          </p>
        </div>
        <div className="model-hero-cards">
          <div>
            <span className="model-hero-icon image">
              <Scan size={17} />
            </span>
            <strong>Vision</strong>
            <span>Whole-image synthetic signal</span>
          </div>
          <div>
            <span className="model-hero-icon review">
              <MessageSquare size={17} />
            </span>
            <strong>Language</strong>
            <span>Deceptive review wording</span>
          </div>
          <div>
            <span className="model-hero-icon behavior">
              <Network size={17} />
            </span>
            <strong>Behaviour</strong>
            <span>Anomaly + coordination graph</span>
          </div>
        </div>
      </section>

      <div className="lab-grid">
        {/* ---- Image model ------------------------------------------------- */}
        <Panel
          eyebrow="Module 01 · Computer vision"
          title="Synthetic image detection"
          className="lab-card"
          action={<span className="model-chip">ONNX Runtime · CPU</span>}
        >
          <div className="lab-card-top">
            <span className="lab-icon image">
              <Scan size={19} />
            </span>
            <div>
              <h3>{image.model_name}</h3>
              <p>
                Fine-tuned from {image.base_model} and exported by {image.onnx_export.split(" (")[0]}. Input: {image.architecture.split(",")[0].replace("SwinForImageClassification", "Swin Transformer")}; 224×224 RGB with ImageNet normalisation.
              </p>
            </div>
          </div>

          <div className="lab-metric-grid four">
            <MetricTile label="Author accuracy" value={pct(imageDomain.accuracy)} />
            <MetricTile label="Author precision" value={pct(imageDomain.precision)} />
            <MetricTile label="Author recall" value={pct(imageDomain.recall)} />
            <MetricTile label="Author F1" value={pct(imageDomain.f1)} />
          </div>
          <p className="lab-caption">{image.reported_metrics.note}</p>

          <div className="lab-subsection">
            <h4>Out-of-domain accuracy, reported by the authors</h4>
            <div className="ood-grid">
              {Object.entries(image.reported_metrics.out_of_domain_accuracy).map(([name, value]) => (
                <div key={name}>
                  <div className="ood-head">
                    <span>{name}</span>
                    <strong>{pct(value)}</strong>
                  </div>
                  <div className="lab-bar">
                    <div style={{ width: pct(value) }} />
                  </div>
                </div>
              ))}
            </div>
            <p className="lab-caption">Out-of-domain numbers matter more than the in-domain score: newer generators are harder to detect.</p>
          </div>

          <div className="lab-chips-row">
            <span className="soft-chip">Strong signal ≥ {pct(image.trustlens_thresholds.strong_signal, 0)}</span>
            <span className="soft-chip">Elevated ≥ {pct(image.trustlens_thresholds.elevated_signal, 0)}</span>
            <span className="soft-chip">Inconclusive ≥ {pct(image.trustlens_thresholds.inconclusive_floor, 0)}</span>
          </div>

          <div className="lab-callout">
            <Info size={15} />
            <p>
              <b>Auxiliary checks:</b> {image.auxiliary_checks.join(" · ")}. These are shown as context and never change the model score.
            </p>
          </div>

          <div className="lab-limitations">
            <h4>Limitations</h4>
            <ul>
              {image.limitations.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
          <div className="lab-source">
            <span>
              <b>Source:</b> {image.source_model}
            </span>
            <span>
              <b>Licence:</b> {image.license}
            </span>
          </div>
        </Panel>

        {/* ---- Review model ------------------------------------------------ */}
        <Panel
          eyebrow="Module 02 · Natural language processing"
          title="Review fraud detection"
          className="lab-card"
          action={<span className="model-chip">scikit-learn · joblib</span>}
        >
          <div className="lab-card-top">
            <span className="lab-icon review">
              <MessageSquare size={19} />
            </span>
            <div>
              <h3>{review.model_name}</h3>
              <p>
                Trained locally on {review.dataset.name} ({review.dataset.license}). {review.features.word_tfidf}; plus {review.features.char_tfidf}.
              </p>
            </div>
          </div>

          <div className="lab-metric-grid four">
            <MetricTile label="Test accuracy" value={pct(reviewTest.accuracy)} note={`${reviewTest.samples.toLocaleString()} held-out reviews`} />
            <MetricTile label="Precision" value={pct(reviewTest.precision)} note="flags that were deceptive" />
            <MetricTile label="Recall" value={pct(reviewTest.recall)} note="deceptive reviews found" />
            <MetricTile label="F1 score" value={pct(reviewTest.f1)} note="at saved threshold" />
          </div>
          <div className="lab-metric-grid four second">
            <MetricTile label="ROC-AUC" value={reviewTest.roc_auc.toFixed(3)} />
            <MetricTile label="PR-AUC" value={reviewTest.pr_auc.toFixed(3)} />
            <MetricTile label="Calibration error" value={reviewTest.calibration_error.toFixed(3)} note="10-bin ECE" />
            <MetricTile label="Flag threshold" value={reviewTest.threshold.toFixed(2)} note={`validation F1 ${reviewVal.f1.toFixed(3)}`} />
          </div>
          <p className="lab-caption">
            {review.threshold_rule}. Training: {review.dataset.train_samples.toLocaleString()} reviews · validation: {review.dataset.validation_samples.toLocaleString()} · test: {review.dataset.test_samples.toLocaleString()}. ROC-AUC of {reviewTest.roc_auc.toFixed(2)} is modest, so review scores are always shown next to behavioural and image evidence.
          </p>

          <div className="lab-subsection">
            <h4>Held-out test confusion matrix</h4>
            <div className="confusion-wrap">
              <div className="confusion-grid">
                <div className="cm-corner">Actual ↓ / Predicted →</div>
                <div className="cm-head">Truthful</div>
                <div className="cm-head">Deceptive</div>
                <div className="cm-rowlabel">Truthful (0)</div>
                <div className="cm-cell tn">
                  <strong>{cm.true_negative.toLocaleString()}</strong>
                  <span>true negative</span>
                </div>
                <div className="cm-cell fp">
                  <strong>{cm.false_positive.toLocaleString()}</strong>
                  <span>false positive</span>
                </div>
                <div className="cm-rowlabel">Deceptive (1)</div>
                <div className="cm-cell fn">
                  <strong>{cm.false_negative.toLocaleString()}</strong>
                  <span>false negative</span>
                </div>
                <div className="cm-cell tp">
                  <strong>{cm.true_positive.toLocaleString()}</strong>
                  <span>true positive</span>
                </div>
              </div>
              <div className="confusion-note">
                <span className="cm-legend-dot good" /> Correct: {cm.true_negative + cm.true_positive}
                <span className="cm-legend-dot bad" /> Errors: {cm.false_positive + cm.false_negative}
                <p>At the saved threshold, about one in three flagged reviews is a false positive on this benchmark. That is why a single flagged review does not make a listing Critical.</p>
              </div>
            </div>
          </div>

          <div className="lab-subsection">
            <h4>Most influential word features</h4>
            <div className="token-columns">
              <div>
                <span className="token-columns-label deceptive">Pushes toward deceptive</span>
                <div className="token-chips">
                  {review.top_deceptive_tokens.slice(0, 12).map((token) => (
                    <span className="token-chip token-positive" key={token.token}>
                      {token.token} <b>+{token.weight.toFixed(2)}</b>
                    </span>
                  ))}
                </div>
              </div>
              <div>
                <span className="token-columns-label truthful">Pushes toward truthful</span>
                <div className="token-chips">
                  {review.top_truthful_tokens.slice(0, 10).map((token) => (
                    <span className="token-chip token-negative" key={token.token}>
                      {token.token} <b>{token.weight.toFixed(2)}</b>
                    </span>
                  ))}
                </div>
              </div>
            </div>
            <p className="lab-caption">Coefficients are from the logistic regression head. For a specific review, TrustLens multiplies each observed word's TF-IDF value by its coefficient to show the top positive drivers.</p>
          </div>

          <div className="lab-limitations">
            <h4>Limitations</h4>
            <ul>
              {review.limitations.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
          <div className="lab-source">
            <span>
              <b>Dataset:</b> {review.dataset.name}
            </span>
            <a href={review.dataset.source} target="_blank" rel="noreferrer">
              {review.dataset.source.replace("https://", "")} <ExternalLink size={11} />
            </a>
          </div>
        </Panel>

        {/* ---- Behaviour model --------------------------------------------- */}
        <Panel
          eyebrow="Module 03 · Behavioural ML"
          title="Bot & coordination detection"
          className="lab-card"
          action={<span className="model-chip">Isolation Forest + graph</span>}
        >
          <div className="lab-card-top">
            <span className="lab-icon behavior">
              <Network size={19} />
            </span>
            <div>
              <h3>{behavior.algorithm}</h3>
              <p>
                An unsupervised Isolation Forest scores each account against the uploaded dataset's own behaviour distribution. A separate graph connects reviewers who used near-identical text or posted on the same listing within {behavior.co_review_window_minutes} minutes.
              </p>
            </div>
          </div>

          <div className="lab-config-grid">
            <div>
              <span>Forest trees</span>
              <strong>{behavior.isolation_forest_estimators}</strong>
            </div>
            <div>
              <span>Contamination rule</span>
              <strong>{behavior.isolation_forest_contamination_rule}</strong>
            </div>
            <div>
              <span>Near-duplicate threshold</span>
              <strong>Jaccard ≥ {behavior.text_similarity_threshold}</strong>
            </div>
            <div>
              <span>Co-review window</span>
              <strong>≤ {behavior.co_review_window_minutes} min</strong>
            </div>
            <div>
              <span>Minimum cluster size</span>
              <strong>{behavior.min_ring_accounts} accounts</strong>
            </div>
            <div>
              <span>Account flag score</span>
              <strong>≥ {behavior.flag_score}/100</strong>
            </div>
          </div>

          <div className="lab-subsection">
            <h4>Account feature vector ({behavior.features.length} features)</h4>
            <div className="feature-list">
              {behavior.features.map((feature, index) => (
                <div key={feature.name}>
                  <span className="feature-index">{String(index + 1).padStart(2, "0")}</span>
                  <div>
                    <strong>{feature.label}</strong>
                    <span>{feature.meaning}</span>
                  </div>
                  <code>{feature.name}</code>
                </div>
              ))}
            </div>
          </div>

          <div className="lab-callout">
            <Info size={15} />
            <p>
              A cluster is reported only when accounts show <b>both</b> repeated wording and timed co-review bursts on at least two listings. Shared wording alone stays a review-level signal, not a ring.
            </p>
          </div>

          <div className="lab-limitations">
            <h4>Limitations</h4>
            <ul>
              {behavior.limitations.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </Panel>

        {/* ---- Trust engine ------------------------------------------------- */}
        <Panel
          eyebrow="Module 04 · Scoring"
          title="Trust Intelligence Engine"
          className="lab-card"
          action={<span className="model-chip">Engine v{engine.version}</span>}
        >
          <div className="lab-card-top">
            <span className="lab-icon engine">
              <Gauge size={19} />
            </span>
            <div>
              <h3>One listing score, built from visible points</h3>
              <p>Each module produces a 0–100 score. The listing score is the sum of module score × weight. Every reason in an investigation file shows which module contributed its points.</p>
            </div>
          </div>

          <div className="weight-visual" aria-label="Base module weights">
            {Object.entries(engine.base_weights).map(([key, weight]) => {
              const meta = MODULE_META[key] ?? { label: key, short: key, color: "#64736e", soft: "#eef2ef" };
              return (
                <div key={key} style={{ width: `${weight * 100}%`, background: meta.color }} title={`${meta.label}: ${Math.round(weight * 100)}%`} />
              );
            })}
          </div>
          <div className="weight-list">
            {Object.entries(engine.base_weights).map(([key, weight]) => {
              const meta = MODULE_META[key] ?? { label: key, short: key, color: "#64736e", soft: "#eef2ef" };
              return (
                <div key={key}>
                  <span className="weight-name">
                    <span className="module-icon-chip" style={{ background: meta.soft, color: meta.color }}>
                      <ModuleIcon module={key} />
                    </span>
                    {meta.label}
                  </span>
                  <div className="lab-bar">
                    <div style={{ width: `${weight * 100}%`, background: meta.color }} />
                  </div>
                  <strong>{Math.round(weight * 100)}%</strong>
                  <code>{key}</code>
                </div>
              );
            })}
          </div>

          <div className="aggregation-grid">
            <div>
              <span className="eyebrow">Image score</span>
              <p>{engine.image_aggregation}.</p>
            </div>
            <div>
              <span className="eyebrow">Review score</span>
              <p>{engine.review_aggregation}.</p>
            </div>
            <div>
              <span className="eyebrow">Behaviour score</span>
              <p>{engine.behavior_aggregation}.</p>
            </div>
          </div>

          <div className="lab-callout">
            <Info size={15} />
            <p>
              <b>Missing evidence rule:</b> {engine.missing_module_rule}
            </p>
          </div>

          <div className="lab-subsection">
            <h4>Risk bands and investigation priority</h4>
            <div className="band-table">
              {bandLabels.map((band) => (
                <div key={band.category} className="band-row">
                  <span className={`band-dot band-${band.category.toLowerCase()}`} />
                  <strong>{band.category}</strong>
                  <span>score {band.range}</span>
                  <span className="priority">{band.priority}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="lab-limitations">
            <h4>How to read the score</h4>
            <ul>
              {engine.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
              <li>Scores are decision support. They are never proof of fraud or intent, and analysts make the final decision.</li>
            </ul>
          </div>
        </Panel>
      </div>

      <div className="lab-footer">
        <AlertTriangle size={17} />
        <p>
          <strong>Evaluation honesty:</strong> the image metrics are author-reported and not re-measured here. The review metrics come from a held-out split of a public benchmark with noisy labels. The demo dataset is synthetic. Real marketplace performance must be measured on your own labelled cases before any automated enforcement decision.
        </p>
      </div>
    </div>
  );
}
