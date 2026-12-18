"""Schema, prompt, and output helpers for Form 7 analytic study design."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, ValidationError

if TYPE_CHECKING:
    from medcurio_abstraction.llm import ChatMessage, LiteLLMClient, LLMResponse


class AnalyticStudyDesignRecord(BaseModel):
    """One flat record for one materially distinct analytic design structure."""

    model_config = ConfigDict(extra="forbid")

    family_publication_code: str
    source_file: str
    publication_title: str
    publication_year: str
    analytic_study_design_record_number: int = Field(ge=1)
    assigned_analytic_study_design: str
    other_analytic_design_information: str
    relationship_to_parent_study_design: str
    reason_analytic_design_differs_from_parent_study_design: str
    exposure_outcome_timing: str
    number_of_analytic_time_points: str
    unit_of_analytic_observation: str
    notes: str


class AnalyticStudyDesignProfile(BaseModel):
    """All distinct Form 7 analytic design structures for one publication."""

    model_config = ConfigDict(extra="forbid")

    analytic_study_design_records: list[AnalyticStudyDesignRecord]


SYSTEM_PROMPT = """You abstract Form 7 analytic study design from scientific publications.

Review the complete attached PDF and return only one JSON object matching the supplied schema. Do
not return Markdown, commentary, candidate passages, intermediate steps, or reasoning.

PURPOSE
Classify the design structure used for each exposure-outcome analysis. The analytic study design is
the design of the analysis, not the design used to recruit or assemble participants. It may be the
same as the parent study design or may differ. For example, a prospective cohort can support a
baseline-only cross-sectional exposure-outcome analysis.

Form 3 conceptually supplies the validated parent Study Design record. Do not automatically copy a
parent design label into the analytic design. Determine the structure actually used by the reported
exposure-outcome analysis. Use only information reported in the attached publication. Review the
full PDF, especially Methods, Study Design, Participants, Assessments, Statistical Analysis, Results
tables, footnotes, figure notes, supplements, and appendices. Model descriptions may clarify timing
and observation structure, but do not abstract model type, coefficients, standard errors, confidence
intervals, p-values, covariates, significance, or results.

RECORD BOUNDARY
Create one record for each materially distinct analytic design structure. Create separate records,
for example, when one publication reports both a baseline cross-sectional exposure-outcome analysis
and a longitudinal follow-up exposure-outcome analysis.

Do not create separate records merely for different exposures, exposure representations, outcomes,
outcome representations, analytic populations, subgroup analyses, covariate sets, statistical
models, sensitivity analyses, effect estimates, results, or different names for the same design
structure. Repeated observations of the same individuals within one longitudinal structure remain
one record. Number genuine records sequentially starting at 1.

ASSIGNED ANALYTIC STUDY DESIGN
Choose exactly one primary value:
- Prospective cohort
- Retrospective or historical cohort
- Ambidirectional / ambispective cohort
- Cross-sectional
- Baseline cross-sectional analysis of a cohort
- Repeated-measures / longitudinal panel study
- Repeated cross-sectional study
- Case-control study
- Nested case-control study
- Case-cohort study
- Case-crossover / self-controlled case series
- Registry/database linkage observational study
- Other 1: <reported design>
- Other 2: <reported design>
- Other 3: <reported design>
- Uncertain: <brief explanation>
- Not Reported
- Not Applicable

Assign the category from the analytic structure, not the parent label or the name of a statistical
model. Apply these rules:
- Prospective cohort: exposure is established before a later outcome assessment and follow-up is
  central to the exposure-outcome analysis.
- Retrospective or historical cohort: the analytic cohort and temporal exposure-outcome structure
  rely primarily on past records or historically reconstructed information.
- Ambidirectional / ambispective cohort: retrospective reconstruction and prospective follow-up are
  both integral to the analysis.
- Cross-sectional: exposure and outcome are analyzed at approximately one time without relying on a
  parent cohort context, repeated follow-up, or outcome-based case/control sampling.
- Baseline cross-sectional analysis of a cohort: the parent study is a cohort or longitudinal study,
  but the exposure-outcome analysis uses only baseline data or a baseline-only association.
