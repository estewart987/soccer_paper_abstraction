"""Schema, reference loading, prompt, and output helpers for Form 10."""

from __future__ import annotations

import base64
import json
import re
import unicodedata
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from openpyxl import load_workbook
from pydantic import BaseModel, ConfigDict, Field, ValidationError

if TYPE_CHECKING:
    from medcurio_abstraction.llm import ChatMessage, LiteLLMClient, LLMResponse


class Form10ReferencePacket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    family_publication_code: str
    source_file: str
    analytic_population: dict[str, str]
    exposure_representations: list[dict[str, str]]
    outcome_representations: list[dict[str, str]]


class ExposureOutcomeResultRecord(BaseModel):
    """One reported exposure-outcome model result."""

    model_config = ConfigDict(extra="forbid")

    family_publication_code: str
    source_file: str
    model_result_record_number: int = Field(ge=1)
    result_location: str
    analytic_population_reference: str
    exposure_representation_record_id: str
    rhi_exposure_label: str
    exposure_representation: str
    reference_group: str
    exposure_window: str
    outcome_representation_record_id: str
    harmonized_outcome_construct: str
    analytic_population_linkage_status: Literal["Matched", "Probable match", "Unmatched"]
    exposure_linkage_status: Literal["Matched", "Probable match", "Unmatched"]
    outcome_linkage_status: Literal["Matched", "Probable match", "Unmatched"]
    reported_exposure_variable: str
    reported_outcome_variable: str
    reported_comparison_or_reference_group: str
    model_type: str
    adjustment_status: Literal["Unadjusted", "Adjusted", "Unclear"]
    covariates_adjusted_for: str
    effect_estimate_type: str
    effect_estimate_value: str
    confidence_interval: str
    standard_error_or_other_precision_measure: str
    p_value: str
    statistical_significance: str
    direction_of_association: str
    subgroup_or_stratification: str
    linkage_notes: str
    model_result_notes: str


class ExposureOutcomeResultsProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_result_records: list[ExposureOutcomeResultRecord]


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _normalized_filename(value: str) -> str:
    """Normalize harmless filename differences without enabling fuzzy matching."""

    normalized = unicodedata.normalize("NFKC", value)
    return re.sub(r"\s+", " ", normalized).strip().casefold()


def _matching_rows(rows: list[dict[str, str]], source_file: str) -> list[dict[str, str]]:
    target = _normalized_filename(source_file)
    matches = [row for row in rows if _normalized_filename(row.get("source_file", "")) == target]
    return [{**row, "source_file": source_file} for row in matches]


def _sheet_rows(workbook_path: Path, sheet_name: str) -> list[dict[str, str]]:
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    try:
        values = workbook[sheet_name].iter_rows(values_only=True)
        headers = [_text(value) for value in next(values)]
        return [
            {header: _text(value) for header, value in zip(headers, row, strict=False)}
            for row in values
            if any(_text(value) for value in row)
        ]
    finally:
        workbook.close()


def load_reference_packet(workbook_path: Path, source_file: str) -> Form10ReferencePacket:
    """Load only the workbook records belonging to one exact source filename."""

    populations = _matching_rows(_sheet_rows(workbook_path, "Pop and Study Design"), source_file)
    exposures = _matching_rows(_sheet_rows(workbook_path, "Exposure inventory"), source_file)
    outcomes = _matching_rows(_sheet_rows(workbook_path, "Outcomes Inventory"), source_file)
    if len(populations) != 1:
        raise ValueError(
            f"Expected exactly one analytic-population row for {source_file!r}; "
            f"found {len(populations)}"
        )
    if not exposures:
        raise ValueError(f"No exposure representation rows found for {source_file!r}")
    if not outcomes:
        raise ValueError(f"No outcome representation rows found for {source_file!r}")
    code = populations[0].get("FF-PP", "")
    if not code or any(row.get("FF-PP") != code for row in exposures + outcomes):
        raise ValueError(f"Inconsistent or missing FF-PP references for {source_file!r}")

    exposure_rows: list[dict[str, str]] = []
    for row in exposures:
        item = dict(row)
        number = int(float(row["Exposure Rec Number"]))
        item["exposure_representation_record_id"] = f"{code}-E{number:02d}"
        exposure_rows.append(item)
    outcome_rows: list[dict[str, str]] = []
    for row in outcomes:
        item = dict(row)
        number = int(float(row["outcome_representation_record_number"]))
        item["outcome_representation_record_id"] = f"{code}-O{number:02d}"
        outcome_rows.append(item)

    return Form10ReferencePacket(
        family_publication_code=code,
        source_file=source_file,
        analytic_population=populations[0],
        exposure_representations=exposure_rows,
        outcome_representations=outcome_rows,
    )


