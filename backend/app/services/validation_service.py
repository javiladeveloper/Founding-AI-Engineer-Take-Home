import re
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional
from ..models.document import ExtractedField

logger = logging.getLogger(__name__)


class ValidationService:

    def __init__(self):
        self.validation_rules: Dict[str, List[callable]] = {}
        logger.info("Validation service initialized")

    def validate_fields(
        self,
        fields: List[ExtractedField],
        schema: Dict[str, Dict]
    ) -> List[ExtractedField]:
        validated_fields = []

        for field in fields:
            field_spec = schema.get(field.name, {})

            is_valid, message = self._validate_field(
                field.value,
                field_spec,
                field.name
            )

            field.validation_passed = is_valid
            field.validation_message = message if not is_valid else None

            if not is_valid and field.confidence > 0.3:
                field.confidence = max(0.3, field.confidence * 0.5)

            validated_fields.append(field)

        return validated_fields

    def _validate_field(
        self,
        value: Any,
        field_spec: Dict,
        field_name: str
    ) -> tuple[bool, Optional[str]]:
        if field_spec.get("required", False) and value is None:
            return False, f"{field_name} is required but not found"

        if value is None:
            return True, None

        field_type = field_spec.get("type", "string")

        if not self._validate_type(value, field_type):
            return False, f"{field_name} has incorrect type, expected {field_type}"

        if "format" in field_spec:
            is_valid, msg = self._validate_format(value, field_spec["format"], field_name)
            if not is_valid:
                return False, msg

        if "pattern" in field_spec and isinstance(value, str):
            is_valid, msg = self._validate_pattern(value, field_spec["pattern"], field_name)
            if not is_valid:
                return False, msg

        if "enum" in field_spec:
            if value not in field_spec["enum"]:
                return False, f"{field_name} must be one of: {', '.join(field_spec['enum'])}"

        if field_name in self.validation_rules:
            for rule in self.validation_rules[field_name]:
                is_valid, msg = rule(value)
                if not is_valid:
                    return False, msg

        return True, None

    def _validate_type(self, value: Any, expected_type: str) -> bool:
        if expected_type == "string":
            return isinstance(value, str)
        elif expected_type == "number":
            return isinstance(value, (int, float))
        elif expected_type == "boolean":
            return isinstance(value, bool)
        elif expected_type == "array":
            return isinstance(value, list)
        else:
            return True

    def _validate_format(
        self,
        value: Any,
        format_spec: str,
        field_name: str
    ) -> tuple[bool, Optional[str]]:

        if format_spec == "YYYY-MM-DD":
            if not isinstance(value, str):
                return False, f"{field_name} must be a string for date format"

            try:
                datetime.strptime(value, "%Y-%m-%d")
                return True, None
            except ValueError:
                return False, f"{field_name} must be in YYYY-MM-DD format"

        return True, None

    def _validate_pattern(
        self,
        value: str,
        pattern: str,
        field_name: str
    ) -> tuple[bool, Optional[str]]:
        try:
            if not re.match(pattern, value):
                return False, f"{field_name} does not match required pattern: {pattern}"
            return True, None
        except re.error as e:
            logger.error(f"Invalid regex pattern '{pattern}': {e}")
            return True, None

    def add_validation_rule(self, field_name: str, rule: callable):
        if field_name not in self.validation_rules:
            self.validation_rules[field_name] = []
        self.validation_rules[field_name].append(rule)
        logger.info(f"Added validation rule for field: {field_name}")

    def add_rules_from_corrections(self, corrections: List[Dict]):
        field_corrections: Dict[str, List[Any]] = {}

        for correction in corrections:
            if "corrected_fields" not in correction:
                continue

            for field_name, corrected_value in correction["corrected_fields"].items():
                if field_name not in field_corrections:
                    field_corrections[field_name] = []
                field_corrections[field_name].append(corrected_value)

        for field_name, values in field_corrections.items():
            if len(values) >= 3:
                if field_name == "account_number_masked":
                    def validate_masked_account(val):
                        if isinstance(val, str) and re.match(r'^\*+\d{4}$', val):
                            return True, None
                        return False, "Account number must be masked (****1234)"

                    self.add_validation_rule(field_name, validate_masked_account)

                elif "date" in field_name.lower():
                    def validate_date_range(val):
                        if isinstance(val, str):
                            try:
                                date_val = datetime.strptime(val, "%Y-%m-%d")
                                if date_val.year < 1900 or date_val.year > 2100:
                                    return False, "Date year out of reasonable range"
                                return True, None
                            except ValueError:
                                return False, "Invalid date format"
                        return True, None

                    self.add_validation_rule(field_name, validate_date_range)

        logger.info(f"Added {len(self.validation_rules)} validation rules from corrections")
