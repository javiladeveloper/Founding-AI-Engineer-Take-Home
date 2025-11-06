from typing import Dict, List, Optional
from pydantic import BaseModel


class ConfusionMatrix(BaseModel):
    matrix: Dict[str, Dict[str, int]]
    labels: List[str]


class ClassificationMetrics(BaseModel):
    accuracy: float
    precision: Dict[str, float]
    recall: Dict[str, float]
    f1_score: Dict[str, float]
    confusion_matrix: ConfusionMatrix
    total_documents: int
    reviewed_documents: int


class FieldMetrics(BaseModel):
    field_name: str
    exact_match_rate: float
    token_f1: float
    avg_confidence: float
    total_extractions: int


class ExtractionMetrics(BaseModel):
    field_metrics: Dict[str, FieldMetrics]
    macro_exact_match: float
    macro_token_f1: float
    overall_confidence: float


class OperationalMetrics(BaseModel):
    p50_latency_ms: float
    p95_latency_ms: float
    avg_latency_ms: float
    avg_cost_per_document: float
    total_cost: float
    auto_approve_rate: float
    human_review_rate: float
    total_documents_processed: int


class ConfidenceDistribution(BaseModel):
    document_type: str
    bins: List[str]  # e.g., ["0.0-0.1", "0.1-0.2", ...]
    classification_counts: List[int]
    extraction_counts: List[int]


class LearningMetrics(BaseModel):
    total_corrections: int
    corrections_by_type: Dict[str, int]
    quality_improvement: Dict[str, float]  # before vs after
    few_shot_examples_used: int
    validation_rules_generated: int


class Metrics(BaseModel):
    classification: ClassificationMetrics
    extraction: ExtractionMetrics
    operational: OperationalMetrics
    confidence_distributions: List[ConfidenceDistribution]
    learning: LearningMetrics
    last_updated: str


class MetricsResponse(BaseModel):
    metrics: Metrics