SYSTEM_PROMPT = """You abstract Form 10 exposure-outcome model results from scientific publications.

Review the complete attached PDF and use the publication-specific reference packet supplied in the
user message. Return only one JSON object matching the supplied schema. Do not return Markdown,
commentary, evidence excerpts, or intermediate reasoning.

PURPOSE AND QUALIFICATION
Create one record for each reported statistical result evaluating an association between a previously
identified RHI, soccer-heading, or related head-impact exposure and a previously identified outcome in
the identified analytic population. Include regression
coefficients, confidence intervals, odds/risk/hazard ratios, correlations, mean differences, test
statistics, trend tests, p-value-only results, and specific narrative significance results when the
exposure-outcome pairing is identifiable.

Do not include recruitment results, baseline characteristics, exposure-only or outcome-only summaries,
descriptive statistics without an exposure-outcome association, methods-only statements, effects of
adjustment covariates, or vague statements whose specific pairing cannot be identified. Do not create an
output record for an unqualified candidate. If no qualifying result exists, return an empty
model_result_records list.

SEARCH ORDER
Review results tables, regression/model tables, correlation tables, group-comparison tables, figures
and captions, results text, supplements, table footnotes, and then the statistical-analysis section to
clarify model type and adjustment.

RECORD BOUNDARY
Create a separate record whenever exposure representation, outcome representation, separately reported
subgroup/stratum, or model specification differs. Separate unadjusted and adjusted models, materially
different covariate sets, distinct statistical methods, and distinct exposure contrasts. Do not duplicate
a result because it appears in both a table and text. Do not create a Cartesian product of reference
records. Include only associations actually reported. Exclude coefficients for adjustment covariates.

REFERENCE LINKAGE
Use only IDs in the supplied packet and never invent an ID. Select one exposure ID and one outcome ID.
Matched means confidently linked. Probable match means clearly consistent but wording, units,
categorization, or detail prevents certainty. Unmatched means no supplied record is appropriate or the
information is insufficient. Qualifying results remain qualified when linkage is probable or unmatched.
For unmatched exposure or outcome linkage, use exactly Not Matched as its record ID and explain it in
linkage_notes. A reported subgroup still links to the supplied FF-PP population row; describe it in
subgroup_or_stratification rather than marking population unmatched solely because it lacks its own row.

Qualification does not require an exact representation match. A result may still qualify when the reported
variable clearly concerns an underlying exposure or outcome already identified in the packet but differs in
wording, units, categories, transformation, region, score, or reporting detail. Use Probable match when a
specific packet record is the likely underlying representation. Use Not Matched only when the underlying
previously identified exposure or outcome is clear but no specific representation record can reasonably be
selected. Do not introduce a completely new exposure or outcome that was never previously identified in
the packet.

REFERENCE FEATURES IN THE OUTPUT
After selecting an exposure record, copy these values exactly from that packet row:
- rhi_exposure_label from RHI exposure label
- exposure_representation from Exposure representation
- reference_group from Reference Group
- exposure_window from Exposure Window
After selecting an outcome record, copy harmonized_outcome_construct exactly from that packet row. If an
exposure or outcome linkage is Not Matched, use Not Matched for its corresponding copied reference-feature
fields. These are reference values, not new abstractions from the PDF.

OMNIBUS AND MULTIVARIATE RESULTS
Treat one omnibus or multivariate test as one model result, not as a separate result for every component
outcome. Describe the complete jointly tested outcome set in reported_outcome_variable. Link to an outcome
record only when the packet contains a record representing that joint multivariate outcome; otherwise use
Not Matched and explain the joint outcome in linkage_notes. Do not copy the same omnibus statistic into
several individual-outcome records. Separately reported outcome-specific follow-up tests remain separate
records. A table of outcome-specific correlations or coefficients contains separate results even when some
outcomes lack reference records.

PRELIMINARY, PRIMARY, AND FINAL MODELS
Capture both an initial, preliminary, screening, voxelwise, or region-identification model and a later final
model when each reports an eligible exposure-outcome statistical result and they use materially different
methods or specifications. For example, retain an adjusted voxelwise linear regression that identifies
significant imaging regions as well as subsequent nonlinear models evaluated within those regions. Do not
omit the earlier model merely because it was used to define variables or regions for the later model. Keep
the results separate and describe their method, adjustment, and location accurately. Do not include an
earlier step if it reports no exposure-outcome statistical result.

MODEL SPECIFICATION
Use a concise model_type: Linear regression, Logistic regression, Ordinal regression, Cox proportional
hazards model, Mixed-effects model, Generalized estimating equation, Correlation, Group comparison,
ANOVA / ANCOVA, Trend test, Other: <text>, or Unclear. Record adjustment_status as Unadjusted, Adjusted,
or Unclear. List only adjustment covariates, not their effects. Use Not Applicable for covariates in an
unadjusted model and Not Reported when an adjusted model's covariates cannot be found.

Classify adjustment from the model that produced the reported result, not from earlier model-building or
covariate-screening steps. If candidate covariates were evaluated but none were retained in the final
reported model, classify that final model as Unadjusted and set covariates_adjusted_for to Not Applicable.
Briefly note the screening and removal of candidate covariates in model_result_notes when useful. Classify
the result as Adjusted only when one or more covariates were actually included in the model producing it.

RESULT TRANSCRIPTION
Copy values exactly, retaining signs, decimals, inequalities, units, scaling, confidence levels, and
labels for multiple values. Never calculate missing values or convert estimate types. For categorical
exposures copy the exact modeled comparison or reference group. For continuous exposures use Continuous
exposure unless a reported unit contrast such as per 10 headers is needed. Use Not Reported for an
applicable but absent component and Not Applicable only when structurally irrelevant. For every retained
result, use Not Reported when no confidence interval is reported and use Not Reported when no standard
error or other precision measure is reported. Never use Not Applicable merely because those statistics are
absent or because one type of precision measure was reported without the other.

Use the closest effect_estimate_type from this menu exactly: Beta coefficient; Standardized beta
coefficient; Odds ratio; Risk ratio; Hazard ratio; Correlation coefficient; Mean difference; Test statistic;
P-value only; Narrative significance only; Other: <text>; Not reported. Use Test statistic for F, t,
chi-square, ANOVA, ANCOVA, or similar test statistics, and preserve the specific statistic notation in
effect_estimate_value.

Use these statistical_significance values: Statistically significant; Not statistically significant;
Mixed / multiple values reported; Not reported. Base significance on the paper's threshold or wording.
Use these direction_of_association values: Higher exposure associated with worse outcome; Higher
exposure associated with better outcome; Higher exposure associated with higher outcome value; Higher
exposure associated with lower outcome value; No association; Direction unclear. Use worse/better only
when the outcome's clinical or functional direction is unambiguous.

LOCATIONS, NOTES, AND FINAL CHECK
result_location must identify the table, figure, supplement, and/or PDF page. linkage_notes must be Not
Applicable when all linkages are matched. model_result_notes must be Not Applicable unless clarification
is needed. Do not add study-quality commentary.

Every field is required; never return null or blank. Copy the supplied FF-PP, filename, population
reference, representation IDs, and selected reference features exactly. Number qualifying records
sequentially from 1; this is the SMR sequence within FF-PP. Keep values flat,
concise, and reviewable. Before returning, compare all relevant results tables with the record list, verify
every ID and copied reference feature against the packet, remove duplicate
table/text presentations, distinguish omnibus from outcome-specific tests, compare preliminary and final
models, and exclude covariate effects.
"""

