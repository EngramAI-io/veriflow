# Deploying Veriflow on DeltaAI

This guide is complete on its own. It takes a fresh clone to the point where the pilot could be submitted.

**Steps 1 to 6 were carried out on DeltaAI on 2026-12-26.** The results are in `research/12-deltaai-pilot-proposal.md`, section 12.6. No job has been submitted and no model loaded, so everything that needs a GPU is still untested.

**What may be done now**: steps 1 to 6. They load no model and submit no job. Steps 7 and 8 spend allocation and need the project owner's go-ahead.

## 1. Look around

```bash
accounts                                   # allocation name and balance
quota                                      # space and file limits
sinfo -s                                   # partitions and time limits
scontrol show partition ghx4
module avail python cuda
ls /sw/user/python /sw/user/NGC_containers # site recipes. Read the vLLM one if there is one
ldd --version | head -1; getconf PAGESIZE; uname -m
```

| Expected | If not |
|---|---|
| `ghx4`: up to 48 hours, charge factor 1 | Adjust `HOURS`, `--time` and `LIMIT` together. A test compares them |
| One service unit = one GH200 for one hour, for up to 110 GB of memory and 72 cores | Check `--mem=90G` and `--cpus-per-task=16` against the real limits |
| At least 120 GB free outside HOME | Weights take 75 GB, and the environment and caches need more. Their size was not measured |
| glibc 2.28 or newer, `aarch64` | Use the container, step 3b |

**NVIDIA driver.** The engine needs **580 or newer**. Login nodes have no GPU but carry the driver packages of the site: `rpm -qa | grep nvidia-open-driver` showed 595.112.13. The smoke test records the version on the compute node. Step 3b is the fallback for an older one.

## 2. Create an isolated directory

`/work/nvme` or `/projects`, not HOME. Nothing outside this directory is changed.

```bash
export VERIFLOW_ROOT=/work/nvme/<project>/$USER/veriflow
mkdir -p "$VERIFLOW_ROOT" && cd "$VERIFLOW_ROOT"
git clone --branch phase1c-deltaai https://github.com/engramAI-io/veriflow.git repo
cp repo/deltaai/site.example.sh site.sh    # then fill it in
export VERIFLOW_SITE="$VERIFLOW_ROOT/site.sh"
```

```
veriflow/
  repo/     this repository
  site.sh   account and paths. Never committed
  env/      Veriflow's own Python environment
  models/   checkpoints, one directory per pinned revision
  cache/    download and compile caches
  runs/     jobs.tsv, logs/, environment/, smoke/, pilot/
```

**Reusing AgentProp.** If AgentProp has a working setup on this account, *read* it: module versions, container image, driver notes, SLURM options that worked. Do not write to its directories, change its environment or install into it. A checkpoint may be reused only if it is the same revision and passes the check in step 4. Copy it. Do not link to it, because a cleanup there would break us.

## 3. Build the environment

**3a. Python packages** (first choice):

```bash
repo/deltaai/setup_env.sh
```

This installs vLLM 0.35.0 and PyTorch 2.14.0 for CUDA 13.2 into `env/`, adds ready-made FlashInfer kernels for the GH200, and writes `environment.lock`. It fails if packages conflict, and prints the versions that matter. It takes about 7 minutes and 17 GB.

- **Kernels.** vLLM uses FlashInfer for the normalisation layers of Qwen3.5. Without the ready-made kernels it compiles them in the job or, if it finds no compiler, silently uses others, which can change answers. Their versions are stored with every answer.
- **Compiler.** `site.sh` names the site's GCC 14, and `common.sh` names our own CUDA compiler. Otherwise a `gcc` in the user's own directories or the site's CUDA 12.9 headers would be used.
- **Harmless messages** when vLLM is imported on a login node: `Can't initialize NVML`, and `No module named 'vllm._C'`, which this version no longer has.

**3b. Container** (if the driver is older than 580, or the packages do not install):

```bash
export APPTAINER_CACHEDIR="$VERIFLOW_ROOT/cache/apptainer"
apptainer pull "$VERIFLOW_ROOT/vllm.sif" docker://vllm/vllm-openai:v0.35.0-aarch64
mkdir -p env/bin
```

Then make `env/bin/python` an executable file with this content, and `env/bin/hf` the same with `hf` in place of `python3`. The other scripts need no change.

```bash
#!/bin/bash
export APPTAINERENV_VLLM_ENABLE_CUDA_COMPATIBILITY=1    # only for drivers older than 580
exec apptainer exec --nv --bind "$VERIFLOW_ROOT" "$VERIFLOW_ROOT/vllm.sif" python3 "$@"
```

The harness needs numpy in the container, and the tests need pytest. The compatibility switch is documented for the image's own start script, so confirm in the smoke test that it takes effect.

## 4. Fetch and check the checkpoints

```bash
repo/deltaai/download_models.sh
```

| Model | Revision | Size | Licence |
|---|---|---|---|
| Qwen/Qwen3.5-27B | `81a287ca484a5e71148f5beb7f367bb5286d70f9` | 55.6 GB | Apache-2.0 |
| Qwen/Qwen3.5-9B | `c202236235762e1c871ad0ccb60c8ee5ba337b9a` | 19.3 GB | Apache-2.0 |

