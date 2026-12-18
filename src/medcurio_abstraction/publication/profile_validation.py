"""Lightweight, conservative checks for publication-profile extractions."""

from __future__ import annotations

import json
import re
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from medcurio_abstraction.publication.pdf_extractor import ExtractedDocument
from medcurio_abstraction.publication.publication_profile import Evidence, PublicationProfile


class CheckStatus(StrEnum):
    PASSED = "passed"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class ValidationItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str
    value: str
    pages: list[int]
    status: CheckStatus
    note: str | None = None


class ValidationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    passed: int
    needs_review: int
    failed: int


class ValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_file: str
    summary: ValidationSummary
    items: list[ValidationItem]


NULLISH_VALUES = {"null", "none", "not reported", "not_reported", "n/a", "na"}
DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$", re.IGNORECASE)
PMID_PATTERN = re.compile(r"^\d+$")
PMCID_PATTERN = re.compile(r"^PMC\d+$", re.IGNORECASE)
SYMBOL_ONLY_PATTERN = re.compile(r"^[^\w]+$", re.UNICODE)


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _evidence_check(
    evidence: list[Evidence], document: ExtractedDocument
) -> tuple[CheckStatus, list[int], str | None]:
    if not evidence:
        return CheckStatus.FAILED, [], "Reported value has no supporting evidence."

    pages = sorted({item.page for item in evidence})
    mismatches: list[str] = []
    for item in evidence:
        if not 1 <= item.page <= len(document.pages):
            return CheckStatus.FAILED, pages, f"Evidence cites invalid page {item.page}."
        page_text = _normalize_text(document.pages[item.page - 1].clean_text)
        if _normalize_text(item.quote) not in page_text:
            mismatches.append(f"quotation not found on page {item.page}")

    if mismatches:
        return CheckStatus.NEEDS_REVIEW, pages, "; ".join(mismatches)
    return CheckStatus.PASSED, pages, None


def _item(
    *,
    field: str,
    value: str,
    evidence: list[Evidence],
    document: ExtractedDocument,
    sanity_error: str | None = None,
    note: str | None = None,
) -> ValidationItem:
    evidence_status, pages, evidence_note = _evidence_check(evidence, document)
    final_note: str | None
    if sanity_error:
        status = CheckStatus.FAILED
        final_note = sanity_error
    else:
        status = evidence_status
        final_note = evidence_note or note
    return ValidationItem(field=field, value=value, pages=pages, status=status, note=final_note)


def _nullish_error(value: str) -> str | None:
    if value.strip().casefold() in NULLISH_VALUES:
        return "Placeholder text was returned as a populated value."
    return None


def _identifier_error(identifier_type: str, value: str) -> str | None:
    nullish = _nullish_error(value)
    if nullish:
        return nullish
    if identifier_type == "DOI" and not DOI_PATTERN.fullmatch(value.strip()):
        return "DOI is clearly malformed."
    if identifier_type == "PMID" and not PMID_PATTERN.fullmatch(value.strip()):
        return "PMID is clearly malformed."
    if identifier_type == "PMCID" and not PMCID_PATTERN.fullmatch(value.strip()):
        return "PMCID is clearly malformed."
    return None


