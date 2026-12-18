"""Schema, prompt, and validation for publication-profile abstraction."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from medcurio_abstraction.publication.pdf_extractor import ExtractedDocument

if TYPE_CHECKING:
    from medcurio_abstraction.llm import ChatMessage, LiteLLMClient, LLMResponse


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quote: str = Field(min_length=1, description="Exact quotation from the supplied page text")
    page: int = Field(ge=1, description="One-based PDF page number")


class ScalarExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str | None
    evidence: list[Evidence]
    notes: str | None


class PublicationDate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    normalized_date: str = Field(
        description="ISO date using only reported precision: YYYY, YYYY-MM, or YYYY-MM-DD"
    )
    date_type: Literal["published", "online_published", "issued", "accepted", "revised", "other"]
    evidence: list[Evidence] = Field(min_length=1)
    notes: str | None


class PublicationSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_type: (
        Literal["journal", "report", "conference_proceeding", "preprint", "book", "other"] | None
    )
    journal_or_source_name: str | None
    volume: str | None
    issue: str | None
    pages_or_article_number: str | None
    evidence: list[Evidence]
    notes: str | None


class PublicationIdentifier(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identifier_type: Literal[
        "DOI", "PMID", "PMCID", "trial_registry", "registry", "report_number", "other"
    ]
    normalized_value: str
    evidence: list[Evidence] = Field(min_length=1)
    notes: str | None


class Organization(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    evidence: list[Evidence] = Field(min_length=1)
    notes: str | None


class Author(BaseModel):
    model_config = ConfigDict(extra="forbid")

    author_order: int = Field(ge=1)
    name_as_reported: str
    affiliations: list[str]
    evidence: list[Evidence] = Field(min_length=1)
    notes: str | None


class NamedEntity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    evidence: list[Evidence] = Field(min_length=1)
    notes: str | None


class FundingEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization: str | None
    grant_or_award_number: str | None
    program_name: str | None
    evidence: list[Evidence] = Field(min_length=1)
    notes: str | None


class PublicationProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_file: str
    publication_title: ScalarExtraction
    publication_dates: list[PublicationDate]
    publication_source: PublicationSource
    publication_identifiers: list[PublicationIdentifier]
    affiliated_organizations: list[Organization]
    authors: list[Author]
    study_names: list[NamedEntity]
    data_source_names: list[NamedEntity]
    funding_and_sponsors: list[FundingEntry]
    extraction_notes: list[str]
    # OpenAI strict structured outputs require every schema property to be
    # required. These assigned-after-abstraction fields must therefore be
    # present in model output, while the None type ensures their value is null.
    publication_family_id: None
    publication_id: None


SYSTEM_PROMPT = """You perform evidence-grounded publication-profile abstraction.

NON-NEGOTIABLE RULES
1. Use only the supplied current publication. Never use prior knowledge.
2. Never infer, guess, complete, or repair missing information.
3. Every populated value must be supported by at least one exact quotation and PDF page number.
   Read the PDF visually and correct obvious OCR or extraction errors in abstracted values.
4. If requested information is absent, return an empty list or null. Add a note only when useful.
5. If text is ambiguous, damaged, or insufficient, return no value and explain the issue in notes.
6. If the publication reports conflicting values, do not choose one without support; explain the
   conflict in notes.
7. Do not extract metadata belonging to works in the reference list or works discussed in the body.
8. Preserve author names exactly as reported, in first-to-last display order. If the publication
   reports initials rather than a full given name, preserve those initials and do not expand them.
   Preserve spelling, capitalization, identifiers, and organizations as reported.
9. Do not infer or expand author names or affiliations from outside knowledge.
10. Do not treat every mentioned organization as affiliated with the publication.
11. Do not treat bibliographic identifiers in cited references as identifiers of this publication.
12. Do not assign publication_family_id or publication_id; both must be null.
13. Return only JSON matching the supplied schema, with no Markdown or additional commentary.

ABSTRACTION SCOPE
- Full publication title.
- All reported publication dates, labeled by date type and precision. A year by itself is a
  valid publication date and must be captured when the current publication's header, footer,
  citation, copyright line, or source information reports only a year. Likewise, capture
  YYYY-MM when only month and year are reported. Never add an unreported month or day. Do not
  mistake accepted, revised, downloaded, accessed, or reference dates for publication dates.
- Journal, report source, conference proceeding, preprint server, or other source and citation.
- DOI, PMID, PMCID, trial/registry number, report number, or other publication identifier.
- All institutions, research centers, teams, leagues, clubs, health systems, and other
  organizations explicitly affiliated with this publication. Do not include publishers,
  copyright holders, funders, sponsors, or ethics committees unless they are explicitly reported
  as author affiliations. Preserve a complete hierarchical affiliation as one organization string.
- All author names exactly as reported, in listed order, and their explicitly reported
  affiliations. Do not separately parse names into first name, last name, or initials. For every
  author, write the human-readable organization name directly in that author's affiliations list.
  These affiliations are plain organization-name strings; do not duplicate affiliation evidence
  inside each author. Translate printed affiliation markers such as *, dagger, superscripts, or
  letters to their organization names. Never return affiliation markers or invented IDs.
