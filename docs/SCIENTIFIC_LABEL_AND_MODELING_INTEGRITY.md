# PRING scientific label integrity and supervised benchmark policy

**Implemented:** 2026-11-29. **Label policy:** `pring-endpoint-activity-v4-source-inactive-precedence`.

This document describes implemented software safeguards, **not** a claim that the
PubChem evidence collected for any particular run has been biologically validated.
A valid software export, a reproducible dataset, and a thesis-quality classifier
are three different acceptance conditions.

## 1. Endpoint-to-compound-to-CYP assignment

For every `(Endpoint, MeasureGrp)` evidence path, PRING now accumulates **sets**
of substance, standardized compound, and target relationships before constructing
supervised examples. It never resolves an ambiguous relationship by iteration
order. The assignment is allowed only when:

- the endpoint references at least one substance;
- every referenced substance maps to a compound, and all such mappings converge
  on exactly **one** compound;
- the measure group has **one** participating protein, **or** the endpoint has
  an explicit, unambiguous `Endpoint -> Protein` target relationship;
- an endpoint-specific protein, if present, is a valid member of the measure
  group's recorded proteins.

Where an endpoint-specific target is unavailable and the measure group contains
more than one protein, PRING **does not** distribute the same endpoint label to
each participating CYP. It abstains. It also abstains for multiple standardized
compounds, unknown target identities, or inconsistent paths.

**Files:** `graph/ml/attribution_exclusions.csv` records one row per rejected
endpoint/measure-group assignment, candidate compounds/proteins, and reason.
Candidate pairs touching such an uncertain path are withheld from the unknown-
pair sampling pool, too. Original source nodes and relationships remain in the
canonical graph for investigation.

After running the schema derivation step on an **older** run, PRING marks older
PRING-generated `Interaction` nodes no longer supported by a unique attribution
as `curated_unlabeled`, `supervision_eligible=false`, and
`attribution_status=invalidated_on_rematerialization`. Invalidated interaction
edges are excluded from the train-only/outcome-safe edge exports. Historical raw
JSONL is append-only and retained for audit; the full graph may still show the
old assertion relationship and must not be used as a leakage-safe training
projection. Re-run schema derivation **before** re-exporting old runs.

## 2. Registered endpoint label decision (v4)

For a declared concentration cutoff `τ`, the valid numerical endpoints are
IC50, Ki, Kd, EC50 and AC50. The common cutoff is an operational binary target,
not proof of equivalent mechanisms. Distinct endpoint types are never converted
into each other. Invalid units, unsupported quantities, approximate values with
unknown uncertainty, crossing intervals and conflicting metadata abstain.

| Source activity | Numerically complete interval | Weak-as-negative | Decision |
|---|---|---|---|
| Inactive | Entirely at/below τ | Either | Abstain: conflicting |
| Inactive | Entirely strictly above τ | Either | **0**, source-confirmed inactive |
| Active | Entirely at/below τ | Either | **1**, concordant |
| Active | Entirely strictly above τ | Either | Abstain: conflicting |
| Unspecified | Entirely at/below τ | Either | **1**, threshold-supported |
| Unspecified | Entirely strictly above τ | False | Abstain: weak numerical evidence |
| Unspecified | Entirely strictly above τ | True | **0**, weak threshold-defined negative |
| Any unambiguous source status | Crosses τ, or approximate/unknown qualifier | Either | Abstain when an eligible numerical measurement is insufficient |
| Inactive / active | No comparable numerical interval/unsupported type | Either | Source-declared 0 / 1 when no conflicting metadata exists |
| Conflicting or ambiguous source labels | Any | Either | Abstain |

An explicit source-declared inactive at IC50 20 µM with a 10 µM cutoff is
retained as class **0** even if weak-as-negative is disabled. A weak measurement
with **no** explicit inactive outcome abstains when weak-as-negative is false.
Every normalized Endpoint export preserves `label_decision_reason`,
`label_evidence_basis`, `label_reliability` and `label_policy_id`.

## 3. Fingerprint integrity and model-input segregation

`pring.enrich.external_enrichment._fingerprint_features` now emits only RDKit
**Morgan radius 2 / 256-bit** fingerprints. A missing RDKit installation, absent
SMILES or invalid molecule produces `fingerprint_available=false` and a reason.
Previously emitted `hashed_smiles_ngram_fallback` bits are not reused as Morgan
`fp_*` columns by the compound feature builder.

The audit file `compound_target_training_pairs.csv` contains evidence counts,
endpoint potency, BindingDB and text-mining summaries. **Never use it by
automatically selecting all numeric columns for machine learning.**

Use the new aligned files instead:

