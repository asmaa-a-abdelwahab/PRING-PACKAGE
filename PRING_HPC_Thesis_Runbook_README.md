# PRING — University HPC Thesis Runbook

**Five-CYP450 full scientific run · PRING 0.3.0 / PRING-APP modeling 0.2.0 · Execution Kit v1.0**  
**Audience:** Researcher preparing, running, monitoring, and auditing the final master's thesis experiment on a university SLURM HPC cluster.  
**Status:** Execution guide derived from the supplied PRING Execution Kit README. Commands that invoke the kit still require verification against the actual scripts and the university's HPC configuration; a final run has **not** been executed or verified by this document.

> **Start here.** Work through the phases **in order**. Do not launch the final run until all preflight gates have passed. Replace only the marked placeholders, not the environment-variable names used by the kit.

## Contents

1. [The end goal](#1-the-end-goal)
2. [One-time information to get from HPC support](#2-one-time-information-to-get-from-hpc-support)
3. [Phase 0 — Connect and identify the server](#3-phase-0--connect-and-identify-the-server)
4. [Phase 1 — Inspect the cluster and available resources](#4-phase-1--inspect-the-cluster-and-available-resources)
5. [Phase 2 — Prepare a clean, versioned project layout](#5-phase-2--prepare-a-clean-versioned-project-layout)
6. [Phase 3 — Create and validate the Python environment](#6-phase-3--create-and-validate-the-python-environment)
7. [Phase 4 — Prepare persistent Neo4j and source connectivity](#7-phase-4--prepare-persistent-neo4j-and-source-connectivity)
8. [Phase 5 — Validate the installation before spending GPU hours](#8-phase-5--validate-the-installation-before-spending-gpu-hours)
9. [Phase 6 — Optional, recommended HPC smoke run](#9-phase-6--optional-recommended-hpc-smoke-run)
10. [Phase 7 — Freeze and submit the final five-CYP experiment](#10-phase-7--freeze-and-submit-the-final-five-cyp-experiment)
11. [Phase 8 — Monitor, troubleshoot, and safely resume](#11-phase-8--monitor-troubleshoot-and-safely-resume)
12. [Phase 9 — Inspect scientific results and release gates](#12-phase-9--inspect-scientific-results-and-release-gates)
13. [Phase 10 — Archive your thesis evidence](#13-phase-10--archive-your-thesis-evidence)
14. [Pipeline stages and model protocol](#14-pipeline-stages-and-model-protocol)
15. [Troubleshooting reference](#15-troubleshooting-reference)
16. [Final readiness checklist](#16-final-readiness-checklist)

---

## 1. The end goal

Run the PRING research pipeline on **all five human CYP450 targets** with uncapped data retrieval, registered modeling splits, multiple models, five-seed evaluation, rankings of unknown compound–CYP pairs, and a final scientific QC report. The supplied kit is a **companion runner**, not a replacement for the original PRING pipeline.

| Outcome | What you should end up with |
|---|---|
| Reproducible source data | Versioned extraction, normalization, validation, and checksums |
| Graph and modeling data | Modeling-ready data, leakage-aware split protocol, persistent Neo4j graph |
| Trained models | Extra Trees; ComplEx/DistMult/RotatE benchmarks; R-GCN; HGT |
| Scientific results | Five-seed held-out evaluation, model comparisons, prediction rankings |
| Thesis material | EDA reports, figures, tables, run manifests, results index |
| Quality control | Final QC report and handoff review documenting what passed and what still requires independent validation |

**Key distinction:** The kit runs PRING's original pipeline **through `qc` (stages 0–10)**, not all sixteen stages. Later steps for model selection, packaging, application integration, and deployment require a separate reviewed decision **after** QC. Do not describe an automatically completed `--to qc` job as a fully deployed application.

**Scientific caution:** A built-in QC PASS is not wet-lab validation, independent assay replication, or proof of external generalization.

## 2. One-time information to get from HPC support

Before beginning, determine the following. Record answers privately; **never paste passwords or tokens into issue trackers or shared logs**.

| Information needed | Why it matters | Your value |
|---|---|---|
| SSH hostname/IP, username, port, VPN requirement | Login | `________` |
| SSH host-key fingerprint confirmed by admin | Host identity | `________` |
| Scheduler (SLURM?) and GPU partition name | Job submission | `________` |
| SLURM account / QoS, if required | Job permission | `________` |
| Maximum wall time, CPU count, RAM, GPU count | Valid resource request | `________` |
| Available Python 3.11 module/version | Predictor version parity | `________` |
| CUDA runtime / driver / GPU type | Compatible GPU PyTorch | `________` |
| Outbound network restrictions and wheelhouse/mirror | Packages + PubChem/IDSM access | `________` |
| Persistent storage location and quota | Final datasets/checkpoints | `________` |
| Neo4j 5+ instance **with GDS**, accessible from compute nodes | Graph load/features | `________` |
| Whether compute nodes can access PubChem/IDSM | Live data acquisition | `________` |

**STOP if:** You do not yet have a persistent Neo4j 5+ / GDS service or a university-approved method to run one. The provided kit **does not launch Neo4j on HPC**.

## 3. Phase 0 — Connect and identify the server

### 0.1 Connect from Windows PowerShell or MobaXterm

Use the actual credentials you were given; this is an example based on the server you previously accessed:

```powershell
ssh asmaa_ali@10.2.132.250
```

Confirm the SSH fingerprint with the administrator before typing `yes` at the first host-key prompt. Then enter your password; it will not appear on-screen. Connect through the university VPN first if required.

### 0.2 Confirm the session type

```bash
whoami
hostname
pwd
uname -a
```

Confirm whether you are on an HPC **login node** or a regular server. Do **not** execute training or full data processing on a shared login node.

**Gate 0 — Continue only when:** SSH works and the machine's role (login vs. compute) is known.

## 4. Phase 1 — Inspect the cluster and available resources

Run these **read-only checks**:

```bash
command -v sbatch || true
command -v squeue || true
command -v sinfo || true
sinfo -o '%P %a %l %D %G' 2>/dev/null || true
module avail Python 2>&1 | head -50 || true
module avail CUDA 2>&1 | head -50 || true
python --version || true
type -a python || true
df -h "$HOME"
quota -s 2>/dev/null || true
```

- **If `sbatch` is missing:** Check with the administrator whether this is actually SLURM. The supplied HPC submission script expects SLURM; do not run it blindly on a non-SLURM server.
- **If Python reports 3.9:** PRING requires Python >= 3.10; use **3.11** for the documented predictor compatibility protocol.
- **If you have only a GPU login node:** Obtain the correct compute partition and allocation procedure from support.
- **If your home directory has a small quota:** Ask for persistent project/scratch storage; the exact dataset/model disk requirement is not specified in the supplied README.

**Gate 1 — Continue only when:** You know the GPU partition, wall-time cap, Python module, storage location, and job account requirements.

## 5. Phase 2 — Prepare a clean, versioned project layout

The documented directory layout is:

```text
~/PRING-Framework/
├── PRING-PACKAGE/                # Git clone
├── PRING-APP/                    # Git clone
└── PRING_Thesis_Execution_Kit/  # The companion kit, placed here

~/venvs/pring-env311/            # Python virtual environment
~/pring-thesis-data/             # Configs, secrets, logs, results (persistent)
```

### 2.1 Clone repositories, if they are not already present

```bash
mkdir -p "$HOME/PRING-Framework"
cd "$HOME/PRING-Framework"

# Run each clone only if the target directory does not already exist.
[ -d PRING-PACKAGE/.git ] || git clone https://github.com/asmaa-a-abdelwahab/PRING-PACKAGE.git
[ -d PRING-APP/.git ] || git clone https://github.com/asmaa-a-abdelwahab/PRING-APP.git
```

Transfer or extract the **actual** `PRING_Thesis_Execution_Kit` directory into `~/PRING-Framework/`. It must contain `bin/setup_env.sh`, `bin/prepare_config.py`, and `hpc/submit_hpc.sh`.

> **Do not use source-only ZIP extracts for a final run.** The source README requires clean, versioned Git commits to establish reproducibility.

### 2.2 Verify the paths (corrects a misleading directory change in the source README)

```bash
export PRING_ROOT="$HOME/PRING-Framework"
cd "$PRING_ROOT"

for f in \
  PRING-PACKAGE/pyproject.toml \
  PRING_Thesis_Execution_Kit/bin/setup_env.sh \
  PRING_Thesis_Execution_Kit/bin/prepare_config.py \
  PRING_Thesis_Execution_Kit/hpc/submit_hpc.sh; do
  test -f "$f" && echo "FOUND: $f" || echo "MISSING: $f"
done

# Confirm what is actually tracked in Git.
git -C "$PRING_ROOT/PRING-PACKAGE" status --short
git -C "$PRING_ROOT/PRING-APP" status --short
git -C "$PRING_ROOT/PRING-PACKAGE" rev-parse HEAD
git -C "$PRING_ROOT/PRING-APP" rev-parse HEAD
```

A final thesis run should use **clean Git worktrees** (empty `status --short`) and recorded commit IDs. Never discard uncommitted work without reviewing it.

**Gate 2 — Continue only when:** Both checkouts and the kit exist, paths are correct, and you have recorded both commits.

## 6. Phase 3 — Create and validate the Python environment

### 3.1 Load Python 3.11 (adapt the module name to the server)

The module name below appeared in a **previous HPC module listing**. Verify it is present on the **current university server** before using it:

```bash
module avail Python 2>&1 | grep -i '3.11' || true
# Only if the module exists here:
module load Python/3.11.5-GCCcore-13.2.0
python --version
type -a python
```

If Bash says `Python/3.11.5-GCCcore-13.2.0-clean: No such file or directory`, inspect an incorrect alias/function:

```bash
type -a python
unalias python 2>/dev/null || true
unset -f python 2>/dev/null || true
hash -r
python --version
```

### 3.2 Create a new virtual environment (one time)

```bash
mkdir -p "$HOME/venvs"
python -m venv "$HOME/venvs/pring-env311"
source "$HOME/venvs/pring-env311/bin/activate"

python --version
python -m pip --version
python -m pip install --upgrade pip setuptools wheel
```

If `~/venvs/pring-env311` exists and uses Python 3.9, **create a different fresh venv** after loading Python 3.11. Do not try to change the interpreter of an existing Python 3.9 venv in place.

### 3.3 Install through the kit **from the project root**

This is the documented installer invocation. Avoid manually `cd`-ing into `PRING-PACKAGE` beforehand, because that makes the supplied relative kit paths incorrect.

```bash
cd "$HOME/PRING-Framework"
source "$HOME/venvs/pring-env311/bin/activate"

# Choose a backend that actually matches your GPU/node software.
# 'cu124' is appropriate only if CUDA/PyTorch 2.5.1 cu124 is supported.
bash PRING_Thesis_Execution_Kit/bin/setup_env.sh \
  "$PWD/PRING-PACKAGE" \
  "$PWD/PRING-APP" \
  "$HOME/venvs/pring-env311" \
  cu124
```

**Do not install `-e .` from `~/PRING-Framework`**: it is a workspace directory, not the package project. An explicit manual package installation, if needed, is:

```bash
python -m pip install -e "$HOME/PRING-Framework/PRING-PACKAGE"
```

Do not combine extra manual package installs and the kit installer unless you have first checked what `setup_env.sh` already installs and pins.

### 3.4 Verify installation

```bash
python --version
python -m pip show pring
pring --help
python -c 'import torch; print("torch:", torch.__version__, "build CUDA:", torch.version.cuda)'
python -m pip check
```

`torch.cuda.is_available()` may be `False` on a login node even if the CUDA build installed correctly. Test the GPU on a scheduled **GPU compute node**.

### 3.5 If NVIDIA wheels repeatedly fail mid-download

You previously saw `nvidia-cusparse-cu12` stop at **105.4 / 207.5 MB**, suggesting a network/proxy interruption. **Retries cannot guarantee a fix**. Use the approved cluster PyPI mirror/wheelhouse, ask HPC support for reliable package transfer, or download wheels on another machine and transfer them (with checksums and matching architecture). Do not silently substitute CPU-only PyTorch for the final GPU protocol.

**Gate 3 — Continue only when:** Python is 3.11, the kit setup completed successfully, `pring --help` works, and `pip check` reports no dependency conflicts.

## 7. Phase 4 — Prepare persistent Neo4j and source connectivity

The kit expects a **dedicated empty persistent Neo4j 5+ database with Graph Data Science (GDS)**, reachable **from allocated compute nodes**. It does **not** start an HPC Neo4j instance.

### 4.1 Obtain and test the Neo4j connection

Ask the admin for the host, port (often 7687), database name, user and the presence of the GDS plugin. Verify GDS using an authorized Neo4j client, e.g. `RETURN gds.version() AS gds_version;` when supported. Do not run destructive Cypher against a shared database.

**The smoke and final experiments must use separate empty Neo4j databases**. Do not put smoke data into the final database.

### 4.2 Confirm scientific source access

The `collect` stage depends on PubChem/IDSM endpoints **unless you supply a previously completed, complete source run**. Check connectivity *from a compute node*, not just the login node, using site-approved tests. If outbound access is blocked, consult the kit documentation for its **source-run input option** before submitting; the attached README does not specify its exact CLI switch.

**Gate 4 — Continue only when:** Neo4j/GDS works from compute nodes, a clean final database is available, and source access (or a complete prior source run) is assured.

## 8. Phase 5 — Validate the installation before spending GPU hours

The kit includes `bin/check_environment.py` and contract tests. Because the supplied source was a README rather than the executable kit, **confirm its supported arguments** in the actual files before using them:

```bash
cd "$HOME/PRING-Framework"
source "$HOME/venvs/pring-env311/bin/activate"

python PRING_Thesis_Execution_Kit/bin/check_environment.py --help
python PRING_Thesis_Execution_Kit/bin/prepare_config.py --help
python -m pring pipeline --help
```

If `pytest` is installed with the kit dependencies, run its offline contract tests:

```bash
python -m pytest -q PRING_Thesis_Execution_Kit/tests/test_execution_kit.py
```

Verify CUDA/PyTorch/PyG from a scheduled GPU node. Follow the university's `srun` syntax, which may require `--account`, `--partition`, and a maximum wall time. Example **only**:

```bash
# Replace the partition and other scheduler arguments with your real allocation.
srun --partition=YOUR_GPU_PARTITION --gres=gpu:1 --pty bash
# Then, inside the allocation:
module load Python/3.11.5-GCCcore-13.2.0  # only if installed on this server
source "$HOME/venvs/pring-env311/bin/activate"
nvidia-smi
python -c 'import torch; print("torch:", torch.__version__, "CUDA available:", torch.cuda.is_available())'
```

Exit the interactive allocation when finished (`exit`). Never assume GPUs will be visible on a login node.

**Gate 5 — Continue only when:** CLI/help works, tests pass or any failure is understood, GPU is visible within allocation, and dependency checks are clean.

## 9. Phase 6 — Optional, recommended HPC smoke run

The smoke run exercises the full stage graph with reduced model work **without producing thesis-reportable model scores**. It requires a **separate run ID and an independent empty Neo4j database**.

From the project root, after confirming the exact options in `prepare_config.py --help`:

```bash
cd "$HOME/PRING-Framework"
source "$HOME/venvs/pring-env311/bin/activate"

python PRING_Thesis_Execution_Kit/bin/prepare_config.py \
  --environment hpc --profile smoke --run-id cyp450_hpc_smoke_001 \
  --package-dir "$PWD/PRING-PACKAGE" --app-dir "$PWD/PRING-APP" \
  --workspace "$HOME/pring-thesis-data" --cpus 16 --memory-mb 120000 \
  --neo4j-uri 'bolt://YOUR_SEPARATE_SMOKE_NEO4J_HOST:7687'
```

Create a protected secrets file if one does not already exist (step 7 below shows the final-run setup). Use the **smoke database credentials** for this job. Then:

```bash
export PRING_SECRETS_FILE="$HOME/pring-thesis-data/secrets.env"
export HPC_PARTITION='YOUR_GPU_PARTITION'
# export HPC_ACCOUNT='YOUR_ACCOUNT'      # only if required
export HPC_WALLTIME='YOUR_ALLOWED_LIMIT'  # e.g., 04:00:00 if permitted
export PRING_ALLOW_HPC_SMOKE=1

bash PRING_Thesis_Execution_Kit/hpc/submit_hpc.sh \
  "$HOME/pring-thesis-data/configs/cyp450_hpc_smoke_001.yaml"

unset PRING_ALLOW_HPC_SMOKE
```

**Do not interpret this as permission to reuse the smoke database or results for final work.** Check outputs, expected errors, GPU resource consumption, and whether checkpoint/resume actually works.

**Gate 6 — Continue only when:** The smoke workflow has demonstrated that the server can run the core stages, or you have explicitly documented why a smoke run was omitted and accepted its risk.

## 10. Phase 7 — Freeze and submit the final five-CYP experiment

**Important:** This phase is only for the actual final thesis run. Work from `~/PRING-Framework` for **every** relative kit invocation.

### 7.1 Re-check code and input state

```bash
cd "$HOME/PRING-Framework"
source "$HOME/venvs/pring-env311/bin/activate"

git -C PRING-PACKAGE status --short
git -C PRING-APP status --short
git -C PRING-PACKAGE rev-parse HEAD
git -C PRING-APP rev-parse HEAD
```

The worktrees should be clean. Record the two commit IDs in your thesis lab notebook. Verify the final Neo4j database is empty, dedicated, and *not the smoke database*.

### 7.2 Generate the immutable final config **once**

```bash
python PRING_Thesis_Execution_Kit/bin/prepare_config.py \
  --environment hpc \
  --profile final \
  --run-id cyp450_thesis_001 \
  --package-dir "$PWD/PRING-PACKAGE" \
  --app-dir "$PWD/PRING-APP" \
  --workspace "$HOME/pring-thesis-data" \
  --cpus 16 \
  --memory-mb 120000 \
  --neo4j-uri 'bolt://YOUR_PERSISTENT_FINAL_NEO4J_HOST:7687'
```

The `16` CPU and `120000` MB RAM values are **examples from the source README**, not validated allocations for your server. Check actual capacity and account limits first. The *final* profile is intended to preserve all five CYP targets, uncapped retrieval, **five seeds**, and **100/150 epochs** per the kit's scientific protocol. Review the generated YAML to ensure those settings are present rather than assuming they were applied.

```bash
ls -lh "$HOME/pring-thesis-data/configs/cyp450_thesis_001.yaml"
sed -n '1,240p' "$HOME/pring-thesis-data/configs/cyp450_thesis_001.yaml"
```

**Do not regenerate or edit this config after a run has begun.** If a scientific setting must change, create a **new run ID** and treat the new results as a different experiment.

### 7.3 Create and secure Neo4j secrets

```bash
mkdir -p "$HOME/pring-thesis-data"
cp PRING_Thesis_Execution_Kit/templates/secrets.env.example \
  "$HOME/pring-thesis-data/secrets.env"
chmod 600 "$HOME/pring-thesis-data/secrets.env"

# Fill the exact variable names specified by the template.
nano "$HOME/pring-thesis-data/secrets.env"
```

Never store credentials inside the repositories or print the populated file into SLURM logs. Confirm the username/password/database correspond to the **final** Neo4j instance.

### 7.4 Configure job scheduling and environment initialization

```bash
export PRING_SECRETS_FILE="$HOME/pring-thesis-data/secrets.env"
export HPC_PARTITION='YOUR_GPU_PARTITION'
# export HPC_ACCOUNT='YOUR_SLURM_ACCOUNT'  # if required
export HPC_WALLTIME='3-00:00:00'            # only if the partition allows it
```

If SLURM jobs do not automatically inherit the Python/CUDA modules and venv, create an initialization script based on `templates/hpc_environment.sh.example` and set `HPC_ENV_SETUP` to its absolute path, as the kit README describes. **Inspect the template first**; its full contents were not included with the supplied README.

### 7.5 Submit the final run

```bash
cd "$HOME/PRING-Framework"

bash PRING_Thesis_Execution_Kit/hpc/submit_hpc.sh \
  "$HOME/pring-thesis-data/configs/cyp450_thesis_001.yaml"
```

Save the **SLURM job ID** returned by the submission. Do not train on the login node or repeatedly submit the same run while an active job is still running.

**Gate 7 — Submitted only when:** Final config is frozen, the source checkouts are clean, Neo4j is persistent, credentials are private, and the scheduler accepted the job.

## 11. Phase 8 — Monitor, troubleshoot, and safely resume

### 8.1 Monitor job state

```bash
squeue -u "$USER"
sacct -u "$USER" --format=JobID,JobName,State,Elapsed,ExitCode --starttime=now-7days
```

For the job log, replace `JOBID` below with the number returned by `sbatch`. The source README indicates the following naming convention:

```bash
JOBID=YOUR_JOB_ID
tail -n 100 -f "$HOME/pring-thesis-data/slurm_logs/pring_cyp450_thesis_001_${JOBID}.out"
```

If that file does not exist, locate actual output files instead:

```bash
find "$HOME/pring-thesis-data/slurm_logs" -maxdepth 1 -type f -name '*cyp450_thesis_001*' -print
```

To stop following a live log, press **Ctrl+C**. This ends `tail`, **not** the SLURM job.

### 8.2 Check pipeline state

```bash
source "$HOME/venvs/pring-env311/bin/activate"
python -m pring pipeline status \
  --config "$HOME/pring-thesis-data/configs/cyp450_thesis_001.yaml"
```

Review stage completion and associated errors. An absent output can mean a stage has not completed, rather than that the workflow is irrecoverable.

### 8.3 Resume only after the previous job has actually stopped

The source README states that **re-submitting the exact same YAML resumes completed stages using checkpoints**, provided the Neo4j state and outputs persist:

```bash
cd "$HOME/PRING-Framework"
source "$HOME/venvs/pring-env311/bin/activate"

# Make sure the old job is no longer active before resubmitting.
squeue -u "$USER"

bash PRING_Thesis_Execution_Kit/hpc/submit_hpc.sh \
  "$HOME/pring-thesis-data/configs/cyp450_thesis_001.yaml"
```

**Do not regenerate the YAML or overwrite the persisted Neo4j database.** Confirm any previous stage failure is fixed first. If the code/environment changed, decide whether that invalidates the resumed experiment and requires a new run ID.

## 12. Phase 9 — Inspect scientific results and release gates

Run these checks only **after** the pipeline has reported `qc` completion:

```bash
cd "$HOME/PRING-Framework"
source "$HOME/venvs/pring-env311/bin/activate"

python PRING_Thesis_Execution_Kit/bin/inspect_results.py \
  --config "$HOME/pring-thesis-data/configs/cyp450_thesis_001.yaml"

cat "$HOME/pring-thesis-data/results/cyp450_thesis_001/01_data_validation/final_qc_report.md"
cat "$HOME/pring-thesis-data/results/cyp450_thesis_001/THESIS_RESULTS_INDEX.md"
```

The kit's handoff audit is documented as generating:

```text
~/pring-thesis-data/results/cyp450_thesis_001/10_release_review/RESEARCH_HANDOFF.md
```

### 9.1 Review the evidence, not just the PASS label

| Review item | Required interpretation |
|---|---|
| Source run + checksums | Confirm source versions, completeness, and provenance |
| Five CYP targets | Confirm every intended target was included; inspect any target-specific missingness |
| Registered splits | Confirm no leakage across train/validation/test and that split definitions are recorded |
| Graph/features | Validate training-scope restrictions and Neo4j/GDS provenance |
| Models | Confirm every intended model trained or document omissions/failures |
| Held-out evaluation | Confirm five seeds, uncertainty, thresholds, calibration, and the exact evaluation population |
| Predictions | Confirm unobserved candidate definition, ranking count, and identifiers |
| Reports | Confirm figure/table values match underlying artifact data and manifests |
| Final QC | Review failed/warned checks individually; do not report an incomplete run as final |
| Handoff | List further external biological validation, reproducibility, and release work |

### 9.2 What the kit **does not** finalize

The `--to qc` research workflow is **11 of 16 stages**. The remaining stages concern model selection, packaging and optional application installation/start/deployment verification. Decide how to execute them only after reviewing the QC and handoff files against the installed CLI. Do not automatically deploy or serve an unreviewed selected model.

**Gate 9 — Results are thesis-ready only when:** QC is complete, scientific metrics are traceable to raw artifacts, limitations are documented, and the final version/seed/split evidence is preserved.

## 13. Phase 10 — Archive your thesis evidence

Save an immutable copy of the final artifacts **on approved research storage**. Before archiving, avoid collecting Neo4j passwords, personal tokens, or any secrets.

Recommended manifest of what to retain:

- PRING-PACKAGE Git commit and PRING-APP Git commit.
- Exact final YAML, SLURM submission scripts, environment initialization, module versions, and `pip freeze` (without credentials).
- Source extraction checksums, evidence/provenance manifests, and modeling splits.
- EDA, graph export/stats, model configs/checkpoints, five-seed metrics, predictions, final report, QC, and handoff review.
- Job IDs and scheduler logs, stripped of credentials and other sensitive information.
- A list of **unresolved scientific limitations** and the thesis wording that accurately describes internal vs independent validation.

Capture an environment record:

```bash
mkdir -p "$HOME/pring-thesis-data/environment_records"
python -m pip freeze > "$HOME/pring-thesis-data/environment_records/pip_freeze_cyp450_thesis_001.txt"
module list 2> "$HOME/pring-thesis-data/environment_records/modules_cyp450_thesis_001.txt" || true
```

Back up the full result tree using the university's approved data management procedure. Do not rely exclusively on a scratch directory that may be purged.

## 14. Pipeline stages and model protocol

The supplied README states that this kit calls:

```bash
python -m pring pipeline run --config /path/to/frozen-config.yaml --to qc
```

| Stage # | PRING stage | Purpose / resulting evidence |
|---:|---|---|
| 0 | `neo4j-up` | Local managed startup or external Neo4j preflight |
| 1 | `collect` | PubChem data extraction, normalization, source checksums |
| 2 | `prepare` | Modeling-ready graph and registered splits |
| 3 | `eda` | Exploratory data analysis, figures, validation |
| 4 | `load-neo4j` | Persist graph, report node/edge statistics |
| 5 | `features` | Train-only graph FastRP and pair features |
| 6 | `train` | Extra Trees, KGE baselines, R-GCN, HGT |
| 7 | `evaluate` | Calibrated five-seed held-out evaluation |
| 8 | `predict` | Rank unobserved compound–CYP candidates |
| 9 | `report` | Tables, figures, manifests |
| 10 | `qc` | Strict research-artifact QC and run manifest |

**Model protocol described by the source:** Extra Trees (stage 1), ComplEx/DistMult/RotatE (stage 2 benchmark models), R-GCN and HGT (stage 3). Deployment selection is described as a fixed-mean three-component score with Platt calibration and a validation-selected threshold/seed; the KGE stage is compared but not included in that default deployment ensemble. The source specifies human taxon **9606** and five CYP targets identified by the kit's existing UniProt IDs. Confirm target IDs in the generated configuration; the supplied README does not list the five accessions.

## 15. Troubleshooting reference

| Symptom | Likely cause | Safe response |
|---|---|---|
| `requires a different Python: 3.9.21 not in >=3.10` | Python 3.9 environment | Load Python 3.11, create a **new** venv, then reinstall |
| `Python/...-clean: No such file or directory` after `module load` | Bad `python` alias or shell function | `type -a python`, remove invalid alias/function, re-check |
| `neither setup.py nor pyproject.toml found` | Ran `pip install -e .` in workspace root | Use `-e "$HOME/PRING-Framework/PRING-PACKAGE"`, or kit setup from root |
| `nvidia-cusparse-cu12` stops around 105 MB | Download interruption / possible site proxy | Use approved mirror, wheelhouse, or transfer verified wheels; consult support |
| `torch.cuda.is_available() == False` on login node | No GPU allocated | Test on scheduled GPU compute node; check module/driver if still false |
| `sbatch: command not found` | Not SLURM / wrong machine | Confirm scheduler/server with HPC support |
| `Invalid partition/account/time limit` | Scheduler options don't match site policy | Inspect `sinfo`, account/QoS, and update env variables |
| Neo4j refused/unreachable | Wrong endpoint/network/security rules | Confirm it is accessible **from compute nodes** and GDS is enabled |
| Collection cannot reach PubChem/IDSM | Compute-node outbound access blocked | Arrange complete previous source run or approved network access |
| Job timed out | Scheduler wall-time cap | Verify stopped, persist Neo4j, resubmit **identical** config to resume |
| Final QC fails | Scientific/data/model artifact problem | Inspect failed checks and source artifacts; don't label run final |
| SSH `Host key verification failed` | Host identity untrusted or changed | Verify host fingerprint with admin; don't disable host-key verification |

For deeper detail, see the kit's own docs: `01_PREREQUISITES_AND_ENVIRONMENTS.md`, `02_HPC_STEP_BY_STEP.md`, `03_LOCAL_AND_RESUME.md`, `04_SCIENTIFIC_VALIDATION_AND_RELEASE_GATES.md`, and `05_OUTPUTS_AND_TROUBLESHOOTING.md`.

## 16. Final readiness checklist

Use this before announcing a completed thesis run.

### Server and implementation

- [ ] Login/host fingerprint verified, and SLURM/GPU account details confirmed.
- [ ] Python 3.11 venv works; `pring --help` and dependency checks pass.
- [ ] GPU accessible from allocated compute node; compatible PyTorch/PyG installed.
- [ ] PRING-PACKAGE and PRING-APP are clean Git worktrees, with commit IDs recorded.
- [ ] Kit scripts exist and their actual CLI options match this guide.
- [ ] Persistent storage available with enough quota.
- [ ] Dedicated **final** Neo4j 5+ / GDS accessible from compute nodes.
- [ ] Data-source access confirmed or complete prior source run supplied.
- [ ] HPC preflight/smoke run passed, or omission documented.

### Final run

- [ ] Immutable **final** YAML generated with a unique run ID.
- [ ] All five CYP targets, uncapped retrieval, five seeds, and expected epochs verified in config.
- [ ] Neo4j credentials stored outside repositories with restrictive file permissions.
- [ ] CPU/RAM/GPU/partition/wall-time conform to university policy.
- [ ] Final SLURM job ID and log paths recorded.
- [ ] All research stages 0–10 completed, including `qc`.
- [ ] Run passed scientific QC; any warnings reviewed individually.

### Thesis evidence and release

- [ ] Results index, source manifests, splits, model metrics, predictions, figures, and QC archived.
- [ ] Thesis claims align with actual measured metrics and limitations.
- [ ] Software/internal QC is **not** misrepresented as external experimental validation.
- [ ] Handoff/release review completed before selecting a public deployment model.
- [ ] Artifacts and logs backed up to approved persistent research storage.

---

### Source and verification note

This document **restructures and corrects the command sequencing** of the user's supplied *“PRING — Five-CYP450 Thesis & Research Validation Execution Kit”* README. It retains the stated stage graph, model families, final/smoke distinction, dependencies, and QC claims. It does **not** independently verify the actual `setup_env.sh`, `prepare_config.py`, `submit_hpc.sh`, Python package, or university scheduler behavior because those executable files were not supplied with this request. Site-specific placeholders must be confirmed with HPC administrators, and the generated YAML must be inspected before final submission.
