"""Compile detailed publication profiles into a non-technical review CSV."""

from __future__ import annotations

import csv
from collections.abc import Sequence
from pathlib import Path

from medcurio_abstraction.publication.profile_validation import (
    CheckStatus,
    ValidationReport,
)
from medcurio_abstraction.publication.publication_profile import NamedEntity, PublicationProfile

CSV_COLUMNS = [
    "source_file",
    "publication_title",
    "publication_date",
    "journal_and_citation",
    "publication_identifiers",
    "affiliated_organizations",
    "coauthors_and_affiliations",
    "study_names",
    "data_source_names",
    "funding_or_sponsor",
    "publication_family_id",
    "publication_id",
    "notes",
    "review_status",
    "review_notes",
]


def _join(values: list[str]) -> str:
    return " | ".join(value.strip() for value in values if value and value.strip())


def _format_dates(profile: PublicationProfile) -> str:
    values: list[str] = []
    for date in profile.publication_dates:
        label = date.date_type.replace("_", " ")
        values.append(f"{date.normalized_date} ({label})")
    return _join(values)


def _format_source(profile: PublicationProfile) -> str:
    source = profile.publication_source
    parts = [source.journal_or_source_name]
    if source.volume:
        parts.append(f"vol. {source.volume}")
    if source.issue:
        parts.append(f"no. {source.issue}")
    if source.pages_or_article_number:
        parts.append(f"pp. {source.pages_or_article_number}")
    return ", ".join(part for part in parts if part)


def _format_authors(profile: PublicationProfile) -> str:
    values: list[str] = []
    for author in profile.authors:
        organizations = _join(author.affiliations)
        values.append(
            f"{author.name_as_reported} — {organizations}"
            if organizations
            else author.name_as_reported
        )
    return _join(values)


def _format_funding(profile: PublicationProfile) -> str:
    values: list[str] = []
    for funding in profile.funding_and_sponsors:
        primary = funding.organization or funding.program_name or ""
        if funding.grant_or_award_number:
            primary = f"{primary} — {funding.grant_or_award_number}"
        values.append(primary)
    return _join(values)


def _review_status(report: ValidationReport | None) -> str:
    if report is None:
        return "not_run"
    if report.summary.failed:
        return "failed_check"
    if report.summary.needs_review:
        return "needs_review"
    return "passed"


def _review_notes(report: ValidationReport | None) -> str:
    if report is None:
        return "Direct-PDF run; extracted-text evidence matching was not performed."
    notes: list[str] = []
    for item in report.items:
        if item.status == CheckStatus.PASSED:
            continue
        description = f"{item.field}: {item.value}"
        if item.note:
            description += f" ({item.note})"
        notes.append(description)
    return _join(notes)


def _profile_notes(profile: PublicationProfile) -> str:
    notes = list(profile.extraction_notes)
    if profile.publication_title.notes:
        notes.append(f"Title: {profile.publication_title.notes}")
    if profile.publication_source.notes:
        notes.append(f"Source: {profile.publication_source.notes}")
    notes.extend(
        f"Date {item.normalized_date}: {item.notes}"
        for item in profile.publication_dates
        if item.notes
    )
    notes.extend(
        f"Identifier {item.normalized_value}: {item.notes}"
        for item in profile.publication_identifiers
        if item.notes
    )
    notes.extend(
        f"Organization {item.name}: {item.notes}"
        for item in profile.affiliated_organizations
        if item.notes
    )
    notes.extend(
        f"Author {item.name_as_reported}: {item.notes}" for item in profile.authors if item.notes
    )
    notes.extend(_named_entry_notes("Study", profile.study_names))
    notes.extend(_named_entry_notes("Data source", profile.data_source_names))
    notes.extend(
        f"Funding {item.organization or item.program_name or 'entry'}: {item.notes}"
        for item in profile.funding_and_sponsors
        if item.notes
    )
    return _join(notes)


def _named_entry_notes(label: str, entries: Sequence[NamedEntity]) -> list[str]:
    return [f"{label} {entry.name}: {entry.notes}" for entry in entries if entry.notes]


def profile_to_row(
    profile: PublicationProfile, report: ValidationReport | None = None
) -> dict[str, str]:
    """Flatten one detailed profile into the human-facing abstraction columns."""

    if report is not None and profile.source_file != report.source_file:
        raise ValueError("Profile and validation report refer to different source files")

    return {
        "source_file": profile.source_file,
        "publication_title": profile.publication_title.value or "",
        "publication_date": _format_dates(profile),
        "journal_and_citation": _format_source(profile),
        "publication_identifiers": _join(
            [
                f"{identifier.identifier_type}: {identifier.normalized_value}"
                for identifier in profile.publication_identifiers
            ]
        ),
        "affiliated_organizations": _join(
            [organization.name for organization in profile.affiliated_organizations]
        ),
        "coauthors_and_affiliations": _format_authors(profile),
        "study_names": _join([entry.name for entry in profile.study_names]),
        "data_source_names": _join([entry.name for entry in profile.data_source_names]),
        "funding_or_sponsor": _format_funding(profile),
        "publication_family_id": "",
        "publication_id": "",
        "notes": _profile_notes(profile),
        "review_status": _review_status(report),
        "review_notes": _review_notes(report),
    }


def compile_review_csv(pairs: list[tuple[Path, Path]], destination: Path) -> list[dict[str, str]]:
    """Load profile/report pairs and write a stable UTF-8 CSV."""

    rows: list[dict[str, str]] = []
    for profile_path, validation_path in pairs:
        profile = PublicationProfile.model_validate_json(profile_path.read_text(encoding="utf-8"))
        report = ValidationReport.model_validate_json(validation_path.read_text(encoding="utf-8"))
        rows.append(profile_to_row(profile, report))

    rows.sort(key=lambda row: (row["publication_title"].casefold(), row["source_file"].casefold()))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=CSV_COLUMNS, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(rows)
    return rows


def compile_profiles_csv(profile_paths: list[Path], destination: Path) -> list[dict[str, str]]:
    """Compile profiles without validation reports, marking validation as not run."""

    rows = [
        profile_to_row(PublicationProfile.model_validate_json(path.read_text(encoding="utf-8")))
        for path in profile_paths
    ]
    rows.sort(key=lambda row: (row["publication_title"].casefold(), row["source_file"].casefold()))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=CSV_COLUMNS, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(rows)
    return rows
