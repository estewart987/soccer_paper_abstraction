"""Page-aware, evidence-preserving PDF text extraction."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import pymupdf
from pydantic import BaseModel, ConfigDict, Field


class TextBlock(BaseModel):
    """A positioned text block in PDF coordinates."""

    model_config = ConfigDict(extra="forbid")

    block_number: int
    bbox: tuple[float, float, float, float]
    text: str
    included_in_clean_text: bool = True
    exclusion_reason: str | None = None


class PageQuality(BaseModel):
    """Simple, auditable indicators of extraction quality."""

    model_config = ConfigDict(extra="forbid")

    character_count: int
    word_count: int
    alphabetic_ratio: float
    replacement_character_count: int
    image_count: int
    needs_ocr: bool
    review_reasons: list[str] = Field(default_factory=list)


class ExtractedPage(BaseModel):
    """Text and provenance retained for a single page."""

    model_config = ConfigDict(extra="forbid")

    page_number: int
    width: float
    height: float
    extraction_method: Literal["embedded_text", "needs_ocr"]
    reading_order: Literal["native_content_stream"] = "native_content_stream"
    raw_text: str
    clean_text: str
    blocks: list[TextBlock]
    quality: PageQuality


class ExtractedDocument(BaseModel):
    """Canonical output of the PDF extraction stage."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    source_file: str
    source_path: str
    sha256: str
    extracted_at_utc: str
    page_count: int
    pdf_metadata: dict[str, str]
    pages: list[ExtractedPage]
    pages_needing_ocr: list[int]
    extraction_warnings: list[str]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_text(raw_text: str) -> str:
    """Conservatively normalize text without discarding the raw evidence."""

    text = unicodedata.normalize("NFC", raw_text)
    text = re.sub(r"(?<=\w)-\n(?=[a-z])", "", text)
    # Repair decorative drop caps extracted as a one-letter line ("S\noccer").
    text = re.sub(r"(?m)^([A-Z])\n(?=[a-z])", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _block_exclusion_reason(
    *, text: str, bbox: tuple[float, float, float, float], page_width: float
) -> str | None:
    """Identify only high-confidence marginal publisher/download overlays."""

    normalized = " ".join(text.lower().split())
    is_extreme_right_margin = bbox[0] >= page_width * 0.94
    overlay_phrases = (
        "protected by copyright",
        "downloaded from",
        "first published as",
        "text and data mining",
    )
    if is_extreme_right_margin and any(phrase in normalized for phrase in overlay_phrases):
        return "publisher_download_overlay_in_extreme_right_margin"
    return None


def _remove_excluded_blocks(raw_text: str, blocks: list[TextBlock]) -> str:
    """Remove marked overlays while retaining them in the canonical block list."""

    result = raw_text
    for block in blocks:
        if block.included_in_clean_text:
            continue
        # PyMuPDF's text representation normally appends a newline to each block.
        result = result.replace(f"{block.text}\n", "", 1)
        result = result.replace(block.text, "", 1)
    return result


def _quality(raw_text: str, image_count: int) -> PageQuality:
    visible = [character for character in raw_text if not character.isspace()]
    alphabetic_count = sum(character.isalpha() for character in visible)
    alphabetic_ratio = alphabetic_count / len(visible) if visible else 0.0
    review_reasons: list[str] = []

    if len(raw_text.strip()) < 50:
        review_reasons.append("fewer_than_50_text_characters")
    if visible and alphabetic_ratio < 0.35:
        review_reasons.append("low_alphabetic_character_ratio")
    if "\ufffd" in raw_text:
        review_reasons.append("unicode_replacement_characters_present")
    if not raw_text.strip() and image_count:
        review_reasons.append("image_present_without_embedded_text")

    return PageQuality(
        character_count=len(raw_text),
        word_count=len(raw_text.split()),
        alphabetic_ratio=round(alphabetic_ratio, 4),
        replacement_character_count=raw_text.count("\ufffd"),
        image_count=image_count,
        needs_ocr="fewer_than_50_text_characters" in review_reasons,
        review_reasons=review_reasons,
    )


def extract_pdf(pdf_path: Path) -> ExtractedDocument:
    """Extract a PDF without overwriting or inventing unavailable page text."""

    path = pdf_path.expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a PDF file: {path}")

    pages: list[ExtractedPage] = []
    warnings: list[str] = []
    with pymupdf.open(path) as document:  # type: ignore[no-untyped-call]
        if document.needs_pass:
            raise ValueError(f"Password-protected PDF cannot be extracted: {path.name}")

        metadata = {
            str(key): str(value)
            for key, value in (document.metadata or {}).items()
            if value not in (None, "")
        }
        for index, page in enumerate(document):
            # Native content-stream order is usually column-aware. Geometric sorting
            # interleaves same-height lines from separate columns.
            raw_text = page.get_text("text", sort=False)
            raw_blocks = page.get_text("blocks", sort=False)
            blocks: list[TextBlock] = []
            for block in raw_blocks:
                block_text = str(block[4]).strip()
                if not block_text:
                    continue
                bbox = (
                    round(float(block[0]), 3),
                    round(float(block[1]), 3),
                    round(float(block[2]), 3),
                    round(float(block[3]), 3),
                )
                exclusion_reason = _block_exclusion_reason(
                    text=block_text, bbox=bbox, page_width=page.rect.width
                )
                blocks.append(
                    TextBlock(
                        block_number=int(block[5]),
                        bbox=bbox,
                        text=block_text,
                        included_in_clean_text=exclusion_reason is None,
                        exclusion_reason=exclusion_reason,
                    )
                )
            quality = _quality(raw_text, len(page.get_images(full=True)))
            method: Literal["embedded_text", "needs_ocr"] = (
                "needs_ocr" if quality.needs_ocr else "embedded_text"
            )
            pages.append(
                ExtractedPage(
                    page_number=index + 1,
                    width=round(page.rect.width, 3),
                    height=round(page.rect.height, 3),
                    extraction_method=method,
                    raw_text=raw_text,
                    clean_text=clean_text(_remove_excluded_blocks(raw_text, blocks)),
                    blocks=blocks,
                    quality=quality,
                )
            )

        pages_needing_ocr = [page.page_number for page in pages if page.quality.needs_ocr]
        if pages_needing_ocr:
            warnings.append("OCR was not run; review or OCR the pages listed in pages_needing_ocr.")

        return ExtractedDocument(
            source_file=path.name,
            source_path=str(path),
            sha256=_sha256(path),
            extracted_at_utc=datetime.now(UTC).isoformat(),
            page_count=len(document),
            pdf_metadata=metadata,
            pages=pages,
            pages_needing_ocr=pages_needing_ocr,
            extraction_warnings=warnings,
        )


def write_extraction(document: ExtractedDocument, output_path: Path) -> None:
    """Write a UTF-8 JSON artifact suitable for review and later LLM input."""

    destination = output_path.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(document.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_review_markdown(document: ExtractedDocument, output_path: Path) -> None:
    """Write a lightweight, page-delimited view for manual text review."""

    destination = output_path.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Extracted text: {document.source_file}",
        "",
        f"- SHA-256: `{document.sha256}`",
        f"- Pages: {document.page_count}",
        f"- Pages needing OCR: {document.pages_needing_ocr or 'None'}",
        "",
        "> This is machine-extracted text for review. The JSON artifact is the canonical",
        "> record and retains raw text, positioned blocks, and quality measurements.",
        "",
    ]
    for page in document.pages:
        lines.extend(
            [
                f"## Page {page.page_number}",
                "",
                (
                    f"Method: `{page.extraction_method}`; characters: "
                    f"{page.quality.character_count}; review reasons: "
                    f"{page.quality.review_reasons or 'None'}"
                ),
                "",
                page.clean_text or "*[No text extracted]*",
                "",
            ]
        )
    destination.write_text("\n".join(lines), encoding="utf-8")
