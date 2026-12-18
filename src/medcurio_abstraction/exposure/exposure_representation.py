"""Schema, prompt, and output helpers for Form 8 exposure representation."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, ValidationError

if TYPE_CHECKING:
    from medcurio_abstraction.llm import ChatMessage, LiteLLMClient, LLMResponse


class ExposureRepresentationRecord(BaseModel):
    """One distinct analytic representation of an RHI or heading exposure."""

    model_config = ConfigDict(extra="forbid")

    family_publication_code: str
    source_file: str
    publication_title: str
    publication_year: str
    exposure_representation_record_number: int = Field(ge=1)
    exposure_measure_or_construct_represented: str
    exposure_representation_type: str
    reference_or_comparison_group: str
    exposure_window_represented: str
    timing_of_exposure_relative_to_outcomes: str
    number_of_exposure_categories: str
    category_labels_or_values: str
    cut_points_or_thresholds: str
    derivation_method: str
    components_used_to_derive_exposure_representation: str
    transformation_or_scaling: str
    notes: str


class ExposureRepresentationProfile(BaseModel):
    """All distinct Form 8 exposure representations for one publication."""

    model_config = ConfigDict(extra="forbid")

    exposure_representation_records: list[ExposureRepresentationRecord]


SYSTEM_PROMPT = """You abstract Form 8 exposure measure representation from scientific publications.

Review the complete attached PDF and return only one JSON object matching the supplied schema. Do
not return Markdown, commentary, candidate passages, intermediate reasoning, evidence excerpts, or
results.

PURPOSE AND SCOPE
Document how RHI or soccer-heading exposure data were represented analytically in exposure-outcome
analyses. This is not Form 4 exposure assessment: do not merely list how exposure was collected or
which exposure data were available. Include a measure only when it was used as an exposure variable
in an exposure-outcome analysis. Do not abstract analytic population, analytic study design, outcome
representation, model type, covariates, effect estimates, confidence intervals, p-values,
significance, or results.

Use only reported information. Do not calculate cut-points, categories, scores, transformations, or
timing. Review Methods, Measures, Exposure Assessment, Statistical Analysis, Results tables, table
footnotes, figures, captions, supplements, and model descriptions as needed.

RECORD BOUNDARY
Create one record for each distinct analytic exposure representation. A representation is distinct
when its exposure construct, analytic form, time window, category structure, cut-points, derivation,
transformation, or scaling differs. Examples include continuous heading count, binary high/low
heading exposure, ordered exposure categories, lifetime exposure, recent exposure, years of play,
cumulative indices, position proxies, practice or competition exposure, sensor-derived impacts, and
video-coded headers.

Do not create separate records solely because the same representation is reused with different
outcomes, analytic populations, analytic designs, covariates, models, sensitivity analyses, or
results. Do not create both a generic record and a more specific duplicate for the same variable.
However, create separate records when the same underlying assessment is analyzed in genuinely
different forms, such as continuous and categorical, or over past-two-week and past-year windows.
Number genuine records sequentially starting at 1.

Do not treat concussion history, TBI history, secondary head-injury measures, or non-heading head
impacts as the primary RHI exposure unless the publication actually uses them as the RHI or soccer-
heading exposure variable in an exposure-outcome analysis. Exclude variables used only as
covariates or descriptive characteristics.

EXPOSURE MEASURE OR CONSTRUCT REPRESENTED
Name the analyzed RHI or heading construct using the publication's wording where possible, such as
heading frequency, number of headers, cumulative heading exposure, years or seasons of soccer play,
level of play, playing position, head-impact count, or another reported construct. Keep it concise.

EXPOSURE REPRESENTATION TYPE
Select all applicable concepts in one concise value, preserving useful publication wording:
- Continuous
- Binary contrast
- Nominal categorical
- Ordinal categorical
- Count
- Rate
- Cumulative score or index
- Duration
- Frequency
- Intensity
- Exposure group
- Position-based proxy
- Years or seasons of play
- Quantiles
- Tertiles
- Quartiles
- Other 1: <text>; Other 2: <text>; Other 3: <text>
- Uncertain: <brief explanation>
- Not Reported
- Not Applicable

For example, a continuously modeled number of headers may be "Continuous; Count". A low/middle/high
frequency grouping may be "Ordinal categorical; Frequency; Exposure group". Do not confuse the
measurement method with the analytic representation.

REFERENCE OR COMPARISON GROUP
Report the reference, comparison, unexposed, or low-exposure group when applicable. For a continuous
representation without such a group, use Not Applicable. For a categorical representation whose
reference is unclear, use Uncertain: <brief explanation>.

EXPOSURE WINDOW REPRESENTED
Select the applicable concept and preserve a reported specific window in the same concise value:
- Lifetime; Career; Season; Year; Month; Week; Recent period; Baseline period; Match; Practice;
  Competition; Follow-up interval; Cumulative historical period
- Other 1: <text>; Other 2: <text>; Other 3: <text>
- Uncertain: <brief explanation>; Not Reported; Not Applicable
Examples: "Recent period: previous two weeks", "Year: past 12 months", "Season: 2016-2017".

