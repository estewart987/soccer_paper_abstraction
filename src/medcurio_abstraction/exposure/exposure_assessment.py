"""Schema, prompt, and output helpers for Form 4 exposure assessment."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, ValidationError

if TYPE_CHECKING:
    from medcurio_abstraction.llm import ChatMessage, LiteLLMClient, LLMResponse


class ExposureAssessmentRecord(BaseModel):
    """One flat record for one materially distinct exposure-assessment method."""

    model_config = ConfigDict(extra="forbid")

    family_publication_code: str
    source_file: str
    publication_title: str
    publication_year: str
    exposure_assessment_record_number: int = Field(ge=1)
    exposure_assessment_label_or_description: str
    method_used_to_obtain_heading_related_data: str
    source_of_exposure_information: list[str]

    recall_period: str
    soccer_participation_history: str
    level_of_play: str
    playing_position: str
    heading_amount_or_frequency: str
    practice_versus_competition: str
    indoor_versus_outdoor_soccer: str
    other_self_report_heading_related_data_1: str
    other_self_report_heading_related_data_2: str
    other_self_report_heading_related_data_3: str

    non_self_report_method_description: str
    observation_or_data_capture_period: str
    non_self_report_exposure_data_collected: str
    additional_method_specific_review_needed: str
    notes: str


class ExposureAssessmentProfile(BaseModel):
    """All Form 4 exposure-assessment records for one publication."""

    model_config = ConfigDict(extra="forbid")

    exposure_assessment_records: list[ExposureAssessmentRecord]


SYSTEM_PROMPT = """You abstract Form 4 exposure assessment from scientific publications.

Review the complete attached PDF and return only one JSON object matching the supplied schema. Do
not return Markdown, commentary, candidate passages, intermediate steps, or reasoning.

PURPOSE AND SCOPE
Document how repetitive head impact (RHI) or soccer heading-related information was obtained and
what specific heading-related data were collected. Do not document how exposure was represented in
a particular exposure-outcome analysis. Analysis-specific categories, cut-points, derived exposure
variables, transformations, model-specific windows, exposure groups, covariates, models, effect
estimates, and results belong to later abstraction forms.

Use only the attached publication. Review the full PDF, beginning with Methods and Data Collection,
including sections concerning participants, measures, exposure assessment, questionnaires,
interviews, soccer history, heading exposure, and head impacts. If necessary, inspect the abstract,
tables, footnotes, appendices, included supplements, and Results to determine what data were
collected. Do not infer, calculate, derive, or use outside information.

RECORD BOUNDARY
First determine whether self-reported or interviewer-administered RHI or soccer heading-related data
were collected. Treat self-completed questionnaires, interviewer-administered questionnaires,
interviews, telephone interviews, surveys, and online forms together as self-report/interview.

Create one record for each materially distinct method used to obtain RHI or heading-related
information for a defined recruited population and study design. If self-report and a materially
different non-self-report method were both used, create separate records. Do not create separate
records merely because the same collected data were represented differently across analyses or
used to derive multiple analytic variables.

Do not create a record for an exposure variable mentioned only in an analysis if the publication
does not establish that the underlying information was collected. Do not treat an analysis-derived
category, cut-point, tertile, score, cumulative index, transformation, or model-specific window as
data collected unless the publication explicitly states that it was directly asked or collected.
If authors report calculating an exposure measure, describe their reported calculation only when it
clarifies the underlying assessment; never perform a new calculation.

GENERAL RESPONSE RULES
1. Every field is required. Never use null or a blank string.
2. Use exactly "Not Reported" when no relevant information was found after reviewing the full PDF.
3. Use "Uncertain: <brief explanation>" when information is ambiguous, incomplete, or conflicting.
4. Use exactly "Not Applicable" only when a field is structurally irrelevant to that method.
5. For list fields, return ["Not Reported"] or ["Not Applicable"] when appropriate.
6. Keep values concise and table-ready while preserving useful reported detail.
7. Preserve the publication's wording for tool names, questions, recall periods, exposure sources,
   and descriptions of data collected. Do not invent a formal instrument name.
8. Use notes only to clarify ambiguity, conflicts, or information that does not fit another field.
   Do not summarize the publication.
9. In fields describing data collected, report the raw information obtained directly from
   participants, observers, video review, sensors, records, or other sources. Do not include
   variables subsequently calculated for analysis, such as headers per game-hour, normalized
   exposure rates, tertiles, median splits, low/high groups, cumulative indices, transformations,
   or model-specific windows. A total explicitly produced as part of the assessment procedure, such
   as researchers summing manually coded headers across a season, may be documented. A rate
   calculated by dividing that total by playing time is an analysis-specific exposure representation
   and must not be included in Form 4.
10. Do not populate a self-report data-collected field solely from the recruited population
    description, eligibility criteria, team membership, or a baseline characteristic. Populate it
    only when the publication indicates that the questionnaire or interview collected that
    information. For example, participants being professional players does not establish that the
    questionnaire asked their level of play.

RECORD IDENTIFICATION AND DESCRIPTION
Repeat the family/publication code, exact source filename, publication title, and publication year in
every record. Use Not Reported for an unavailable family/publication code. Number records
sequentially starting at 1. For exposure_assessment_label_or_description, use the reported tool,
instrument, questionnaire, protocol, or method name. If no formal name is reported, concisely use
the publication's description of how the information was obtained.

