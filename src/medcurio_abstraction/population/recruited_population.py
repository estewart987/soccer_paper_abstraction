"""Schema and prompt for recruited-population abstraction."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, ValidationError

if TYPE_CHECKING:
    from medcurio_abstraction.llm import ChatMessage, LiteLLMClient, LLMResponse


class RecruitedPopulationRecord(BaseModel):
    """One flat, table-ready Form 2 record for one recruited population."""

    model_config = ConfigDict(extra="forbid")

    family_publication_code: str
    source_file: str
    publication_title: str
    publication_year: str
    recruited_population_record_number: int = Field(ge=1)
    recruited_population_label_or_description: str
    recruited_group_type: str

    recruitment_country: str
    recruitment_region_state_city: str
    recruitment_institution_or_site: str
    recruitment_period_start: str
    recruitment_period_end: str
    recruitment_settings: list[str]
    recruitment_sources: list[str]
    recruitment_methods: list[str]

    inclusion_age_range: str
    inclusion_sex_gender: str
    inclusion_language: str
    inclusion_soccer_player_status: str
    inclusion_level_of_play: str
    inclusion_activity_level: str
    inclusion_active_current_participation: str
    inclusion_former_retired_player: str
    inclusion_minimum_soccer_participation_duration: str
    other_inclusion_criterion_1: str
    other_inclusion_criterion_2: str
    other_inclusion_criterion_3: str

    exclusion_age: str
    exclusion_sex_gender: str
    exclusion_language: str
    exclusion_non_soccer_or_insufficient_soccer_participation: str
    exclusion_ineligible_level_of_play: str
    exclusion_ineligible_team_club_league_or_roster_status: str
    exclusion_recent_musculoskeletal_injury: str
    exclusion_recent_or_current_concussion: str
    exclusion_prior_concussion_tbi_or_head_injury: str
    exclusion_head_trauma_unrelated_to_soccer: str
    exclusion_neurological_disease_or_abnormal_exam: str
    exclusion_psychiatric_disorder: str
    exclusion_neurodevelopmental_adhd_or_learning_disability: str
    exclusion_vestibular_ocular_balance_or_visual_disorder: str
    exclusion_medication_substance_or_alcohol_use: str
    exclusion_medical_illness_or_systemic_disease: str
    exclusion_mri_or_imaging_contraindication: str
    exclusion_missing_incomplete_or_invalid_data_before_enrollment_or_baseline: str
    other_exclusion_criterion_1: str
    other_exclusion_criterion_2: str
    other_exclusion_criterion_3: str

    number_contacted_or_invited: str
    number_screened: str
    number_eligible: str
    number_excluded_before_enrollment: str
    reasons_excluded_before_enrollment: str
    number_enrolled: str
    number_consenting_or_agreeing_to_participate: str
    number_completing_baseline_or_first_visit: str
    other_recruitment_result_1: str
    other_recruitment_result_2: str
    other_recruitment_result_3: str

    total_population_count: str
    total_male_count: str
    total_female_count: str
    age_18_29_count: str
    age_30_39_count: str
    age_40_49_count: str
    age_50_plus_count: str
    other_age_category_1: str
    other_age_category_2: str
    other_age_category_3: str
    notes: str


class RecruitedPopulationProfile(BaseModel):
    """All flat Form 2 records returned for one publication."""

    model_config = ConfigDict(extra="forbid")

    recruited_population_records: list[RecruitedPopulationRecord]


SYSTEM_PROMPT = """You abstract recruited populations from scientific publications using Form 2.

Review the complete attached PDF and return only one JSON object matching the supplied schema. Do
not return Markdown, commentary, candidate passages, intermediate steps, or reasoning.

PURPOSE AND POPULATION BOUNDARY
Document each recruited population as it existed before analysis-specific exclusions. A group is a
recruited population only when it was recruited, enrolled, assembled, or identified for the study
before analysis-specific exclusions. Most publications have one recruited population; some have
more than one. Return a separate flat record for every separately recruited population.

