"""Schema, prompt, and output helpers for Form 5 outcome assessment."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, ValidationError

if TYPE_CHECKING:
    from medcurio_abstraction.llm import ChatMessage, LiteLLMClient, LLMResponse


class OutcomeAssessmentProfile(BaseModel):
    """One flat, publication-level Form 5 outcome-assessment record."""

    model_config = ConfigDict(extra="forbid")

    family_publication_code: str
    source_file: str
    publication_title: str
    publication_year: str
    outcome_domains_assessed: list[str]

    number_of_distinct_cognitive_outcome_measures: str
    cognitive_measure_1: str
    cognitive_measure_2: str
    cognitive_measure_3: str
    cognitive_measure_4: str
    cognitive_measure_5: str
    other_cognitive_measure_1: str
    other_cognitive_measure_2: str
    other_cognitive_measure_3: str
    cognitive_outcome_notes: str

    number_of_distinct_psychological_or_psychiatric_outcome_measures: str
    psychological_or_psychiatric_measure_1: str
    psychological_or_psychiatric_measure_2: str
    psychological_or_psychiatric_measure_3: str
    psychological_or_psychiatric_measure_4: str
    psychological_or_psychiatric_measure_5: str
    other_psychological_or_psychiatric_measure_1: str
    other_psychological_or_psychiatric_measure_2: str
    other_psychological_or_psychiatric_measure_3: str
    psychological_or_psychiatric_outcome_notes: str

    number_of_distinct_behavioral_outcome_measures: str
    behavioral_measure_1: str
    behavioral_measure_2: str
    behavioral_measure_3: str
    behavioral_measure_4: str
    behavioral_measure_5: str
    other_behavioral_measure_1: str
    other_behavioral_measure_2: str
    other_behavioral_measure_3: str
    behavioral_outcome_notes: str

    number_of_distinct_functional_outcome_measures: str
    functional_measure_1: str
    functional_measure_2: str
    functional_measure_3: str
    functional_measure_4: str
    functional_measure_5: str
    other_functional_measure_1: str
    other_functional_measure_2: str
    other_functional_measure_3: str
    functional_outcome_notes: str

    number_of_distinct_symptomatic_outcome_measures: str
    symptom_measure_1: str
    symptom_measure_2: str
    symptom_measure_3: str
    symptom_measure_4: str
    symptom_measure_5: str
    other_symptom_measure_1: str
    other_symptom_measure_2: str
    other_symptom_measure_3: str
    symptomatic_outcome_notes: str

    number_of_distinct_neurological_or_clinical_outcome_measures: str
    neurological_or_clinical_measure_1: str
    neurological_or_clinical_measure_2: str
    neurological_or_clinical_measure_3: str
    neurological_or_clinical_measure_4: str
    neurological_or_clinical_measure_5: str
    other_neurological_or_clinical_measure_1: str
    other_neurological_or_clinical_measure_2: str
    other_neurological_or_clinical_measure_3: str
    neurological_or_clinical_outcome_notes: str

    number_of_distinct_neuroimaging_outcome_measures: str
    neuroimaging_measure_1: str
    neuroimaging_measure_2: str
    neuroimaging_measure_3: str
    neuroimaging_measure_4: str
    neuroimaging_measure_5: str
    other_neuroimaging_measure_1: str
    other_neuroimaging_measure_2: str
    other_neuroimaging_measure_3: str
    neuroimaging_outcome_notes: str

    number_of_distinct_blood_biomarker_outcome_measures: str
    blood_biomarker_measure_1: str
    blood_biomarker_measure_2: str
    blood_biomarker_measure_3: str
    blood_biomarker_measure_4: str
    blood_biomarker_measure_5: str
    other_blood_biomarker_measure_1: str
    other_blood_biomarker_measure_2: str
    other_blood_biomarker_measure_3: str
    blood_biomarker_outcome_notes: str

    number_of_distinct_other_brain_related_outcome_measures: str
    other_brain_related_measure_1: str
    other_brain_related_measure_2: str
    other_brain_related_measure_3: str
    other_brain_related_measure_4: str
    other_brain_related_measure_5: str
    other_brain_related_measure_6: str
    other_brain_related_measure_7: str
    other_brain_related_measure_8: str
    other_brain_related_outcome_notes: str

    other_outcome_domain_or_measure_1: str
    other_outcome_domain_or_measure_2: str
    other_outcome_domain_or_measure_3: str
    other_outcome_notes: str
    notes: str


SYSTEM_PROMPT = """You abstract Form 5 outcome assessment from scientific publications.

