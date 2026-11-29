# PRING modeling exports

All generated normalized, model-matrix, and strict tensor feature statistics are
fitted from training-partition nodes only. Validation, test, and candidate rows
are transformed using those frozen statistics. Summaries record
`fit_scope=train_only` and the number of nodes used for each node type.

`dataset_id` is content-addressed from complete node, edge, train-edge,
supervised-pair, and candidate-pair hashes. `split_registry_id` includes every
supervised pair assignment rather than only aggregate split counts.

Endpoint supervision uses the versioned
`pring-endpoint-activity-v4-source-inactive-precedence` policy. Numeric threshold labels
require a declared threshold and are restricted to IC50, Ki, Kd, EC50, and
AC50. Endpoint identity is never erased: a common threshold is a binary-task
harmonization choice, not evidence that these observables have identical
mechanistic meaning. Inequality-qualified measurements are labeled only when
the complete molar interval lies on one side of the configured threshold;
otherwise the labeler abstains. Endpoint feature exports include the
normalization status, molar bounds, pX scale, eligibility/exclusion reason, and
the auditable label-decision basis.

PRING now writes stage-organized modeling artifacts under:

```text
<run_dir>/graph/ml/modeling/
```

These files are generated in addition to the existing `graph/ml` exports. They do not change the canonical JSONL graph artifacts, Neo4j loading workflow, or existing Streamlit/analysis implementations.

## Stage 1 — Neo4j GDS baselines

Folder:

```text
graph/ml/modeling/stage1_neo4j_gds_baselines/
```

Includes:

- `compound_target_training_pairs_for_gds.csv`
- `candidate_pairs_for_gds_scoring.csv`
- `relationship_schema_counts.csv`
- `cypher/00_create_observed_interacts_with.cypher`
- `cypher/01_project_modeling_graph.cypher`
- `cypher/02_fastrp_embeddings.cypher`
- `cypher/03_graphsage_embeddings.cypher`
- `cypher/04_link_prediction_pipeline.cypher`

This stage supports Neo4j Graph Data Science baselines using FastRP, GraphSAGE, and a link-prediction pipeline.

## Stage 2 — Knowledge graph embedding baselines

Folder:

```text
graph/ml/modeling/stage2_kg_embedding_baselines/
```

Includes triple files for KG embedding models such as DistMult, ComplEx, and RotatE:

- `entities.tsv`
- `relations.tsv`
- `all_graph_triples.tsv`
- `train_graph_triples_leakage_safe.tsv`
- `target_relation_train.tsv`
- `target_relation_valid.tsv`
- `target_relation_test.tsv`
- `candidate_target_triples_to_score.tsv`
- `pykeen/train.tsv`
- `pykeen/valid.tsv`
- `pykeen/test.tsv`
- `pykeen/candidates_to_score.tsv`

The PyKEEN files are header-free TSVs with `head`, `relation`, and `tail` columns.

## Stage 3 — Advanced heterogeneous GNN models

Folder:

```text
graph/ml/modeling/stage3_heterogeneous_gnn/
```

Includes copied ML-ready files for R-GCN, HGT, HeteroGraphSAGE, or an MLP decoder over compound/protein embeddings:

- node and relation mappings
- full and train-only edge indices
- holdout-removed edges for leakage checking
- compound/protein/endpoint/protein-embedding feature tensors
- compound-target pair labels and candidate pairs
- PyG/DGL-friendly exports under `pyg_export/`

Use `edge_index_train_only.csv` or the train-only edge payload in `pyg_export/heterodata.pt` for leakage-safe validation/test scoring.

## Manifest

The folder also includes:

```text
graph/ml/modeling/modeling_stage_manifest.json
```

This records row counts, file locations, label semantics, and leakage-control notes.

## Scientific-safeguard exports (November 2026)

For a **supervised, inductive CYP classification benchmark**, use the new
`compound_target_predictors.csv` with its separate, row-aligned
`compound_target_predictors_metadata.csv` for labels and split groups. Do not
feed the full evidence-rich pair CSV directly into a classifier: endpoint
counts and potency are the ingredients used to construct the label.

`attribution_exclusions.csv` records ambiguous compound and target mappings,
`classification_readiness.json` provides per-target and per-split binary
readiness, and `predictor_feature_manifest.json` registers the chemistry-only
allowlist, missingness masks, train-only imputation and fingerprint policy.
The raw `node_features_compound.csv` retains similarity degree for audit, but
inductive normalized/model-matrix/tensor exports omit full-graph similarity
features. Incompatible hashed-SMILES/Morgan bit vectors are **never combined**.

Read [Scientific Label and Modeling Integrity](SCIENTIFIC_LABEL_AND_MODELING_INTEGRITY.md)
for interpretation, exclusions, versioned label precedence and acceptance gates.
