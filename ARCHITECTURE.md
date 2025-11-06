# Architecture Documentation

## System Overview

This MVP implements an AI-powered document classification and data extraction system with human-in-the-loop corrections and automated learning.

## Architecture Diagram

```
┌──────────────────────────────────────────────────────────┐
│                    Frontend (React)                      │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐ │
│  │Upload Panel │  │Document View │  │   Dashboard    │ │
│  │             │  │- PDF Viewer  │  │  - Metrics     │ │
│  │             │  │- Field Editor│  │  - Charts      │ │
│  └─────────────┘  └──────────────┘  └────────────────┘ │
└────────────────────────┬─────────────────────────────────┘
                         │ REST API
                         │
┌────────────────────────▼─────────────────────────────────┐
│                 FastAPI Backend                          │
│                                                           │
│  ┌──────────────────────────────────────────────────┐   │
│  │              Pipeline Orchestrator                │   │
│  │  OCR → Classification → Extraction → Validation  │   │
│  └──────────────────────────────────────────────────┘   │
│                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ OCR Service  │  │Classification│  │ Extraction   │  │
│  │ (Tesseract)  │  │Service (LLM) │  │Service (LLM) │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
│                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ Validation   │  │  Learning    │  │   Metrics    │  │
│  │   Service    │  │   Service    │  │   Service    │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
│                                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ Document     │  │ Correction   │  │   Schema     │  │
│  │   Store      │  │    Store     │  │    Store     │  │
│  │  (SQLite)    │  │   (JSONL)    │  │   (JSON)     │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└───────────────────────────────────────────────────────────┘
                         │
                         │
         ┌───────────────┼───────────────┐
         │               │               │
    ┌────▼────┐    ┌────▼────┐    ┌────▼────┐
    │ SQLite  │    │  JSONL  │    │ChromaDB │
    │Database │    │  Files  │    │(Vectors)│
    └─────────┘    └─────────┘    └─────────┘
```

## Data Flow

### 1. Document Upload Flow
```
User uploads PDF/Image
    ↓
Save file to disk
    ↓
Create document record (status: uploaded)
    ↓
Background processing starts
```

### 2. Processing Pipeline
```
OCR Service
    ↓ (extracts text + bounding boxes)
Learning Service (retrieve few-shot examples)
    ↓
Classification Service
    ↓ (predicts document type + confidence)
Check confidence threshold
    ↓
Learning Service (retrieve extraction examples)
    ↓
Extraction Service
    ↓ (extracts fields + confidence)
Validation Service
    ↓ (validates fields, applies rules)
Determine status (needs_review / completed)
    ↓
Save document with results
```

### 3. Human-in-the-Loop Flow
```
User views document
    ↓
System shows predictions + confidence
    ↓
User corrects type and/or fields
    ↓
Submit correction
    ↓
Update document record
    ↓
Feed correction to Learning Service
    ↓
ChromaDB stores for few-shot retrieval
    ↓
Update validation rules
    ↓
Recompute metrics
```

### 4. Learning Loop
```
Correction submitted
    ↓
Store in ChromaDB with embedding
    ↓
Next document with similar content
    ↓
Retrieve top-K similar corrections
    ↓
Include as few-shot examples in prompt
    ↓
Improved predictions
```

## Components

### Backend Services

#### OCR Service
- **Purpose**: Extract text from PDFs and images
- **Technology**: Tesseract OCR
- **Output**: Full text + per-page text + bounding boxes
- **Performance**: ~2-5 seconds per page

#### Classification Service
- **Purpose**: Classify document type
- **Technology**: OpenAI GPT-4o with structured outputs
- **Input**: OCR text + few-shot examples
- **Output**: Predicted type + confidence + reasoning
- **Features**:
  - Uses JSON schema for structured output
  - Includes all document types in scoring
  - Configurable threshold per type

#### Extraction Service
- **Purpose**: Extract structured fields
- **Technology**: OpenAI GPT-4o with structured outputs
- **Input**: OCR text + schema + few-shot examples
- **Output**: Field values + per-field confidence
- **Features**:
  - Dynamic JSON schema from config
  - Field-level confidence scoring
  - Bounding box matching

#### Validation Service
- **Purpose**: Validate extracted fields
- **Features**:
  - Type checking
  - Format validation (dates, patterns)
  - Regex pattern matching
  - Enum validation
  - Dynamic rule generation from corrections

#### Learning Service
- **Purpose**: Implement few-shot learning
- **Technology**: ChromaDB for vector similarity
- **Features**:
  - Store corrections with embeddings
  - Retrieve similar examples
  - Configurable similarity threshold
  - Separate collections for classification/extraction

#### Metrics Service
- **Purpose**: Compute system metrics
- **Metrics**:
  - Classification: accuracy, precision, recall, F1, confusion matrix
  - Extraction: exact match, token F1, per-field metrics
  - Operational: latency (p50/p95), cost, review rates
  - Learning: corrections count, quality improvement