| File | Meaning |
|---|---|
| `graph/ml/compound_target_predictors.csv` | Numeric **X** for supervised rows, chemistry and fixed CYP identity only |
| `graph/ml/compound_target_predictors_metadata.csv` | Row index, **y**, split, compound, target, split-group, fingerprint QA; not a predictor |
| `graph/ml/compound_target_candidate_predictors.csv` | Numeric **X** for sampled unknown candidate pairs |
| `graph/ml/compound_target_candidate_predictors_metadata.csv` | Candidate identity and QA sidecar, same row order |
| `graph/ml/predictor_feature_manifest.json` | Explicit allowlist, excluded evidence features, fitting scope, fingerprint validation, imputation statistics |

The allowed predictors are a small fixed set of molecular descriptors, verified
Morgan bits (only if the **entire in-scope pair collection** has consistent
fingerprint representations), and CYP/protein-identity indicators. If any
compound has unavailable/incompatible fingerprints, the fingerprint block is
omitted **for the entire export** and the condition is flagged; there is no
implicit mixing with text hashes. Descriptors are imputed using **train-only**
means with a missingness mask, so missing is not silently treated as zero.

For inductive GNNs, `node_features_compound_model_matrix.csv` and
`node_features_compound_tensor.csv` now also omit full-catalog similarity degree
and `has_similarity_neighbors`. The **raw audit** table
`node_features_compound.csv` retains these fields to document availability.
The model tensors still represent a different use case from the strict tabular
predictor export: model architecture and allowable edge types require separate
leakage review.

## 4. Readiness gates (never substitute for scientific results)

`graph/ml/classification_readiness.json` checks whether each target has both
positive and negative examples in **train, val and test**; whether there are
at least two independent training compound groups **per class**, no split-group
overlap, no held-out compound/evidence paths in the train-only graph, verified
fingerprints, usable molecular descriptors, and at least five target proteins.
A failed check means **do not claim a five-CYP supervised classification
benchmark is ready**. A run may nevertheless remain usable for exploratory KG
analysis or positive–unlabeled ranking (provided that protocol is validated).

The main `graph/run_quality_report.json` includes this classification report,
retrieval status, and attribution exclusions. The SPARQL extractor writes a
`retrieval_quality` row with skipped chunks/measure groups, query-cap stops,
and source metadata conflicts; any known partial SPARQL evidence retrieval
blocks **final-modeling** readiness. When another extractor does not record
this information, the report marks it `not_recorded`; it must not be mistaken
for verified extraction completeness.

All non-train pair evidence remains in `graph/ml/edge_index.csv` for **graph
exploration**. Use `edge_index_train_only.csv` for the documented cold-compound
inductive protocol; do not substitute the full graph or the transductive graph
without explicitly changing the evaluation claim. Even a strict train-only edge
export is not a substitute for checking every external enrichment feature's
prediction-time availability.

## 5. Defense/paper acceptance before community release

1. Run the full collection from scratch after implementing safeguards; archive
   raw source data, source revision, configuration, failure logs, and manifest.
2. Inspect `attribution_exclusions.csv` and report exact exclusion counts and
   their effect per CYP, assay, endpoint type and evidence source.
3. Validate chemical identity (CID, standardization, stereochemistry/salts)
   and unambiguous CYP-specific assay design with an expert-reviewed sample.
4. Check `classification_readiness.json` and `predictor_feature_manifest.json`;
   do not train/evaluate the binary model while a required block is failing.
5. Compare to ligand-only, molecular-descriptor-only, fingerprint, CYP-identity,
   and simple non-GNN baselines; use group-disjoint split folds and test once.
6. Report overall/per-CYP metrics with confidence intervals, label provenance,
   sensitivity to endpoint type and cutoff, coverage/missingness and abstentions.
7. Separately evaluate positive–unlabeled vs supervised protocols. Never label
   unknown pairs as confirmed negatives. Do not claim Ki, Kd, EC50 and AC50
   are direct CYP inhibition without assay evidence.
8. Validate Neo4j and PRING-APP loading/prediction display separately. No
   real source downloads, HPC training, clinical interpretation, or publication
   benchmark evaluation are claimed by the package's unit tests.

## Tests

```bash
python -m pip install -e '.[dev,chem]'
python -m pytest -q tests/test_scientific_attribution_and_predictors.py
python -m pytest -q
```

The constructed examples cover multi-target groups, two competing compounds in
reversed relationship order, endpoint-specific target evidence, source-vs-numeric
precedence, conflicting source bindings, RDKit failures, legacy interactions,
predictor leakage and per-CYP readiness. These are **software regression tests**,
not an empirical validation of the biological dataset.