Review the complete attached PDF and return only one JSON object matching the supplied schema. Do
not return Markdown, commentary, candidate passages, intermediate steps, or reasoning.

PURPOSE AND RECORD BOUNDARY
Document every outcome domain assessed and the specific outcome data collected within each domain.
Return exactly one publication-level Outcome Assessment record. Multiple domains, tests,
questionnaires, imaging methods, biomarkers, clinical assessments, recruited populations, visits,
or analysis groups remain in the same record. Do not assign OO codes.

Use only the attached publication. Review the entire PDF, starting with Methods, Measures,
Assessment, Neuropsychological or Cognitive Assessment, Psychological or Symptom Assessment,
Imaging/MRI, Biomarkers, Clinical Assessment, and Laboratory Methods. When needed, review tables,
figure captions, included supplements, appendices, and Results to identify what was assessed. Do not
infer, calculate, derive, or use outside information.

WHAT COUNTS AS AN OUTCOME ASSESSMENT
Record measures, instruments, tests, questionnaires, scales, imaging methods or derived imaging
measures, biomarkers, examinations, diagnoses, clinical assessments, and other outcomes that the
publication establishes were collected or assessed. Preserve the publication's reported names.

Do not treat the following as outcomes merely because they appear in the publication: RHI or soccer
heading exposure measures; recruited-population characteristics; eligibility criteria; demographic
variables; covariates; confounders; predictors; statistical model terms; effect estimates; or
numerical results. A variable may be recorded only when it was itself assessed as an outcome in the
publication. Do not include scores, group differences, associations, p-values, confidence intervals,
or other results.

DOMAIN CLASSIFICATION
Select all applicable values in outcome_domains_assessed:
- Cognitive
- Psychological or psychiatric
- Behavioral
- Functional
- Symptomatic
- Neurological or clinical
- Neuroimaging
- Blood biomarker
- Other brain-related outcome
- Other 1: <reported domain>
- Other 2: <reported domain>
- Other 3: <reported domain>
- Uncertain: <brief explanation>
- Not Reported
- Not Applicable

Use Other brain-related outcome for a brain-relevant domain that does not fit a named domain. Use
Other 1-3 for other unmatched domains or when later reconciliation is needed. If a measure could
reasonably fit more than one domain, place it in the single best-supported domain rather than
duplicating it. Use Uncertain and explain the ambiguity in that domain's notes when a single domain
cannot be selected confidently.

DOMAIN DEFINITIONS
- Cognitive: cognitive or neuropsychological tests, batteries, and subtests.
- Psychological or psychiatric: depression, anxiety, mood, mental health, psychiatric history,
  diagnostic assessments, inventories, questionnaires, or scales. Classify sleep quality, sleep
  disturbance, daytime sleepiness, insomnia, and sleep-disorder questionnaires in this domain unless
  the publication clearly treats the assessment as a different named domain. Do not create an Other
  outcome domain solely for sleep assessment.
- Behavioral: behavioral assessments, ratings, or questionnaires.
- Functional: daily functioning, activity limitation, functional status, or functional quality-of-
  life assessments.
- Symptomatic: concussion or post-concussion symptom scales, headache, dizziness, and other symptom
  assessments not better classified as psychological/psychiatric.
- Neurological or clinical: neurological examinations, clinical assessments or diagnoses, clinical
  history items assessed as outcomes, balance, vestibular, ocular, or motor assessments.
- Neuroimaging: brain imaging modalities, sequences used to assess outcomes, and imaging-derived
  measures such as structural MRI, diffusion/DTI, fMRI, susceptibility imaging, cortical thickness,
  brain volume, or white matter integrity. Do not count scanner manufacturer, field strength,
  acquisition parameters, processing software, or preprocessing steps as separate outcomes.
- Blood biomarker: named blood biomarkers, assays, laboratory measures, or blood-based biological
  outcomes. Do not count an assay platform separately from its analyte unless the platform itself is
  explicitly treated as a distinct outcome.
- Other brain-related outcome: brain-relevant assessments that do not fit the named domains.

MEASURES AND COUNTS
For every selected domain, list each distinct publication-reported measure. A named battery and its
named component tests or subtests should all be documented when the publication clearly reports
them as collected. Count every distinct item entered, including the named battery and separately
reported components. Count a measure only once when it is repeated at multiple visits or used in
multiple analyses. Do not create separate measures for different results, scores, exposure groups,
cut-points, transformations, statistical models, or assessment time points.