### Stores

#### Document Store (SQLite)
- Persists document records
- Supports async operations
- Includes OCR, classification, extraction, corrections

#### Correction Store (JSONL)
- Append-only log of corrections
- Easy to inspect and replay
- Feeds learning loop

#### Schema Store (JSON)
- Document type definitions
- Field schemas with validation rules
- Confidence thresholds
- Cost configuration

### Frontend Components

#### Upload Panel
- Drag-and-drop file upload
- Real-time status updates
- Document list with filtering

#### Document Viewer
- PDF/image preview
- Document type selector
- Field editor with validation feedback
- Confidence indicators
- Save corrections button

#### Dashboard
- KPI cards (accuracy, latency, cost, review rate)
- Classification performance by type
- Extraction quality metrics
- Confidence distributions
- Learning loop impact
- Operational stats

## Confidence Scoring

### Classification Confidence
- LLM returns probability distribution over all types
- Confidence = probability of top prediction
- Threshold triggers human review

### Extraction Confidence
- LLM returns confidence per field (0-1)
- Reduced if validation fails
- Overall confidence = average across fields

## Configuration

### Thresholds
- Per-type classification threshold (default 0.75)
- Per-type extraction threshold (default 0.65)
- Adjustable via UI settings page

### Learning
- Few-shot retrieval count (default 3)
- Similarity threshold (default 0.7)
- Min corrections for rule generation (default 3)

### Costs
- Model token costs per 1K tokens
- OCR cost per page
- Estimated, can be replaced with actual API metrics

## Scalability Considerations

### Current MVP Limitations
- Single-threaded processing
- Local SQLite database
- No caching
- No rate limiting
- No authentication

### Phase 2 Enhancements
1. **Async Processing Queue**: Use Celery/RQ for background jobs
2. **Distributed Storage**: PostgreSQL + S3 for files
3. **Caching**: Redis for API responses and document data
4. **Rate Limiting**: Protect against API abuse
5. **Authentication**: Multi-user support with RBAC
6. **Monitoring**: Prometheus + Grafana for observability
7. **A/B Testing**: Compare different prompts/models
8. **Model Fine-tuning**: Train custom models on corrections

## Security

### Current Implementation
- API key in .env (not committed)
- Masked sensitive fields in logs
- CORS restrictions
- Input validation

### Production Requirements
- Encrypt PII at rest and in transit
- Audit logging for all corrections
- Role-based access control
- API rate limiting
- WAF for DDoS protection
- Regular security audits

## Testing Strategy

### Unit Tests (Not Implemented - MVP)
- Service-level logic
- Validation rules
- Metrics computation

### Integration Tests (Not Implemented - MVP)
- Full pipeline
- API endpoints
- Store operations

### Manual Testing
- Upload various document types
- Verify classification accuracy
- Check extraction quality
- Submit corrections
- Monitor metrics updates
- Test learning loop impact

## Trade-offs Made

1. **Tesseract vs Cloud OCR**
   - Chose Tesseract for cost/simplicity
   - Trade-off: Lower accuracy on complex documents
   - Cloud OCR would improve quality significantly

2. **SQLite vs PostgreSQL**
   - Chose SQLite for MVP simplicity
   - Trade-off: Not suitable for production scale
   - Easy to migrate later

3. **JSONL vs Database for Corrections**
   - Chose JSONL for transparency and simplicity
   - Trade-off: No indexing, slower queries
   - Good enough for MVP volume

4. **Synchronous vs Async Processing**
   - Chose background tasks but simplified
   - Trade-off: Limited concurrency
   - Would use proper queue in production

5. **Generic vs Specialized Prompts**
   - Chose generic prompts with few-shot learning
   - Trade-off: Could be more accurate with specialized prompts
   - More maintainable and adaptive

## Metrics Definition

### Classification Accuracy
- Correct predictions / Total predictions
- Only counted on reviewed documents

### Precision/Recall
- Per document type
- True positives / (True positives + False positives)
- True positives / (True positives + False negatives)

### Token F1
- Token-level similarity between predicted and actual text
- Used for string fields in extraction

### Latency
- End-to-end processing time
- P50 and P95 percentiles

### Cost
- Estimated based on token usage
- Input tokens + output tokens × model price

### Review Rate
- Documents needing review / Total documents
- Lower is better (higher automation)

## Future Improvements

1. **Active Learning**: Intelligently select which documents to review
2. **Model Ensemble**: Combine multiple models for better accuracy
3. **Custom Fine-tuning**: Train models on domain-specific data
4. **Streaming Processing**: Handle large documents incrementally
5. **Multi-modal Learning**: Use both text and visual features
6. **Confidence Calibration**: Automatically tune thresholds
7. **Explainability**: Show why predictions were made
8. **Batch Processing**: Process multiple documents efficiently
