"""Runs the DeltaAI scripts with stand-ins for sbatch, nvidia-smi, module and python. Nothing real is submitted."""
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from vfstudy.accounting import service_units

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
echo "python $* | $HF_HUB_OFFLINE $VLLM_NO_USAGE_STATS $DO_NOT_TRACK $VLLM_ENABLE_V1_MULTIPROCESSING $VLLM_COMPUTE_NANS_IN_LOGITS" >> {calls}
if [ -n "$HANG" ]; then exec sleep 30; fi
exit ${{FAKE_EXIT:-0}}
''')
    (root / "site.sh").write_text(f"export VERIFLOW_ROOT={root}\nexport VERIFLOW_ACCOUNT=abcd-dtai-gh\nVERIFLOW_MODULES=\n")
    env = {"PATH": f"{bin_}:{os.environ['PATH']}", "VERIFLOW_SITE": str(root / "site.sh"), "HOME": str(tmp_path)}
    run = lambda script, *a, **more: subprocess.run(["bash", str(SCRIPTS / script), *a], env={**env, **more},
                                                    capture_output=True, text=True, timeout=30)
    return root, calls, run, env


BEFORE = "start\t9\t0\t1\t15.53\n"           # so that 5 units are left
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
    assert f"--out {root}/runs/pilot/larger" in line and line.endswith("| 1 1 1 0 1")
    start, end = (root / "runs" / "jobs.tsv").read_text().splitlines()
    assert re.fullmatch(r"start\t42\t\d+\t2\t1", start) and re.fullmatch(r"end\t42\t\d+", end)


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


def test_smoke_job_can_be_limited_to_one_model(site):
    _, calls, run, _ = site
    assert run("submit.sh", "smoke", "larger").returncode == 0 and calls.read_text().endswith("smoke.sbatch larger\n")
    assert "--gpus-per-node=1 --cpus-per-task=16 --mem=90G" in calls.read_text()
    assert run("smoke.sbatch", "larger", **JOB).returncode == 0
    line, = [x for x in calls.read_text().splitlines() if "vfstudy.smoke" in x]
    assert "--model larger" in line


def test_the_main_models_get_two_gpus_and_their_own_configuration(site):
    root, calls, run, _ = site
    assert run("submit.sh", "smoke", "qwen").returncode == 0 and run("submit.sh", "deepseek").returncode == 0
    a, b = calls.read_text().splitlines()
    assert "--time=45 --gpus-per-node=2 --cpus-per-task=32 --mem=180G" in a and "--time=120 --gpus-per-node=2" in b
    assert re.fullmatch(r"start\t101\t\d+\t4\t0.75\nstart\t102\t\d+\t4\t2\n", (root / "runs" / "jobs.tsv").read_text())
    assert run("smoke.sbatch", "qwen", **JOB).returncode == 0 and run("pilot.sbatch", "deepseek", **JOB).returncode == 0
    x, y = [x for x in calls.read_text().splitlines() if x.startswith("python -m vfstudy.") and "--config" in x]
    assert "qualification.toml --model qwen" in x and "--requests 40" in x and "qualification.toml --model deepseek" in y


def test_the_fever_jobs(site):
    root, calls, run, _ = site
    assert run("submit.sh", "fever-smoke", "qwen").returncode == 0 and run("submit.sh", "fever", "deepseek").returncode == 0
    a, b = calls.read_text().splitlines()
    assert "--job-name=veriflow-fever-smoke-qwen" in a and "--time=30 --gpus-per-node=2" in a and "--time=60 --gpus-per-node=2" in b
    assert run("submit.sh", "fever").returncode != 0
    assert run("fever.sbatch", "fever-smoke", "qwen", **JOB).returncode == 0 and run("fever.sbatch", "fever", "deepseek", **JOB).returncode == 0
    x, y = [x for x in calls.read_text().splitlines() if x.startswith("python external/fever")]
    assert "--model qwen" in x and f"{root}/runs/fever-smoke/42/qwen --smoke" in x and f"--out {root}/runs/fever/deepseek |" in y


def test_a_job_can_wait_in_the_normal_partition_and_be_moved(site):
    root, calls, run, _ = site
    assert run("submit.sh", "smoke", "deepseek", VERIFLOW_PARTITION="ghx4").returncode == 0
    line = calls.read_text()
    assert "--partition=ghx4 " in line and "--job-name=veriflow-smoke-deepseek " in line            # waits for no other smoke test
    ledger = root / "runs" / "jobs.tsv"
    assert re.fullmatch(r"start\t101\t\d+\t2\t0.75\n", ledger.read_text())
    for partition, rate in (("ghx4", 2), ("ghx4-interactive", 4)):                                   # what counts is where it runs
        assert run("smoke.sbatch", "deepseek", **{**JOB, "SLURM_JOB_ID": "101", "SLURM_JOB_PARTITION": partition}).returncode == 0
        assert re.search(rf"start\t101\t\d+\t{rate}\t0.75\nend\t101\t\d+\n$", ledger.read_text())
    assert run("submit.sh", "smoke", "deepseek", VERIFLOW_PARTITION="other").returncode == 2


def test_submission_is_checked_against_the_budget_first(site):
    root, calls, run, _ = site
    assert run("submit.sh", "smoke").returncode == 0
    assert run("submit.sh", "larger").returncode == 0
    a, b = [x for x in calls.read_text().splitlines() if x.startswith("sbatch")]
    assert "--account=abcd-dtai-gh" in a and a.endswith("smoke.sbatch") and b.endswith("pilot.sbatch larger")
    (root / "runs" / "jobs.tsv").write_text(BEFORE + "start\t1\t0\t1\t2\nend\t1\t7200\nstart\t2\t0\t1\t2\n")       # all but 1 used
    r = run("submit.sh", "larger")
    assert r.returncode == 3 and len(calls.read_text().splitlines()) == 2
    assert run("submit.sh", "smoke").returncode == 0                                                         # one unit is left
    assert run("submit.sh", "everything").returncode == 2


def test_jobs_waiting_in_the_queue_count_against_the_budget(site):
    root, calls, run, _ = site
    (root / "runs").mkdir()
    (root / "runs" / "jobs.tsv").write_text(BEFORE)
    assert [run("submit.sh", x).returncode for x in ("smoke", "larger", "smaller")] == [0, 0, 0]              # 5 asked for
    assert run("submit.sh", "smoke").returncode == 3 and len(calls.read_text().splitlines()) == 3
    assert re.fullmatch(re.escape(BEFORE) + r"start\t101\t\d+\t2\t0.5\n(start\t10[23]\t\d+\t2\t1\n){2}", (root / "runs" / "jobs.tsv").read_text())
    assert run("smoke.sbatch", **{**JOB, "SLURM_JOB_ID": "101"}).returncode == 0                              # it counts once, with its real time
    assert 19.53 <= service_units(root / "runs" / "jobs.tsv") < 19.63


def test_an_hour_in_the_interactive_partition_counts_double(tmp_path):
    jobs = tmp_path / "jobs.tsv"
    jobs.write_text("start\t1\t0\t2\t1\n")
    assert service_units(jobs) == 2
    jobs.write_text("start\t1\t0\t2\t1\nend\t1\t900\n")
    assert service_units(jobs) == 0.5


def test_two_jobs_for_one_model_wait_for_each_other(site):
    _, calls, run, _ = site
    for x in ("larger", "smaller"):
        run("submit.sh", x)
    a, b = calls.read_text().splitlines()
    assert "--job-name=veriflow-larger --partition=ghx4-interactive --dependency=singleton" in a and "--job-name=veriflow-smaller --partition=ghx4-interactive --dependency=singleton" in b


def test_a_new_attempt_can_use_the_answers_of_the_first(site):
    root, calls, run, _ = site
    assert run("submit.sh", "larger", "second").returncode == 0 and calls.read_text().endswith("pilot.sbatch larger second\n")
    assert run("pilot.sbatch", "larger", "second", **JOB).returncode == 0
    line = next(x for x in calls.read_text().splitlines() if "vfstudy.run" in x)
    assert f"--out {root}/runs/pilot/larger-second --reuse {root}/runs/pilot/larger |" in line


def test_a_job_submitted_past_the_budget_check_stops_at_once(site):
    root, calls, run, _ = site
    (root / "runs").mkdir()
    (root / "runs" / "jobs.tsv").write_text(BEFORE + "start\t1\t0\t1\t2\nend\t1\t14400\n")                 # all but 1 used
    assert run("pilot.sbatch", "larger", **JOB).returncode == 3
    assert not calls.exists() or "vfstudy.run" not in calls.read_text()
    assert "end\t42" in (root / "runs" / "jobs.tsv").read_text()


def test_the_script_works_from_the_copy_that_slurm_makes(site, tmp_path):
    root, calls, _, env = site
    copy = tmp_path / "spool" / "slurm_script"
    copy.parent.mkdir()
    copy.write_text((SCRIPTS / "pilot.sbatch").read_text())
    r = subprocess.run(["bash", str(copy), "larger"], env={**env, **JOB, "VERIFLOW_REPO": str(HERE)}, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert "vfstudy.run" in calls.read_text()


def test_an_unreadable_job_list_is_named_as_the_reason(site):
    root, calls, run, _ = site
    (root / "runs").mkdir()
    (root / "runs" / "jobs.tsv").write_text("end\t9\t100\n")
    r = run("submit.sh", "smoke")
    assert r.returncode == 2 and "exceed" not in r.stderr and not calls.exists()


def test_a_module_command_that_uses_unset_variables_does_not_stop_a_job(site):
    root, calls, run, env = site
    (root / "site.sh").write_text((root / "site.sh").read_text().replace("VERIFLOW_MODULES=", "VERIFLOW_MODULES=python\nmodule() { echo \"module $* $NOT_SET\" >> " + str(calls) + "; }"))
    r = run("pilot.sbatch", "larger", **JOB)
    assert r.returncode == 0, r.stderr
    assert "module load python" in calls.read_text()


def test_a_refused_submission_costs_nothing(site):
    root, _, run, _ = site
    assert run("submit.sh", "larger", REFUSE="1").returncode == 1
    assert not (root / "runs" / "jobs.tsv").exists()


def test_time_limits_in_the_scripts_are_what_the_budget_assumes():
    import tomllib
    for script, limit in (("pilot.sbatch", "01:00:00"), ("smoke.sbatch", "00:30:00")):
        text = (SCRIPTS / script).read_text()
        assert f"--time={limit}\n" in text and "--gpus-per-node=1" in text
        assert "--no-requeue" in text and "--cpus-per-task=16\n" in text and "--mem=90G\n" in text
        assert "--partition=ghx4-interactive\n" in text and 'begin "$HOURS" "$RATE"\n' in text
    assert "LIMIT=20.53 " in (SCRIPTS / "common.sh").read_text()
    show = lambda *a: subprocess.run(["bash", "-c", f'eval "$(sed -n "/^settings()/,/^}}/p" {SCRIPTS}/common.sh)"; REPO={HERE}; settings {" ".join(a)}; echo $CONFIG $GPUS $MINUTES $RATE $HOURS $UNITS'],
                                     capture_output=True, text=True).stdout.split()
    for config in ("pilot", "qualification"):
        for name, m in tomllib.loads((HERE / "configs" / f"{config}.toml").read_text())["models"].items():
            for kind in ("pilot", "smoke"):
                path, gpus, minutes, rate, hours, units = show(name, kind)
                assert path == f"{HERE}/configs/{config}.toml" and int(gpus) == m["gpus"] and int(rate) == 2 * m["gpus"]
                assert float(hours) == int(minutes) / 60 and float(units) == float(hours) * int(rate) and int(minutes) <= 120


def test_a_job_compiles_with_our_tools_and_into_our_directory(site):
    root, _, run, env = site
    show = root / "show.sh"
    show.write_text(f'source {SCRIPTS}/common.sh\necho "$PATH|$CUDA_HOME|$FLASHINFER_WORKSPACE_BASE|$TRITON_CACHE_DIR|${{CPATH-unset}}|$CC"\n')
    (root / "site.sh").write_text((root / "site.sh").read_text() + "export CC=/site/gcc\n")
    path, *rest = subprocess.run(["bash", str(show)], env={**env, "CPATH": "/old/cuda", "CC": "/home/gcc"},
                                 capture_output=True, text=True, check=True).stdout.strip().split("|")
    assert path.startswith(f"{root}/env/bin:")
    assert rest == [f"{root}/env/lib/python3.12/site-packages/nvidia/cu13", f"{root}/cache/flashinfer", f"{root}/cache/triton", "unset", "/site/gcc"]


KNOWN = "nvidia-cusparselt-cu13 0.8.1 is not supported on this platform"


@pytest.mark.parametrize("complaints, code", [("No broken requirements found.", 0), (KNOWN, 0), (KNOWN + "\nvllm 1 requires torch, which is not installed.", 1)])
def test_setup_fetches_kernels_and_accepts_only_the_known_complaint(site, complaints, code):
    root, calls, run, env = site
    python = root / "env" / "bin" / "python"
    python.unlink(), python.parent.rmdir(), python.parent.parent.rmdir()
    made = root / "made"
    made.write_text(f'''#!/bin/bash
