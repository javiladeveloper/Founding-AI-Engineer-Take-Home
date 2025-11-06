import json
import logging
from typing import Any, Dict, List, Optional
from openai import OpenAI
from ..models.document import ExtractedField, ExtractionResult, BoundingBox

logger = logging.getLogger(__name__)


class ExtractionService:

    def __init__(self, api_key: str, model: str = "gpt-4o-2024-08-06"):
        self.client = OpenAI(api_key=api_key)
        self.model = model
        logger.info(f"Extraction service initialized with model: {model}")

    def extract_fields(
        self,
        ocr_text: str,
        document_type: str,
        schema: Dict[str, Dict],
        page_boxes: Optional[Dict[int, List[Dict]]] = None,
        few_shot_examples: Optional[List[Dict]] = None,
        threshold: float = 0.6
    ) -> ExtractionResult:
        try:
            prompt = self._build_extraction_prompt(
                ocr_text, document_type, schema, few_shot_examples
            )

            logger.info(f"OCR text length: {len(ocr_text)} characters")
            if few_shot_examples:
                logger.info(f"Using {len(few_shot_examples)} few-shot examples for extraction")
                for idx, ex in enumerate(few_shot_examples, 1):
                    logger.info(f"  Example {idx}: {list(ex['fields'].keys())}")

            json_schema = self._build_json_schema(schema)

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert data extraction system for loan documents. "
                        "Extract fields accurately and provide confidence scores for each field."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "extraction_result",
                        "strict": True,
                        "schema": json_schema
                    }
                },
                temperature=0.1
            )

            result_data = json.loads(response.choices[0].message.content)

            logger.info("Extraction complete:")
            for field_name, field_info in result_data["fields"].items():
                logger.info(f"  {field_name}: {field_info['value']} (confidence: {field_info['confidence']:.2f})")

            fields = []
            confidences = []

            for field_name, field_info in result_data["fields"].items():
                value = field_info["value"]
                confidence = max(0.0, min(1.0, field_info["confidence"]))
                confidences.append(confidence)

                bounding_box = self._find_bounding_box(
                    value, page_boxes
                ) if page_boxes and isinstance(value, str) else None

                fields.append(
                    ExtractedField(
                        name=field_name,
                        value=value,
                        confidence=confidence,
                        page=bounding_box.page if bounding_box else None,
                        bounding_box=bounding_box,
                        validation_passed=True
                    )
                )

            overall_confidence = sum(confidences) / len(confidences) if confidences else 0.0
            needs_review = overall_confidence < threshold

            return ExtractionResult(
                fields=fields,
                overall_confidence=overall_confidence,
                needs_review=needs_review
            )

        except Exception as e:
            logger.error(f"Error during extraction: {e}")
            return ExtractionResult(
                fields=[],
                overall_confidence=0.0,
                needs_review=True
            )

    def _build_extraction_prompt(
        self,
        ocr_text: str,
        document_type: str,
        schema: Dict[str, Dict],
        few_shot_examples: Optional[List[Dict]] = None
    ) -> str:

        schema_parts = []
        for field_name, field_spec in schema.items():
            required = "REQUIRED" if field_spec.get("required", False) else "OPTIONAL"
            field_type = field_spec["type"]
            description = field_spec.get("description", "")
            format_info = f" (format: {field_spec['format']})" if "format" in field_spec else ""
            pattern_info = f" (pattern: {field_spec['pattern']})" if "pattern" in field_spec else ""
            enum_info = f" (allowed values: {', '.join(field_spec['enum'])})" if "enum" in field_spec else ""

            schema_parts.append(
                f"- **{field_name}** ({field_type}): {description}{format_info}{pattern_info}{enum_info} [{required}]"
            )

        schema_text = "\n".join(schema_parts)

        examples_text = ""
        if few_shot_examples:
            examples_parts = []
            for idx, example in enumerate(few_shot_examples, 1):
                example_text = example['text'][:1000]
                examples_parts.append(
                    f"Example {idx} (from previous correct extraction):\n"
                    f"Document Text:\n```\n{example_text}\n```\n"
                    f"Correctly Extracted Fields:\n{json.dumps(example['fields'], indent=2)}\n"
                )
            examples_text = "\n\n".join(examples_parts)
            examples_section = f"\n\n## Learn from these correct examples:\n{examples_text}\n"
        else:
            examples_section = ""

        truncated_text = ocr_text[:4000]
        if len(ocr_text) > 4000:
            truncated_text += "\n...[truncated]"

        prompt = f"""Extract structured data from this {document_type} document.

        ## Fields to Extract:
        {schema_text}
        {examples_section}

        ## Document Text:
        ```
        {truncated_text}
        ```

        For each field, provide:
        1. The extracted value (or null if not found)
        2. Your confidence in the extraction (0.0 to 1.0)

        Important notes:
        - **USE THE EXAMPLES ABOVE** - They show the correct format and extraction patterns
        - For dates, use YYYY-MM-DD format (see examples for reference)
        - For masked numbers, use asterisks followed by last 4 digits (e.g., ****1234)
        - For arrays, extract all applicable items
        - Look for date patterns like "January 1, 2025" or "2025-01-01" and convert to YYYY-MM-DD
        - **For NAMES in passports/IDs:** Look in MULTIPLE places - the name may appear as "Given Names", "BOREN", "CHELSEA", or in the MRZ zone (bottom lines with <<<). Combine all parts to form the complete name (e.g., "CHELSEA BOREN" or "BOREN, CHELSEA")
        - If a field is not found or unclear, set value to null and confidence to 0.0
        - Be precise with numerical values and formats

        Return your response as JSON matching the document schema.
        """
        return prompt

    def _build_json_schema(self, schema: Dict[str, Dict]) -> Dict:

        properties = {}
        required_fields = ["fields"]

        field_properties = {}
        for field_name, field_spec in schema.items():
            field_type = field_spec["type"]

            if field_type == "string":
                value_schema = {"type": ["string", "null"]}
            elif field_type == "number":
                value_schema = {"type": ["number", "null"]}
            elif field_type == "boolean":
                value_schema = {"type": ["boolean", "null"]}
            elif field_type == "array":
                value_schema = {
                    "type": ["array", "null"],
                    "items": {"type": "string"}
                }
            else:
                value_schema = {"type": ["string", "null"]}

            field_properties[field_name] = {
                "type": "object",
                "properties": {
                    "value": value_schema,
                    "confidence": {
                        "type": "number",
                        "description": "Confidence score 0.0-1.0"
                    }
                },
                "required": ["value", "confidence"],
                "additionalProperties": False
            }

        properties["fields"] = {
            "type": "object",
            "properties": field_properties,
            "required": list(schema.keys()),
            "additionalProperties": False
        }

        return {
            "type": "object",
            "properties": properties,
            "required": required_fields,
            "additionalProperties": False
        }

    def _find_bounding_box(
        self,
        text_value: str,
        page_boxes: Dict[int, List[Dict]]
    ) -> Optional[BoundingBox]:
        if not text_value or not isinstance(text_value, str):
            return None

        clean_value = text_value.strip().lower()

        for page_num, boxes in page_boxes.items():
            for box in boxes:
                box_text = box.get('text', '').strip().lower()
                if clean_value in box_text or box_text in clean_value:
                    return BoundingBox(
                        x=box['x'],
                        y=box['y'],
                        width=box['width'],
                        height=box['height'],
                        page=page_num
                    )

        return None

    def estimate_cost(self, input_tokens: int, output_tokens: int, cost_config: Dict) -> float:
        model_costs = cost_config.get(self.model, {})
        input_cost = (input_tokens / 1000) * model_costs.get("input_per_1k_tokens", 0)
        output_cost = (output_tokens / 1000) * model_costs.get("output_per_1k_tokens", 0)
        return input_cost + output_cost
