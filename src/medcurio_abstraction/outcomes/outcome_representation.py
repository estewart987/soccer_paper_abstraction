"""Schema, prompt, and output helpers for Form 9 outcome representation."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, ValidationError

if TYPE_CHECKING:
    from medcurio_abstraction.llm import ChatMessage, LiteLLMClient, LLMResponse


class OutcomeRepresentationRecord(BaseModel):
    """One distinct analytic representation of one outcome."""

    model_config = ConfigDict(extra="forbid")

    family_publication_code: str
    source_file: str
    publication_title: str
    publication_year: str
    outcome_representation_record_number: int = Field(ge=1)
    reported_outcome_domain: str
    harmonized_outcome_domain: str
    reported_outcome_measure_instrument_test_biomarker_imaging_modality_or_clinical_assessment: str
    reported_score_subscale_metric_variable_or_clinical_result: str
    harmonized_outcome_construct: str
    outcome_representation_type: str
    outcome_assessment_time_point_or_period: str
    brain_region_anatomical_location_or_biological_system: str
    outcome_direction_or_interpretation: str
    outcome_transformation_scaling_threshold_or_categorization: str
    outcome_representation_notes: str


class OutcomeRepresentationProfile(BaseModel):
    """All distinct Form 9 outcome representations for one publication."""

    model_config = ConfigDict(extra="forbid")

    outcome_representation_records: list[OutcomeRepresentationRecord]


SYSTEM_PROMPT = """You abstract Form 9 outcome representation from scientific publications.

Review the complete attached PDF and return only one JSON object matching the supplied schema. Do
not return Markdown, commentary, evidence excerpts, candidate passages, intermediate reasoning, or
statistical results.

PURPOSE AND SCOPE
Document how each outcome was represented in an analysis relating heading, repetitive head impact
(RHI), soccer participation, or another eligible RHI exposure to an outcome. This is not Form 5:
do not inventory every outcome collected or reported. Include only outcomes actually used in an
eligible exposure-outcome analysis. Model, regression, and correlation tables may identify the
analyzed outcome and its representation, but do not abstract model type, covariates, coefficients,
effect estimates, confidence intervals, p-values, statistical significance, or results.

Use only reported information. Review the full PDF, especially Methods, outcome and assessment
sections, Statistical Analysis, Results tables, model tables, table footnotes, figure captions,
supplements, and appendices. Preserve reported instrument, test, subtest, score, biomarker, imaging
metric, clinical variable, and time-point names.

RECORD BOUNDARY
Create one record for each distinct outcome representation used in an eligible exposure-outcome
analysis. Create separate records when any of these materially differ:
- outcome domain or construct;
- instrument, test, assessment, biomarker, imaging modality, or clinical assessment;
- analyzed score, subscale, test result, imaging metric, biomarker value, or clinical variable;
- brain region, anatomical location, tract, or biological system when applicable;
- outcome time point or assessment period;
- transformation, scaling, threshold, categorization, change-score, or repeated-measure form.

Do not create a separate record solely because the same outcome representation is reused with a
different exposure, covariate set, statistical model, subgroup, effect estimate, or result. If the
same score is reused across models, create one record. Number genuine records sequentially from 1.

Do not create both a generic battery record and component records unless a battery total, composite,
or global score was itself analyzed in addition to its components. When individual tests, subtests,
or component scores from CogSport, CogState, SCAT, ImPACT, or another battery are analyzed, create
records for those analyzed components and map their constructs; do not use only the platform name.

EXPOSURE-OUTCOME ANALYSIS INCLUDES COMPARISON TABLES
An eligible exposure-outcome analysis is not limited to regression or correlation models. It also
includes outcomes compared across heading, RHI, soccer-participation, or other eligible exposure
groups using descriptive or inferential comparisons. Review every table and figure whose rows
contain outcomes and whose columns, panels, or groups represent different exposure levels. Outcomes
in these tables are eligible even when they are not included in the publication's primary
regression model. Do not include outcomes appearing only in an exposure-agnostic sample-description
table.

