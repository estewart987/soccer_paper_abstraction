"""Schema, prompt, and output helpers for Form 3 study-design abstraction."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from medcurio_abstraction.publication.publication_profile import Evidence

if TYPE_CHECKING:
    from medcurio_abstraction.llm import ChatMessage, LiteLLMClient, LLMResponse


ReportingStatus = Literal[
    "reported",
    "contextually_supported",
    "not_reported",
    "uncertain",
    "not_applicable",
]

StudyDesign = Literal[
    "Prospective cohort",
    "Retrospective or historical cohort",
    "Ambidirectional/ambispective cohort",
    "Cross-sectional",
    "Baseline cross-sectional analysis of a cohort",
    "Repeated-measures/longitudinal panel study",
    "Repeated cross-sectional study",
    "Case-control study",
    "Nested case-control study",
    "Case-cohort study",
    "Case-crossover/self-controlled case series",
    "Registry/database linkage observational study",
    "Other",
    "Uncertain",
]


class TextExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str | None
    reporting_status: ReportingStatus
    evidence: list[Evidence]


class AssignedDesignExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: StudyDesign
    reporting_status: Literal["reported", "contextually_supported", "uncertain"]
    evidence: list[Evidence]


class DesignFeatures(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessment_timing: TextExtraction
    same_individuals_followed_over_time: TextExtraction
    temporal_direction: TextExtraction
    selection_based_on_case_control_status: TextExtraction
    cases_controls_nested_in_cohort_or_registry: TextExtraction
    registry_database_or_existing_records_primary_source: TextExtraction


class StudyDesignRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recruited_population_or_component: TextExtraction
    study_design_unit_description: TextExtraction
    author_reported_design_label: TextExtraction
    parent_study_context: TextExtraction
    assigned_study_design: AssignedDesignExtraction
    design_features: DesignFeatures
    author_label_matches_assigned_design: TextExtraction
    parent_vs_reported_design_note: TextExtraction
    other_design_information: TextExtraction
    human_review_required: bool
    human_review_reasons: list[str]


class StudyDesignProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_file: str
    study_design_records: list[StudyDesignRecord]
    human_review_required: bool
    human_review_reasons: list[str]
    publication_level_notes: TextExtraction


SYSTEM_PROMPT = """You abstract study design from scientific publications.

Review the complete attached PDF and return only one JSON object matching the supplied schema. Do
not output Markdown, commentary, candidate passages, intermediate stages, or hidden reasoning.

PURPOSE AND SCOPE
Classify the design used to generate the study data reported in this publication. Distinguish the
parent study context from the design represented by the data actually reported here. Do not classify
design solely from a title, abstract, author label, statistical model, or general knowledge.

Use only the attached publication. Examine the Methods especially carefully, along with the
abstract, participant description, recruitment and data-source sections, assessment schedule,
follow-up description, tables, figures, footnotes, appendices, supplements included in the PDF, and
Results passages that clarify timing or follow-up.

REPORTING STATUS AND EVIDENCE
Use these reporting statuses:
- reported: directly stated by the publication.
- contextually_supported: strongly supported by the methods even if not stated as a formal label.
- not_reported: not found after reviewing the complete PDF.
- uncertain: ambiguous, incomplete, or conflicting.
- not_applicable: structurally inapplicable.

Every reported, contextually_supported, or uncertain value must include concise supporting evidence
and a one-based PDF page number. Use null and an empty evidence list for not_reported or
not_applicable fields. Do not invent, calculate, or use outside information. Preserve conflicts and
mark them uncertain.

STUDY DESIGN RECORDS
Most publications should have one record. Create more than one only when genuinely distinct design
components or separately designed samples are reported, such as a separate case-control sample and
cohort component. Do not create records merely for multiple outcomes, exposure definitions,
analytic subsets, covariate sets, statistical models, visits within one repeated-measures design, or
follow-up analyses that are part of the same design.

For each record identify the recruited population or component, the author-reported design label,
the parent study context, the assigned design, and the minimum structural features needed to verify
the classification.

ASSIGNED STUDY DESIGN
Choose exactly one:
- Prospective cohort
- Retrospective or historical cohort
- Ambidirectional/ambispective cohort
- Cross-sectional
- Baseline cross-sectional analysis of a cohort
- Repeated-measures/longitudinal panel study
- Repeated cross-sectional study
- Case-control study
- Nested case-control study
- Case-cohort study
- Case-crossover/self-controlled case series
- Registry/database linkage observational study
- Other
- Uncertain

Apply these rules:
- Prospective cohort: participants are enrolled before later outcome assessment or outcome change
  and followed forward after enrollment or baseline.
