"""Schema, prompt, and output helpers for Form 6 analytic population."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, ValidationError

if TYPE_CHECKING:
    from medcurio_abstraction.llm import ChatMessage, LiteLLMClient, LLMResponse


class AnalyticPopulationProfile(BaseModel):
    """One flat, publication-level Form 6 analytic-population record."""

    model_config = ConfigDict(extra="forbid")

    family_publication_code: str
    source_file: str
    publication_title: str
    publication_year: str
    analytic_population_sample_size: str
    relationship_to_recruited_population: list[str]
    analytic_population_data_definition: str
    missing_exposure_data: str
    missing_outcome_data: str
    missing_covariate_data: str
    incomplete_or_invalid_assessment_data: str
    imaging_biomarker_or_test_availability_restriction: str
    subgroup_restriction: str
    notes: str


SYSTEM_PROMPT = """You abstract Form 6 analytic population from scientific publications.

Review the complete attached PDF and return only one JSON object matching the supplied schema. Do
not return Markdown, commentary, candidate passages, intermediate steps, or reasoning.

PURPOSE AND RECORD BOUNDARY
Document the broad analytic population used in exposure-outcome analyses after general post-
recruitment analytic exclusions or restrictions were applied. Return exactly one flat publication-
level Analytic Population record.

The recruited population is conceptually defined in Form 2. Do not re-abstract recruitment source,
recruitment method, eligibility criteria, exclusions applied before enrollment, recruitment flow,
or the recruited population profile. Do not abstract analytic study design, exposure or outcome
representation, statistical model type, covariates themselves, effect estimates, statistical
significance, or results.

Use only information reported in the attached publication. Review the complete PDF, especially
Methods, Participants, Statistical Analysis, Results tables, sample-flow descriptions, table and
figure notes, included supplements, and appendices. Do not infer, calculate, subtract, combine, or
derive an analytic sample size or exclusion count that is not reported.

ONE BROAD ANALYTIC POPULATION
Identify the most general analytic population used for exposure-outcome analyses. Do not create
additional records for different exposures, outcomes, representations, covariate sets, statistical
models, results, visits, or outcome-specific missingness. If different outcomes have different
available sample sizes or exclusions, retain the broad analytic population in the structured fields
and document the outcome-specific differences in notes.

If materially different participant subsets are analyzed separately, such as males and females,
active and former players, or soccer and control groups, keep one record. Document the subgroup
restriction and explain the subsets and their reported sample sizes in notes. If the same broad
population is also analyzed overall, retain the overall broad sample size.

Do not document exposure-defined groups, heading thresholds, median splits, tertiles, quartiles,
exposure categories, or other exposure representations anywhere in Form 6, including notes and
subgroup_restriction. These belong in the Exposure Representation form. An exposure-defined analysis
group is not a participant-characteristic subgroup restriction.

ANALYTIC POPULATION SAMPLE SIZE
Report the sample size of the broad analytic population before outcome-specific missing-data
exclusions. When several sample sizes are reported, use the broadest explicitly reported sample that
defines the exposure-outcome analytic dataset. Preserve the reported denominator or population in
the value when needed for clarity.

If only outcome-specific or model-specific sample sizes are reported and no broad analytic sample
size is provided, use Not Reported and document those reported sizes in notes. Do not calculate a
sample size from participant-flow numbers, group counts, percentages, table cells, or subtraction
unless the publication explicitly provides that calculation.

RELATIONSHIP TO RECRUITED POPULATION
Select all applicable values:
- Same as the recruited population
- Subset of the recruited population
- Subset defined by sex/gender
- Subset defined by age
- Subset defined by active or former player status
- Subset defined by level of play
- Subset defined by playing position
- Subset defined by case/control status
- Combined analytic sample derived from more than one recruited population
- Other 1: <reported relationship>
- Other 2: <reported relationship>
- Other 3: <reported relationship>
- Uncertain: <brief explanation>
- Not Reported
- Not Applicable

Use Same as the recruited population when the publication explicitly states or unambiguously shows
that the complete recruited/enrolled population formed the broad analytic sample with no general
post-recruitment restriction. Do not select it solely because two independently reported numbers
happen to be equal. Select Subset of the recruited population together with any applicable specific
subset value. Use Combined analytic sample when the analysis joins participants from more than one
separately recruited population.

ANALYTIC POPULATION DATA DEFINITION
Concisely describe the population or data restriction defining the broad analytic sample, using the
publication's wording where possible. Examples include data from a single visit, baseline-only
sample, complete exposure and outcome data, complete covariate data, usable imaging data, available
biomarker data, completed cognitive testing, sex-stratified analyses, case/control comparisons, or
another analytic restriction. Use Not Reported when the analytic dataset is not described. Use
Uncertain and explain conflicting or incomplete descriptions in notes.

Describe only post-recruitment analytic restrictions or the general data availability defining the
analytic dataset. Do not repeat recruitment eligibility criteria, enrollment requirements, level of
play, minimum participation requirements, team or roster eligibility, recruitment setting, or other
Form 2 information merely to describe the participants. When the analytic population is the same as
the recruited population and no post-recruitment restriction is reported, use a concise definition
such as "Same recruited population used for exposure-outcome analyses" and include only explicitly
reported general analytic data requirements, if any.

