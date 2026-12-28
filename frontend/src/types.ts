export type RiskCategory = "Critical" | "High" | "Medium" | "Low";
export type ListingStatus = "open" | "reviewed" | "cleared" | "escalated";

export interface User {
  id: number;
  email: string;
  name: string;
  role: string;
}

export interface DatasetOut {
  id: number;
  name: string;
  original_filename: string;
  status: "processing" | "completed" | "failed" | string;
  error_message: string | null;
  warnings: string[];
  uploaded_by: string;
  created_at: string | null;
  completed_at: string | null;
  listing_count: number;
  review_count: number;
  account_count: number;
  campaign_count: number;
  flagged_listing_count: number;
  flagged_review_count: number;
  coordinated_account_count: number;
  behavior_flagged_account_count: number;
  image_count: number;
  open_investigations: number;
  escalated_count: number;
  cleared_count: number;
  reviewed_count: number;
}

export interface ListingItem {
  id: number;
  dataset_id: number;
  external_id: string;
  title: string;
  category: string;
  price: number | null;
  seller_id: string;
  image_url: string | null;
  has_image: boolean;
  risk_score: number;
  risk_category: RiskCategory;
  priority: string;
  status: ListingStatus;
  review_count: number;
  flagged_review_count: number;
  image_probability: number;
  image_score: number;
  review_score: number;
  behavior_score: number;
  top_reason: string | null;
  summary: string;
  updated_at: string | null;
}

export interface Signal {
  code: string;
  label: string;
  severity: "high" | "medium" | "low" | "info" | string;
  detail: string;
}

export interface TopToken {
  token: string;
  weight: number;
}

export interface ReviewOut {
  id: number;
  external_id: string;
  reviewer_external_id: string;
  reviewer_name: string;
  rating: number;
  text: string;
  reviewed_at: string | null;
  verified_purchase: boolean | null;
  suspicion_score: number;
  is_suspicious: boolean;
  signals: Signal[];
  top_tokens: TopToken[];
  duplicate_group: string | null;
  listing_id?: number;
  listing_external_id?: string;
  listing_title?: string;
  listing_risk_category?: RiskCategory;
  listing_risk_score?: number;
}

export interface ActionOut {
  id: number;
  action: string;
  note: string | null;
  user_name: string;
  created_at: string | null;
}

export interface CampaignOut {
  id: number;
  label: string;
  confidence: number;
  account_count: number;
  review_count: number;
  listing_count: number;
  summary: string;
  account_ids: string[];
  listing_ids: string[];
  evidence: Record<string, unknown>;
  created_at: string | null;
}

export interface AccountOut {
  id: number;
  external_id: string;
  display_name: string;
  review_count: number;
  suspicious_review_count: number;
  listing_count: number;
  avg_rating: number;
  bot_score: number;
  behavior_score: number;
  is_flagged: boolean;
  features: Record<string, number>;
  top_signals: { feature: string; label: string; strength: number; detail: string }[];
  cluster_label: string | null;
  campaign: { label: string; confidence: number; summary: string } | null;
}

export interface ImageIndicator {
  name: string;
  score: number;
  level: string;
  detail: string;
}

export interface ImageAnalysis {
  available: boolean;
  ai_probability: number;
  authenticity_probability: number;
  confidence: number;
  model: string;
  model_version: string;
  summary: string;
  indicators: ImageIndicator[];
  forensics: Record<string, string | number | boolean>;
  latency_ms: number;
  elapsed_ms: number;
}

export interface ModuleScore {
  available: boolean;
  score: number;
  weight: number;
  base_weight?: number;
  contribution: number;
  confidence?: number;
}

export interface Reason {
  code: string;
  title: string;
  detail: string;
  module: "image" | "review" | "behavior" | string;
  severity: "high" | "medium" | "low" | "info" | string;
  contribution: number;
}

