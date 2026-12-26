# Handoff prompt for the DeltaAI session

**Carried out on 2026-12-26.** The results are in `research/12-deltaai-pilot-proposal.md`, section 12.6. Kept for a rebuild or another machine. External benchmark decisions have changed since: see `research/13-external-benchmark-plan.md`.

Copy everything below the line into a Claude Code session that runs on DeltaAI.

---

You are preparing DeltaAI for Veriflow, a study of whether the evidence that language-model agents declare for their claims is sufficient. The code is finished and was tested without a cluster. It has never run on DeltaAI. Your job is to find out whether it fits this machine, set it up, and report. **You will not run any model.**

**Get the code**

```bash
git clone --branch phase1b-harness https://github.com/engramAI-io/veriflow.git
```

Clone it to its final place, which `deltaai/README.md` describes. Then read, in this order: `deltaai/README.md`, `research/12-deltaai-pilot-proposal.md`, `configs/pilot.toml`, `vfstudy/local.py`. The rest of `research/` is background.

**Allowed**
- Look at allocation, storage, partitions, modules, drivers, containers and site policies.
- Create one new directory for Veriflow and install into it.
- Download the two pinned checkpoints and check them.
- Run the offline tests, the tokenizer check and `sbatch --test-only`.
- Fix scripts if this machine requires it. Add or change a test with each fix.

**Not allowed**
- Submitting any job, with `sbatch`, `srun` or `salloc`, including the smoke test. `deltaai/submit.sh` submits, so do not run it.
- Loading a model, on any node, for any reason.
- Paid services, hosted models, API keys or access tokens.
- Changing anything that belongs to AgentProp or to other users. Reading AgentProp's setup to learn from it is welcome.
- Changing prompts, parser, metrics, thresholds, the number of cases or the pilot's rules. If something there looks wrong, report it.
- Putting the account name, user name or paths that contain them into any commit.

**Do this**
1. Follow steps 1 to 6 of `deltaai/README.md`. Keep heavy work off the login nodes, as the site rules ask.
2. Check these assumptions, which could not be verified from outside:
   - NVIDIA driver version. The engine needs 580 or newer.
   - Whether vLLM 0.35.0 and PyTorch 2.14.0 for CUDA 13.2 install on this system, and import without loading a model.
   - Whether vLLM 0.35.0 knows `Qwen3_5ForConditionalGeneration`. Look it up in the installed package.
   - Whether the installed engine reads `VLLM_COMPUTE_NANS_IN_LOGITS` and fills `metrics` in offline use. Without it, corrupted answers would go unnoticed. Look it up in the installed package.
   - Whether `module load` works inside a batch script, as `deltaai/common.sh` uses it.
   - Whether every engine argument in `configs/pilot.toml` and `vfstudy/local.py` exists in the installed version.
   - Whether one GH200 is billed for `--gpus-per-node=1 --cpus-per-task=16 --mem=90G`, whether elapsed or requested time is charged, and any minimum charge.
   - Whether SQLite files work reliably on the chosen file system. The tests exercise this if the temporary directory is placed there (`TMPDIR`).
   - Whether `/work/nvme` is ever purged. The documentation contradicts itself.
   - Whether large downloads are allowed on login nodes.
   - Whether the site's rules allow an automated session to work under this account. This is for the account holder to judge. Quote the rule you find.
3. If a checkpoint or the engine does not fit, propose an alternative and say why. Do not switch on your own. The prepared fallbacks are:
   - the container in step 3b,
   - vLLM 0.36.0, which was released on 2026-12-25,
   - Qwen/Qwen3-32B (`9216db5781bf21249d130ec9da846c4624c16137`) with Qwen/Qwen3-8B (`b968826d9c46dd6066d109eabc6255188de91218`). They are older and of a plain design. A switch needs new entries in `checkpoints.json`, other stop tokens and a new check of the chat template.
4. With the measured token counts, say whether 5 service units are realistic. Do not raise the limit.

**Report**
- Allocation balance, partition limits, storage, and the answers to the list above, each marked as *seen on the machine* or *read in the documentation*.
- Paths of the environment, models and runs. Versions from `environment.lock`.
- Result of the file check for each model.
- Token counts from the tokenizer check, for each model.
- Result of the offline tests, with the number passed and any failure in full.
- Output of `sbatch --test-only`.
- Every change you made to the repository. Commit on a new branch, `phase1c-deltaai`, and push only if your user agrees.
- The exact commands for the smoke test and the pilot.
- A clear verdict: ready to submit the smoke test, or not, and what is missing.

State plainly what you did not check. Then stop. Submission is the project owner's decision.
