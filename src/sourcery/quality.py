import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import pymupdf as fitz


@dataclass(frozen=True)
class QualityProfile:
    version: str = "quality-v1"
    full_page_image_ratio: float = 0.80
    min_native_characters: int = 40
    inspection_dpi: int = 150
    ink_grayscale_threshold: int = 245
    blank_ink_ratio: float = 0.001

    @property
    def profile_hash(self) -> str:
        payload = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode()).hexdigest()[:16]


@dataclass(frozen=True)
class QualityDecision:
    status: str
    reason: str
    signals: dict
    warnings: tuple[str, ...] = ()


class PageQualityClassifier:
    def __init__(self, profile: QualityProfile | None = None):
        self.profile = profile or QualityProfile()

    def classify(self, pdf_path: Path, page_number: int, native_text: str) -> QualityDecision:
        with fitz.open(pdf_path) as document:
            if page_number < 1 or page_number > document.page_count:
                raise IndexError(f"Page {page_number} is outside 1..{document.page_count}")
            page = document.load_page(page_number - 1)
            page_area = page.rect.width * page.rect.height
            images = page.get_image_info()
            image_coverages = [
                fitz.Rect(image["bbox"]).get_area() / page_area
                for image in images
                if page_area > 0
            ]
            largest_image_coverage = max(image_coverages, default=0.0)
            alphanumeric_characters = sum(character.isalnum() for character in native_text)
            native_word_count = len(re.findall(r"\w+", native_text))
            base_signals = {
                "profile": self.profile.version,
                "profile_hash": self.profile.profile_hash,
                "page_width": round(page.rect.width, 3),
                "page_height": round(page.rect.height, 3),
                "native_alphanumeric_characters": alphanumeric_characters,
                "native_word_count": native_word_count,
                "image_count": len(images),
                "largest_image_coverage": round(largest_image_coverage, 6),
            }
            if largest_image_coverage >= self.profile.full_page_image_ratio:
                return QualityDecision(
                    "ocr_pending", "suspect_embedded_text", base_signals,
                    ("suspect_embedded_text",),
                )
            if alphanumeric_characters >= self.profile.min_native_characters:
                return QualityDecision("native_searchable", "native_text_sufficient", base_signals)
            pixmap = page.get_pixmap(
                dpi=self.profile.inspection_dpi,
                colorspace=fitz.csGRAY,
                alpha=False,
            )
            samples = memoryview(pixmap.samples)
            ink_pixels = sum(value < self.profile.ink_grayscale_threshold for value in samples)
            ink_ratio = ink_pixels / len(samples) if samples else 0.0
            signals = {**base_signals, "ink_ratio": round(ink_ratio, 8)}
            if ink_ratio < self.profile.blank_ink_ratio:
                return QualityDecision("blank", "insufficient_visible_content", signals)
            return QualityDecision("ocr_pending", "visible_content_needs_ocr", signals)
