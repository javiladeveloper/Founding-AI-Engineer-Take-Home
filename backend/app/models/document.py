from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DocumentStatus(str, Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    NEEDS_REVIEW = "needs_review"
    REVIEWED = "reviewed"
    COMPLETED = "completed"
    ERROR = "error"


class BoundingBox(BaseModel):
    x: float
    y: float
    width: float
    height: float
    page: int


class ClassificationResult(BaseModel):
    predicted_type: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    all_scores: Dict[str, float] = Field(default_factory=dict)
    reasoning: Optional[str] = None
    needs_review: bool = False


class ExtractedField(BaseModel):
    name: str
    value: Any
    confidence: float = Field(..., ge=0.0, le=1.0)
    page: Optional[int] = None
    bounding_box: Optional[BoundingBox] = None
    validation_passed: bool = True
    validation_message: Optional[str] = None


class ExtractionResult(BaseModel):
    fields: List[ExtractedField]
    overall_confidence: float = Field(..., ge=0.0, le=1.0)
    needs_review: bool = False


class Document(BaseModel):
    id: str
    filename: str
    file_path: str
    uploaded_at: datetime
    status: DocumentStatus

    # OCR results
    ocr_text: Optional[str] = None
    total_pages: int = 1

    # Classification
    classification: Optional[ClassificationResult] = None

    # Extraction
    extraction: Optional[ExtractionResult] = None

    # Corrections
    corrected_type: Optional[str] = None
    corrected_fields: Optional[Dict[str, Any]] = None
    corrected_at: Optional[datetime] = None

    # Metrics
    processing_time_ms: Optional[float] = None
    estimated_cost: Optional[float] = None

    # Learning
    used_few_shot_examples: List[str] = Field(default_factory=list)

    class Config:
        json_schema_extra = {
            "example": {
                "id": "doc_123abc",
                "filename": "bank_statement.pdf",
                "file_path": "uploads/doc_123abc.pdf",
                "uploaded_at": "2025-01-15T10:30:00Z",
                "status": "needs_review",
                "ocr_text": "Sample OCR text...",
                "total_pages": 3,
                "classification": {
                    "predicted_type": "bank_statement",
                    "confidence": 0.92,
                    "needs_review": False
                },
                "extraction": {
                    "fields": [
                        {
                            "name": "account_holder_name",
                            "value": "John Doe",
                            "confidence": 0.95,
                            "page": 1
                        }
                    ],
                    "overall_confidence": 0.88,
                    "needs_review": False
                }
            }
        }


class DocumentUploadResponse(BaseModel):
    document_id: str
    status: str
    message: str


class DocumentListResponse(BaseModel):
    documents: List[Document]
    total: int
    page: int
    page_size: int
