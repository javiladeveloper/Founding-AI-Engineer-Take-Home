import os
import tempfile
from typing import Dict, List, Optional, Tuple
import pytesseract
from pdf2image import convert_from_path
from PIL import Image, ImageEnhance, ImageFilter
import logging
import numpy as np

logger = logging.getLogger(__name__)


class OCRService:

    def __init__(self, tesseract_cmd: Optional[str] = None, poppler_path: Optional[str] = None):
        if tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

        self.poppler_path = poppler_path

        try:
            pytesseract.get_tesseract_version()
            logger.info("Tesseract OCR initialized successfully")
        except Exception as e:
            logger.warning(f"Tesseract OCR initialization failed: {e}")
            logger.warning("OCR will not work until Tesseract is installed")

    def preprocess_image(self, image: Image.Image, aggressive: bool = False) -> Image.Image:
        image = image.convert('L')

        if aggressive:
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(2.0)
            image = image.filter(ImageFilter.SHARPEN)
            image = image.filter(ImageFilter.MedianFilter(size=3))
        else:
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(1.3)
            image = image.filter(ImageFilter.UnsharpMask(radius=1, percent=100))

        return image

    def extract_text_from_pdf(self, pdf_path: str) -> Tuple[str, int, Dict[int, str]]:
        try:
            images = convert_from_path(pdf_path, dpi=300, poppler_path=self.poppler_path)
            num_pages = len(images)

            page_texts: Dict[int, str] = {}
            all_text_parts: List[str] = []

            for page_num, image in enumerate(images, start=1):
                processed_image = self.preprocess_image(image)

                custom_config = r'--oem 3 --psm 3'
                text = pytesseract.image_to_string(processed_image, lang='eng', config=custom_config)
                page_texts[page_num] = text
                all_text_parts.append(f"\n--- Page {page_num} ---\n{text}")

            full_text = "\n".join(all_text_parts)

            logger.info(f"Successfully extracted text from {num_pages} pages")
            return full_text, num_pages, page_texts

        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            raise

    def extract_text_from_image(self, image_path: str) -> str:
        try:
            image = Image.open(image_path)
            text = pytesseract.image_to_string(image, lang='eng')
            logger.info(f"Successfully extracted text from image")
            return text
        except Exception as e:
            logger.error(f"Error extracting text from image: {e}")
            raise

    def extract_with_bounding_boxes(self, image_path: str, psm_mode: int = 3) -> List[Dict]:
        try:
            image = Image.open(image_path)

            config = f'--oem 3 --psm {psm_mode}'
            data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT, config=config)

            results = []
            n_boxes = len(data['text'])

            for i in range(n_boxes):
                if int(data['conf'][i]) > 0:
                    results.append({
                        'text': data['text'][i],
                        'confidence': float(data['conf'][i]) / 100.0,
                        'x': data['left'][i],
                        'y': data['top'][i],
                        'width': data['width'][i],
                        'height': data['height'][i],
                        'page': data['page_num'][i]
                    })

            return results

        except Exception as e:
            logger.error(f"Error extracting bounding boxes: {e}")
            return []

    def _merge_ocr_results(self, boxes1: List[Dict], boxes2: List[Dict]) -> List[Dict]:
        def is_alphanumeric_long(text: str) -> bool:
            has_letter = any(c.isalpha() for c in text)
            has_digit = any(c.isdigit() for c in text)
            return has_letter and has_digit and len(text) >= 20

        merged = {}

        for box in boxes1:
            key = (box['x'] // 30, box['y'] // 30)
            merged[key] = box

        for box in boxes2:
            key = (box['x'] // 30, box['y'] // 30)
            if key in merged:
                existing = merged[key]

                new_is_alphanum = is_alphanumeric_long(box['text'])
                existing_is_alphanum = is_alphanumeric_long(existing['text'])

                if new_is_alphanum and not existing_is_alphanum:
                    merged[key] = box
                    logger.debug(f"Preferring alphanumeric: '{box['text']}' over '{existing['text']}'")
                elif new_is_alphanum and existing_is_alphanum:
                    if len(box['text']) > len(existing['text']):
                        merged[key] = box
                        logger.debug(f"Preferring longer alphanumeric: '{box['text']}'")
                elif not new_is_alphanum and not existing_is_alphanum:
                    if len(box['text']) > len(existing['text']) + 2:
                        merged[key] = box
                    elif abs(len(box['text']) - len(existing['text'])) <= 2:
                        if box['confidence'] > existing['confidence']:
                            merged[key] = box
            else:
                merged[key] = box

        result = list(merged.values())
        logger.info(f"Merged OCR results: {len(boxes1)} + {len(boxes2)} -> {len(result)} unique boxes")
        return result

    def extract_pdf_with_boxes(self, pdf_path: str) -> Tuple[str, int, Dict[int, List[Dict]]]:
        try:
            images = convert_from_path(pdf_path, dpi=300, poppler_path=self.poppler_path)
            num_pages = len(images)

            page_boxes: Dict[int, List[Dict]] = {}
            all_text_parts: List[str] = []

            with tempfile.TemporaryDirectory() as temp_dir:
                for page_num, image in enumerate(images, start=1):
                    temp_image_original = os.path.join(temp_dir, f"page_{page_num}_original.png")
                    temp_image_processed = os.path.join(temp_dir, f"page_{page_num}_processed.png")

                    image.save(temp_image_original)
                    processed_image = self.preprocess_image(image, aggressive=True)
                    processed_image.save(temp_image_processed)

                    boxes_original_psm3 = self.extract_with_bounding_boxes(temp_image_original, psm_mode=3)
                    boxes_original_psm11 = self.extract_with_bounding_boxes(temp_image_original, psm_mode=11)

                    boxes_processed_psm11 = self.extract_with_bounding_boxes(temp_image_processed, psm_mode=11)

                    boxes_temp = self._merge_ocr_results(boxes_original_psm3, boxes_original_psm11)
                    boxes = self._merge_ocr_results(boxes_temp, boxes_processed_psm11)
                    page_boxes[page_num] = boxes

                    page_text = " ".join([box['text'] for box in boxes if box['text'].strip()])
                    all_text_parts.append(f"\n--- Page {page_num} ---\n{page_text}")

            full_text = "\n".join(all_text_parts)

            logger.info(f"Successfully extracted text with bounding boxes from {num_pages} pages")
            return full_text, num_pages, page_boxes

        except Exception as e:
            logger.error(f"Error extracting PDF with boxes: {e}")
            raise

    def process_document(self, file_path: str) -> Dict:
        file_ext = os.path.splitext(file_path)[1].lower()

        try:
            if file_ext == '.pdf':
                full_text, num_pages, page_boxes = self.extract_pdf_with_boxes(file_path)
                return {
                    'text': full_text,
                    'num_pages': num_pages,
                    'page_boxes': page_boxes,
                    'success': True
                }
            elif file_ext in ['.png', '.jpg', '.jpeg', '.tiff', '.bmp']:
                boxes = self.extract_with_bounding_boxes(file_path)
                text = " ".join([box['text'] for box in boxes if box['text'].strip()])
                return {
                    'text': text,
                    'num_pages': 1,
                    'page_boxes': {1: boxes},
                    'success': True
                }
            else:
                raise ValueError(f"Unsupported file format: {file_ext}")

        except Exception as e:
            logger.error(f"Error processing document: {e}")
            return {
                'text': '',
                'num_pages': 0,
                'page_boxes': {},
                'success': False,
                'error': str(e)
            }