echo "$*" >> {calls}
case "$*" in "-m pip check") echo "{complaints}"; [ "{complaints}" = "No broken requirements found." ];; esac
''')
    made.chmod(0o755)
    bin_ = Path(env["PATH"].split(":")[0])
    (bin_ / "uname").write_text("#!/bin/bash\necho aarch64\n")
    (bin_ / "python3").write_text(f'#!/bin/bash\nmkdir -p "$3/bin" && cp {made} "$3/bin/python"\n')
    for x in ("uname", "python3"):
        (bin_ / x).chmod(0o755)
    r = run("setup_env.sh")
    assert r.returncode == code, r.stderr
    assert ("requires torch" in r.stderr) == bool(code)
    assert ("-m flashinfer download-kernels --sm sm90" in calls.read_text()) == (code == 0)
    assert (root / "environment.lock").exists() == (code == 0)


def test_the_gpu_compiler_is_told_which_host_compiler_to_use(site):
    """nvcc ignores CXX. With the system's old gcc the FP8 kernels do not compile, and the site's CUDA headers must not get in."""
    root, _, _, env = site
    show = lambda **more: subprocess.run(["bash", "-c", f'source {SCRIPTS}/common.sh; echo "${{NVCC_CCBIN:-none}} ${{CPATH:-none}}"'],
                                         env={**env, "CPATH": "/old/cuda", **more}, capture_output=True, text=True).stdout.split()
    assert show(CXX="/opt/gcc/14/bin/g++") == ["/opt/gcc/14/bin/g++", "none"] and show() == ["none", "none"]
