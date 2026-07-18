import hashlib
import json
import shutil
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from sourcery.ocr import OcrProfile, OcrResult


class OcrArtifactIntegrityError(RuntimeError):
    pass


@dataclass(frozen=True)
class ArtifactReceipt:
    relative_path: str
    text_sha256: str
    tsv_sha256: str
    receipt_sha256: str


class OcrArtifactStore:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def publish(
        self,
        asset_sha256: str,
        page_number: int,
        profile: OcrProfile,
        result: OcrResult,
    ) -> ArtifactReceipt:
        self._validate_key(asset_sha256, page_number)
        relative_path = Path(
            "ocr",
            asset_sha256[:2],
            asset_sha256,
            f"page-{page_number:04d}",
            profile.profile_hash,
        )
        final_dir = self.root / relative_path
        if final_dir.exists():
            return self._load_and_verify(
                final_dir, relative_path, asset_sha256, page_number, profile, result
            )

        final_dir.parent.mkdir(parents=True, exist_ok=True)
        temporary_dir = Path(
            tempfile.mkdtemp(prefix=f".{profile.profile_hash}.tmp-", dir=final_dir.parent)
        )
        try:
            text_bytes = result.text.encode("utf-8")
            tsv_bytes = result.tsv.encode("utf-8")
            text_sha256 = self._sha256(text_bytes)
            tsv_sha256 = self._sha256(tsv_bytes)
            (temporary_dir / "text.txt").write_bytes(text_bytes)
            (temporary_dir / "words.tsv").write_bytes(tsv_bytes)
            receipt_payload = {
                "asset_sha256": asset_sha256,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "engine": result.engine,
                "engine_version": result.engine_version,
                "metrics": {
                    "alphanumeric_characters": result.alphanumeric_characters,
                    "confidence": result.confidence,
                    "word_count": result.word_count,
                },
                "ocr_profile": asdict(profile),
                "page_number": page_number,
                "profile_hash": profile.profile_hash,
                "status": result.status,
                "text_sha256": text_sha256,
                "tsv_sha256": tsv_sha256,
                "warnings": list(result.warnings),
            }
            receipt_bytes = self._canonical_json(receipt_payload)
            (temporary_dir / "receipt.json").write_bytes(receipt_bytes)
            receipt = ArtifactReceipt(
                relative_path=relative_path.as_posix(),
                text_sha256=text_sha256,
                tsv_sha256=tsv_sha256,
                receipt_sha256=self._sha256(receipt_bytes),
            )
            if final_dir.exists():
                return self._load_and_verify(
                    final_dir, relative_path, asset_sha256, page_number, profile, result
                )
            try:
                temporary_dir.replace(final_dir)
            except FileExistsError:
                return self._load_and_verify(
                    final_dir, relative_path, asset_sha256, page_number, profile, result
                )
            return receipt
        finally:
            if temporary_dir.exists():
                self._remove_temporary_directory(temporary_dir)

    def _load_and_verify(
        self,
        final_dir: Path,
        relative_path: Path,
        asset_sha256: str,
        page_number: int,
        profile: OcrProfile,
        result: OcrResult,
    ) -> ArtifactReceipt:
        receipt_path = final_dir / "receipt.json"
        try:
            receipt_bytes = receipt_path.read_bytes()
            payload = json.loads(receipt_bytes)
        except (OSError, json.JSONDecodeError) as error:
            raise OcrArtifactIntegrityError(f"Unable to read artifact receipt: {error}") from error
        if receipt_bytes != self._canonical_json(payload):
            raise OcrArtifactIntegrityError("receipt.json is not canonical")
        expected_identity = {
            "asset_sha256": asset_sha256,
            "page_number": page_number,
            "profile_hash": profile.profile_hash,
            "ocr_profile": asdict(profile),
        }
        for field, expected_value in expected_identity.items():
            if payload.get(field) != expected_value:
                raise OcrArtifactIntegrityError(
                    f"receipt.json {field} does not match the publication identity"
                )
        try:
            text_sha256 = payload["text_sha256"]
            tsv_sha256 = payload["tsv_sha256"]
        except KeyError as error:
            raise OcrArtifactIntegrityError(f"receipt.json is missing {error.args[0]}") from error
        text_path = final_dir / "text.txt"
        tsv_path = final_dir / "words.tsv"
        if not text_path.is_file() or self._sha256(text_path.read_bytes()) != text_sha256:
            raise OcrArtifactIntegrityError("text.txt hash does not match receipt.json")
        if not tsv_path.is_file() or self._sha256(tsv_path.read_bytes()) != tsv_sha256:
            raise OcrArtifactIntegrityError("words.tsv hash does not match receipt.json")
        if text_sha256 != self._sha256(result.text.encode("utf-8")):
            raise OcrArtifactIntegrityError("text.txt conflicts with this OCR result")
        if tsv_sha256 != self._sha256(result.tsv.encode("utf-8")):
            raise OcrArtifactIntegrityError("words.tsv conflicts with this OCR result")
        return ArtifactReceipt(
            relative_path=relative_path.as_posix(),
            text_sha256=text_sha256,
            tsv_sha256=tsv_sha256,
            receipt_sha256=self._sha256(receipt_bytes),
        )

    def _remove_temporary_directory(self, temporary_dir: Path) -> None:
        if temporary_dir.resolve().is_relative_to(self.root):
            shutil.rmtree(temporary_dir)
        else:
            raise OcrArtifactIntegrityError("Refusing to remove a temporary directory outside the store root")

    @staticmethod
    def _validate_key(asset_sha256: str, page_number: int) -> None:
        if len(asset_sha256) != 64 or any(character not in "0123456789abcdef" for character in asset_sha256):
            raise ValueError("asset_sha256 must be a lowercase SHA-256 hex digest")
        if page_number < 1:
            raise ValueError("page_number must be one-based")

    @staticmethod
    def _canonical_json(payload: dict) -> bytes:
        return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")

    @staticmethod
    def _sha256(contents: bytes) -> str:
        return hashlib.sha256(contents).hexdigest()