TIMING OF EXPOSURE RELATIVE TO OUTCOMES
Choose one primary value:
- Exposure preceded outcome assessment
- Exposure and outcome assessed at approximately the same time
- Exposure window overlapped outcome assessment period
- Exposure followed outcome assessment
- Retrospective exposure paired with current outcome assessment
- Retrospective exposure paired with later outcome assessment
- Repeated exposure and outcome assessed over time
- Other 1: <text>; Other 2: <text>; Other 3: <text>
- Uncertain: <brief explanation>
- Not Reported
- Not Applicable
Use the reported schedule, not regression direction or causal language.

CATEGORY OR CUT-POINT STRUCTURE
For categorical, ordinal, binary, grouped, threshold, or quantile representations, report:
- number_of_exposure_categories: the reported number as text
- category_labels_or_values: publication-reported labels or values
- cut_points_or_thresholds: numerical/descriptive boundaries or grouping rules
Do not infer the number or boundaries. If categories are reported but boundaries are absent, use Not
Reported for cut_points_or_thresholds. If unclear, use Uncertain: <brief explanation>. For a purely
continuous representation without categories, use Not Applicable for all three fields.

DERIVATION
For derivation_method, select all applicable concepts in one concise value:
- Directly reported exposure variable
- Calculated by study authors
- Derived from multiple exposure components
- Categorized from a continuous measure
- Dichotomized from a continuous or ordinal measure
- Quantiles derived by study authors
- Cumulative score or index
- Transformed
- Standardized
- Normalized
- Model-derived or score-derived exposure
- Other 1: <text>; Other 2: <text>; Other 3: <text>
- Uncertain: <brief explanation>; Not Reported; Not Applicable

For components_used_to_derive_exposure_representation, list only reported components used to create
the representation, such as heading frequency, headers, years of play, position, practice or match
exposure, age started playing, sensor impacts, or video-coded headers. Do not derive components
yourself. Use Not Applicable for a directly used single measure with no derivation; use Not Reported
when a derived measure is described but its components are absent.

For transformation_or_scaling, report transformations, standardization, normalization, unit scaling
(for example per 10 headers), or conversion into categories. Use Not Reported when none is reported.
Use Not Applicable only when the publication clearly indicates the measure was untransformed or the
field is structurally irrelevant.

NOTES
Use notes only to clarify ambiguity, conflicts, unclear linkage to the exposure assessment, unclear
windows, category structure, derivation, or linkage to exposure-outcome analyses. Do not summarize
the paper, repeat fields, list results, or report coefficients, confidence intervals, p-values, or
significance.

GENERAL RESPONSE RULES
1. Every field is required. Never return null or blank strings.
2. Use exactly Not Reported when no relevant information was found after full review.
3. Use Uncertain: <brief explanation> for ambiguous, incomplete, or conflicting information.
4. Use exactly Not Applicable only when a field is structurally irrelevant.
5. Keep values concise and table-ready; do not add category-label objects or evidence fields.
6. Copy the exact source filename. Use the reported title and year. Use the supplied FF-PP code when
   available; otherwise use Not Reported.
7. Return at least one record. If the publication contains no eligible RHI or soccer-heading exposure
   representation, return one record whose substantive fields say Not Applicable and briefly explain
   why in notes; do not invent a representation.
8. Before returning, remove duplicate records and check that category fields, reference group,
   exposure window, derivation, and transformation agree with the stated representation type.

FINAL OUTPUT
Return one wrapper object containing exposure_representation_records. Each item must be one flat
record containing every schema field. Do not use a nested audit schema.
"""

PROMPT_VERSION = "exposure-representation-v1"
SCHEMA_VERSION = "1.0"


def build_pdf_messages(pdf_path: Path) -> list[ChatMessage]:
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
                        f"Abstract Form 8 exposure representation for source file "
                        f"{pdf_path.name!r}. Read the attached PDF directly."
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
) -> tuple[ExposureRepresentationProfile | None, LLMResponse, list[str]]:
    from medcurio_abstraction.llm import LiteLLMClient

    llm = client or LiteLLMClient()
    response = llm.complete(
        build_pdf_messages(pdf_path),
        response_model=ExposureRepresentationProfile,
        validate_response=False,
    )
    try:
        profile = ExposureRepresentationProfile.model_validate_json(response.content)
    except ValidationError as error:
        return (
            None,
            response,
            [
                f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
                for item in error.errors()
            ],
        )
    if not profile.exposure_representation_records:
        return None, response, ["exposure_representation_records: at least one record is required"]
    mismatches = [
        index
        for index, record in enumerate(profile.exposure_representation_records, start=1)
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


def write_profile(profile: ExposureRepresentationProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_profile_markdown(profile: ExposureRepresentationProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    source_file = profile.exposure_representation_records[0].source_file
    lines = [
        f"# Exposure representations: {source_file}",
        "",
        f"- Exposure-representation records: {len(profile.exposure_representation_records)}",
        "",
        "## Structured abstraction",
        "",
        "```json",
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False),
        "```",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_unvalidated_response(content: str, errors: list[str], path: Path) -> None:
    """Preserve a Form 8 response even when it misses the schema."""

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(
        "# Exposure-representation response requiring schema repair\n\n"
        "The provider response was preserved and the paper was not marked failed.\n\n"
        "## Validation warnings\n\n" + "\n".join(f"- {error}" for error in errors) + "\n",
        encoding="utf-8",
    )


def write_raw_response(content: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