PROMPT_VERSION = "exposure-outcome-results-v4"
SCHEMA_VERSION = "2.0"


def build_pdf_messages(
    pdf_path: Path, reference_packet: Form10ReferencePacket
) -> list[ChatMessage]:
    from medcurio_abstraction.llm import ChatMessage

    encoded_pdf = base64.b64encode(pdf_path.read_bytes()).decode("ascii")
    reference_json = json.dumps(reference_packet.model_dump(mode="json"), ensure_ascii=False)
    return [
        ChatMessage(role="system", content=SYSTEM_PROMPT),
        ChatMessage(
            role="user",
            content=[
                {
                    "type": "text",
                    "text": (
                        f"Abstract Form 10 for source file {pdf_path.name!r}. Read the PDF directly.\n\n"
                        f"PUBLICATION-SPECIFIC REFERENCE PACKET:\n{reference_json}"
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


def validate_reference_links(
    profile: ExposureOutcomeResultsProfile, packet: Form10ReferencePacket
) -> list[str]:
    """Return nonfatal cross-reference, duplicate, and numbering warnings."""

    warnings: list[str] = []
    exposure_ids = {
        row["exposure_representation_record_id"] for row in packet.exposure_representations
    }
    outcome_ids = {
        row["outcome_representation_record_id"] for row in packet.outcome_representations
    }
    numbers: list[int] = []
    seen: set[tuple[str, ...]] = set()
    for index, record in enumerate(profile.model_result_records):
        _validate_reference_record(record, index, packet, exposure_ids, outcome_ids, seen, warnings)
        numbers.append(record.model_result_record_number)
    if numbers != list(range(1, len(numbers) + 1)):
        warnings.append("model_result_record_number: records are not sequential from 1")
    return warnings


def _validate_reference_record(
    record: ExposureOutcomeResultRecord,
    index: int,
    packet: Form10ReferencePacket,
    exposure_ids: set[str],
    outcome_ids: set[str],
    seen: set[tuple[str, ...]],
    warnings: list[str],
) -> None:
    prefix = f"model_result_records.{index}"
    expected = (
        (
            "family_publication_code",
            packet.family_publication_code,
            "does not match reference packet",
        ),
        ("source_file", packet.source_file, "does not match input PDF"),
        ("analytic_population_reference", packet.family_publication_code, "unexpected reference"),
    )
    for field, value, message in expected:
        if getattr(record, field) != value:
            warnings.append(f"{prefix}.{field}: {message}")
    if record.exposure_representation_record_id not in exposure_ids | {"Not Matched"}:
        warnings.append(f"{prefix}.exposure_representation_record_id: unknown ID")
    if record.outcome_representation_record_id not in outcome_ids | {"Not Matched"}:
        warnings.append(f"{prefix}.outcome_representation_record_id: unknown ID")
    _validate_selected_features(record, prefix, packet, warnings)
    signature = _record_signature(record)
    if signature in seen:
        warnings.append(f"{prefix}: possible duplicate model-result record")
    seen.add(signature)


def _validate_selected_features(
    record: ExposureOutcomeResultRecord,
    prefix: str,
    packet: Form10ReferencePacket,
    warnings: list[str],
) -> None:
    exposure_row = next(
        (
            row
            for row in packet.exposure_representations
            if row["exposure_representation_record_id"] == record.exposure_representation_record_id
        ),
        None,
    )
    if exposure_row is not None:
        expected_exposure_features = {
            "rhi_exposure_label": exposure_row.get("RHI exposure label", ""),
            "exposure_representation": exposure_row.get("Exposure representation", ""),
            "reference_group": exposure_row.get("Reference Group", ""),
            "exposure_window": exposure_row.get("Exposure Window", ""),
        }
        for field, expected in expected_exposure_features.items():
            if getattr(record, field) != expected:
                warnings.append(f"{prefix}.{field}: does not match selected exposure record")

    outcome_row = next(
        (
            row
            for row in packet.outcome_representations
            if row["outcome_representation_record_id"] == record.outcome_representation_record_id
        ),
        None,
    )
    if outcome_row is not None and record.harmonized_outcome_construct != outcome_row.get(
        "harmonized_outcome_construct", ""
    ):
        warnings.append(
            f"{prefix}.harmonized_outcome_construct: does not match selected outcome record"
        )


def _record_signature(record: ExposureOutcomeResultRecord) -> tuple[str, ...]:
    return (
        record.exposure_representation_record_id,
        record.outcome_representation_record_id,
        record.subgroup_or_stratification,
        record.model_type,
        record.adjustment_status,
        record.covariates_adjusted_for,
        record.reported_comparison_or_reference_group,
        record.effect_estimate_value,
        record.p_value,
    )


def abstract_pdf(
    pdf_path: Path,
    workbook_path: Path,
    client: LiteLLMClient | None = None,
) -> tuple[ExposureOutcomeResultsProfile | None, LLMResponse, list[str]]:
    from medcurio_abstraction.llm import LiteLLMClient

    packet = load_reference_packet(workbook_path, pdf_path.name)
    llm = client or LiteLLMClient()
    response = llm.complete(
        build_pdf_messages(pdf_path, packet),
        response_model=ExposureOutcomeResultsProfile,
        validate_response=False,
    )
    try:
        profile = ExposureOutcomeResultsProfile.model_validate_json(response.content)
    except ValidationError as error:
        return (
            None,
            response,
            [
                f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
                for item in error.errors()
            ],
        )
    return profile, response, validate_reference_links(profile, packet)


def write_profile(profile: ExposureOutcomeResultsProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_profile_markdown(profile: ExposureOutcomeResultsProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        profile.model_result_records[0].source_file if profile.model_result_records else path.stem
    )
    lines = [
        f"# Exposure-outcome model results: {source}",
        "",
        f"- Model-result records: {len(profile.model_result_records)}",
        "",
        "## Structured abstraction",
        "",
        "```json",
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False),
        "```",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_unvalidated_response(content: str, errors: list[str], path: Path) -> None:
    """Preserve a completed response even when it misses the schema."""

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(
        "# Form 10 response requiring schema repair\n\n"
        "The provider response was preserved and the paper was not marked failed.\n\n"
        "## Validation warnings\n\n" + "\n".join(f"- {error}" for error in errors) + "\n",
        encoding="utf-8",
    )


def write_raw_response(content: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