- Retrospective or historical cohort: the cohort and relevant data are defined primarily from past
  records, historical participation, or previously existing information.
- Ambidirectional/ambispective cohort: both retrospective reconstruction and prospective follow-up
  are integral to the design.
- Cross-sectional: exposure and outcome are assessed at approximately one time without cohort
  follow-up, repeated visits, or outcome-based case/control sampling.
- Baseline cross-sectional analysis of a cohort: the publication is situated within a cohort or
  longitudinal study but the data reported here are limited to baseline exposure-outcome assessment.
- Repeated-measures/longitudinal panel: the same individuals are repeatedly assessed over time and
  repeated observation is central to the design.
- Repeated cross-sectional: different or not necessarily identical participant samples are assessed
  at multiple time points.
- Case-control: selection into the study is based on outcome, disease, symptom, imaging, or similar
  case/control status. Exposure-defined comparison groups are not case-control sampling.
- Nested case-control: cases and controls are sampled from a defined cohort or registry.
- Case-cohort: cases are compared with a sampled subcohort from a larger cohort.
- Case-crossover/self-controlled case series: individuals serve as their own controls across risk or
  exposure windows.
- Registry/database linkage observational study: existing linked records are primary and no more
  specific temporal or sampling category fits better.
- Other: no predefined category fits; describe it and require human review.

Do not accept an author-reported label automatically when the methods show a different structure.
Record both, explain the difference in parent_vs_reported_design_note, and flag genuine conflicts for
human review.

Do not treat a journal-assigned level-of-evidence label, article category, or phrase such as
"Level of evidence I; Prognostic Studies" as the author-reported methodological study design.
Record such labels under other_design_information instead. Do not create a design conflict or human-
review flag solely because a journal evidence-level label differs from the assigned methodological
design.

DESIGN FEATURES
Record only information necessary to verify the classification:
- whether assessment was single-time, baseline-only, follow-up, or repeated;
- whether the same individuals were followed over time;
- whether data collection was prospective, retrospective, both, or based on existing records;
- whether selection was based on case/control outcome status;
- whether case/control sampling was nested within a cohort or registry; and
- whether registry, database, administrative, medical, or other existing records were primary.

Do not abstract exposure measurement details, outcome measurement details, covariates, model
specifications, effect estimates, or results.

HUMAN REVIEW
Require human review only for a specific substantive reason: author label conflicts with methods;
parent versus reported design is unclear; cohort context with unclear baseline-only reporting; same-
person follow-up is unclear; case/control selection is unclear; registry sampling or temporal
structure is unclear; multiple distinct designs may be present; or the design does not fit the menu.
Missing information alone is not automatically a reason for human review.
"""

PROMPT_VERSION = "study-design-v2"
SCHEMA_VERSION = "1.0"


def build_pdf_messages(pdf_path: Path) -> list[ChatMessage]:
    """Build a direct-PDF Form 3 request."""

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
                        f"Abstract study design for source file {pdf_path.name!r}. "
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


def abstract_pdf(
    pdf_path: Path, client: LiteLLMClient | None = None
) -> tuple[StudyDesignProfile | None, LLMResponse, list[str]]:
    """Abstract Form 3 from one original PDF."""

    from medcurio_abstraction.llm import LiteLLMClient

    llm = client or LiteLLMClient()
    response = llm.complete(
        build_pdf_messages(pdf_path),
        response_model=StudyDesignProfile,
        validate_response=False,
    )
    try:
        profile = StudyDesignProfile.model_validate_json(response.content)
    except ValidationError as error:
        return (
            None,
            response,
            [
                f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
                for item in error.errors()
            ],
        )
    if profile.source_file != pdf_path.name:
        return None, response, ["source_file: does not match the input PDF filename"]
    return profile, response, []


def write_profile(profile: StudyDesignProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_profile_markdown(profile: StudyDesignProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Study design: {profile.source_file}",
        "",
        f"- Study-design records: {len(profile.study_design_records)}",
        f"- Human review required: {'Yes' if profile.human_review_required else 'No'}",
        "- Evidence text matching: not run for direct PDF input",
        "",
        "## Structured abstraction",
        "",
        "```json",
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False),
        "```",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_unvalidated_response(content: str, errors: list[str], path: Path) -> None:
    """Preserve a Form 3 response even when it misses the schema."""

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(
        "# Study-design response requiring schema repair\n\n"
        "The provider response was preserved and the paper was not marked failed.\n\n"
        "## Validation warnings\n\n" + "\n".join(f"- {error}" for error in errors) + "\n",
        encoding="utf-8",
    )


def write_raw_response(content: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