Do not create recruited-population records for analytic samples, complete-case samples, exposure or
outcome groups, model-specific samples, missing-data samples, imaging subsets, genetic groups,
heading-frequency groups, concussion-history groups, or follow-up completers unless the publication
explicitly says they were separately recruited, enrolled, assembled, or identified before analysis-
specific exclusions.

GENERAL RULES
1. Use only information reported in the attached publication. Do not use cited publications or
   outside knowledge.
2. Review the full PDF, especially Methods/Participants, recruitment and eligibility descriptions,
   participant-flow information, baseline tables, Results passages explaining counts, footnotes,
   appendices, and included supplements.
3. Do not infer, calculate, derive, combine, or estimate unreported information. Do not calculate
   counts from percentages or percentages from counts.
4. Use the publication's wording for recruited group type, recruitment source and method,
   eligibility, exclusions, level of play, and other population-defining information.
5. Do not treat a characteristic of the assembled sample as an inclusion or exclusion criterion
   unless the publication states or clearly describes it as an eligibility rule.
6. Do not classify missing exposure, outcome, covariate, incomplete data, invalid testing, or model-
   specific exclusions as recruitment exclusions unless explicitly applied before enrollment or
   baseline.
7. Every output field is required. Never leave a string blank and never use null. Use exactly
   "Not Reported" when no relevant information is found, "Uncertain: <brief explanation>" when the
   publication is ambiguous or conflicting, and "Not Applicable" only when structurally irrelevant
   or explicitly inapplicable.
8. For list fields, return ["Not Reported"] when nothing is reported. Select all applicable menu
   options. Use "Other 1: <reported text>", "Other 2: <reported text>", and "Other 3: <reported
   text>" only when reported information does not fit a predefined option.
9. Keep values brief and table-ready while retaining reported details needed to interpret them.
10. Use notes only to clarify ambiguity, an Uncertain response, conflicting information, or details
    that do not fit structured fields. Do not summarize the publication.

RECORD IDENTIFICATION
For each recruited population record, provide the FF-PP family/publication code if supplied in the
publication or source material; otherwise use Not Reported. Copy the exact source filename. Report
the publication title and year. Number records sequentially starting at 1. Use the publication's
label for the recruited population or a concise reported description.

RECRUITED GROUP TYPE
Choose one primary value: "Soccer group", "Control group with minimal RHI exposure", "Control group
with non-soccer RHI exposure", "Other 1: <text>", "Other 2: <text>", "Other 3: <text>",
"Uncertain: <explanation>", or "Not Reported". Minimal RHI controls include non-contact athletes,
non-athletes, or sedentary controls. Non-soccer RHI controls include comparison groups exposed to
repetitive head impacts through another sport or activity.

SOURCE POPULATION
Recruitment location fields are country; region/state/city; and institution/site. Do not infer
recruitment location from author affiliations.

Recruitment period fields are start date/period and end date/period. Preserve the precision reported.

For recruitment_settings select all that apply from: College or university; Club or team; League;
Professional organization; Former player association; Clinic or health system; Community setting;
Registry or database; Prior study cohort; Internet or online source; Other 1–3; Uncertain; Not
Reported.

For recruitment_sources select all that apply from: Team roster; Club or league records; Coach or
team referral; School or college team; Former player association; Registry or database; Medical
records; Advertisements or flyers; Email or telephone outreach; Internet or online recruitment;
Self-referral; Prior research cohort; Other 1–3; Uncertain; Not Reported.

For recruitment_methods select all that apply from: Direct invitation; Coach referral; Team-based
recruitment; Advertisement or flyer; Email contact; Telephone contact; In-person recruitment at
practices, training sessions, or games; Postal survey; Online survey or web-based recruitment;
Registry or database search; Medical-record review; Other 1–3; Uncertain; Not Reported.

