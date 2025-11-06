import json
import logging
import os
from datetime import datetime
from typing import Dict, List
from ..models.correction import Correction, CorrectionType

logger = logging.getLogger(__name__)


class CorrectionStore:

    def __init__(self, data_dir: str = "./data"):
        self.data_dir = data_dir
        self.jsonl_path = os.path.join(data_dir, "corrections.jsonl")
        os.makedirs(data_dir, exist_ok=True)
        logger.info(f"Correction store initialized at {self.jsonl_path}")

    def save_correction(self, correction: Correction) -> bool:
        try:
            with open(self.jsonl_path, 'a') as f:
                correction_dict = correction.model_dump()
                correction_dict['created_at'] = correction.created_at.isoformat()
                f.write(json.dumps(correction_dict) + '\n')

            logger.info(f"Saved correction {correction.id}")
            return True

        except Exception as e:
            logger.error(f"Error saving correction: {e}")
            return False

    def get_all_corrections(self) -> List[Correction]:
        corrections = []

        if not os.path.exists(self.jsonl_path):
            return corrections

        try:
            with open(self.jsonl_path, 'r') as f:
                for line in f:
                    if line.strip():
                        correction_dict = json.loads(line)
                        correction_dict['created_at'] = datetime.fromisoformat(
                            correction_dict['created_at']
                        )
                        corrections.append(Correction(**correction_dict))

            logger.info(f"Loaded {len(corrections)} corrections")
            return corrections

        except Exception as e:
            logger.error(f"Error loading corrections: {e}")
            return []

    def get_corrections_by_document(self, document_id: str) -> List[Correction]:
        all_corrections = self.get_all_corrections()
        return [c for c in all_corrections if c.document_id == document_id]

    def get_corrections_by_type(self, correction_type: CorrectionType) -> List[Correction]:
        all_corrections = self.get_all_corrections()
        return [c for c in all_corrections if c.correction_type == correction_type]

    def get_corrections_as_dicts(self) -> List[Dict]:
        corrections = self.get_all_corrections()
        return [c.model_dump() for c in corrections]

    def count_corrections(self) -> int:
        return len(self.get_all_corrections())

    def clear_all_corrections(self) -> bool:
        try:
            if os.path.exists(self.jsonl_path):
                os.remove(self.jsonl_path)
            logger.info("Cleared all corrections")
            return True
        except Exception as e:
            logger.error(f"Error clearing corrections: {e}")
            return False