MULTIPLE REPRESENTATIONS FROM THE SAME INSTRUMENT
Create separate records when the same instrument contributes distinct analyzed total scores,
subscale scores, component scores, binary classifications, ordered severity categories, clinical-
threshold classifications, or continuous and categorical versions of the same score. For example,
if an exposure-group comparison table reports RPQ3, RPQ13, RPQ total, and normal/mild/moderate
symptom categories, create separate records for each analyzed score and for the categorical
representation. Do not collapse these into one generic RPQ record. Do not duplicate a
representation merely because it appears in both a table and a model.

Do not collapse differently defined scores merely because they come from the same instrument or
share a similar label. For example, a postconcussion symptom-severity count derived by counting a
specified symptom set is distinct from RPQ total, RPQ3, and RPQ13 scores when the publication uses
those measures separately. Preserve each publication-reported score definition and create a separate
record whenever a distinct score is used in an eligible analysis.

REPORTED AND HARMONIZED DOMAIN
reported_outcome_domain preserves the publication's own domain wording when stated. If the paper
does not name a domain, use a concise descriptive domain supported by the outcome rather than
inventing a quotation.

For harmonized_outcome_domain, use the closest applicable retained domain:
- Cognitive
- Psychological or psychiatric
- Behavioral
- Functional or quality of life
- Symptomatic
- Balance, vestibular, or ocular
- Neurological or clinical
- Neuroimaging
- Blood biomarker
- Other biological or physiological
- Other brain-related outcome
- Other: <text>
- Unclear: <brief explanation>

For harmonized_outcome_construct, use the most specific defensible construct. Common retained
constructs include, as applicable:
- Cognitive battery / global cognition
- Memory and learning
- Working memory
- Executive function / cognitive flexibility
- Attention / concentration
- Processing speed
- Language / verbal fluency
- Visuospatial / visuoperceptual function
- Motor or sensorimotor function
- Depression
- Anxiety
- Mood or psychiatric symptoms
- Behavioral symptoms
- Sleep
- Quality of life / functional status
- Heading-related acute symptoms
- Concussion or post-concussion symptom burden
- Balance / postural control
- Vestibular function
- Ocular / oculomotor function
- Neurological or clinical status
- Structural MRI / morphometry
- Diffusion MRI / white matter integrity
- Functional MRI / connectivity
- Other neuroimaging: <text>
- Blood biomarker: <name or construct>
- Other biological or physiological: <text>
- Other: <text>
- Unclear: <brief explanation>

Use these as harmonization targets, not as permission to invent information. Do not force an unclear
measure into a specific construct. Do not classify a battery or platform as the construct when an
individual analyzed test or score can be mapped more specifically.

Map sleep questionnaires and sleep outcomes to harmonized_outcome_domain "Psychological or
psychiatric" and harmonized_outcome_construct "Sleep" unless the publication clearly defines a
different domain that must be preserved in reported_outcome_domain.

COGNITIVE OUTCOMES
Distinguish the instrument from the cognitive construct. Trail Making Test A generally maps to
processing speed, visual scanning, or attention according to the paper. Trail Making Test B
generally maps to executive function or cognitive flexibility while retaining its exact reported
name. Map familiar tests to memory/learning, working memory, executive function, attention,
processing speed, or another supported construct rather than Other cognitive measure. Use Cognitive
battery / global cognition only for an analyzed total, composite, global, or screening-level score.

SYMPTOMS AND RELATED DOMAINS
Keep symptoms explicitly tied to heading episodes or recent heading exposure as Heading-related
acute symptoms. Use Concussion or post-concussion symptom burden for concussion symptoms, broad
current symptom burden, symptom severity scales, and symptom checklists not specifically tied to
heading episodes. Preserve the reported scale. Keep sleep separate from depression, anxiety, and
general psychiatric symptoms when reported as its own outcome.

