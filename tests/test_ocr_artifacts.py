import hashlib
import json
from dataclasses import asdict

import pytest

from sourcery.ocr import OcrProfile, OcrResult
from sourcery.ocr_artifacts import OcrArtifactIntegrityError, OcrArtifactStore


@pytest.fixture
def searchable_result():
    return OcrResult(
        text="Searchable archival evidence with enough recognized words to publish safely.",
        tsv=(
            "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
            "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t96\tSearchable\n"
        ),
        confidence=96.0,
        word_count=9,
        alphanumeric_characters=59,
        status="ocr_searchable",
        warnings=(),
        engine="tesseract",
        engine_version="5.3.0",
    )


def test_publish_is_reusable_and_hash_verified(tmp_path, searchable_result):
    store = OcrArtifactStore(tmp_path)

    first = store.publish("a" * 64, 1, OcrProfile(), searchable_result)
    second = store.publish("a" * 64, 1, OcrProfile(), searchable_result)

    assert first == second
    assert (tmp_path / first.relative_path / "receipt.json").is_file()
    assert first.relative_path == (
        f"ocr/aa/{'a' * 64}/page-0001/{OcrProfile().profile_hash}"
    )


def test_existing_artifact_mutation_is_an_integrity_error(tmp_path, searchable_result):
    store = OcrArtifactStore(tmp_path)
    receipt = store.publish("a" * 64, 1, OcrProfile(), searchable_result)
    text_path = tmp_path / receipt.relative_path / "text.txt"
    text_path.write_text("tampered", encoding="utf-8")

    with pytest.raises(OcrArtifactIntegrityError, match="text.txt"):
        store.publish("a" * 64, 1, OcrProfile(), searchable_result)

    assert text_path.read_text(encoding="utf-8") == "tampered"


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("asset_sha256", "b" * 64),
        ("page_number", 2),
        ("profile_hash", "0" * 16),
        ("ocr_profile", asdict(OcrProfile(min_confidence=74.0))),
    ],
)
def test_reuse_rejects_receipt_identity_mismatch(tmp_path, searchable_result, field, replacement):
    store = OcrArtifactStore(tmp_path)
    receipt = store.publish("a" * 64, 1, OcrProfile(), searchable_result)
    receipt_path = tmp_path / receipt.relative_path / "receipt.json"
    payload = json.loads(receipt_path.read_text(encoding="utf-8"))
    payload[field] = replacement
    receipt_path.write_text(json.dumps(payload, sort_keys=True, separators=(",", ":")), encoding="utf-8")

    with pytest.raises(OcrArtifactIntegrityError, match=field):
        store.publish("a" * 64, 1, OcrProfile(), searchable_result)


def test_receipt_is_canonical_and_hashes_published_bytes(tmp_path, searchable_result):
    receipt = OcrArtifactStore(tmp_path).publish("b" * 64, 2, OcrProfile(), searchable_result)
    receipt_path = tmp_path / receipt.relative_path / "receipt.json"
    payload = json.loads(receipt_path.read_text(encoding="utf-8"))

    assert receipt_path.read_text(encoding="utf-8") == json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    )
    assert receipt.text_sha256 == hashlib.sha256(
        (tmp_path / receipt.relative_path / "text.txt").read_bytes()
    ).hexdigest()
    assert receipt.tsv_sha256 == hashlib.sha256(
        (tmp_path / receipt.relative_path / "words.tsv").read_bytes()
    ).hexdigest()