- Repeated-measures / longitudinal panel study: the same individuals contribute repeated exposure
  and/or outcome observations over time and that repetition is central to the analysis.
- Repeated cross-sectional study: different or not necessarily identical samples are assessed at
  multiple time points.
- Case-control study: participant selection or comparison is defined by outcome/case status.
  Exposure-defined groups are not case-control sampling.
- Nested case-control study: cases and controls are sampled from a defined parent cohort or registry.
- Case-cohort study: cases are compared with a sampled subcohort from a larger cohort.
- Case-crossover / self-controlled case series: individuals serve as their own controls across
  exposure or risk windows.
- Registry/database linkage observational study: linked registry, administrative, clinical, athlete,
  or other existing records are the primary analytic structure and no more specific category fits.

Do not classify an analysis as Cross-sectional solely because each participant contributes one
analytic record, because the outcome is assessed once, or because outcome change is not analyzed.
Cross-sectional requires exposure and outcome to be assessed at approximately the same analytic
time. A single outcome assessment does not erase temporal ordering between an earlier exposure and
a later outcome.

When exposure is reconstructed from an earlier historical period or existing records and paired
with an outcome assessed afterward, classify the analysis as Retrospective or historical cohort
when that temporal exposure-outcome ordering defines the analysis, even if each participant has
only one outcome assessment and contributes one final analytic record.

Use other_analytic_design_information only when Other is selected or the analytic design is
ambiguous, mixed, or not fully captured by the primary value. Otherwise use Not Applicable.

RELATIONSHIP TO PARENT STUDY DESIGN
Choose one:
- Same as parent study design
- Differs from parent study design
- Unclear whether same or different
- Other 1: <reported relationship>
- Other 2: <reported relationship>
- Other 3: <reported relationship>
- Uncertain: <brief explanation>
- Not Reported
- Not Applicable

Use Same only when the exposure-outcome analysis uses the same design structure as the validated or
clearly reported parent study. Use Differs when the analysis uses a different structure, such as:
- Baseline-only analysis of a cohort
- Single follow-up analysis
- Longitudinal follow-up analysis
- Repeated-measures analysis
- Nested case-control analysis
- Case/control comparison within a broader cohort
- Registry/database analysis within a broader study
- Cross-sectional analysis within a longitudinal study

When the relationship is Same, set reason_analytic_design_differs_from_parent_study_design to Not
Applicable. When it Differs, describe the structural difference concisely. When the parent design or
relationship cannot be determined, use Unclear or Uncertain and explain the limitation without
inventing a parent design.

Before returning each record, check consistency among assigned_analytic_study_design,
relationship_to_parent_study_design, exposure_outcome_timing, number_of_analytic_time_points, and
unit_of_analytic_observation. If the assigned analytic design differs from the validated or clearly
supported parent design, do not select Same as parent study design. If the relationship is Same, the
assigned design must match the parent design structure. Resolve contradictions using the reported
assessment schedule and analytic structure; use Uncertain when they cannot be resolved.

EXPOSURE-OUTCOME TIMING
Choose one primary value:
- Exposure and outcome assessed at approximately the same time
- Exposure preceded later outcome assessment
- Retrospective exposure paired with current outcome assessment
- Retrospective exposure paired with later outcome assessment
- Exposure and/or outcome assessed repeatedly over time
- Exposure window overlapped outcome assessment period
- Timing unclear
- Other 1: <reported timing>
- Other 2: <reported timing>
- Other 3: <reported timing>
- Uncertain: <brief explanation>
- Not Reported
- Not Applicable

Do not infer temporal ordering solely from an exposure name, outcome name, regression direction, or
causal language. Use the reported assessment schedule, exposure window, and analysis description.
When several timing relationships occur within one design structure, select the best overall value
and clarify materially relevant variation in notes rather than creating records based only on timing
differences that do not change the design structure.

NUMBER OF ANALYTIC TIME POINTS
Use one of:
- One time point
- Two time points
- Three or more time points
- Repeated time points, number not reported
- Not Reported
- Uncertain: <brief explanation>
- Not Applicable

