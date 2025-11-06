import logging
from collections import defaultdict
from datetime import datetime
from typing import Dict, List
import numpy as np

from ..models.metrics import (
    Metrics, ClassificationMetrics, ExtractionMetrics, OperationalMetrics,
    ConfusionMatrix, FieldMetrics, ConfidenceDistribution, LearningMetrics
)

logger = logging.getLogger(__name__)


class MetricsService:

    def __init__(self):
        logger.info("Metrics service initialized")

    def compute_metrics(
        self,
        documents: List[Dict],
        corrections: List[Dict],
        learning_stats: Dict
    ) -> Metrics:
        valid_documents = [doc for doc in documents if doc and doc.get('classification')]

        reviewed_docs = [
            doc for doc in valid_documents
            if doc.get('corrected_type') or doc.get('corrected_fields')
        ]

        classification_metrics = self._compute_classification_metrics(reviewed_docs)
        extraction_metrics = self._compute_extraction_metrics(reviewed_docs)
        operational_metrics = self._compute_operational_metrics(valid_documents, reviewed_docs)
        confidence_distributions = self._compute_confidence_distributions(valid_documents)
        learning_metrics = self._compute_learning_metrics(corrections, learning_stats, valid_documents, reviewed_docs)

        return Metrics(
            classification=classification_metrics,
            extraction=extraction_metrics,
            operational=operational_metrics,
            confidence_distributions=confidence_distributions,
            learning=learning_metrics,
            last_updated=datetime.now().isoformat()
        )

    def _compute_classification_metrics(self, reviewed_docs: List[Dict]) -> ClassificationMetrics:

        if not reviewed_docs:
            return ClassificationMetrics(
                accuracy=0.0,
                precision={},
                recall={},
                f1_score={},
                confusion_matrix=ConfusionMatrix(matrix={}, labels=[]),
                total_documents=0,
                reviewed_documents=0
            )

        all_labels = set()
        confusion: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

        correct_predictions = 0
        total_predictions = 0

        true_positives: Dict[str, int] = defaultdict(int)
        false_positives: Dict[str, int] = defaultdict(int)
        false_negatives: Dict[str, int] = defaultdict(int)

        for doc in reviewed_docs:
            if not doc:
                continue

            classification = doc.get('classification') or {}
            predicted = classification.get('predicted_type', 'unknown') if isinstance(classification, dict) else 'unknown'
            actual = doc.get('corrected_type') or predicted

            if predicted:
                all_labels.add(predicted)
            if actual:
                all_labels.add(actual)

            confusion[actual][predicted] += 1
            total_predictions += 1

            if predicted == actual:
                correct_predictions += 1
                true_positives[actual] += 1
            else:
                false_positives[predicted] += 1
                false_negatives[actual] += 1

        accuracy = correct_predictions / total_predictions if total_predictions > 0 else 0.0

        precision = {}
        recall = {}
        f1_score = {}

        for label in all_labels:
            tp = true_positives[label]
            fp = false_positives[label]
            fn = false_negatives[label]

            prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = 2 * (prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0

            precision[label] = round(prec, 3)
            recall[label] = round(rec, 3)
            f1_score[label] = round(f1, 3)

        return ClassificationMetrics(
            accuracy=round(accuracy, 3),
            precision=precision,
            recall=recall,
            f1_score=f1_score,
            confusion_matrix=ConfusionMatrix(
                matrix={k: dict(v) for k, v in confusion.items()},
                labels=sorted([label for label in all_labels if label])
            ),
            total_documents=len(reviewed_docs),
            reviewed_documents=len(reviewed_docs)
        )

    def _compute_extraction_metrics(self, reviewed_docs: List[Dict]) -> ExtractionMetrics:

        if not reviewed_docs:
            return ExtractionMetrics(
                field_metrics={},
                macro_exact_match=0.0,
                macro_token_f1=0.0,
                overall_confidence=0.0
            )

        field_data: Dict[str, Dict] = defaultdict(lambda: {
            'exact_matches': 0,
            'total': 0,
            'token_f1_scores': [],
            'confidences': []
        })

        for doc in reviewed_docs:
            if not doc:
                continue

            extraction = doc.get('extraction') or {}
            fields = extraction.get('fields', []) if isinstance(extraction, dict) else []
            corrected_fields = doc.get('corrected_fields') or {}

            for field in fields:
                field_name = field['name']
                predicted_value = field['value']
                actual_value = corrected_fields.get(field_name, predicted_value)
                confidence = field['confidence']

                field_data[field_name]['total'] += 1
                field_data[field_name]['confidences'].append(confidence)

                if predicted_value == actual_value:
                    field_data[field_name]['exact_matches'] += 1

                if isinstance(predicted_value, str) and isinstance(actual_value, str):
                    token_f1 = self._compute_token_f1(predicted_value, actual_value)
                    field_data[field_name]['token_f1_scores'].append(token_f1)

        field_metrics = {}
        all_exact_match_rates = []
        all_token_f1_scores = []

        for field_name, data in field_data.items():
            exact_match_rate = data['exact_matches'] / data['total'] if data['total'] > 0 else 0.0
            avg_token_f1 = np.mean(data['token_f1_scores']) if data['token_f1_scores'] else 0.0
            avg_confidence = np.mean(data['confidences']) if data['confidences'] else 0.0

            field_metrics[field_name] = FieldMetrics(
                field_name=field_name,
                exact_match_rate=round(exact_match_rate, 3),
                token_f1=round(float(avg_token_f1), 3),
                avg_confidence=round(float(avg_confidence), 3),
                total_extractions=data['total']
            )

            all_exact_match_rates.append(exact_match_rate)
            if data['token_f1_scores']:
                all_token_f1_scores.append(avg_token_f1)

        macro_exact_match = np.mean(all_exact_match_rates) if all_exact_match_rates else 0.0
        macro_token_f1 = np.mean(all_token_f1_scores) if all_token_f1_scores else 0.0

        all_confidences = []
        for doc in reviewed_docs:
            extraction = doc.get('extraction', {})
            if 'overall_confidence' in extraction:
                all_confidences.append(extraction['overall_confidence'])

        overall_confidence = np.mean(all_confidences) if all_confidences else 0.0

        return ExtractionMetrics(
            field_metrics=field_metrics,
            macro_exact_match=round(float(macro_exact_match), 3),
            macro_token_f1=round(float(macro_token_f1), 3),
            overall_confidence=round(float(overall_confidence), 3)
        )

    def _compute_token_f1(self, predicted: str, actual: str) -> float:
        pred_tokens = set(predicted.lower().split())
        actual_tokens = set(actual.lower().split())

        if not pred_tokens and not actual_tokens:
            return 1.0
        if not pred_tokens or not actual_tokens:
            return 0.0

        common = pred_tokens & actual_tokens
        precision = len(common) / len(pred_tokens)
        recall = len(common) / len(actual_tokens)

        if precision + recall == 0:
            return 0.0

        return 2 * (precision * recall) / (precision + recall)

    def _compute_operational_metrics(
        self,
        all_docs: List[Dict],
        reviewed_docs: List[Dict]
    ) -> OperationalMetrics:

        if not all_docs:
            return OperationalMetrics(
                p50_latency_ms=0.0,
                p95_latency_ms=0.0,
                avg_latency_ms=0.0,
                avg_cost_per_document=0.0,
                total_cost=0.0,
                auto_approve_rate=0.0,
                human_review_rate=0.0,
                total_documents_processed=0
            )

        latencies = [doc['processing_time_ms'] for doc in all_docs if doc.get('processing_time_ms')]

        if latencies:
            p50 = float(np.percentile(latencies, 50))
            p95 = float(np.percentile(latencies, 95))
            avg = float(np.mean(latencies))
        else:
            p50 = p95 = avg = 0.0

        costs = [doc['estimated_cost'] for doc in all_docs if doc.get('estimated_cost')]
        total_cost = sum(costs)
        avg_cost = np.mean(costs) if costs else 0.0

        total = len(all_docs)
        reviewed = len(reviewed_docs)
        auto_approve_rate = (total - reviewed) / total if total > 0 else 0.0
        human_review_rate = reviewed / total if total > 0 else 0.0

        return OperationalMetrics(
            p50_latency_ms=round(p50, 2),
            p95_latency_ms=round(p95, 2),
            avg_latency_ms=round(avg, 2),
            avg_cost_per_document=round(float(avg_cost), 4),
            total_cost=round(total_cost, 4),
            auto_approve_rate=round(auto_approve_rate, 3),
            human_review_rate=round(human_review_rate, 3),
            total_documents_processed=total
        )

    def _compute_confidence_distributions(self, documents: List[Dict]) -> List[ConfidenceDistribution]:

        type_docs: Dict[str, List[Dict]] = defaultdict(list)

        for doc in documents:
            doc_type = doc.get('classification', {}).get('predicted_type', 'unknown')
            type_docs[doc_type].append(doc)

        distributions = []
        bins = ["0.0-0.1", "0.1-0.2", "0.2-0.3", "0.3-0.4", "0.4-0.5",
                "0.5-0.6", "0.6-0.7", "0.7-0.8", "0.8-0.9", "0.9-1.0"]

        for doc_type, docs in type_docs.items():
            classification_counts = [0] * 10
            extraction_counts = [0] * 10

            for doc in docs:
                classification = doc.get('classification') or {}
                class_conf = classification.get('confidence', 0.0) if isinstance(classification, dict) else 0.0
                bin_idx = min(int(class_conf * 10), 9)
                classification_counts[bin_idx] += 1

                extraction = doc.get('extraction') or {}
                extract_conf = extraction.get('overall_confidence', 0.0) if isinstance(extraction, dict) else 0.0
                bin_idx = min(int(extract_conf * 10), 9)
                extraction_counts[bin_idx] += 1

            distributions.append(ConfidenceDistribution(
                document_type=doc_type,
                bins=bins,
                classification_counts=classification_counts,
                extraction_counts=extraction_counts
            ))

        return distributions

    def _calculate_quality_improvement(self, reviewed_docs: List[Dict]) -> Dict[str, float]:
        if len(reviewed_docs) < 2:
            return {
                "classification_accuracy": 0.0,
                "extraction_accuracy": 0.0
            }

        sorted_docs = sorted(reviewed_docs, key=lambda d: d.get('uploaded_at', ''))

        first_doc = sorted_docs[0]
        first_extraction = first_doc.get('extraction', {})
        first_confidence = first_extraction.get('overall_confidence', 0.0)

        last_doc = sorted_docs[-1]
        last_extraction = last_doc.get('extraction', {})
        last_confidence = last_extraction.get('overall_confidence', 0.0)

        extraction_improvement = last_confidence - first_confidence

        first_class_conf = first_doc.get('classification', {}).get('confidence', 0.0)
        last_class_conf = last_doc.get('classification', {}).get('confidence', 0.0)
        classification_improvement = last_class_conf - first_class_conf

        return {
            "classification_accuracy": round(classification_improvement, 3),
            "extraction_accuracy": round(extraction_improvement, 3)
        }

    def _compute_learning_metrics(
        self,
        corrections: List[Dict],
        learning_stats: Dict,
        all_documents: List[Dict],
        reviewed_docs: List[Dict]
    ) -> LearningMetrics:

        corrections_by_type: Dict[str, int] = defaultdict(int)

        for correction in corrections:
            corr_type = correction.get('correction_type', 'unknown')
            corrections_by_type[corr_type] += 1

        total_few_shot_used = 0
        for doc in all_documents:
            examples = doc.get('used_few_shot_examples', [])
            if examples:
                total_few_shot_used += len(examples)

        total_classification_corrections = learning_stats.get('total_classification_corrections', 0)
        total_extraction_corrections = learning_stats.get('total_extraction_corrections', 0)

        quality_improvement = self._calculate_quality_improvement(reviewed_docs)

        return LearningMetrics(
            total_corrections=len(corrections),
            corrections_by_type=dict(corrections_by_type),
            quality_improvement=quality_improvement,
            few_shot_examples_used=total_few_shot_used,
            validation_rules_generated=0
        )