def validate_profile(profile: PublicationProfile, document: ExtractedDocument) -> ValidationReport:
    """Apply schema-backed evidence and minimal sanity checks without semantic re-judging."""

    items: list[ValidationItem] = []
    if profile.publication_title.value:
        items.append(
            _item(
                field="Publication title",
                value=profile.publication_title.value,
                evidence=profile.publication_title.evidence,
                document=document,
                sanity_error=_nullish_error(profile.publication_title.value),
            )
        )

    for date in profile.publication_dates:
        items.append(
            _item(
                field=f"Publication date ({date.date_type})",
                value=date.normalized_date,
                evidence=date.evidence,
                document=document,
                sanity_error=_nullish_error(date.normalized_date),
            )
        )

    source_values = [
        profile.publication_source.journal_or_source_name,
        profile.publication_source.volume,
        profile.publication_source.issue,
        profile.publication_source.pages_or_article_number,
    ]
    source_display = "; ".join(value for value in source_values if value)
    if source_display:
        items.append(
            _item(
                field="Journal and citation",
                value=source_display,
                evidence=profile.publication_source.evidence,
                document=document,
            )
        )

    for identifier in profile.publication_identifiers:
        items.append(
            _item(
                field=f"Publication identifier ({identifier.identifier_type})",
                value=identifier.normalized_value,
                evidence=identifier.evidence,
                document=document,
                sanity_error=_identifier_error(
                    identifier.identifier_type, identifier.normalized_value
                ),
            )
        )

    for organization in profile.affiliated_organizations:
        items.append(
            _item(
                field="Affiliated organization",
                value=organization.name,
                evidence=organization.evidence,
                document=document,
                sanity_error=_nullish_error(organization.name),
            )
        )

    for author in profile.authors:
        items.append(
            _item(
                field=f"Author {author.author_order}",
                value=author.name_as_reported,
                evidence=author.evidence,
                document=document,
                sanity_error=_nullish_error(author.name_as_reported),
            )
        )
        for affiliation in author.affiliations:
            value = affiliation
            sanity_error = _nullish_error(value)
            if SYMBOL_ONLY_PATTERN.fullmatch(value.strip()):
                sanity_error = "Author affiliation contains only a marker or symbol."
            if sanity_error:
                items.append(
                    ValidationItem(
                        field=f"Author affiliation — {author.name_as_reported}",
                        value=value,
                        pages=[],
                        status=CheckStatus.FAILED,
                        note=sanity_error,
                    )
                )

    collections = (
        ("Study name", profile.study_names),
        ("Data source", profile.data_source_names),
    )
    for field, entries in collections:
        for entry in entries:
            items.append(
                _item(
                    field=field,
                    value=entry.name,
                    evidence=entry.evidence,
                    document=document,
                    sanity_error=_nullish_error(entry.name),
                )
            )

    for funding in profile.funding_and_sponsors:
        value = funding.organization or funding.grant_or_award_number or funding.program_name or ""
        items.append(
            _item(
                field="Funding or sponsor",
                value=value,
                evidence=funding.evidence,
                document=document,
                sanity_error=(
                    _nullish_error(value) if value else "Funding entry has no populated value."
                ),
            )
        )

    if profile.publication_family_id is not None or profile.publication_id is not None:
        items.append(
            ValidationItem(
                field="Internal publication IDs",
                value="Model-assigned value",
                pages=[],
                status=CheckStatus.FAILED,
                note="Publication and family IDs must be assigned outside the model.",
            )
        )

    summary = ValidationSummary(
        passed=sum(item.status == CheckStatus.PASSED for item in items),
        needs_review=sum(item.status == CheckStatus.NEEDS_REVIEW for item in items),
        failed=sum(item.status == CheckStatus.FAILED for item in items),
    )
    return ValidationReport(source_file=profile.source_file, summary=summary, items=items)


def write_validation_report(report: ValidationReport, json_path: Path, markdown_path: Path) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    lines = [
        f"# Validation report: {report.source_file}",
        "",
        (
            f"Passed: {report.summary.passed} · Needs review: "
            f"{report.summary.needs_review} · Failed: {report.summary.failed}"
        ),
        "",
        "| Field | Value | Page | Check | Note |",
        "|---|---|---:|---|---|",
    ]
    for item in report.items:
        value = item.value.replace("|", "\\|").replace("\n", " ")
        note = (item.note or "").replace("|", "\\|").replace("\n", " ")
        pages = ", ".join(str(page) for page in item.pages)
        lines.append(f"| {item.field} | {value} | {pages} | {item.status} | {note} |")
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
