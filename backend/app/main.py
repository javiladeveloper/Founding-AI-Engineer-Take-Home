import os
import time
import uuid
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from .models.document import Document, DocumentStatus, DocumentUploadResponse, DocumentListResponse
from .models.correction import CorrectionRequest, CorrectionResponse, Correction, CorrectionType
from .models.metrics import MetricsResponse
from .services.ocr_service import OCRService
from .services.classification_service import ClassificationService
from .services.extraction_service import ExtractionService
from .services.validation_service import ValidationService
from .services.learning_service import LearningService
from .services.metrics_service import MetricsService
from .stores.document_store import DocumentStore
from .stores.correction_store import CorrectionStore
from .stores.schema_store import SchemaStore

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-2024-08-06")
TESSERACT_CMD = os.getenv("TESSERACT_CMD")
POPPLER_PATH = os.getenv("POPPLER_PATH")
UPLOADS_DIR = os.getenv("UPLOADS_DIR", "./uploads")
DATA_DIR = os.getenv("DATA_DIR", "./data")

os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

ocr_service = None
classification_service = None
extraction_service = None
validation_service = None
learning_service = None
metrics_service = None
document_store = None
correction_store = None
schema_store = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global ocr_service, classification_service, extraction_service
    global validation_service, learning_service, metrics_service
    global document_store, correction_store, schema_store

    logger.info("Initializing services...")

    ocr_service = OCRService(tesseract_cmd=TESSERACT_CMD, poppler_path=POPPLER_PATH)
    classification_service = ClassificationService(api_key=OPENAI_API_KEY, model=OPENAI_MODEL)
    extraction_service = ExtractionService(api_key=OPENAI_API_KEY, model=OPENAI_MODEL)
    validation_service = ValidationService()
    learning_service = LearningService(data_dir=DATA_DIR)
    metrics_service = MetricsService()

    document_store = DocumentStore(db_path=f"{DATA_DIR}/app.db")
    await document_store.initialize()

    correction_store = CorrectionStore(data_dir=DATA_DIR)
    schema_store = SchemaStore()

    corrections = correction_store.get_corrections_as_dicts()
    validation_service.add_rules_from_corrections(corrections)

    logger.info("All services initialized successfully")

    yield

    logger.info("Shutting down services...")


