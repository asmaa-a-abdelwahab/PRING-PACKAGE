# PRING-PACKAGE v0.2.1 – scientific-integrity remediation

This release implements the safeguards requested in the 2026-11-29
implementation assessment. These are **code changes**, not evidence that a new
CYP450 dataset has been collected or validated.

## Source changes

- `pring/utils/run_store.py`: introduced one shared endpoint attribution rule
  for graph-derived interactions, supervised pair labels and BindingDB path
  joins. Relationships are collected as sets rather than overwritten by the
  last encountered edge. Rejected paths remain in `attribution_exclusions.csv`
  and are excluded from both supervised examples and unknown-pair candidates.
  Older PRING interactions with no longer valid attribution are invalidated on
  schema re-materialization and omitted from train-only graph edges.
- `pring/utils/run_store.py`: advanced label policy to v4. A source-declared
  inactive with an entirely weak numeric IC50 interval remains negative even
  if the optional threshold-derived weak-negative policy is off. Numeric/source
  conflicts and inconsistent endpoint metadata abstain. Raw endpoint exports
  retain decision, provenance and reason. Reported label policy IDs are updated.
- `pring/enrich/external_enrichment.py`: removed the pseudo-Morgan hashed-SMILES
  fallback, which formerly reused the same `fp_*` columns. Missing RDKit,
  absent or invalid SMILES explicitly mark fingerprints unavailable instead.
  Legacy fallback bits are ignored in downstream compound feature rows.
- `pring/utils/predictor_export.py` (new): explicit, numeric-only, model input
  tables with aligned metadata/label tables and an allowlist limiting predictors
  to molecular structure/physicochemical descriptors, uniform Morgan bits and
  target identity. Train-only imputation with missingness masks, no direct
  endpoint, same-pair BindingDB, text-mining or similarity-degree inputs.
- `pring/utils/run_store.py`: added per-target and per-split supervised binary
  classification readiness, split-group independence and held-out edge checks.
  Existing inductive compound tensors exclude full-graph similarity degree.
- `pring/extract/pubchem_sparql_mirror.py`: emits complementary metadata from
  repeated SPARQL endpoint bindings, flags conflicting values, tracks retrieval
  failures and query-cap truncation in an extractable summary row. Partial
  retrieval prevents a final-modeling-ready verdict.
- `pring/extract/pubchem_core.py`: retains source-metadata conflict flags on
  Endpoint nodes for audit and label abstention.

## New run artifacts

The following files are created after running the package's CSV/ML export
(not bundled as fabricated or precomputed test results):

```text
graph/ml/attribution_exclusions.csv
graph/ml/compound_target_predictors.csv
graph/ml/compound_target_predictors_metadata.csv
graph/ml/compound_target_candidate_predictors.csv
graph/ml/compound_target_candidate_predictors_metadata.csv
graph/ml/predictor_feature_manifest.json
graph/ml/classification_readiness.json
```

`graph/run_quality_report.json` and `graph/ml/modeling_readiness_manifest.json`
now include the new checks. Raw evidence tables are preserved for audit but
must not be treated as numeric predictor matrices.

## Regression tests and limitations

Added constructed tests in
`tests/test_scientific_attribution_and_predictors.py`, including reversed
relationship order, multi-CYP measure groups, explicit endpoint-to-target
attribution, historical interaction invalidation, label precedence, legacy
fingerprint methods, predictor allowlisting, class/group coverage and SPARQL
metadata/retrieval failures.

The package was tested locally without a new PubChem harvest, live Neo4j
instance, HPC execution, training a CYP model or assessing clinical/biological
accuracy. The README and
`docs/SCIENTIFIC_LABEL_AND_MODELING_INTEGRITY.md` document the necessary
full-scale thesis/publication acceptance checks and important risks.