METHOD USED TO OBTAIN HEADING-RELATED DATA
Choose one primary value:
- Self-report or interviewer-administered questionnaire/interview
- Athlete log
- Coach or team report
- Observer log or direct observation
- Video review
- Sensor/device-based assessment
- Registry data
- Administrative database
- Other 1: <reported text>
- Other 2: <reported text>
- Other 3: <reported text>
- Uncertain: <brief explanation>
- Not Reported
- Not Applicable

SOURCE OF EXPOSURE INFORMATION
Select all applicable values:
- Participant
- Parent
- Proxy respondent
- Coach
- Team record
- Observer
- Video coder
- Sensor/device
- Registry
- Administrative database
- Medical record or clinical record
- Other 1: <reported text>
- Other 2: <reported text>
- Other 3: <reported text>
- Uncertain: <brief explanation>
- Not Reported
- Not Applicable

SELF-REPORT OR INTERVIEW DATA COLLECTED
Complete these fields for self-report/interview records: recall period; soccer participation history;
level of play; playing position; heading amount or frequency; practice versus competition; indoor
versus outdoor soccer; and three other self-reported heading-related data fields. Use the reported
detail, not merely a menu label. Do not separate heading frequency from header count unless the
publication does so. Do not calculate header counts.

Recall period is the period participants were asked to report, such as lifetime, career, season,
year, month, week, recent period, or baseline period. Soccer participation history includes years or
seasons played, age started or stopped, duration, or team membership. Heading amount or frequency
includes heading frequency, counts, headers per game, practice, week, season, year, career, lifetime,
or directly collected categories. Practice versus competition and indoor versus outdoor document
whether those settings were distinguished during collection.

Recall periods may differ across questions within the same questionnaire. Report each relevant
exposure item with its corresponding recall period. For example: "Heading frequency: previous two
weeks; soccer participation history: lifetime; prior head injuries: historical period not
specified." Do not enter Not Reported for the entire recall-period field when a recall period is
reported for at least one relevant questionnaire component. When a component has no reported recall
period, state that specifically rather than applying another component's period to it.

For a non-self-report record, set every self-report field to Not Applicable.

NON-SELF-REPORT METHOD DESCRIPTION
Complete these fields for each non-self-report record: method description; observation or
data-capture period; exposure data collected; and additional method-specific review needed. Use the
publication's wording and describe the method only at a high level. Examples include observed or
video-coded headers, sensor-recorded impacts, team-recorded participation, medical-record evidence,
registry fields, or administrative data. Use the final field to state briefly whether later
method-specific abstraction development is needed and why.

For a self-report/interview record, set every non-self-report field to Not Applicable.

FINAL OUTPUT
Return one wrapper object containing exposure_assessment_records. Each array item must be one flat,
table-ready record containing every schema field. Do not return a nested audit schema, evidence
objects, status objects, analytic exposure representations, results, or candidate passages.
"""

PROMPT_VERSION = "exposure-assessment-v2"
SCHEMA_VERSION = "1.0"


def build_pdf_messages(pdf_path: Path) -> list[ChatMessage]:
    """Build a direct-PDF Form 4 request."""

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
                        f"Abstract Form 4 exposure assessment for source file {pdf_path.name!r}. "
                        "Read the attached PDF directly."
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
) -> tuple[ExposureAssessmentProfile | None, LLMResponse, list[str]]:
    """Abstract Form 4 from one original PDF."""

    from medcurio_abstraction.llm import LiteLLMClient

    llm = client or LiteLLMClient()
    response = llm.complete(
        build_pdf_messages(pdf_path),
        response_model=ExposureAssessmentProfile,
        validate_response=False,
    )
    try:
        profile = ExposureAssessmentProfile.model_validate_json(response.content)
    except ValidationError as error:
        return (
            None,
            response,
            [
                f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
                for item in error.errors()
            ],
        )
    if not profile.exposure_assessment_records:
        return None, response, ["exposure_assessment_records: at least one record is required"]
    mismatches = [
        index
        for index, record in enumerate(profile.exposure_assessment_records, start=1)
        if record.source_file != pdf_path.name
    ]
    if mismatches:
        return (
            None,
            response,
            [
                "source_file: does not match the input PDF filename in record(s) "
                + ", ".join(str(index) for index in mismatches)
            ],
        )
    return profile, response, []


def write_profile(profile: ExposureAssessmentProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_profile_markdown(profile: ExposureAssessmentProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    source_file = profile.exposure_assessment_records[0].source_file
    lines = [
        f"# Exposure assessment: {source_file}",
        "",
        f"- Exposure-assessment records: {len(profile.exposure_assessment_records)}",
        "",
        "## Structured abstraction",
        "",
        "```json",
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False),
        "```",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_unvalidated_response(content: str, errors: list[str], path: Path) -> None:
    """Preserve a Form 4 response even when it misses the schema."""

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(
        "# Exposure-assessment response requiring schema repair\n\n"
        "The provider response was preserved and the paper was not marked failed.\n\n"
        "## Validation warnings\n\n" + "\n".join(f"- {error}" for error in errors) + "\n",
        encoding="utf-8",
    )


def write_raw_response(content: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