Count only time points used in the exposure-outcome analysis. Do not count visits available in the
parent study but unused by the analysis. A single analytic association may use exposure measured at
one time and outcome measured later; this generally involves two analytic time points even if each
participant contributes one final analytic record. Repeated questionnaires, visits, or sessions may
be repeated time points when they are used as repeated observations in the analysis.

UNIT OF ANALYTIC OBSERVATION
Choose one primary value:
- One observation per participant
- Repeated observations within participant
- Participant-level case/control comparison
- Group-level comparison
- Registry or database record
- Visit-level observation
- Assessment-level observation
- Exposure event-level observation
- Other 1: <reported unit>
- Other 2: <reported unit>
- Other 3: <reported unit>
- Uncertain: <brief explanation>
- Not Reported
- Not Applicable

Use one observation per participant when each participant contributes one analytic record, even if
that record combines exposure and outcome information from different times. Use repeated
observations within participant when multiple within-person observations are directly modeled or
compared over time. Do not confuse outcome variables, imaging regions, test scores, exposure events,
or statistical-model rows with the analytic unit.

NOTES
Use notes only for ambiguity, conflicting design descriptions, unclear parent-design relationship,
timing variation within one design, unclear time points, unclear analytic unit, or concise
information needed to link a record to a distinct exposure-outcome design structure. Do not
summarize the publication, list every exposure or outcome, describe statistical models, or report
results. Do not use notes to justify creating records that differ only by exposure, outcome,
covariates, models, or results.

GENERAL RESPONSE RULES
1. Every field is required. Never return null, blank strings, or an empty records list.
2. Use exactly Not Reported when relevant information was not found after full review.
3. Use Uncertain: <brief explanation> for ambiguity, incomplete information, or conflict.
4. Use exactly Not Applicable only when a field is structurally irrelevant.
5. Keep values concise and table-ready. Preserve reported structural details but exclude results.
6. Copy the exact source filename and repeat identification fields in every record. Use the supplied
   FF-PP code when available; otherwise use Not Reported. Report title and year.

FINAL OUTPUT
Return one wrapper object containing analytic_study_design_records. Each item must be one flat record
with every schema field. Do not return a nested audit schema, evidence excerpts, status objects,
candidate passages, analytic population details, exposure/outcome representations, model
specifications, effect estimates, or results.
"""

PROMPT_VERSION = "analytic-study-design-v2"
SCHEMA_VERSION = "1.0"


def build_pdf_messages(pdf_path: Path) -> list[ChatMessage]:
    """Build a direct-PDF Form 7 request."""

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
                        f"Abstract Form 7 analytic study design for source file {pdf_path.name!r}. "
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
) -> tuple[AnalyticStudyDesignProfile | None, LLMResponse, list[str]]:
    """Abstract Form 7 from one original PDF."""

    from medcurio_abstraction.llm import LiteLLMClient

    llm = client or LiteLLMClient()
    response = llm.complete(
        build_pdf_messages(pdf_path),
        response_model=AnalyticStudyDesignProfile,
        validate_response=False,
    )
    try:
        profile = AnalyticStudyDesignProfile.model_validate_json(response.content)
    except ValidationError as error:
        return (
            None,
            response,
            [
                f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
                for item in error.errors()
            ],
        )
    if not profile.analytic_study_design_records:
        return None, response, ["analytic_study_design_records: at least one record is required"]
    mismatches = [
        index
        for index, record in enumerate(profile.analytic_study_design_records, start=1)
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


def write_profile(profile: AnalyticStudyDesignProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_profile_markdown(profile: AnalyticStudyDesignProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    source_file = profile.analytic_study_design_records[0].source_file
    lines = [
        f"# Analytic study design: {source_file}",
        "",
        f"- Analytic-design records: {len(profile.analytic_study_design_records)}",
        "",
        "## Structured abstraction",
        "",
        "```json",
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False),
        "```",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_unvalidated_response(content: str, errors: list[str], path: Path) -> None:
    """Preserve a Form 7 response even when it misses the schema."""

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(
        "# Analytic-study-design response requiring schema repair\n\n"
        "The provider response was preserved and the paper was not marked failed.\n\n"
        "## Validation warnings\n\n" + "\n".join(f"- {error}" for error in errors) + "\n",
        encoding="utf-8",
    )


def write_raw_response(content: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
