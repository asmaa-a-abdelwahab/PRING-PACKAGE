"""Leakage-controlled, chemistry-only binary CYP predictor exports.

Intentionally separate from the full evidence/audit tables. Only molecular
features and known target identity are used. No labels, endpoint summaries,
BindingDB affinities, text mining, target outcome graph features, full-catalog
similarity degree or graph-derived evidence are permitted in model X.
"""
from __future__ import annotations

import csv
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable


# Stable, explicitly justified molecular input columns. Do not infer features
# from arbitrary columns or outcomes. The first available non-empty alias wins.
MOLECULAR_DESCRIPTOR_SOURCES: dict[str, tuple[str, ...]] = {
    "molecular_weight": ("molgraph_molecular_weight", "properties_molecular_weight"),
    "xlogp": ("molgraph_xlogp", "properties_xlogp3", "properties_xlogp"),
    "tpsa": ("molgraph_tpsa", "properties_tpsa"),
    "hbond_donor_count": ("molgraph_hbond_donor_count", "properties_hbond_donor_count"),
    "hbond_acceptor_count": ("molgraph_hbond_acceptor_count", "properties_hbond_acceptor_count"),
    "rotatable_bond_count": ("molgraph_rotatable_bond_count", "properties_rotatable_bond_count"),
    "heavy_atom_count": ("molgraph_heavy_atom_count", "properties_heavy_atom_count"),
    "formal_charge": ("molgraph_charge", "properties_charge"),
    "formula_atom_count": ("molgraph_formula_atom_count",),
    "formula_hetero_atom_count": ("molgraph_formula_hetero_atom_count",),
}


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _numeric(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (ValueError, TypeError):
        return None


def _truthy(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes"}


def _protein_feature_name(ref: str) -> str:
    protein_id = ref.split("protein_id=", 1)[-1].split("|", 1)[0] if "protein_id=" in ref else ref
    return "target_" + (re.sub(r"[^A-Za-z0-9]+", "_", protein_id).strip("_") or "unknown")


def _compound_descriptor(row: dict[str, Any], name: str) -> float | None:
    for col in MOLECULAR_DESCRIPTOR_SOURCES[name]:
        result = _numeric(row.get(col))
        if result is not None:
            return result
    return None


def _fingerprint_check(row: dict[str, Any], expected_bits: int = 256) -> str:
    method = str(row.get("molgraph_fingerprint_method") or "").strip()
    if method != "rdkit_morgan_radius2":
        return "missing_or_non_morgan_method"
    if not _truthy(row.get("molgraph_fingerprint_available")):
        return "fingerprint_unavailable"
    bits = _numeric(row.get("molgraph_fingerprint_nbits"))
    if bits != expected_bits:
        return "fingerprint_size_mismatch"
    if any(_numeric(row.get(f"molgraph_fp_{idx}")) not in (0.0, 1.0) for idx in range(expected_bits)):
        return "missing_or_invalid_fingerprint_bit"
    return "valid"


def write_predictor_exports(
    out_dir: Path,
    *,
    compound_feature_rows: list[dict[str, Any]],
    protein_feature_rows: list[dict[str, Any]],
    training_pair_rows: list[dict[str, Any]],
    candidate_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Write aligned X/metadata files, with descriptor imputers fit on train only.

    Full chemical fingerprints are exported only when all compounds in the
    training/candidate scope use the exact same verified RDKit representation.
    Otherwise the fingerprint block is omitted from both files and explicitly
    reported as unavailable; missing molecular descriptors carry masks.
    """
    out_dir = Path(out_dir)
    compounds = {str(r.get("node_ref")): r for r in compound_feature_rows}
    proteins = sorted({str(r.get("protein_node_ref")) for r in training_pair_rows + candidate_rows if r.get("protein_node_ref")})
    target_cols = sorted({_protein_feature_name(ref) for ref in proteins})
    all_pairs = training_pair_rows + candidate_rows
    scoped_compounds = sorted({str(r.get("compound_node_ref")) for r in all_pairs})
    fingerprint_reasons = {ref: _fingerprint_check(compounds.get(ref, {})) for ref in scoped_compounds}
    all_fingerprints_valid = bool(scoped_compounds) and all(val == "valid" for val in fingerprint_reasons.values())
    fingerprint_cols = [f"morgan_r2_256_{i:03d}" for i in range(256)] if all_fingerprints_valid else []

    descriptor_cols = list(MOLECULAR_DESCRIPTOR_SOURCES)
    train_pairs = [r for r in training_pair_rows if str(r.get("split") or "").lower() == "train"]
    fit_stats: dict[str, dict[str, Any]] = {}
    for feature in descriptor_cols:
        valid = [
            _compound_descriptor(compounds.get(str(pair.get("compound_node_ref")), {}), feature)
            for pair in train_pairs
        ]
        train_values = [v for v in valid if v is not None]
        fit_stats[feature] = {
            "train_nonmissing": len(train_values),
            "train_missing": len(train_pairs) - len(train_values),
            "mean_train_only": sum(train_values) / len(train_values) if train_values else 0.0,
            "imputed_without_training_evidence": not bool(train_values),
        }

    x_columns = (
        descriptor_cols + [f"missing_{feature}" for feature in descriptor_cols]
        + target_cols + fingerprint_cols
    )
    metadata_columns = [
        "row_index", "compound_node_ref", "protein_node_ref", "label",
        "split", "split_group", "fingerprint_status", "molecular_descriptor_present_count",
    ]
    audit: dict[str, Any] = {}

    for name, pairs in (
        ("compound_target_predictors", training_pair_rows),
        ("compound_target_candidate_predictors", candidate_rows),
    ):
        x_rows: list[dict[str, Any]] = []
        meta_rows: list[dict[str, Any]] = []
        for i, pair in enumerate(pairs):
            cref = str(pair.get("compound_node_ref") or "")
            pref = str(pair.get("protein_node_ref") or "")
            compound = compounds.get(cref, {})
            x: dict[str, Any] = {}
            known = 0
            for feature in descriptor_cols:
                value = _compound_descriptor(compound, feature)
                if value is not None:
                    known += 1
                x[feature] = value if value is not None else fit_stats[feature]["mean_train_only"]
                x[f"missing_{feature}"] = int(value is None)
            for target in target_cols:
                x[target] = int(target == _protein_feature_name(pref))
            for j, col in enumerate(fingerprint_cols):
                x[col] = int(float(compound[f"molgraph_fp_{j}"]))
            x_rows.append(x)
            meta_rows.append({
                "row_index": i,
                "compound_node_ref": cref,
                "protein_node_ref": pref,
                "label": pair.get("label", ""),
                "split": pair.get("split", ""),
                "split_group": pair.get("split_group", ""),
                "fingerprint_status": fingerprint_reasons.get(cref, "missing"),
                "molecular_descriptor_present_count": known,
            })
        _write_csv(out_dir / f"{name}.csv", x_rows, x_columns)
        _write_csv(out_dir / f"{name}_metadata.csv", meta_rows, metadata_columns)
        audit[name] = {"rows": len(pairs), "predictor_columns": len(x_columns), "metadata_rows": len(meta_rows)}

    reason_counts: dict[str, int] = defaultdict(int)
    for reason in fingerprint_reasons.values():
        reason_counts[reason] += 1
    manifest = {
        "schema": "pring-chemical-predictors-v1",
        "task": "CYP-specific compound activity classification under declared endpoint policy",
        "prediction_protocol": "cold_compound_inductive",
        "training_fit_scope": "split=train only",
        "allowed_feature_sources": ["compound molecular descriptors", "RDKit Morgan radius=2, 256-bit fingerprint", "protein identity"],
        "explicitly_prohibited_predictors": [
            "endpoint outcomes and potency", "positive/negative/ambiguous endpoint counts",
            "evidence and assay counts", "BindingDB same-pair affinities",
            "textmine same-pair evidence", "full-graph similarity degree",
            "interaction and graph labels", "split labels/IDs",
        ],
        "descriptor_sources": MOLECULAR_DESCRIPTOR_SOURCES,
        "descriptor_fit_stats": fit_stats,
        "target_identity_columns": target_cols,
        "predictor_columns": x_columns,
        "fingerprint_block_included": all_fingerprints_valid,
        "fingerprint_policy": "all in-scope compound fingerprints must be RDKit Morgan radius=2 nBits=256; never mix hashed SMILES",
        "fingerprint_missing_reasons": dict(sorted(reason_counts.items())),
        "compounds_in_scope": len(scoped_compounds),
        "compounds_with_verified_morgan": sum(v == "valid" for v in fingerprint_reasons.values()),
        "training_pairs_without_any_molecular_descriptor": sum(
            not any(_compound_descriptor(compounds.get(str(row.get("compound_node_ref")), {}), f) is not None for f in descriptor_cols)
            for row in training_pair_rows
        ),
        "files": audit,
        "aligned_rows": True,
        "label_not_in_X": True,
        "audit_metadata_is_not_a_predictor": True,
    }
    (out_dir / "predictor_feature_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return manifest


def classification_readiness(
    *,
    training_pair_rows: list[dict[str, Any]],
    protein_feature_rows: list[dict[str, Any]],
    predictor_manifest: dict[str, Any],
    train_edge_rows: list[dict[str, Any]],
    heldout_compound_refs: set[str],
    heldout_evidence_nodes: set[str],
) -> dict[str, Any]:
    """Task-level evidence check; never confuse successful export with validity."""
    blockers: list[str] = []
    warnings: list[str] = []
    proteins = sorted({str(row.get("node_ref")) for row in protein_feature_rows})
    if len(proteins) < 5:
        blockers.append("fewer_than_five_target_proteins")
    if not training_pair_rows:
        blockers.append("no_supervised_training_pairs")
    if not predictor_manifest["fingerprint_block_included"]:
        blockers.append("fingerprints_not_uniform_rdkit_morgan_for_modeling_scope")
    if predictor_manifest["training_pairs_without_any_molecular_descriptor"]:
        blockers.append("supervised_pairs_missing_all_molecular_descriptors")
    if any(v["imputed_without_training_evidence"] for v in predictor_manifest["descriptor_fit_stats"].values()):
        warnings.append("some_descriptor_statistics_have_no_training_observations")
    if not any(str(row.get("split")) == "train" for row in training_pair_rows):
        blockers.append("training_split_empty")

    per_cyp: dict[str, Any] = {}
    split_sets: dict[str, set[str]] = defaultdict(set)
    for pair in training_pair_rows:
        split_sets[str(pair.get("split") or "missing")].add(str(pair.get("split_group") or ""))
    intersecting = [
        f"{left}/{right}"
        for i, left in enumerate(sorted(split_sets))
        for right in sorted(split_sets)[i+1:]
        if split_sets[left] & split_sets[right]
    ]
    if intersecting:
        blockers.append("compound_similarity_split_groups_overlap")
    for protein in proteins:
        rows = [r for r in training_pair_rows if str(r.get("protein_node_ref")) == protein]
        split_distribution: dict[str, dict[str, Any]] = {}
        protein_blockers = []
        for split in ("train", "val", "test"):
            relevant = [r for r in rows if str(r.get("split")) == split]
            n_pos = sum(str(r.get("label")) == "1" for r in relevant)
            n_neg = sum(str(r.get("label")) in ("0", "0.0") for r in relevant)
            pos_groups = {str(r.get("split_group")) for r in relevant if str(r.get("label")) == "1"}
            neg_groups = {str(r.get("split_group")) for r in relevant if str(r.get("label")) in ("0", "0.0")}
            split_distribution[split] = {
                "positive": n_pos, "negative": n_neg,
                "independent_compound_groups": len({str(r.get("split_group")) for r in relevant}),
                "positive_groups": len(pos_groups), "negative_groups": len(neg_groups),
            }
            if not n_pos or not n_neg:
                protein_blockers.append(f"{split}_missing_class")
            if split == "train" and (len(pos_groups) < 2 or len(neg_groups) < 2):
                protein_blockers.append("train_has_fewer_than_two_groups_per_class")
        per_cyp[protein] = {
            "status": "ready" if not protein_blockers else "not_ready",
            "blockers": protein_blockers,
            "splits": split_distribution,
        }
    if per_cyp and any(info["status"] != "ready" for info in per_cyp.values()):
        blockers.append("per_target_binary_class_or_independent_group_coverage_insufficient")
    forbidden_refs = heldout_compound_refs | heldout_evidence_nodes
    leaking_edges = [
        edge for edge in train_edge_rows
        if str(edge.get("start_node_ref")) in forbidden_refs
        or str(edge.get("end_node_ref")) in forbidden_refs
    ]
    if leaking_edges:
        blockers.append("heldout_compound_or_evidence_path_in_train_edges")
    return {
        "status": "ready" if not blockers else "not_ready",
        "ready_for_supervised_binary_classification": not blockers,
        "blockers": blockers,
        "warnings": warnings,
        "per_target": per_cyp,
        "group_overlap": intersecting,
        "heldout_evidence_edges_in_train": len(leaking_edges),
        "model_x_file": "compound_target_predictors.csv",
        "model_y_split_and_ids_file": "compound_target_predictors_metadata.csv",
        "missingness_handling": "train-only means with explicit missing masks",
        "full_graph_similarity_degree_used": False,
    }