app = FastAPI(
    title="Document Tagging & Extraction API",
    description="AI-powered document classification and data extraction for loan origination",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.post("/api/documents/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None
):
    try:
        if not file.filename.lower().endswith(('.pdf', '.png', '.jpg', '.jpeg', '.tiff')):
            raise HTTPException(400, "Invalid file type. Only PDF and images are supported.")

        doc_id = f"doc_{uuid.uuid4().hex[:12]}"

        file_path = os.path.join(UPLOADS_DIR, f"{doc_id}_{file.filename}")
        with open(file_path, 'wb') as f:
            content = await file.read()
            f.write(content)

        document = Document(
            id=doc_id,
            filename=file.filename,
            file_path=file_path,
            uploaded_at=datetime.now(),
            status=DocumentStatus.UPLOADED
        )

        await document_store.save_document(document)

        if background_tasks:
            background_tasks.add_task(process_document, doc_id)
        else:
            await process_document(doc_id)

        return DocumentUploadResponse(
            document_id=doc_id,
            status="uploaded",
            message="Document uploaded successfully and is being processed"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading document: {e}")
        raise HTTPException(500, f"Upload failed: {str(e)}")


async def process_document(document_id: str):
    try:
        start_time = time.time()

        await document_store.update_status(document_id, DocumentStatus.PROCESSING)

        document = await document_store.get_document(document_id)
        if not document:
            logger.error(f"Document {document_id} not found")
            return

        logger.info(f"Running OCR on document {document_id}")
        ocr_result = ocr_service.process_document(document.file_path)

        if not ocr_result['success']:
            document.status = DocumentStatus.ERROR
            await document_store.save_document(document)
            return

        document.ocr_text = ocr_result['text']
        document.total_pages = ocr_result['num_pages']
        page_boxes = ocr_result.get('page_boxes', {})

        learning_config = schema_store.get_learning_config()
        few_shot_count = learning_config.get("few_shot_retrieval_count", 3)
        similarity_threshold = learning_config.get("similarity_threshold", 0.7)

        classification_examples = learning_service.get_similar_classifications(
            document.ocr_text,
            n_results=few_shot_count,
            min_similarity=similarity_threshold
        )

        logger.info(f"Classifying document {document_id}")
        document_types = schema_store.get_document_types()

        classification_result = classification_service.classify_document(
            document.ocr_text,
            document_types,
            few_shot_examples=classification_examples,
            threshold=0.7
        )

        type_threshold = schema_store.get_classification_threshold(
            classification_result.predicted_type
        )
        classification_result.needs_review = classification_result.confidence < type_threshold

        document.classification = classification_result

        if classification_examples:
            document.used_few_shot_examples.extend([
                f"classification:{ex['type']}" for ex in classification_examples
            ])

        extraction_examples = learning_service.get_similar_extractions(
            document.ocr_text,
            classification_result.predicted_type,
            n_results=few_shot_count,
            min_similarity=similarity_threshold
        )

        logger.info(f"Extracting fields from document {document_id}")
        schema = schema_store.get_schema_for_type(classification_result.predicted_type)

        if schema:
            extraction_result = extraction_service.extract_fields(
                document.ocr_text,
                classification_result.predicted_type,
                schema,
                page_boxes=page_boxes,
                few_shot_examples=extraction_examples,
                threshold=schema_store.get_extraction_threshold(classification_result.predicted_type)
            )

            logger.info(f"Validating extracted fields for document {document_id}")
            extraction_result.fields = validation_service.validate_fields(
                extraction_result.fields,
                schema
            )

            failed_validations = [f for f in extraction_result.fields if not f.validation_passed]
            if failed_validations:
                extraction_result.needs_review = True

            document.extraction = extraction_result

            if extraction_examples:
                document.used_few_shot_examples.extend([
                    f"extraction:{ex['type']}" for ex in extraction_examples
                ])

        if classification_result.needs_review or (document.extraction and document.extraction.needs_review):
            document.status = DocumentStatus.NEEDS_REVIEW
        else:
            document.status = DocumentStatus.COMPLETED

        processing_time = (time.time() - start_time) * 1000
        document.processing_time_ms = processing_time

        cost_config = schema_store.get_cost_config()
        estimated_cost = 0.01
        document.estimated_cost = estimated_cost

        await document_store.save_document(document)

        logger.info(f"Document {document_id} processed successfully in {processing_time:.2f}ms")

    except Exception as e:
        logger.error(f"Error processing document {document_id}: {e}")
        document = await document_store.get_document(document_id)
        if document:
            document.status = DocumentStatus.ERROR
            await document_store.save_document(document)


@app.get("/api/documents/{document_id}", response_model=Document)
async def get_document(document_id: str):
    document = await document_store.get_document(document_id)

    if not document:
        raise HTTPException(404, "Document not found")

    return document


@app.get("/api/documents", response_model=DocumentListResponse)
async def list_documents(
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None
):
    offset = (page - 1) * page_size

    status_filter = DocumentStatus(status) if status else None

    documents = await document_store.get_all_documents(
        limit=page_size,
        offset=offset,
        status=status_filter
    )

    total = await document_store.count_documents(status=status_filter)

    return DocumentListResponse(
        documents=documents,
        total=total,
        page=page,
        page_size=page_size
    )


@app.post("/api/documents/{document_id}/correct", response_model=CorrectionResponse)
async def submit_correction(
    document_id: str,
    correction_request: CorrectionRequest
):
    try:
        document = await document_store.get_document(document_id)
        if not document:
            raise HTTPException(404, "Document not found")

        correction_type = CorrectionType.BOTH
        if correction_request.document_type and not correction_request.fields:
            correction_type = CorrectionType.CLASSIFICATION
        elif correction_request.fields and not correction_request.document_type:
            correction_type = CorrectionType.EXTRACTION

        correction_id = f"corr_{uuid.uuid4().hex[:12]}"
        correction = Correction(
            id=correction_id,
            document_id=document_id,
            correction_type=correction_type,
            created_at=datetime.now(),
            original_type=document.classification.predicted_type if document.classification else None,
            corrected_type=correction_request.document_type,
            original_fields={field.name: field.value for field in document.extraction.fields} if document.extraction else None,
            corrected_fields=correction_request.fields,
            notes=correction_request.notes
        )

        correction_store.save_correction(correction)

        if correction_request.document_type:
            document.corrected_type = correction_request.document_type

        if correction_request.fields:
            document.corrected_fields = correction_request.fields

        document.corrected_at = datetime.now()
        document.status = DocumentStatus.REVIEWED

        await document_store.save_document(document)

        if correction_type in [CorrectionType.CLASSIFICATION, CorrectionType.BOTH]:
            learning_service.add_classification_correction(
                document_id=document_id,
                ocr_text=document.ocr_text,
                original_type=correction.original_type,
                corrected_type=correction.corrected_type
            )

        if correction_type in [CorrectionType.EXTRACTION, CorrectionType.BOTH]:
            complete_fields = {}
            if correction.original_fields:
                complete_fields.update(correction.original_fields)
            if correction.corrected_fields:
                complete_fields.update(correction.corrected_fields)

            logger.info(f"Saving correction to learning loop: {len(complete_fields)} total fields")
            logger.info(f"  Original fields: {list(correction.original_fields.keys()) if correction.original_fields else []}")
            logger.info(f"  Corrected fields: {list(correction.corrected_fields.keys()) if correction.corrected_fields else []}")

            learning_service.add_extraction_correction(
                document_id=document_id,
                document_type=correction.corrected_type or correction.original_type,
                ocr_text=document.ocr_text,
                original_fields=correction.original_fields or {},
                corrected_fields=complete_fields
            )

        corrections = correction_store.get_corrections_as_dicts()
        validation_service.add_rules_from_corrections(corrections)

        logger.info(f"Correction {correction_id} applied to document {document_id}")

        return CorrectionResponse(
            correction_id=correction_id,
            message="Correction applied successfully",
            metrics_updated=True
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error applying correction: {e}")
        raise HTTPException(500, f"Correction failed: {str(e)}")


@app.get("/api/metrics", response_model=MetricsResponse)
async def get_metrics():
    try:
        documents = await document_store.get_documents_as_dicts()
        corrections = correction_store.get_corrections_as_dicts()
        learning_stats = learning_service.get_correction_stats()

        metrics = metrics_service.compute_metrics(
            documents,
            corrections,
            learning_stats
        )

        return MetricsResponse(metrics=metrics)

    except Exception as e:
        import traceback
        logger.error(f"Error computing metrics: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(500, f"Failed to compute metrics: {str(e)}")


class ThresholdUpdate(BaseModel):
    type_key: str
    threshold_type: str
    value: float


@app.get("/api/config/thresholds")
async def get_thresholds():
    return schema_store.get_all_thresholds()


@app.put("/api/config/thresholds")
async def update_threshold(update: ThresholdUpdate):
    success = schema_store.update_threshold(
        update.type_key,
        update.threshold_type,
        update.value
    )

    if success:
        schema_store.reload_config()
        return {"message": "Threshold updated successfully"}
    else:
        raise HTTPException(400, "Failed to update threshold")


@app.get("/api/config/document-types")
async def get_document_types():
    return schema_store.get_document_types()


@app.get("/api/files/{document_id}")
async def get_file(document_id: str):
    document = await document_store.get_document(document_id)

    if not document:
        raise HTTPException(404, "Document not found")

    if not os.path.exists(document.file_path):
        raise HTTPException(404, "File not found")

    return FileResponse(
        document.file_path,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline"}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