export interface ListingDetail extends ListingItem {
  image_filename: string | null;
  image_analysis: ImageAnalysis;
  module_scores: Record<string, ModuleScore>;
  reasons: Reason[];
  recommended_action: string;
  decision_note: string | null;
  confidence: number;
  created_at: string | null;
  reviews: ReviewOut[];
  reviewers: AccountOut[];
  campaigns: CampaignOut[];
  actions: ActionOut[];
}

export interface ActionActivity extends ActionOut {
  listing_id: number;
  listing_external_id: string;
  listing_title: string;
}

export interface Overview {
  dataset: DatasetOut;
  kpis: {
    total_listings: number;
    suspicious_listings: number;
    suspicious_share: number;
    total_reviews: number;
    flagged_reviews: number;
    total_accounts: number;
    coordinated_accounts: number;
    behavior_flagged_accounts: number;
    open_investigations: number;
    mean_risk: number;
    escalated: number;
    cleared: number;
    reviewed: number;
    multi_signal_listings: number;
  };
  risk_distribution: { category: RiskCategory; count: number; percentage: number }[];
  module_summary: {
    key: string;
    label: string;
    average_score: number;
    signal_count: number;
    listings_covered: number;
    weight: number;
  }[];
  signal_summary: {
    image_signals: number;
    review_signals: number;
    behavior_signals: number;
    missing_images: number;
    multi_signal_listings: number;
  };
  priority_queue: ListingItem[];
  top_campaigns: CampaignOut[];
  campaigns: CampaignOut[];
  recent_activity: ActionActivity[];
  status_breakdown: Record<string, number>;
}

export interface Paged<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ReviewsResponse {
  items: ReviewOut[];
  total: number;
  all_count: number;
  flagged_count: number;
}

export interface AccountsResponse {
  items: AccountOut[];
  campaigns: CampaignOut[];
  summary: {
    account_count: number;
    behavior_flagged_count: number;
    coordinated_count: number;
    campaign_count: number;
  };
}

export interface ReviewMetric {
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  roc_auc: number;
  pr_auc: number;
  threshold: number;
  confusion_matrix: {
    true_negative: number;
    false_positive: number;
    false_negative: number;
    true_positive: number;
  };
  calibration_error: number;
  samples: number;
}

export interface ModelCards {
  image: {
    model_name: string;
    version: string;
    source_model: string;
    onnx_export: string;
    architecture: string;
    base_model: string;
    license: string;
    input_preprocessing: string;
    classes: Record<string, string>;
    reported_metrics: {
      note: string;
      in_domain_test: { accuracy: number; precision: number; recall: number; f1: number };
      out_of_domain_accuracy: Record<string, number>;
    };
    trustlens_thresholds: Record<string, number>;
    auxiliary_checks: string[];
    limitations: string[];
  };
  review: {
    model_name: string;
    version: string;
    trained_at: string;
    dataset: {
      name: string;
      license: string;
      source: string;
      train_samples: number;
      validation_samples: number;
      test_samples: number;
      label_map: Record<string, string>;
    };
    features: { word_tfidf: string; char_tfidf: string; word_vocabulary: number; char_vocabulary: number };
    hyperparameters: Record<string, string | number>;
    threshold: number;
    threshold_rule: string;
    validation: ReviewMetric;
    test: ReviewMetric;
    score_distribution_test: Record<string, number>;
    top_deceptive_tokens: TopToken[];
    top_truthful_tokens: TopToken[];
    limitations: string[];
  };
  behavior: {
    algorithm: string;
    isolation_forest_estimators: number;
    isolation_forest_contamination_rule: string;
    text_similarity_threshold: number;
    co_review_window_minutes: number;
    burst_gap_minutes: number;
    min_ring_accounts: number;
    flag_score: number;
    features: { name: string; label: string; meaning: string }[];
    limitations: string[];
    isolation_forest_applied?: boolean;
    accounts_analysed?: number;
  };
  engine: {
    name: string;
    version: string;
    base_weights: Record<string, number>;
    risk_bands: { category: RiskCategory; floor: number; priority: string }[];
    review_aggregation: string;
    image_aggregation: string;
    behavior_aggregation: string;
    missing_module_rule: string;
    notes: string[];
  };
  limits: Record<string, number>;
}
