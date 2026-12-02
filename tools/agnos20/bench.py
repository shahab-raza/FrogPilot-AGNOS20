"""Run a bounded UI or driver-view smoke test on a disconnected Comma 3X."""
import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, nullcontext
from pathlib import Path
from typing import TextIO

from openpilot.tools.agnos20.bench_metrics import driver_metrics, process_cpu_seconds, system_summary, temperatures
from openpilot.tools.agnos20.safety import MSGQ_SHM, check_bench_runtime

ROOT = Path(__file__).resolve().parents[2]


def stop_process(proc: subprocess.Popen) -> None:
  if proc.poll() is None:
    proc.terminate()
  try:
    proc.wait(timeout=5)
  except subprocess.TimeoutExpired:
    proc.kill()
    proc.wait()


def interrupted(_signum, _frame) -> None:
  raise KeyboardInterrupt


def run_bench(driver_view: bool, display: str, seconds: int, report: TextIO | None = None) -> None:
  # Qt's offscreen platform may lack a QOpenGLWidget context. A headless
  # driver-view test runs the actual camera and monitoring without a window.
  commands = {} if driver_view and display == "offscreen" else {"ui": (ROOT / "selfdrive/ui/ui",)}
  if driver_view:
    commands.update({
      "camerad": (ROOT / "system/camerad/camerad",),
      "dmonitoringmodeld": (sys.executable, "-m", "openpilot.selfdrive.modeld.dmonitoringmodeld"),
      "dmonitoringd": (sys.executable, "-m", "openpilot.selfdrive.monitoring.dmonitoringd"),
    })

  for executable, *_ in commands.values():
    if not os.access(executable, os.X_OK):
      raise RuntimeError(f"Missing executable: {executable}. Build the bench targets first.")

  if driver_view:
    for name in ("dmonitoring_model_metadata.pkl", "dmonitoring_model_tinygrad.pkl"):
      if not (ROOT / "selfdrive/modeld/models" / name).is_file():
        raise RuntimeError(f"Missing driver monitoring model artifact: {name}.")

  with ExitStack() as stack:
    scratch = stack.enter_context(tempfile.TemporaryDirectory(prefix="frogpilot-agnos20-"))
    ipc_dir = stack.enter_context(tempfile.TemporaryDirectory(prefix="msgq_frogpilot-agnos20-", dir=MSGQ_SHM))
    env = os.environ.copy()
    env.pop("ZMQ", None)  # MSGQ prefixes do not work with the TCP ZeroMQ backend.
    env.pop("SIMULATION", None)
    env.pop("FROGPILOT_SIM_ROOT", None)
    env["OPENPILOT_PREFIX"] = Path(ipc_dir).name.removeprefix("msgq_")
    # Params uses the same prefix beneath PARAMS_ROOT in both Python and C++.
    env["PARAMS_ROOT"] = str(Path(scratch) / "params")
    env["PYTHONPATH"] = os.pathsep.join((str(ROOT / "frogpilot/third_party"), str(ROOT)))
    env["QT_QPA_PLATFORM"] = display
    env["XDG_RUNTIME_DIR"] = scratch
    env.setdefault("XDG_CACHE_HOME", str(Path(scratch) / "cache"))
    if display == "eglfs":
      env.setdefault("QT_QPA_EGLFS_INTEGRATION", "eglfs_kms")
    if driver_view:
      env["DISABLE_WIDE_ROAD"] = "1"
      env["DISABLE_ROAD"] = "1"
      env.pop("DISABLE_DRIVER", None)
      env.pop("DEBUG_FRAMES", None)
    init_params = f"""
from openpilot.common.params import Params

params = Params()
params.put_bool("IsOffroad", True)
params.put_bool("IsDriverViewEnabled", {driver_view})
"""
    subprocess.run([sys.executable, "-c", init_params], cwd=ROOT, env=env, timeout=10, check=True)

    processes = {}
    for name, command in commands.items():
      cwd = command[0].parent if isinstance(command[0], Path) else ROOT
      proc = subprocess.Popen(command, cwd=cwd, env=env)
      stack.callback(stop_process, proc)
      processes[name] = proc

    # A supervised probe detects stalls even when every daemon is still alive.
    ready_file = Path(scratch) / "driver-view.ready"
    metrics_file = Path(scratch) / "driver-view.jsonl"
    if driver_view:
      monitor_cmd = [sys.executable, "-m", "openpilot.tools.agnos20.driver_view_check", str(ready_file)]
      if report is not None:
        monitor_cmd += ["--metrics", str(metrics_file)]
      probe = subprocess.Popen(monitor_cmd, cwd=ROOT, env=env)
      stack.callback(stop_process, probe)
      processes["driver_view_check"] = probe

    started = time.monotonic()
    deadline, next_sample = started + seconds, started
    snapshots = []
    healthy = False
    try:
      while True:
        for proc in processes.values():
          if proc.poll() is not None:
            raise RuntimeError(f"{proc.args} exited early with status {proc.returncode}.")
        now = time.monotonic()
        if report is not None and (now >= next_sample or now >= deadline):
          snapshots.append({
            "elapsed_seconds": round(now - started, 3),
            "cpu_seconds": {name: process_cpu_seconds(proc.pid) for name, proc in processes.items()},
            "temperatures_c": temperatures(),
          })
          next_sample = now + 1
        if now >= deadline:
          break
        time.sleep(0.25)
      if driver_view and not ready_file.exists():
        raise RuntimeError("No sustained cabin frames and driver monitoring updates arrived before the deadline.")
      healthy = True
    finally:
      if report is not None:
        if driver_view:
          stop_process(probe)
        json.dump({
          "completed_smoke": healthy,
          "display": display,
          "driver_view": driver_metrics(metrics_file) if driver_view else None,
          "system_summary": system_summary(snapshots),
          "system_samples": snapshots,
        }, report, indent=2)
        report.write("\n")


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
  parser.add_argument("--confirm-disconnected", action="store_true", required=True,
                      help="confirm bench power only, with the vehicle harness and external Panda disconnected")
  parser.add_argument("--display", choices=("offscreen", "eglfs"), default="offscreen")
  parser.add_argument("--driver-view", action="store_true", help="also start the camera and driver monitoring daemons")
  parser.add_argument("--seconds", type=int, choices=range(1, 121), metavar="1-120", default=30)
  parser.add_argument("--report", type=Path, help="write measurements to a new JSON file")
  args = parser.parse_args()
  check_bench_runtime()
  signal.signal(signal.SIGTERM, interrupted)
  with args.report.open("x") if args.report else nullcontext() as report:
    run_bench(args.driver_view, args.display, args.seconds, report)


if __name__ == "__main__":
  try:
    main()
  except KeyboardInterrupt:
    sys.exit(130)
  except (OSError, RuntimeError, subprocess.SubprocessError) as error:
    sys.exit(f"AGNOS 20.6 bench: {error}")