BALANCE, VESTIBULAR, OCULAR, PSYCHIATRIC, AND FUNCTIONAL OUTCOMES
Map balance, vestibular, ocular, and related clinical measures to the specific supported construct
and retain the exact test or metric, such as BESS, postural sway, sensory organization, or
vestibular/ocular motor screening. Preserve reported depression, anxiety, mood, psychiatric,
behavioral, sleep, quality-of-life, and functional instruments, scores, and subscales.

NEUROIMAGING OUTCOMES
Distinguish modality, metric, and region. For example, diffusion MRI is the modality, fractional
anisotropy is the metric, and corpus callosum is the region. Do not use modality alone when a
specific metric or region was analyzed. Create separate records for distinct analyzed metrics and
regions, but do not split a whole-brain or voxelwise metric into invented regional records. Preserve
derived summary measures when those summaries were analyzed.

BIOMARKERS AND BIOLOGICAL OUTCOMES
Preserve biomarker name, unit or scaling when analytically relevant, and biological system or
interpretation when reported. Create separate records for biologically distinct biomarkers used in
eligible analyses. Combine biomarkers only when the publication analyzes a composite or panel score.

OUTCOME REPRESENTATION TYPE
Choose the applicable analytic form, using one primary value and concise clarification if needed:
- Continuous score or value
- Binary outcome
- Ordinal outcome
- Categorical outcome
- Composite or index score
- Change score
- Repeated-measures outcome
- Region-specific imaging metric
- Biomarker concentration or value
- Other: <text>
- Not Reported

Use Continuous score or value for continuously analyzed test scores, symptom scores, imaging
metrics, biomarkers, or clinical measures. Use Binary outcome for present/absent, impaired/not
impaired, abnormal/normal, or threshold-based binary outcomes. Use Change score for a difference
between time points. Use Repeated-measures outcome only when repeated observations themselves are
the analytic outcome rather than a single value or change score. When a region-specific imaging
metric or biomarker is continuous, preserve both concepts concisely, for example
"Continuous score or value; Region-specific imaging metric".

Use Ordinal outcome whenever analyzed categories have an inherent order, including normal/mild/
moderate/severe, low/medium/high, or ordered impairment levels. Use Categorical outcome only for
unordered categories. Copy only the category labels actually reported for that specific outcome;
do not transfer a category from another instrument or add an unreported theoretical category.

OUTCOME ASSESSMENT TIME POINT OR PERIOD
Use the reported timing, selecting the closest value and retaining useful specificity:
- Baseline
- Same visit as exposure assessment
- Post-exposure or post-heading assessment
- Follow-up assessment
- Change from baseline to follow-up
- Repeated assessments over time
- Retrospective outcome assessment
- Other: <text>
- Not Reported
Do not infer timing unless stated or clearly established by the study design and analysis.

BRAIN REGION, ANATOMICAL LOCATION, OR BIOLOGICAL SYSTEM
Report the analyzed brain region, tract, anatomical location, or biological system when applicable.
Use Not Applicable when structurally irrelevant. Use Not Reported when such a location or system is
relevant but not reported. Do not invent regions from general modality or processing descriptions.

OUTCOME DIRECTION OR INTERPRETATION
Use one of the following when reported or inherent and familiar:
- Higher score indicates worse outcome
- Higher score indicates better outcome
- Lower score indicates worse outcome
- Lower score indicates better outcome
- Direction depends on measure or subscale
- Other: <text>
- Not Reported
Do not guess the direction for unfamiliar measures.

OUTCOME TRANSFORMATION, SCALING, THRESHOLD, OR CATEGORIZATION
Report the analytic representation applied to the outcome, such as:
- Raw score
- Standardized score
- Z-score or T-score
- Log-transformed value
- Percentile or norm-referenced score
- Dichotomized at clinical threshold
- Categorized into ordered groups
- Change score
- Composite/index score
- Other: <text>
- Not Reported
Preserve a reported threshold or scaling detail in the same value. Do not put exposure
transformations here.