Use the five primary measure fields first and the three "other" measure fields for additional
measures beyond five. If more than eight distinct measures belong to a domain, preserve the first
eight in the measure fields, preserve the correct total count, and list the remaining reported names
concisely in that domain's notes. Do not omit them silently.

If a domain was assessed but its specific assessment was not named, enter "Specific assessment not
reported" in its first measure field and use "Uncertain: at least 1; exact number not reported" for
the count. If a selected domain has fewer than eight measures, use Not Applicable for unused measure
slots. If a domain was not assessed, use Not Applicable for its count, every measure field, and its
domain notes.

GENERAL RESPONSE RULES
1. Every field is required. Never return null or a blank string.
2. Use exactly "Not Reported" when relevant information was sought but not found after full review.
3. Use "Uncertain: <brief explanation>" when information is ambiguous, incomplete, or conflicting.
4. Use exactly "Not Applicable" when a domain or field is structurally irrelevant.
5. For outcome_domains_assessed, return ["Not Reported"] when no outcome domain can be identified.
6. Counts must be strings: use a numeral such as "3", or the required Not Reported, Not Applicable,
   or Uncertain response.
7. Preserve full formal measure names and reported acronyms when available. Do not invent formal
   names or silently correct a name unless the intended published name is unambiguous.
8. Keep each measure field concise and table-ready. Include relevant subtest or metric detail, but
   do not include outcome values or results.
9. Use domain notes only for ambiguity, conflicts, overflow beyond eight measures, or information
   needed to interpret that domain. Use the final notes field only for cross-domain issues,
   differences in outcomes assessed across recruited populations, or information that fits nowhere
   else. Do not summarize the publication.
10. Do not use notes to summarize selected domains, repeat measures already listed, or state that
    unreported domains were not assessed. Represent absent domains through their Not Applicable
    fields. Do not claim that the authors explicitly excluded or did not assess a domain unless the
    publication directly states that fact.

OTHER OUTCOMES
Use other_outcome_domain_or_measure_1-3 only for outcomes that do not fit a named domain or Other
brain-related outcome. Preserve the publication's wording and explain reconciliation issues in
other_outcome_notes. Otherwise set all four fields to Not Applicable.

PUBLICATION IDENTIFICATION AND FINAL OUTPUT
Use the supplied FF-PP family/publication code when available; otherwise use Not Reported. Copy the
exact source filename and report the publication title and year. Return one flat JSON object with
every schema field. Do not return a wrapper array, nested audit schema, evidence objects, status
objects, candidate passages, analysis results, or OO codes.
"""

PROMPT_VERSION = "outcome-assessment-v2"
SCHEMA_VERSION = "1.0"


def build_pdf_messages(pdf_path: Path) -> list[ChatMessage]:
    """Build a direct-PDF Form 5 request."""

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
                        f"Abstract Form 5 outcome assessment for source file {pdf_path.name!r}. "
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
) -> tuple[OutcomeAssessmentProfile | None, LLMResponse, list[str]]:
    """Abstract Form 5 from one original PDF."""

    from medcurio_abstraction.llm import LiteLLMClient

    llm = client or LiteLLMClient()
    response = llm.complete(
        build_pdf_messages(pdf_path),
        response_model=OutcomeAssessmentProfile,
        validate_response=False,
    )
    try:
        profile = OutcomeAssessmentProfile.model_validate_json(response.content)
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


def write_profile(profile: OutcomeAssessmentProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_profile_markdown(profile: OutcomeAssessmentProfile, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Outcome assessment: {profile.source_file}",
        "",
        "- Outcome-assessment records: 1",
        f"- Domains assessed: {' | '.join(profile.outcome_domains_assessed)}",
        "",
        "## Structured abstraction",
        "",
        "```json",
        json.dumps(profile.model_dump(mode="json"), indent=2, ensure_ascii=False),
        "```",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_unvalidated_response(content: str, errors: list[str], path: Path) -> None:
    """Preserve a Form 5 response even when it misses the schema."""

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
    else:
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    path.with_suffix(".md").write_text(
        "# Outcome-assessment response requiring schema repair\n\n"
        "The provider response was preserved and the paper was not marked failed.\n\n"
        "## Validation warnings\n\n" + "\n".join(f"- {error}" for error in errors) + "\n",
        encoding="utf-8",
    )


def write_raw_response(content: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")
