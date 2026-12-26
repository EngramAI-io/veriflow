"""Runs the DeltaAI scripts with stand-ins for sbatch, nvidia-smi, module and python. Nothing real is submitted."""
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).parent.parent
SCRIPTS = HERE / "deltaai"
SHELL = sorted([*SCRIPTS.glob("*.sh"), *SCRIPTS.glob("*.sbatch")])


@pytest.fixture
def site(tmp_path):
    """A pretend project directory whose commands write down how they were called."""
    root, bin_ = tmp_path / "veriflow", tmp_path / "bin"
    for d in (root / "env" / "bin", root / "models", bin_):
        d.mkdir(parents=True)
    (root / "repo").symlink_to(HERE)

    def tool(path, body):
        path.write_text("#!/bin/bash\n" + body)
        path.chmod(0o755)
    calls = tmp_path / "calls"
    tool(bin_ / "nvidia-smi", f'echo "nvidia-smi $*" >> {calls}\n')
    tool(bin_ / "sbatch", f'[ -z "$REFUSE" ] || exit 1\necho "sbatch $*" >> {calls}\necho "$((100 + $(grep -c ^sbatch {calls})));cluster"\n')
    tool(root / "env" / "bin" / "python", f'''case "$*" in *"vfstudy.accounting --jobs"*) exec {sys.executable} "$@";; esac
echo "python $* | $HF_HUB_OFFLINE $VLLM_NO_USAGE_STATS $DO_NOT_TRACK $VLLM_ENABLE_V1_MULTIPROCESSING" >> {calls}
if [ -n "$HANG" ]; then exec sleep 30; fi
exit ${{FAKE_EXIT:-0}}
''')
    (root / "site.sh").write_text(f"export VERIFLOW_ROOT={root}\nexport VERIFLOW_ACCOUNT=abcd-dtai-gh\nVERIFLOW_MODULES=\n")
    env = {"PATH": f"{bin_}:{os.environ['PATH']}", "VERIFLOW_SITE": str(root / "site.sh"), "HOME": str(tmp_path)}
    run = lambda script, *a, **more: subprocess.run(["bash", str(SCRIPTS / script), *a], env={**env, **more},
                                                    capture_output=True, text=True, timeout=30)
    return root, calls, run, env


JOB = {"SLURM_JOB_ID": "42", "SLURMD_NODENAME": "gh001"}


@pytest.mark.parametrize("path", SHELL, ids=lambda p: p.name)
def test_scripts_are_valid_and_hold_no_account_or_secret(path):
    assert subprocess.run(["bash", "-n", str(path)], capture_output=True).returncode == 0
    text = path.read_text()
    assert "set -euo pipefail" in text or path.name in ("common.sh", "site.example.sh")
    assert not re.search(r"--account=\w+-dtai|token|password|api[_-]key|ssh ", text, re.I)


def test_no_script_but_submit_can_submit():
    for path in SHELL:
        used = [line for line in path.read_text().splitlines() if re.search(r"\b(sbatch|srun|salloc)\b", line) and not line.lstrip().startswith("#")]
        assert bool(used) == (path.name == "submit.sh"), path.name


def test_a_job_collects_one_model_offline_and_records_its_time(site):
    root, calls, run, _ = site
    r = run("pilot.sbatch", "larger", **JOB)
    assert r.returncode == 0, r.stderr
    line = next(x for x in calls.read_text().splitlines() if x.startswith("python"))
    assert "-m vfstudy.run" in line and "--model larger" in line and f"--weights {root}/models" in line
    assert f"--out {root}/runs/pilot/larger" in line and line.endswith("| 1 1 1 0")
    start, end = (root / "runs" / "jobs.tsv").read_text().splitlines()
    assert re.fullmatch(r"start\t42\t\d+\t1\t2", start) and re.fullmatch(r"end\t42\t\d+", end)


def test_a_failing_job_fails_and_still_records_its_end(site):
    root, _, run, _ = site
    assert run("pilot.sbatch", "smaller", FAKE_EXIT="2", **JOB).returncode == 2
    assert "end\t42" in (root / "runs" / "jobs.tsv").read_text()


def test_a_job_told_to_stop_records_its_end(site):
    root, calls, _, env = site
    p = subprocess.Popen(["bash", str(SCRIPTS / "pilot.sbatch"), "larger"], env={**env, **JOB, "HANG": "1"},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        if calls.exists() and "vfstudy.run" in calls.read_text():
            break
        assert p.poll() is None, "the job ended by itself"
        time.sleep(0.05)
    p.send_signal(signal.SIGTERM)
    assert p.wait(timeout=10) == 143 and "end\t42" in (root / "runs" / "jobs.tsv").read_text()


def test_jobs_refuse_to_run_outside_an_allocation(site):
    root, calls, run, _ = site
    for script in ("pilot.sbatch", "smoke.sbatch"):
        assert run(script, "larger").returncode != 0
    assert not calls.exists() and not (root / "runs" / "jobs.tsv").exists()


def test_smoke_job_tries_both_models(site):
    _, calls, run, _ = site
    assert run("smoke.sbatch", **JOB).returncode == 0
    lines = [x for x in calls.read_text().splitlines() if "vfstudy.smoke" in x]
    assert ["larger" in x for x in lines] == [False, True] and "smaller" in lines[0]


def test_submission_is_checked_against_the_budget_first(site):
    root, calls, run, _ = site
    assert run("submit.sh", "smoke").returncode == 0
    assert run("submit.sh", "larger").returncode == 0
    a, b = [x for x in calls.read_text().splitlines() if x.startswith("sbatch")]
    assert "--account=abcd-dtai-gh" in a and a.endswith("smoke.sbatch") and b.endswith("pilot.sbatch larger")
    (root / "runs" / "jobs.tsv").write_text("start\t1\t0\t1\t2\nend\t1\t7200\nstart\t2\t0\t1\t2\n")       # 4 used
    r = run("submit.sh", "larger")
    assert r.returncode == 3 and len(calls.read_text().splitlines()) == 2
    assert run("submit.sh", "smoke").returncode == 0                                                         # one hour is left
    assert run("submit.sh", "everything").returncode == 2


def test_jobs_waiting_in_the_queue_count_against_the_budget(site):
    root, calls, run, _ = site
    assert [run("submit.sh", x).returncode for x in ("smoke", "larger", "smaller")] == [0, 0, 0]              # 5 asked for
    assert run("submit.sh", "smoke").returncode == 3 and len(calls.read_text().splitlines()) == 3
    assert re.fullmatch(r"(start\t10[123]\t\d+\t1\t[12]\n){3}", (root / "runs" / "jobs.tsv").read_text())
    assert run("smoke.sbatch", **{**JOB, "SLURM_JOB_ID": "101"}).returncode == 0                              # it counts once, with its real time
    assert run("submit.sh", "smoke").returncode == 0 and run("submit.sh", "smoke").returncode == 3


def test_a_refused_submission_costs_nothing(site):
    root, _, run, _ = site
    assert run("submit.sh", "larger", REFUSE="1").returncode == 1
    assert not (root / "runs" / "jobs.tsv").exists()


def test_time_limits_in_the_scripts_are_what_the_budget_assumes():
    for script, hours in (("pilot.sbatch", 2), ("smoke.sbatch", 1)):
        text = (SCRIPTS / script).read_text()
        assert f"--time=0{hours}:00:00" in text and f"HOURS={hours}\n" in text and "--gpus-per-node=1" in text
        assert "--partition=ghx4\n" in text and "--no-requeue" in text
    assert "LIMIT=5\n" in (SCRIPTS / "submit.sh").read_text()
