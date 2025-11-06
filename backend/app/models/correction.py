from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional
from pydantic import BaseModel


class CorrectionType(str, Enum):
    CLASSIFICATION = "classification"
    EXTRACTION = "extraction"
    BOTH = "both"


class Correction(BaseModel):
    id: str
    document_id: str
    correction_type: CorrectionType
    created_at: datetime

    # Classification correction
    original_type: Optional[str] = None
    corrected_type: Optional[str] = None

    # Extraction corrections
    original_fields: Optional[Dict[str, Any]] = None
    corrected_fields: Optional[Dict[str, Any]] = None

    # Metadata
    user_id: Optional[str] = "system"  # For future multi-user support
    notes: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "id": "corr_123abc",
                "document_id": "doc_123abc",
                "correction_type": "both",
                "created_at": "2025-01-15T10:35:00Z",
                "original_type": "w9",
                "corrected_type": "bank_statement",
                "original_fields": {
                    "account_holder_name": "Jon Doe"
                },
                "corrected_fields": {
                    "account_holder_name": "John Doe"
                }
            }
        }


class CorrectionRequest(BaseModel):
    document_type: Optional[str] = None
    fields: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None


class CorrectionResponse(BaseModel):
    correction_id: str
    message: str
    metrics_updated: bool