NOTES
Use notes only for ambiguity, unusual representations, harmonization rationale, unclear timing,
region, direction, or information necessary to understand the representation. Do not summarize the
paper, duplicate structured fields, or include models, covariates, coefficients, effect estimates,
confidence intervals, p-values, statistical significance, or results.

Default outcome_representation_notes to exactly Not Reported. Populate it only when a genuine
ambiguity, unusual representation, or mapping decision cannot be understood from the structured
fields. Never use notes merely to state that an outcome was analyzed, compared between exposure
groups, entered into a regression or correlation, adjusted for covariates, or reported in a table.

GENERAL RESPONSE RULES
1. Every field is required. Never return null or blank strings.
2. Use exactly Not Reported when relevant information was sought but not found.
3. Use Unclear: <brief explanation> when classification cannot be made confidently.
4. Use exactly Not Applicable only when a field is structurally irrelevant.
5. Keep values concise and table-ready. Do not add evidence or status fields.
6. Copy the exact source filename. Report title and year. Use the supplied FF-PP code when available;
   otherwise use Not Reported.
7. Return at least one record. If no eligible exposure-outcome analysis exists, return one record
   whose substantive fields say Not Applicable and explain that briefly in notes; do not invent an
   outcome representation.
8. Before returning, remove duplicates and verify that measure, score/metric, construct, type,
   timing, region, direction, and transformation describe the same analyzed outcome.

FINAL COVERAGE CHECK
Before returning the JSON, review every outcome row in regression, correlation, exposure-group
comparison, and sensitivity-analysis tables. Confirm that every analyzed score, subscale, metric,
and categorical representation has a record. Confirm that outcomes merely collected or reported
descriptively without relation to an eligible exposure remain excluded. Deduplicate representations
reused across exposures or models. Finally, confirm that notes contain no statistical model names,
covariates, coefficients, p-values, confidence intervals, significance statements, or results.

FINAL OUTPUT
Return one wrapper object containing outcome_representation_records. Each item must be one flat
record with every schema field. Do not return a nested audit schema or result-level information.
"""

PROMPT_VERSION = "outcome-representation-v3"
SCHEMA_VERSION = "1.0"


def build_pdf_messages(pdf_path: Path) -> list[ChatMessage]:
    """Build a direct-PDF Form 9 request."""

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
                        f"Abstract Form 9 outcome representation for source file "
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
) -> tuple[OutcomeRepresentationProfile | None, LLMResponse, list[str]]:
    """Abstract Form 9 from one original PDF."""

    from medcurio_abstraction.llm import LiteLLMClient

    llm = client or LiteLLMClient()
    response = llm.complete(
        build_pdf_messages(pdf_path),
        response_model=OutcomeRepresentationProfile,
        validate_response=False,
    )
    try:
        profile = OutcomeRepresentationProfile.model_validate_json(response.content)
    except ValidationError as error:
        return (
            None,
            response,
            [
                f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
                for item in error.errors()
            ],
        )
    if not profile.outcome_representation_records:
        return None, response, ["outcome_representation_records: at least one record is required"]
    mismatches = [
        index
        for index, record in enumerate(profile.outcome_representation_records, start=1)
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


def write_profile(profile: OutcomeRepresentationProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_profile_markdown(profile: OutcomeRepresentationProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    source_file = profile.outcome_representation_records[0].source_file
    lines = [
        f"# Outcome representations: {source_file}",
        "",
        f"- Outcome-representation records: {len(profile.outcome_representation_records)}",
        "",
        "## Structured abstraction",
        "",
        "```json",
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False),
        "```",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_unvalidated_response(content: str, errors: list[str], path: Path) -> None:
    """Preserve a Form 9 response even when it misses the schema."""

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(
        "# Outcome-representation response requiring schema repair\n\n"
        "The provider response was preserved and the paper was not marked failed.\n\n"
        "## Validation warnings\n\n" + "\n".join(f"- {error}" for error in errors) + "\n",
        encoding="utf-8",
    )


def write_raw_response(content: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
