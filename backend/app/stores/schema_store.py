import json
import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class SchemaStore:

    def __init__(self, config_path: str = "./app/config.json"):
        self.config_path = config_path
        self.config = self._load_config()
        logger.info("Schema store initialized")

    def _load_config(self) -> Dict:
        try:
            with open(self.config_path, 'r') as f:
                config = json.load(f)
            logger.info(f"Loaded configuration from {self.config_path}")
            return config
        except Exception as e:
            logger.error(f"Error loading configuration: {e}")
            return {"document_types": {}, "learning": {}, "costs": {}}

    def reload_config(self):
        self.config = self._load_config()

    def get_document_types(self) -> Dict[str, Dict]:
        return self.config.get("document_types", {})

    def get_document_type(self, type_key: str) -> Optional[Dict]:
        return self.config.get("document_types", {}).get(type_key)

    def get_schema_for_type(self, type_key: str) -> Optional[Dict]:
        doc_type = self.get_document_type(type_key)
        return doc_type.get("schema") if doc_type else None

    def get_classification_threshold(self, type_key: str) -> float:
        doc_type = self.get_document_type(type_key)
        if doc_type:
            return doc_type.get("classification_threshold", 0.7)
        return 0.7

    def get_extraction_threshold(self, type_key: str) -> float:
        doc_type = self.get_document_type(type_key)
        if doc_type:
            return doc_type.get("extraction_threshold", 0.6)
        return 0.6

    def get_learning_config(self) -> Dict:
        return self.config.get("learning", {
            "few_shot_retrieval_count": 3,
            "min_corrections_for_rule": 3,
            "similarity_threshold": 0.7
        })

    def get_cost_config(self) -> Dict:
        return self.config.get("costs", {})

    def update_threshold(self, type_key: str, threshold_type: str, value: float) -> bool:
        try:
            if type_key not in self.config["document_types"]:
                return False

            threshold_key = f"{threshold_type}_threshold"
            self.config["document_types"][type_key][threshold_key] = value

            with open(self.config_path, 'w') as f:
                json.dump(self.config, f, indent=2)

            logger.info(f"Updated {threshold_key} for {type_key} to {value}")
            return True

        except Exception as e:
            logger.error(f"Error updating threshold: {e}")
            return False

    def get_all_thresholds(self) -> Dict[str, Dict[str, float]]:
        thresholds = {}

        for type_key, type_config in self.get_document_types().items():
            thresholds[type_key] = {
                "classification": type_config.get("classification_threshold", 0.7),
                "extraction": type_config.get("extraction_threshold", 0.6)
            }

        return thresholds
