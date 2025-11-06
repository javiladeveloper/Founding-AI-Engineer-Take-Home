import json
import logging
import os
import aiosqlite
from datetime import datetime
from typing import Dict, List, Optional
from ..models.document import Document, DocumentStatus

logger = logging.getLogger(__name__)


class DocumentStore:

    def __init__(self, db_path: str = "./data/app.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        logger.info(f"Document store initialized at {db_path}")

    async def initialize(self):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    uploaded_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    ocr_text TEXT,
                    total_pages INTEGER DEFAULT 1,
                    classification TEXT,
                    extraction TEXT,
                    corrected_type TEXT,
                    corrected_fields TEXT,
                    corrected_at TEXT,
                    processing_time_ms REAL,
                    estimated_cost REAL,
                    used_few_shot_examples TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await db.commit()

        logger.info("Document store schema initialized")

    async def save_document(self, document: Document) -> bool:
        try:
            async with aiosqlite.connect(self.db_path) as db:
                doc_dict = document.model_dump()

                await db.execute("""
                    INSERT OR REPLACE INTO documents (
                        id, filename, file_path, uploaded_at, status,
                        ocr_text, total_pages, classification, extraction,
                        corrected_type, corrected_fields, corrected_at,
                        processing_time_ms, estimated_cost, used_few_shot_examples,
                        updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    document.id,
                    document.filename,
                    document.file_path,
                    document.uploaded_at.isoformat(),
                    document.status.value,
                    document.ocr_text,
                    document.total_pages,
                    json.dumps(doc_dict.get('classification')) if document.classification else None,
                    json.dumps(doc_dict.get('extraction')) if document.extraction else None,
                    document.corrected_type,
                    json.dumps(document.corrected_fields) if document.corrected_fields else None,
                    document.corrected_at.isoformat() if document.corrected_at else None,
                    document.processing_time_ms,
                    document.estimated_cost,
                    json.dumps(document.used_few_shot_examples),
                    datetime.now().isoformat()
                ))
                await db.commit()

            logger.info(f"Saved document {document.id}")
            return True

        except Exception as e:
            logger.error(f"Error saving document: {e}")
            return False

    async def get_document(self, document_id: str) -> Optional[Document]:
        try:
            async with aiosqlite.connect(self.db_path) as db:
                db.row_factory = aiosqlite.Row
                async with db.execute(
                    "SELECT * FROM documents WHERE id = ?",
                    (document_id,)
                ) as cursor:
                    row = await cursor.fetchone()

                    if row:
                        return self._row_to_document(row)
                    return None

        except Exception as e:
            logger.error(f"Error getting document: {e}")
            return None

    async def get_all_documents(
        self,
        limit: int = 100,
        offset: int = 0,
        status: Optional[DocumentStatus] = None
    ) -> List[Document]:
        try:
            async with aiosqlite.connect(self.db_path) as db:
                db.row_factory = aiosqlite.Row

                query = "SELECT * FROM documents"
                params = []

                if status:
                    query += " WHERE status = ?"
                    params.append(status.value)

                query += " ORDER BY uploaded_at DESC LIMIT ? OFFSET ?"
                params.extend([limit, offset])

                async with db.execute(query, params) as cursor:
                    rows = await cursor.fetchall()
                    return [self._row_to_document(row) for row in rows]

        except Exception as e:
            logger.error(f"Error getting documents: {e}")
            return []

    async def update_status(self, document_id: str, status: DocumentStatus) -> bool:
        try:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute(
                    "UPDATE documents SET status = ?, updated_at = ? WHERE id = ?",
                    (status.value, datetime.now().isoformat(), document_id)
                )
                await db.commit()
            return True
        except Exception as e:
            logger.error(f"Error updating status: {e}")
            return False

    async def delete_document(self, document_id: str) -> bool:
        try:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute("DELETE FROM documents WHERE id = ?", (document_id,))
                await db.commit()
            logger.info(f"Deleted document {document_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting document: {e}")
            return False

    async def count_documents(self, status: Optional[DocumentStatus] = None) -> int:
        try:
            async with aiosqlite.connect(self.db_path) as db:
                if status:
                    query = "SELECT COUNT(*) FROM documents WHERE status = ?"
                    params = (status.value,)
                else:
                    query = "SELECT COUNT(*) FROM documents"
                    params = ()

                async with db.execute(query, params) as cursor:
                    row = await cursor.fetchone()
                    return row[0] if row else 0

        except Exception as e:
            logger.error(f"Error counting documents: {e}")
            return 0

    def _row_to_document(self, row: aiosqlite.Row) -> Document:
        return Document(
            id=row['id'],
            filename=row['filename'],
            file_path=row['file_path'],
            uploaded_at=datetime.fromisoformat(row['uploaded_at']),
            status=DocumentStatus(row['status']),
            ocr_text=row['ocr_text'],
            total_pages=row['total_pages'] or 1,
            classification=json.loads(row['classification']) if row['classification'] else None,
            extraction=json.loads(row['extraction']) if row['extraction'] else None,
            corrected_type=row['corrected_type'],
            corrected_fields=json.loads(row['corrected_fields']) if row['corrected_fields'] else None,
            corrected_at=datetime.fromisoformat(row['corrected_at']) if row['corrected_at'] else None,
            processing_time_ms=row['processing_time_ms'],
            estimated_cost=row['estimated_cost'],
            used_few_shot_examples=json.loads(row['used_few_shot_examples']) if row['used_few_shot_examples'] else []
        )

    async def get_documents_as_dicts(self) -> List[Dict]:
        documents = await self.get_all_documents(limit=10000)
        return [doc.model_dump() for doc in documents]
