# Medcurio publication abstraction

Evidence-grounded extraction of publication profile information from scientific PDFs.

The installable application lives in `src/medcurio_abstraction/`. The normal workflow uses the
`medcurio-*` commands described below. Files under `scripts/` are historical, dataset-specific
maintenance utilities and are not required by the application.

## Development setup

```bash
cd abstraction_system
source .venv/bin/activate
```

The environment is managed with `uv`. To reproduce or update it:

```bash
uv sync
```

The configured LLM provider must be reachable; the default uses Hugging Face and requires an API
token. If you switch to an Ollama model, Ollama must be running separately. OCR of scanned PDFs also
requires the `tesseract` system executable; the Python package alone does not install it.

## Commands

| Command | Purpose |
|---|---|
| `medcurio-extract` | Extract one PDF into page-aware JSON and Markdown. |
| `medcurio-abstract` | Run a supported abstraction level for one PDF. |
| `medcurio-validate` | Validate a publication profile against extracted text. |
| `medcurio-compile` | Compile one abstraction level into a review CSV. |
| `medcurio-batch` | Run a resumable abstraction stage over a PDF directory. |

Extract exactly one PDF with:

```bash
medcurio-extract "RHI_systematic_review_papers/example.pdf"
```

## LLM configuration

Copy `.env.example` to `.env` only when local overrides are needed. The default model is
`huggingface/Qwen/Qwen3.5-9B` through LiteLLM. Credentials are read from
`MEDCURIO_LLM_API_KEY`, `HUGGINGFACE_API_KEY`, or `HF_TOKEN`.

Later, change `MEDCURIO_LLM_MODEL` and the provider's API-key environment variable to
use a hosted model without changing the extraction pipeline.

## Resumable batch processing

The abstraction stage sends each original PDF directly to the configured model. It processes PDFs
sequentially, checkpoints after every file, continues past individual failures, and skips matching
completed outputs on rerun. Text extraction is optional and is not required before abstraction:

```bash
medcurio-batch RHI_systematic_review_papers --stage abstract
```

Batch manifests are written under `output/manifests/`. Use `--force` only when completed
outputs should be regenerated.

Available stages are:

- `extract`
- `abstract` (publication profile)
- `recruited-population`
- `study-design`
- `exposure-assessment`
- `outcome-assessment`
- `analytic-population`
- `analytic-study-design`
- `exposure-representation`
- `outcome-representation`
- `exposure-outcome-results`

The form-specific stages accept `--only "exact filename.pdf"` for a single publication. Form 10
also accepts repeatable `--exclude` values. The Form 10 stage reads its cross-reference workbook;
the other form stages read the source PDF directly.

## Recruited-population abstraction

The second abstraction level reviews each original PDF directly and records separately recruited
populations, recruitment procedures, eligibility criteria, recruitment counts, age, sex or gender,
and soccer participation characteristics. To test one PDF when ready:

```bash
medcurio-abstract "RHI_systematic_review_papers/example.pdf" \
  --level recruited-population \
  --output-dir "output/test_recruited_populations"
```

The resumable sequential batch command is:

```bash
medcurio-batch RHI_systematic_review_papers --stage recruited-population
```

Use `--only "exact filename.pdf"` to process and checkpoint one paper in the same final batch.

Batch results are kept separate from publication profiles under
`output/recruited_populations/<model>/recruited-population-v4/`, with independent manifests named
`output/manifests/recruited-population.<model>.manifest.*`.

## Study-design abstraction

Form 3 reads each original PDF directly, distinguishes parent-study context from the design of the
data reported in the publication, and writes one JSON and one Markdown review file per paper.

To test one paper in the final resumable output location:

```bash
medcurio-batch RHI_systematic_review_papers --stage study-design \
  --only "exact filename.pdf"
```

To process every paper sequentially:

```bash
medcurio-batch RHI_systematic_review_papers --stage study-design
```

Outputs are written under `output/study_designs/<model>/study-design-v1/`. Schema-imperfect model
responses are preserved with validation warnings and marked completed; API or transport failures are
recorded as failed so they can be retried on the next resumable run.

## Compiling review CSVs

Use `medcurio-compile` with the matching abstraction level. For example:

```bash
medcurio-compile output/exposure_assessments/<model>/<version>/*.json \
  --level exposure-assessment \
  --output output/review/exposure_assessments.csv
```

The supported `--level` values mirror the abstraction stages listed above, except `extract` and the
batch-only stage name `abstract`; publication profiles use `publication-profile`.

## Repository layout

```text
src/medcurio_abstraction/  Installable package, shared pipeline code, and CLIs
  analytics/                Analytic population and analytic study-design forms
  exposure/                 Exposure assessment, representation, and result forms
  outcomes/                 Outcome assessment and representation forms
  population/               Recruited-population form and cleanup tools
  publication/              PDF extraction, publication profiles, and validation
  study/                    Study-design form
tests/                     Automated pytest suite
scripts/                   Dataset-specific repair and enrichment utilities
instructions/              Form instructions and reference inputs
output/                    Generated artifacts (when present)
```

### About `scripts/`

The scripts are not tests, are not imported by the main package, and are not installed as commands.
They capture one-time work performed on particular project outputs:

- `add_form10_analytic_sample_sizes.py` and `add_form10_participant_age_ranges.py` run additional
  LLM extraction passes and update a hard-coded Form 10 master CSV.
- `run_form10_missing_six.py` creates Form 10 results for six publications absent from the composite
  reference workbook.
- Files beginning with `manual_fix_` apply source-reviewed corrections to specific Form 9 or Form 10
  output files.

These utilities contain project-, model-, and version-specific paths. Review those paths and back up
the target artifacts before running a script because several modify generated JSON or CSV files in
place. They can be archived once the corresponding corrected outputs have been preserved elsewhere;
deleting them does not affect the installed CLIs or the normal pipeline.

## Development checks

```bash
pytest
ruff check src tests
complexipy
```

Complexipy scans `src/` and uses a configured maximum cognitive complexity of 10. A small set of
existing orchestration functions remains above that target; the limit is intended to prevent new
high-complexity code and guide future consolidation rather than hide those known results.

## Consolidation opportunities

The form modules intentionally keep their schemas and prompts separate, but their execution plumbing
is repetitive. The safest next consolidation is a typed form registry describing each form's stage,
schema and prompt versions, abstractor, writers, output suffix, and compiler. `batch_pipeline.py`, the
single-file abstraction CLI, and the compilation CLI could then dispatch through that registry.
Shared helpers could also own atomic JSON writes, raw/unvalidated-response persistence, manifest
records, and Markdown output. Prompts and Pydantic models should remain form-specific so that
consolidation does not blur the scientific meaning of the forms.
