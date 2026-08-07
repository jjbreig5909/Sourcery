import hashlib
import json
import subprocess
import tempfile
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

import pymupdf as fitz


TSV_HEADER = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
)


@dataclass(frozen=True)
class OcrProfile:
    version: str = "ocr-v1"
    language: str = "eng"
    render_dpi: int = 300
    timeout_seconds: int = 120
    min_confidence: float = 75.0
    min_words: int = 5
    min_alphanumeric_characters: int = 40
    normalizer_version: str = "text-v1"

    @property
    def profile_hash(self) -> str:
        payload = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode()).hexdigest()[:16]


class OcrEngineError(RuntimeError):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class ParsedTsv:
    text: str
    confidence: float | None
    word_count: int


@dataclass(frozen=True)
class OcrResult:
    text: str
    tsv: str
    confidence: float | None
    word_count: int
    alphanumeric_characters: int
    status: str
    warnings: tuple[str, ...]
    engine: str
    engine_version: str


def parse_tesseract_tsv(tsv: str) -> ParsedTsv:
    lines = tsv.splitlines()
    if not lines or f"{lines[0]}\n" != TSV_HEADER:
        raise ValueError("Tesseract TSV header is invalid")

    grouped_tokens: dict[tuple[int, int, int, int], list[tuple[int, str, float]]] = defaultdict(list)
    for line in lines[1:]:
        fields = line.split("\t", maxsplit=11)
        if len(fields) != 12:
            raise ValueError("Tesseract TSV row does not contain 12 fields")
        try:
            level, page_number, block_number, paragraph_number, line_number, word_number = (
                int(value) for value in fields[:6]
            )
            confidence = float(fields[10])
        except ValueError as error:
            raise ValueError("Tesseract TSV row has invalid numeric fields") from error
        token = fields[11].strip()
        if level != 5 or not token or confidence < 0:
            continue
        grouped_tokens[(page_number, block_number, paragraph_number, line_number)].append(
            (word_number, token, confidence)
        )

    tokens: list[tuple[str, float]] = []
    text_lines: list[str] = []
    for line_key in sorted(grouped_tokens):
        words = sorted(grouped_tokens[line_key], key=lambda item: item[0])
        text_lines.append(" ".join(token for _, token, _ in words))
        tokens.extend((token, confidence) for _, token, confidence in words)

    character_count = sum(len(token) for token, _ in tokens)
    confidence = (
        round(sum(len(token) * value for token, value in tokens) / character_count, 1)
        if character_count
        else None
    )
    return ParsedTsv("\n".join(text_lines), confidence, len(tokens))


def classify_ocr_text(
    text: str,
    confidence: float | None,
    word_count: int,
    profile: OcrProfile | None = None,
) -> str:
    profile = profile or OcrProfile()
    alphanumeric_characters = sum(character.isalnum() for character in text)
    if word_count < profile.min_words and alphanumeric_characters < profile.min_alphanumeric_characters:
        return "blank"
    if (
        word_count >= profile.min_words
        and alphanumeric_characters >= profile.min_alphanumeric_characters
        and confidence is not None
        and confidence >= profile.min_confidence
    ):
        return "ocr_searchable"
    return "ocr_quarantined"


class OcrRunner:
    def __init__(self, profile: OcrProfile | None = None):
        self.profile = profile or OcrProfile()
        try:
            version = subprocess.run(
                ["tesseract", "--version"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise OcrEngineError("ocr_engine_error", str(error)) from error
        if version.returncode != 0:
            raise OcrEngineError("ocr_engine_error", version.stderr.strip())
        self.engine_version = version.stdout.splitlines()[0].replace("tesseract ", "", 1)

    def run(self, pdf_path: Path, page_number: int) -> OcrResult:
        temporary = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        png_path = Path(temporary.name)
        temporary.close()
        try:
            with fitz.open(pdf_path) as document:
                if page_number < 1 or page_number > document.page_count:
                    raise IndexError(f"Page {page_number} is outside 1..{document.page_count}")
                pixmap = document.load_page(page_number - 1).get_pixmap(
                    dpi=self.profile.render_dpi,
                    alpha=False,
                )
                pixmap.save(png_path)
            try:
                completed = subprocess.run(
                    [
                        "tesseract",
                        str(png_path),
                        "stdout",
                        "--dpi",
                        str(self.profile.render_dpi),
                        "-l",
                        self.profile.language,
                        "tsv",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=self.profile.timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired as error:
                raise OcrEngineError(
                    "ocr_timeout", f"OCR exceeded {self.profile.timeout_seconds}s"
                ) from error
            except OSError as error:
                raise OcrEngineError("ocr_engine_error", str(error)) from error
            if completed.returncode != 0:
                raise OcrEngineError("ocr_engine_error", completed.stderr.strip()[:4000])
            try:
                parsed = parse_tesseract_tsv(completed.stdout)
            except ValueError as error:
                raise OcrEngineError("ocr_engine_error", str(error)) from error
            status = classify_ocr_text(parsed.text, parsed.confidence, parsed.word_count, self.profile)
            warnings = {
                "blank": ("ocr_no_machine_readable_text",),
                "ocr_quarantined": ("ocr_low_confidence",),
            }.get(status, ())
            return OcrResult(
                text=parsed.text,
                tsv=completed.stdout,
                confidence=parsed.confidence,
                word_count=parsed.word_count,
                alphanumeric_characters=sum(character.isalnum() for character in parsed.text),
                status=status,
                warnings=warnings,
                engine="tesseract",
                engine_version=self.engine_version,
            )
        finally:
            png_path.unlink(missing_ok=True)