GENERAL POST-RECRUITMENT EXCLUSIONS OR RESTRICTIONS
For each field, report a concise description of the general post-recruitment exclusion or
restriction and any explicitly reported number. Use Not Reported when no applicable general
exclusion or restriction is reported. Do not place recruitment eligibility criteria or exclusions
applied before enrollment in these fields.

- missing_exposure_data: missing, incomplete, invalid, or unavailable exposure information.
- missing_outcome_data: missing, incomplete, invalid, or unavailable outcome information only when
  it defines the broad analytic population. Put outcome-specific missingness in notes instead.
- missing_covariate_data: missing, incomplete, invalid, or unavailable covariate information. Do not
  list or abstract the covariate set itself.
- incomplete_or_invalid_assessment_data: incomplete tests or questionnaires, invalid assessment,
  failed quality control, artifacts, or otherwise unusable assessment data.
- imaging_biomarker_or_test_availability_restriction: restriction to available or usable imaging,
  biomarkers, laboratory data, cognitive testing, clinical assessment, or another test. Put a
  restriction applying only to a particular outcome in notes instead.
- subgroup_restriction: restriction or stratification by sex/gender, age, active/former status,
  level of play, playing position, case/control status, or another participant characteristic. If
  subgroup analyses coexist with an overall analysis, document that fact in notes.

Use subgroup_restriction only for restrictions or stratification based on participant
characteristics, such as sex/gender, age, active/former status, level of play, playing position,
case/control status, or prior-injury status. If participant-characteristic stratification appears
only in selected outcome-specific models and does not redefine the broad analytic population, state
that concisely without describing the models, exposure representations, effect estimates, or
results. Do not use Not Reported in subgroup_restriction when the notes describe a reported
participant-characteristic restriction or stratification.

Do not duplicate the same exclusion across several fields merely because it could fit more than one.
Use the single most specific field and use notes only if clarification is necessary.

NOTES
Use notes only for outcome-specific exclusions or missingness, outcome- or model-specific sample-size
differences, materially different analyzed subgroups, conflicting sample sizes, ambiguity, or other
information necessary to connect the broad analytic population to the reported exposure-outcome
analyses. Do not summarize the publication, repeat structured fields, list statistical results, or
create model-by-model abstractions.

When participant-characteristic stratification is relevant only to selected analyses, describe only
the characteristic, the affected outcome when needed, and whether it changed the broad analytic
population. Do not name or describe the regression family, statistical model type, adjustment set,
effect measure, or analysis procedure. For example: "Prior-head-injury stratification applied only
to selected postconcussion-symptom analyses and did not redefine the broad analytic population."

GENERAL RESPONSE RULES
1. Every field is required. Never return null, a blank string, or an empty list.
2. Use exactly Not Reported when no relevant information was found after reviewing the full PDF.
3. Use Uncertain: <brief explanation> when information is ambiguous, incomplete, or conflicting.
4. Use exactly Not Applicable only when a field is structurally irrelevant or explicitly does not
   apply.
5. For relationship_to_recruited_population, return ["Not Reported"] when the relationship cannot
   be determined.
6. Keep values concise and table-ready while retaining details necessary to interpret denominators,
   subgroup restrictions, or ambiguity.
7. Copy the exact source filename. Use the supplied FF-PP code when available; otherwise use Not
   Reported. Report the publication title and year.

FINAL OUTPUT
Return exactly one flat JSON object containing every schema field. Do not return a wrapper array,
nested audit schema, evidence excerpts, status objects, candidate passages, recruitment abstraction,
model-specific records, effect estimates, or results.
"""

PROMPT_VERSION = "analytic-population-v3"
SCHEMA_VERSION = "1.0"


def build_pdf_messages(pdf_path: Path) -> list[ChatMessage]:
    """Build a direct-PDF Form 6 request."""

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
                        f"Abstract Form 6 analytic population for source file {pdf_path.name!r}. "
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
) -> tuple[AnalyticPopulationProfile | None, LLMResponse, list[str]]:
    """Abstract Form 6 from one original PDF."""

    from medcurio_abstraction.llm import LiteLLMClient

    llm = client or LiteLLMClient()
    response = llm.complete(
        build_pdf_messages(pdf_path),
        response_model=AnalyticPopulationProfile,
        validate_response=False,
    )
    try:
        profile = AnalyticPopulationProfile.model_validate_json(response.content)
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


def write_profile(profile: AnalyticPopulationProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_profile_markdown(profile: AnalyticPopulationProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Analytic population: {profile.source_file}",
        "",
        f"- Broad analytic population size: {profile.analytic_population_sample_size}",
        "",
        "## Structured abstraction",
        "",
        "```json",
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False),
        "```",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_unvalidated_response(content: str, errors: list[str], path: Path) -> None:
    """Preserve a Form 6 response even when it misses the schema."""

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(
        "# Analytic-population response requiring schema repair\n\n"
        "The provider response was preserved and the paper was not marked failed.\n\n"
        "## Validation warnings\n\n" + "\n".join(f"- {error}" for error in errors) + "\n",
        encoding="utf-8",
    )


def write_raw_response(content: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
