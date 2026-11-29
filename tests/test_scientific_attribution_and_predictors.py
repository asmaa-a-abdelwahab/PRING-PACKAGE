"""Constructed counterexamples from scientific review; run without external APIs."""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from pring.enrich.external_enrichment import _fingerprint_features
from pring.utils.predictor_export import write_predictor_exports, classification_readiness
from pring.utils.run_store import RunStore, _endpoint_supervision_decision


def records(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def build_minimal_store(tmp_path, *, targets=("P08684",), compound_ids=(1,), order=None, explicit_target=None):
    store = RunStore(tmp_path / "run", save_raw=False, save_extracted=True)
    nodes = {
        "MeasureGrp": [("mg_id", "MG")],
        "Endpoint": [("endpoint_id", "E")],
        "Substance": [("sid", 10)],
        "Compound": [("cid", cid) for cid in compound_ids],
        "Protein": [("protein_id", p) for p in targets],
    }
    for label, items in nodes.items():
        for key_name, key_val in items:
            props = {key_name: key_val}
            if label == "Endpoint":
                props.update({"value": "1", "unit": "uM", "outcome_label": "IC50"})
            store.save_node({"label": label, "key": {key_name: key_val}, "props": props})

    def relationship(typ, sl, sk, el, ek):
        store.save_relationship({
            "schema_label": typ, "type": typ,
            "start": {"label": sl, "key": sk}, "end": {"label": el, "key": ek}, "props": {},
        })

    relationship("HAS_ENDPOINT", "MeasureGrp", {"mg_id": "MG"}, "Endpoint", {"endpoint_id": "E"})
    relationship("ABOUT_SUBSTANCE", "Endpoint", {"endpoint_id": "E"}, "Substance", {"sid": 10})
    for cid in (order if order is not None else compound_ids):
        relationship("STANDARDIZED_TO", "Substance", {"sid": 10}, "Compound", {"cid": cid})
    for p in targets:
        relationship("TESTED_ON", "MeasureGrp", {"mg_id": "MG"}, "Protein", {"protein_id": p})
    if explicit_target:
        relationship("HAS_TARGET", "Endpoint", {"endpoint_id": "E"}, "Protein", {"protein_id": explicit_target})
    return store


def test_multi_target_measuregroup_abstains_in_derived_and_supervised_exports(tmp_path):
    store = build_minimal_store(tmp_path, targets=("P08684", "P05177"))
    derived = store.materialize_schema_derived_graph(activity_threshold_um=10)
    assert derived["attribution_exclusions"] == {"ambiguous_measuregroup_target_without_endpoint_attribution": 1}
    assert not (store.nodes_dir / "Interaction.jsonl").exists()
    summary = store.materialize_csv_mirrors(activity_threshold_um=10, candidate_pair_mode="all")
    assert summary["ml"]["training_pair_records"] == 0
    assert summary["ml"]["candidate_missing_compound_target_pairs"] == 0
    excluded = records(store.ml_dir / "attribution_exclusions.csv")
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "ambiguous_measuregroup_target_without_endpoint_attribution"
    assert "P08684" in excluded[0]["candidate_protein_refs"]


def test_ambiguous_compound_mapping_independent_of_relationship_order(tmp_path):
    for order in ((1, 2), (2, 1)):
        store = build_minimal_store(tmp_path / str(order), compound_ids=(1, 2), order=order)
        derived = store.materialize_schema_derived_graph(activity_threshold_um=10)
        assert derived["attribution_exclusions"] == {"ambiguous_substance_to_compound_mapping": 1}
        store.materialize_csv_mirrors(activity_threshold_um=10, candidate_pair_mode="all")
        assert records(store.ml_dir / "compound_target_training_pairs.csv") == []
        assert records(store.ml_dir / "candidate_missing_compound_target_pairs.csv") == []
        assert records(store.ml_dir / "attribution_exclusions.csv")[0]["reason"] == "ambiguous_substance_to_compound_mapping"


def test_explicit_endpoint_target_resolves_multitarget_measuregroup(tmp_path):
    store = build_minimal_store(
        tmp_path, targets=("P08684", "P05177"), explicit_target="P08684",
    )
    derived = store.materialize_schema_derived_graph(activity_threshold_um=10)
    assert derived["attribution_exclusions"] == {}
    store.materialize_csv_mirrors(activity_threshold_um=10)
    pairs = records(store.ml_dir / "compound_target_training_pairs.csv")
    assert len(pairs) == 1
    assert pairs[0]["label"] == "1"
    assert "P08684" in pairs[0]["protein_node_ref"]
    assert "P05177" not in pairs[0]["protein_node_ref"]


@pytest.mark.parametrize("outcome,weak,label,reason", [
    ("inactive", False, 0, "source_inactive_concordant_with_weak_interval"),
    ("inactive", True, 0, "source_inactive_concordant_with_weak_interval"),
    (None, False, None, "weak_numeric_activity_not_configured_as_negative"),
    (None, True, 0, "complete_interval_strictly_above_threshold"),
    ("active", False, None, "numeric_weak_conflicts_with_source_active"),
    ("active", True, None, "numeric_weak_conflicts_with_source_active"),
])
def test_source_outcome_vs_weak_numeric_policy(outcome, weak, label, reason):
    row = {"endpoint_type": "IC50", "value_molar": 20e-6, "has_numeric_value": True}
    if outcome:
        row["outcome_label"] = outcome
    actual = _endpoint_supervision_decision(row, activity_threshold_um=10, weak_activity_as_negative=weak)
    assert (actual["label"], actual["reason"]) == (label, reason)


def test_conflicting_endpoint_metadata_prevents_labels_even_if_materialized():
    actual = _endpoint_supervision_decision({
        "source_metadata_conflict": True, "endpoint_type": "IC50",
        "value_molar": 1e-6, "supervision_label": 1,
    }, activity_threshold_um=10)
    assert actual["label"] is None
    assert actual["reason"] == "conflicting_source_metadata_for_same_endpoint"


def test_invalid_fingerprint_never_returns_hash_bits():
    out = _fingerprint_features("not-a-valid-smiles-]", n_bits=32)
    assert out["fingerprint_available"] is False
    assert out["fingerprint_method"] == "invalid_smiles"
    assert not any(k.startswith("fp_") for k in out)


def test_predictor_export_excludes_evidence_and_requires_one_fingerprint_space(tmp_path):
    compounds = [
        {"node_ref": "Compound|cid=1", "properties_molecular_weight": 88.0,
         "molgraph_fingerprint_method": "rdkit_morgan_radius2", "molgraph_fingerprint_available": "true",
         "molgraph_fingerprint_nbits": 256, **{f"molgraph_fp_{i}": i % 2 for i in range(256)}},
        {"node_ref": "Compound|cid=2", "properties_molecular_weight": 100.0,
         "molgraph_fingerprint_method": "hashed_smiles_ngram_fallback", "molgraph_fingerprint_available": "true",
         "molgraph_fingerprint_nbits": 256, **{f"molgraph_fp_{i}": 1 for i in range(256)}},
    ]
    pairs = [
        {"compound_node_ref": "Compound|cid=1", "protein_node_ref": "Protein|protein_id=P08684",
         "label": 1, "split": "train", "split_group": "G1", "positive_endpoint_count": 18,
         "bindingdb_best_affinity_value": 0.1, "similarity_degree": 500},
        {"compound_node_ref": "Compound|cid=2", "protein_node_ref": "Protein|protein_id=P08684",
         "label": 0, "split": "test", "split_group": "G2", "positive_endpoint_count": 0},
    ]
    manifest = write_predictor_exports(
        tmp_path, compound_feature_rows=compounds, protein_feature_rows=[],
        training_pair_rows=pairs, candidate_rows=[],
    )
    assert manifest["fingerprint_block_included"] is False
    assert manifest["compounds_with_verified_morgan"] == 1
    x = records(tmp_path / "compound_target_predictors.csv")
    assert len(x) == 2
    assert set(x[0]) == set(manifest["predictor_columns"])
    assert not any(any(word in k for word in ("bindingdb", "endpoint", "evidence", "similarity", "label", "split", "morgan")) for k in x[0])
    assert x[0]["molecular_weight"] == "88.0"
    assert x[1]["molecular_weight"] == "100.0"
    metadata = records(tmp_path / "compound_target_predictors_metadata.csv")
    assert [r["label"] for r in metadata] == ["1", "0"]
    assert metadata[1]["fingerprint_status"] == "missing_or_non_morgan_method"


def test_supervised_readiness_checks_classes_groups_and_heldout_paths():
    readiness = classification_readiness(
        training_pair_rows=[{
            "protein_node_ref": "Protein|protein_id=P08684", "compound_node_ref": "Compound|cid=1",
            "label": 1, "split": "train", "split_group": "G1",
        }],
        protein_feature_rows=[{"node_ref": "Protein|protein_id=P08684"}],
        predictor_manifest={
            "fingerprint_block_included": False,
            "training_pairs_without_any_molecular_descriptor": 1,
            "descriptor_fit_stats": {},
        },
        train_edge_rows=[{"start_node_ref": "Compound|cid=999", "end_node_ref": "Protein|protein_id=P08684"}],
        heldout_compound_refs={"Compound|cid=999"},
        heldout_evidence_nodes=set(),
    )
    assert readiness["status"] == "not_ready"
    assert "fewer_than_five_target_proteins" in readiness["blockers"]
    assert "heldout_compound_or_evidence_path_in_train_edges" in readiness["blockers"]
    assert readiness["per_target"]["Protein|protein_id=P08684"]["splits"]["test"]["negative"] == 0


def test_historical_cross_product_interaction_is_invalidated_on_rematerialization(tmp_path):
    from pring.utils.run_store import _node_ref, _stable_id
    store = build_minimal_store(tmp_path, targets=("P08684", "P05177"))
    pair = ("Compound|cid=1", "Protein|protein_id=P08684")
    old_id = _stable_id("|".join(pair), prefix="interaction")
    old_ref = _node_ref("Interaction", {"interaction_id": old_id})
    store.save_node({
        "label": "Interaction", "key": {"interaction_id": old_id},
        "props": {"created_by": "PRING", "label": "curated_active", "confidence": "old"},
    })
    store.save_relationship({
        "schema_label": "ASSERTS_CHEMICAL", "type": "ASSERTS_CHEMICAL",
        "start": {"label": "Interaction", "key": {"interaction_id": old_id}},
        "end": {"label": "Compound", "key": {"cid": 1}}, "props": {},
    })
    derived = store.materialize_schema_derived_graph(activity_threshold_um=10)
    assert derived["invalidated_historical_interactions"] == 1
    store.materialize_csv_mirrors(activity_threshold_um=10)
    interaction = records(store.nodes_csv_dir / "Interaction.csv")[0]
    assert interaction["props_label"] == "curated_unlabeled"
    assert interaction["props_supervision_eligible"] == "false"
    assert old_ref not in (store.ml_dir / "edge_index_train_only.csv").read_text(encoding="utf-8-sig")


def test_sparql_emits_complementary_endpoint_bindings_and_retrieval_quality():
    from pring.config import BuildCaps, BuildFlags, SparqlConfig
    from pring.extract.pubchem_sparql_mirror import PubChemSparqlMirrorExtractor

    class Client:
        cfg = SparqlConfig()

    base = {
        "mg": {"value": "http://rdf.ncbi.nlm.nih.gov/pubchem/measuregroup/MG1"},
        "endpoint": {"value": "http://rdf.ncbi.nlm.nih.gov/pubchem/endpoint/EP1"},
        "sub": {"value": "http://rdf.ncbi.nlm.nih.gov/pubchem/substance/SID1"},
        "compound": {"value": "http://rdf.ncbi.nlm.nih.gov/pubchem/compound/CID1"},
    }
    first = {**base, "value": {"value": "1"}}
    second = {**base, "unit": {"value": "uM"}}
    third = {**base, "value": {"value": "20"}}
    extractor = PubChemSparqlMirrorExtractor(Client())
    extractor._select_evidence_rows_adaptive = lambda *args, **kwargs: ([first, second, third], 0, 0, None)
    result = list(extractor._emit_from_measuregroups(
        ["measuregroup:MG1"], BuildCaps(), BuildFlags(),
    ))
    endpoints = [r["data"] for r in result if r["kind"] == "endpoint"]
    assert len(endpoints) == 3
    assert endpoints[1]["unit"] == "uM"
    assert endpoints[2]["source_metadata_conflict"] is True
    assert "value" in endpoints[2]["source_metadata_conflict_fields"]
    report = [r["data"] for r in result if r["kind"] == "retrieval_quality"]
    assert len(report) == 1
    assert report[0]["status"] == "complete"
    assert report[0]["endpoints_with_conflicting_source_metadata"] == 1


def test_spatially_partial_sparql_retrieval_is_reported_not_silenced():
    from pring.config import BuildCaps, BuildFlags, SparqlConfig
    from pring.extract.pubchem_sparql_mirror import PubChemSparqlMirrorExtractor

    class Client:
        cfg = SparqlConfig()

    extractor = PubChemSparqlMirrorExtractor(Client())
    extractor._select_evidence_rows_adaptive = lambda *args, **kwargs: ([], 1, 1, RuntimeError("timeout"))
    result = list(extractor._emit_from_measuregroups(
        ["measuregroup:MG1"], BuildCaps(), BuildFlags(),
    ))
    qa = [item["data"] for item in result if item["kind"] == "retrieval_quality"]
    assert len(qa) == 1
    assert qa[0]["status"] == "partial"
    assert qa[0]["failed_measuregroups"] == 1
