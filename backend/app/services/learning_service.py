import json
import logging
from typing import Dict, List, Optional
import chromadb

logger = logging.getLogger(__name__)


class LearningService:

    def __init__(self, data_dir: str = "./data"):
        self.client = chromadb.PersistentClient(path=f"{data_dir}/chromadb")

        try:
            self.classification_collection = self.client.get_or_create_collection(
                name="classification_corrections",
                metadata={"description": "Corrected document classifications"}
            )
            self.extraction_collection = self.client.get_or_create_collection(
                name="extraction_corrections",
                metadata={"description": "Corrected field extractions"}
            )
        except Exception as e:
            logger.warning(f"Error initializing ChromaDB: {e}. Creating fresh collections.")
            try:
                self.client.delete_collection("classification_corrections")
            except:
                pass
            try:
                self.client.delete_collection("extraction_corrections")
            except:
                pass

            self.classification_collection = self.client.create_collection(
                name="classification_corrections"
            )
            self.extraction_collection = self.client.create_collection(
                name="extraction_corrections"
            )

        logger.info("Learning service initialized with ChromaDB")

    def add_classification_correction(
        self,
        document_id: str,
        ocr_text: str,
        original_type: str,
        corrected_type: str,
        reasoning: Optional[str] = None
    ):
        try:
            text_for_embedding = ocr_text[:1000]

            metadata = {
                "document_id": document_id,
                "original_type": original_type,
                "corrected_type": corrected_type,
                "reasoning": reasoning or ""
            }

            self.classification_collection.add(
                documents=[text_for_embedding],
                metadatas=[metadata],
                ids=[f"classification_{document_id}"]
            )

            logger.info(f"Added classification correction for document {document_id}")

        except Exception as e:
            logger.error(f"Error adding classification correction: {e}")

    def add_extraction_correction(
        self,
        document_id: str,
        document_type: str,
        ocr_text: str,
        original_fields: Dict,
        corrected_fields: Dict
    ):
        try:
            text_for_embedding = ocr_text[:1000]

            metadata = {
                "document_id": document_id,
                "document_type": document_type,
                "corrected_fields": json.dumps(corrected_fields)
            }

            self.extraction_collection.add(
                documents=[text_for_embedding],
                metadatas=[metadata],
                ids=[f"extraction_{document_id}"]
            )

            logger.info(f"Added extraction correction for document {document_id}")

        except Exception as e:
            logger.error(f"Error adding extraction correction: {e}")

    def get_similar_classifications(
        self,
        ocr_text: str,
        n_results: int = 3,
        min_similarity: float = 0.7
    ) -> List[Dict]:
        try:
            if self.classification_collection.count() == 0:
                return []

            text_for_query = ocr_text[:1000]

            results = self.classification_collection.query(
                query_texts=[text_for_query],
                n_results=min(n_results, self.classification_collection.count())
            )

            examples = []
            if results['documents'] and results['metadatas']:
                for doc, metadata, distance in zip(
                    results['documents'][0],
                    results['metadatas'][0],
                    results['distances'][0] if 'distances' in results else [0] * len(results['documents'][0])
                ):
                    similarity = 1.0 / (1.0 + distance)

                    if similarity >= min_similarity:
                        examples.append({
                            'text': doc,
                            'type': metadata['corrected_type'],
                            'reason': metadata.get('reasoning', ''),
                            'similarity': similarity
                        })

            logger.info(f"Retrieved {len(examples)} similar classification examples")
            return examples

        except Exception as e:
            logger.error(f"Error retrieving classification examples: {e}")
            return []

    def get_similar_extractions(
        self,
        ocr_text: str,
        document_type: str,
        n_results: int = 3,
        min_similarity: float = 0.3
    ) -> List[Dict]:
        try:
            if self.extraction_collection.count() == 0:
                return []

            text_for_query = ocr_text[:1000]

            query_count = min(n_results * 3, self.extraction_collection.count())

            results = self.extraction_collection.query(
                query_texts=[text_for_query],
                n_results=query_count,
                where={"document_type": document_type} if document_type else None
            )

            examples = []
            if results['documents'] and results['metadatas']:
                for doc, metadata, distance in zip(
                    results['documents'][0],
                    results['metadatas'][0],
                    results['distances'][0] if 'distances' in results else [0] * len(results['documents'][0])
                ):
                    similarity = 1.0 / (1.0 + distance)

                    if similarity >= min_similarity:
                        try:
                            corrected_fields = json.loads(metadata['corrected_fields'])
                            examples.append({
                                'text': doc,
                                'type': metadata['document_type'],
                                'fields': corrected_fields,
                                'similarity': similarity
                            })
                        except json.JSONDecodeError:
                            continue

                    if len(examples) >= n_results:
                        break

            if examples:
                logger.info(f"Retrieved {len(examples)} similar extraction examples (similarities: {[f'{e['similarity']:.2f}' for e in examples]})")
                for ex in examples:
                    logger.info(f"  Using example from {ex['type']} with fields: {list(ex['fields'].keys())}")
            else:
                logger.warning(f"No similar examples found (threshold: {min_similarity}, total corrections: {self.extraction_collection.count()})")
            return examples

        except Exception as e:
            logger.error(f"Error retrieving extraction examples: {e}")
            return []

    def get_correction_stats(self) -> Dict:
        try:
            classification_count = self.classification_collection.count()
            extraction_count = self.extraction_collection.count()

            return {
                "total_classification_corrections": classification_count,
                "total_extraction_corrections": extraction_count,
                "total_corrections": classification_count + extraction_count
            }
        except Exception as e:
            logger.error(f"Error getting correction stats: {e}")
            return {
                "total_classification_corrections": 0,
                "total_extraction_corrections": 0,
                "total_corrections": 0
            }

    def clear_all_corrections(self):
        try:
            self.client.delete_collection("classification_corrections")
            self.client.delete_collection("extraction_corrections")

            self.classification_collection = self.client.create_collection(
                name="classification_corrections"
            )
            self.extraction_collection = self.client.create_collection(
                name="extraction_corrections"
            )

            logger.info("Cleared all corrections from learning system")
        except Exception as e:
            logger.error(f"Error clearing corrections: {e}")
