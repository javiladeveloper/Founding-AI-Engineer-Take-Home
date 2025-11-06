export type DocumentStatus =
  | 'uploaded'
  | 'processing'
  | 'needs_review'
  | 'reviewed'
  | 'completed'
  | 'error';

export interface BoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
  page: number;
}

export interface ClassificationResult {
  predicted_type: string;
  confidence: number;
  all_scores: Record<string, number>;
  reasoning?: string;
  needs_review: boolean;
}

export interface ExtractedField {
  name: string;
  value: any;
  confidence: number;
  page?: number;
  bounding_box?: BoundingBox;
  validation_passed: boolean;
  validation_message?: string;
}

export interface ExtractionResult {
  fields: ExtractedField[];
  overall_confidence: number;
  needs_review: boolean;
}

export interface Document {
  id: string;
  filename: string;
  file_path: string;
  uploaded_at: string;
  status: DocumentStatus;
  ocr_text?: string;
  total_pages: number;
  classification?: ClassificationResult;
  extraction?: ExtractionResult;
  corrected_type?: string;
  corrected_fields?: Record<string, any>;
  corrected_at?: string;
  processing_time_ms?: number;
  estimated_cost?: number;
  used_few_shot_examples: string[];
}

export interface CorrectionRequest {
  document_type?: string;
  fields?: Record<string, any>;
  notes?: string;
}

export interface Metrics {
  classification: ClassificationMetrics;
  extraction: ExtractionMetrics;
  operational: OperationalMetrics;
  confidence_distributions: ConfidenceDistribution[];
  learning: LearningMetrics;
  last_updated: string;
}

export interface ClassificationMetrics {
  accuracy: number;
  precision: Record<string, number>;
  recall: Record<string, number>;
  f1_score: Record<string, number>;
  confusion_matrix: ConfusionMatrix;
  total_documents: number;
  reviewed_documents: number;
}

export interface ConfusionMatrix {
  matrix: Record<string, Record<string, number>>;
  labels: string[];
}

export interface ExtractionMetrics {
  field_metrics: Record<string, FieldMetrics>;
  macro_exact_match: number;
  macro_token_f1: number;
  overall_confidence: number;
}

export interface FieldMetrics {
  field_name: string;
  exact_match_rate: number;
  token_f1: number;
  avg_confidence: number;
  total_extractions: number;
}

export interface OperationalMetrics {
  p50_latency_ms: number;
  p95_latency_ms: number;
  avg_latency_ms: number;
  avg_cost_per_document: number;
  total_cost: number;
  auto_approve_rate: number;
  human_review_rate: number;
  total_documents_processed: number;
}

export interface ConfidenceDistribution {
  document_type: string;
  bins: string[];
  classification_counts: number[];
  extraction_counts: number[];
}

export interface LearningMetrics {
  total_corrections: number;
  corrections_by_type: Record<string, number>;
  quality_improvement: Record<string, number>;
  few_shot_examples_used: number;
  validation_rules_generated: number;
}

export interface DocumentType {
  label: string;
  description: string;
  classification_threshold: number;
  extraction_threshold: number;
  schema: Record<string, FieldSchema>;
}

export interface FieldSchema {
  type: string;
  required: boolean;
  description: string;
  format?: string;
  pattern?: string;
  enum?: string[];
}