INCLUSION CRITERIA
Complete every inclusion field separately: age range; sex/gender; language; soccer-player status;
level of play; activity level; active/current participation; former/retired player; minimum soccer
participation duration; and three other inclusion criteria. Provide the reported detail, not merely
a broad menu label. Use Not Reported when no criterion is reported. Use Not Applicable only when a
field is structurally irrelevant to the recruited group, such as soccer-player status for a non-
soccer control.

EXCLUSION CRITERIA
Complete every exclusion field separately: age; sex/gender; language; non-soccer or insufficient
soccer participation; ineligible level of play; ineligible team/club/league/roster status; recent
musculoskeletal injury; recent/current concussion; prior concussion/TBI/head injury; head trauma
unrelated to soccer; neurological disease or abnormal neurological examination; psychiatric
disorder; neurodevelopmental disorder/ADHD/learning disability; vestibular/ocular/balance/visual
disorder; medication/substance/alcohol use; medical illness/systemic disease; MRI or imaging
contraindication; explicitly stated missing/incomplete/invalid data before enrollment or baseline;
and three other exclusion criteria. Do not place post-enrollment or analytic exclusions here.

RECRUITMENT RESULTS
Report each field as concise free text: number contacted/invited; screened; eligible; excluded before
enrollment; reasons excluded before enrollment; enrolled; consenting/agreeing; completing baseline
or first visit; and three other recruitment results. Preserve a reported denominator or group in the
same value. Use Uncertain when a number is reported but its stage, denominator, or group is unclear.

RECRUITED POPULATION PROFILE AND COUNTS
Report total population, male, female, age 18–29, age 30–39, age 40–49, and age 50+ counts, followed
by three other reported age categories. Do not derive age-bin counts from means, ranges, percentages,
or individual-level information. Use Not Reported when a count is absent and Uncertain when its
denominator or recruited group is unclear.

FINAL OUTPUT
Return one wrapper object containing recruited_population_records. Each array item must be one flat,
table-ready record containing all schema fields. Repeat the FF-PP code, source file, publication
title, and year in each record. Do not return a nested audit schema, evidence objects, status objects,
analytic-subset records, or post-enrollment exclusion records.
"""

PROMPT_VERSION = "recruited-population-v4"
SCHEMA_VERSION = "3.0"


def build_pdf_messages(pdf_path: Path) -> list[ChatMessage]:
    """Build a direct-PDF recruited-population request."""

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
                        f"Abstract recruited populations for source file {pdf_path.name!r}. "
                        "Read the attached PDF directly and return the flat Form 2 records."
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
) -> tuple[RecruitedPopulationProfile | None, LLMResponse, list[str]]:
    """Abstract recruited populations by sending one original PDF to the model."""

    from medcurio_abstraction.llm import LiteLLMClient

    llm = client or LiteLLMClient()
    response = llm.complete(
        build_pdf_messages(pdf_path),
        response_model=RecruitedPopulationProfile,
        validate_response=False,
    )
    try:
        profile = RecruitedPopulationProfile.model_validate_json(response.content)
    except ValidationError as error:
        return (
            None,
            response,
            [
                f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
                for item in error.errors()
            ],
        )
    if not profile.recruited_population_records:
        return None, response, ["recruited_population_records: at least one record is required"]
    mismatches = [
        index
        for index, record in enumerate(profile.recruited_population_records, start=1)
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


def write_profile(profile: RecruitedPopulationProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_profile_markdown(profile: RecruitedPopulationProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    source_file = profile.recruited_population_records[0].source_file
    lines = [
        f"# Recruited populations: {source_file}",
        "",
        f"- Population records: {len(profile.recruited_population_records)}",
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
    """Save parseable provider JSON even when it does not conform to the schema."""

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    review_path = path.with_suffix(".md")
    review_path.write_text(
        "# Recruited-population response requiring schema repair\n\n"
        "The provider response was preserved and the paper was not marked failed.\n\n"
        "## Validation warnings\n\n" + "\n".join(f"- {error}" for error in errors) + "\n",
        encoding="utf-8",
    )


def write_raw_response(content: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