- Study, cohort, registry, project, acronym, or other named study identifier.
- Named cohort, registry, database, archive, surveillance system, team dataset, league dataset,
  or other named data source.
- Funding agency, grant number, sponsor, or program useful for identifying related publications.
- Notes about ambiguity, absent information, extraction defects, or decisions.
"""

PROMPT_VERSION = "publication-profile-v3"
PROFILE_SCHEMA_VERSION = "2.0"


def build_messages(document: ExtractedDocument) -> list[ChatMessage]:
    from medcurio_abstraction.llm import ChatMessage

    pages = "\n\n".join(
        f"===== PDF PAGE {page.page_number} =====\n{page.clean_text}" for page in document.pages
    )
    user_prompt = (
        f"Abstract the publication profile for source file {document.source_file!r}.\n\n"
        "PUBLICATION TEXT\n"
        f"{pages}"
    )
    return [
        ChatMessage(role="system", content=SYSTEM_PROMPT),
        ChatMessage(role="user", content=user_prompt),
    ]


def build_pdf_messages(pdf_path: Path) -> list[ChatMessage]:
    """Build a Gemini-compatible request containing the original PDF."""

    from medcurio_abstraction.llm import ChatMessage

    encoded_pdf = base64.b64encode(pdf_path.read_bytes()).decode("ascii")
    return [
        ChatMessage(role="system", content=SYSTEM_PROMPT),
        ChatMessage(
            role="user",
            content=[
                {
                    "type": "text",
                    "text": (
                        f"Abstract the publication profile for source file {pdf_path.name!r}. "
                        "Read the attached PDF directly and use one-based PDF page numbers."
                    ),
                },
                {
                    "type": "file",
                    "file": {
                        "file_data": f"data:application/pdf;base64,{encoded_pdf}",
                        "filename": pdf_path.name,
                    },
                },
            ],
        ),
    ]


def _normalize_evidence(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def validate_evidence(profile: PublicationProfile, document: ExtractedDocument) -> list[str]:
    """Return errors for evidence quotations not found on their claimed pages."""

    errors: list[str] = []
    _visit_evidence(profile.model_dump(mode="json"), "profile", document, errors)
    return errors


def _visit_evidence(
    value: object, location: str, document: ExtractedDocument, errors: list[str]
) -> None:
    if isinstance(value, list):
        for index, child in enumerate(value):
            _visit_evidence(child, f"{location}[{index}]", document, errors)
        return
    if not isinstance(value, dict):
        return
    if {"quote", "page"}.issubset(value):
        _check_evidence(value, location, document, errors)
    for key, child in value.items():
        _visit_evidence(child, f"{location}.{key}", document, errors)


def _check_evidence(
    evidence: dict[object, object],
    location: str,
    document: ExtractedDocument,
    errors: list[str],
) -> None:
    page_number = evidence["page"]
    quote = evidence["quote"]
    if not isinstance(page_number, int) or not 1 <= page_number <= len(document.pages):
        errors.append(f"{location}: invalid page {page_number!r}")
        return
    if not isinstance(quote, str):
        return
    page_text = _normalize_evidence(document.pages[page_number - 1].clean_text)
    if _normalize_evidence(quote) not in page_text:
        errors.append(f"{location}: quotation not found on page {page_number}")


def abstract_publication(
    document: ExtractedDocument, client: LiteLLMClient | None = None
) -> tuple[PublicationProfile, LLMResponse, list[str]]:
    from medcurio_abstraction.llm import LiteLLMClient

    llm = client or LiteLLMClient()
    response = llm.complete(build_messages(document), response_model=PublicationProfile)
    profile = PublicationProfile.model_validate_json(response.content)
    if profile.source_file != document.source_file:
        raise ValueError("Model returned a source_file that does not match the input document")
    return profile, response, validate_evidence(profile, document)


def abstract_pdf(
    pdf_path: Path, client: LiteLLMClient | None = None
) -> tuple[PublicationProfile, LLMResponse]:
    """Abstract one publication by sending its original PDF to the model."""

    from medcurio_abstraction.llm import LiteLLMClient

    llm = client or LiteLLMClient()
    response = llm.complete(build_pdf_messages(pdf_path), response_model=PublicationProfile)
    profile = PublicationProfile.model_validate_json(response.content)
    if profile.source_file != pdf_path.name:
        raise ValueError("Model returned a source_file that does not match the input PDF")
    return profile, response


def load_extracted_document(path: Path) -> ExtractedDocument:
    return ExtractedDocument.model_validate_json(path.read_text(encoding="utf-8"))


def write_profile(profile: PublicationProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_profile_markdown(
    profile: PublicationProfile, evidence_errors: list[str] | None, path: Path
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Publication profile: {profile.source_file}",
        "",
        f"- Title: {profile.publication_title.value or 'Not reported'}",
        (
            f"- Evidence validation errors: {len(evidence_errors)}"
            if evidence_errors is not None
            else "- Evidence text matching: not run for direct PDF input"
        ),
        "",
        "## Structured abstraction",
        "",
        "```json",
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False),
        "```",
    ]
    if evidence_errors:
        lines.extend(["", "## Evidence validation errors", ""])
        lines.extend(f"- {error}" for error in evidence_errors)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
