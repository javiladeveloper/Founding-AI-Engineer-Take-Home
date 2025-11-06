import json
import logging
from typing import Dict, List, Optional
from openai import OpenAI
from ..models.document import ClassificationResult

logger = logging.getLogger(__name__)


class ClassificationService:

    def __init__(self, api_key: str, model: str = "gpt-4o-2024-08-06"):
        self.client = OpenAI(api_key=api_key)
        self.model = model
        logger.info(f"Classification service initialized with model: {model}")

    def classify_document(
        self,
        ocr_text: str,
        document_types: Dict[str, Dict],
        few_shot_examples: Optional[List[Dict]] = None,
        threshold: float = 0.7
    ) -> ClassificationResult:
        try:
            prompt = self._build_classification_prompt(
                ocr_text, document_types, few_shot_examples
            )

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert document classifier for loan origination. "
                        "Analyze documents and classify them accurately with confidence scores."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "classification_result",
                        "strict": True,
                        "schema": {
                            "type": "object",
                            "properties": {
                                "predicted_type": {
                                    "type": "string",
                                    "description": "The predicted document type key"
                                },
                                "confidence": {
                                    "type": "number",
                                    "description": "Confidence score between 0 and 1"
                                }
                            },
                            "required": ["predicted_type", "confidence"],
                            "additionalProperties": False
                        }
                    }
                },
                temperature=0.1
            )

            result_data = json.loads(response.choices[0].message.content)

            confidence = max(0.0, min(1.0, result_data["confidence"]))

            needs_review = confidence < threshold

            return ClassificationResult(
                predicted_type=result_data["predicted_type"],
                confidence=confidence,
                all_scores=result_data.get("all_scores", {}),
                reasoning=result_data.get("reasoning"),
                needs_review=needs_review
            )

        except Exception as e:
            logger.error(f"Error during classification: {e}")
            return ClassificationResult(
                predicted_type="unknown",
                confidence=0.0,
                all_scores={},
                reasoning=f"Classification failed: {str(e)}",
                needs_review=True
            )

    def _build_classification_prompt(
        self,
        ocr_text: str,
        document_types: Dict[str, Dict],
        few_shot_examples: Optional[List[Dict]] = None
    ) -> str:

        types_desc = []
        for type_key, type_info in document_types.items():
            types_desc.append(
                f"- **{type_key}**: {type_info['label']} - {type_info['description']}"
            )

        types_text = "\n".join(types_desc)

        examples_text = ""
        if few_shot_examples:
            examples_parts = []
            for idx, example in enumerate(few_shot_examples, 1):
                examples_parts.append(
                    f"Example {idx}:\n"
                    f"Text: {example['text'][:200]}...\n"
                    f"Classification: {example['type']}\n"
                    f"Reason: {example.get('reason', 'N/A')}\n"
                )
            examples_text = "\n\n".join(examples_parts)
            examples_section = f"\n\n## Example Classifications:\n{examples_text}\n"
        else:
            examples_section = ""

        truncated_text = ocr_text[:3000]
        if len(ocr_text) > 3000:
            truncated_text += "\n...[truncated]"

        prompt = f"""Classify the following document into one of these types:

        {types_text}
        {examples_section}

        ## Document Text:
        ```
        {truncated_text}
        ```

        Analyze the document carefully and provide:
        1. The predicted document type (use the exact type key like "bank_statement", "government_id", etc.)
        2. Your confidence score (0.0 to 1.0)
        3. Confidence scores for ALL document types (should sum to approximately 1.0)
        4. Brief reasoning for your classification

        Return your response as JSON with this exact structure:
        {{
            "predicted_type": "document_type_key",
            "confidence": 0.95,
            "all_scores": {{
                "bank_statement": 0.95,
                "government_id": 0.02,
                "w9": 0.01,
                "certificate_of_insurance": 0.01,
                "articles_of_incorporation": 0.01
            }},
            "reasoning": "This document contains account numbers, statement dates, and transaction history typical of bank statements."
        }}
        """
        return prompt

    def estimate_cost(self, input_tokens: int, output_tokens: int, cost_config: Dict) -> float:
        model_costs = cost_config.get(self.model, {})
        input_cost = (input_tokens / 1000) * model_costs.get("input_per_1k_tokens", 0)
        output_cost = (output_tokens / 1000) * model_costs.get("output_per_1k_tokens", 0)
        return input_cost + output_cost
