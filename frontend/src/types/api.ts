export interface UserProfile {
  uid: string;
  email: string;
  name: string;
  role: string;
  phone?: string | null;
  state?: string | null;
  district?: string | null;
  total_predictions?: number;
  is_active: boolean;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  role: string;
  name: string;
}

export interface TopClassPrediction {
  class_key: string;
  display_name: string;
  confidence: number;
}

export interface ImageQualityInfo {
  width: number;
  height: number;
  laplacian_variance: number;
  brightness: number;
  foliage_ratio: number;
  is_blurry: boolean;
  is_poor_lighting: boolean;
  is_likely_non_leaf: boolean;
  enhancement_applied?: boolean;
  enhancement_note?: string | null;
  quality_passed: boolean;
  quality_warning?: string | null;
}

export interface DiseasePrediction {
  prediction_id: string;
  user_id?: string;
  image_url: string;
  disease_name: string;
  disease_class_key?: string | null;
  confidence: number;
  confidence_margin?: number | null;
  normalized_entropy?: number | null;
  prediction_status: "DISEASE_DETECTED" | "HEALTHY" | "UNCERTAIN" | string;
  severity: "healthy" | "mild" | "moderate" | "severe" | "uncertain" | string;
  is_healthy: boolean;
  crop_type?: string | null;
  is_supported_crop?: boolean;
  crop_mismatch?: boolean;
  crop_warning?: string | null;
  quality_warning?: string | null;
  image_quality?: ImageQualityInfo | null;
  uncertainty_reason?: string | null;
  treatments: string[];
  prevention_tips: string[];
  recommended_pesticides: string[];
  organic_remedies: string[];
  top_3: TopClassPrediction[];
  explanation_available: boolean;
  explanation_data_uri?: string | null;
  model_architecture?: string | null;
  model_version?: string;
  created_at: string;
}

export interface RiskPrediction {
  assessment_id: string;
  crop_type: string;
  is_supported_crop: boolean;
  crop_scope_warning?: string | null;
  risk_level: "Low" | "Medium" | "High" | string;
  risk_score: number;
  disease_probability: number;
  probabilities: {
    no_disease_probability: number;
    disease_risk_probability: number;
  };
  contributing_factors: string[];
  temperature?: number;
  humidity?: number;
  rainfall?: number;
  month?: number;
  model_algorithm?: string;
  model_version?: string;
  disclaimer?: string;
  created_at: string;
}

export interface LiveWeatherReading {
  location_name: string;
  latitude: number;
  longitude: number;
  temperature: number;
  humidity: number;
  rainfall: number;
  month: number;
  weather_code: number;
  weather_label: string;
  observed_at: string;
  source: string;
}

export interface AssistantCitation {
  source_title: string;
  institution: string;
  urls: string[];
  top_similarity: number;
}

export interface AssistantResponse {
  success: boolean;
  session_id?: string | null;
  query: string;
  answer: string;
  intent: {
    intent: string;
    intent_display: string;
    confidence: number;
    is_low_confidence: boolean;
  };
  evidence_available: boolean;
  storage_backend: string;
  citations: AssistantCitation[];
  retrieved_chunks_count: number;
  llm_used: boolean;
  generation_mode: string;
  model_name: string;
  notice?: string | null;
  disclaimer: string;
}

export interface DashboardSummary {
  total_disease_predictions: number;
  total_predictions: number;
  recent_disease_predictions: DiseasePrediction[];
  top_diseases: { disease: string; count: number }[];
  severity_breakdown: Record<string, number>;
  healthy_count: number;
  diseased_count: number;
  monthly_disease_counts: Record<string, number>;
}

export interface DiagnosisReport {
  report_title: string;
  prediction_id: string;
  created_at: string;
  crop_type?: string | null;
  prediction_status?: string;
  disease_name: string;
  confidence_percent: number;
  severity: string;
  uncertainty_reason?: string | null;
  crop_warning?: string | null;
  quality_warning?: string | null;
  treatments: string[];
  prevention_tips: string[];
  organic_remedies: string[];
  explanation_available: boolean;
  image_url: string;
  model_architecture?: string | null;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}