- The site asks to use Globus for large transfers and to keep heavy work off login nodes, but Globus cannot reach this source. At low priority both downloads took 23 seconds. An interrupted download continues.
- Every file is compared with the SHA-256 list in `checkpoints.json`. Missing, changed and extra files are all reported. A model that passes gets a file `<folder>.checked.json`, and the program refuses to load a model without it, or if a file has changed since.
- No account or token is needed. Both models are open.

## 5. Check prompts without a model

`download_models.sh` ends with this check, and it can be repeated:

```bash
cd "$VERIFLOW_ROOT/repo"
../env/bin/python -m vfstudy.preflight --config configs/pilot.toml --model larger --weights ../models --files deltaai/checkpoints.json
```

It needs only the tokenizer. It must report no file problems, `too_long: 0`, and a prompt ending in an empty reasoning block (`<think>`, blank line, `</think>`). Measured for both models: 983 requests, 1,010,983 tokens, longest 2,515.

## 6. Run the offline tests

```bash
PYTHON=../env/bin/python scripts/test.sh
bash -n deltaai/*.sh deltaai/*.sbatch
source "$VERIFLOW_SITE"
sbatch --test-only --account="$VERIFLOW_ACCOUNT" deltaai/smoke.sbatch     # asks the scheduler, submits nothing
sbatch --test-only --account="$VERIFLOW_ACCOUNT" deltaai/pilot.sbatch larger
```

The tests use scripted agents and a fake engine. They take about a minute on several cores.

---

## 7. Smoke test. Needs authorization. At most 1 service unit

```bash
deltaai/submit.sh smoke
```

It runs in `ghx4-interactive`, which starts much sooner and costs two units per hour. GPU memory is sampled into `runs/smoke/<job>/gpu.csv`. Twenty requests per model: twice in one order and once in another. Read `runs/smoke/<job>/<model>/smoke.json`:

| Field | Continue if | Otherwise |
|---|---|---|
| `format qualifies` | `true`: at least 95% valid JSON, and 95% with every claim readable | Read the raw answers. Do not change the parser to make them fit |
| `reasoning tags` | 0 | Reasoning is not off. Stop |
| `answers checked for corrupted numbers` | 20 | The engine is not checking its own output. Find out why before the pilot |
| `truncated` | 0 | Look for repetition loops |
| Log of the job | No line `FlashInfer kernels are disabled` | The ready-made kernels are missing. Repeat step 3a |
| `same text when repeated in the same order` | 20 | Report it. Even a repeated schedule does not give the same answers |
| `same text in both orders` | Any value. It is a measurement | Report it. Low agreement limits claims about exact reproduction |
| `generated_tokens`, `seconds`, `load_seconds` | The pilot fits its time limit, see below | Raise it with the project owner before the pilot |

Stored answers can be read again without a GPU: `python -m vfstudy.smoke --config configs/pilot.toml --answers DIR`.

`seconds` is the time for the 20 requests sent together. A cautious estimate for one model:
`hours = (load_seconds + 1,113 / 20 × seconds) / 3600`.
This overestimates, because the pilot sends up to 256 requests at a time.

## 8. Pilot. Needs authorization. At most 4 service units

```bash
deltaai/submit.sh larger
deltaai/submit.sh smaller        # when the first has ended: the partition takes one job per user
```

Then, without a GPU:

```bash
../env/bin/python -m vfstudy.run --config configs/pilot.toml \
    --answers ../runs/pilot/larger ../runs/pilot/smaller --out ../runs/pilot/analysis
../env/bin/python -m vfstudy.accounting ../runs/pilot/larger ../runs/pilot/smaller --jobs ../runs/jobs.tsv
sacct -j <job ids> --format=JobID,Elapsed,AllocTRES%60,State        # the cluster's own figures
```

- **If a job is killed**, submit the same command again. Finished answers are kept, at most one batch of 256 is lost.
- **If the program changed in between**, the run is refused. Submit a new attempt with a name, such as `deltaai/submit.sh larger second`. It writes to `runs/pilot/larger-second` and takes over the answers of `runs/pilot/larger` that match its exact input and engine settings.
- **If the engine fails on a request**, the job stops, and the failure is in the log table of `responses.db`. Nothing is retried in silence. Report it.
- **Two jobs for one model** wait for each other and never run at once.
- **The budget** is checked before each submission, and again when a job starts. A job counts with its full limit from submission until it has ended, and then with its real time. If a job was cancelled or died before it started its work, add `end<TAB>JOBID<TAB>TIME` to `runs/jobs.tsv`, with the time from its start line.

## What is recorded

`runs/pilot/<model>/responses.db` is the record. It can only be added to.

| Table | Content |
|---|---|
| `responses` | For each request: the prompt, the exact formatted text and token ids sent, the text returned, the raw text with special tokens, the output token ids, the reason it stopped, token counts, and the checkpoint, revision, engine, precision, template and settings that produced it |
| `log` | Each session with its job and node, each batch with its duration and tokens, each failure |

Model output is never repaired. An answer that does not parse is counted as such.

## Deliberate settings

| Setting | Reason |
|---|---|
| Greedy decoding | Needed for comparisons between conditions. **The model cards recommend sampling instead**, so the paper must say this |
| Reasoning off, checked on every prompt | It is on by default |
| Prefix caching off | Experimental for this architecture. The prompts are short, so little is lost |
| Engine in one process | Makes scheduling deterministic |
| Same two stop tokens for both sizes | Their own defaults differ |
| No server, no downloads, no usage reports in jobs | The engine reports usage by default |
