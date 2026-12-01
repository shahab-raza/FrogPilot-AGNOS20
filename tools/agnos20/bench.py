"""Run a bounded UI or driver-view smoke test on a disconnected Comma 3X."""
import argparse
import os
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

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


def run_bench(driver_view: bool, display: str, seconds: int) -> None:
  commands = [(ROOT / "selfdrive/ui/ui",)]
  if driver_view:
    commands += [
      (ROOT / "system/camerad/camerad",),
      (sys.executable, "-m", "openpilot.selfdrive.modeld.dmonitoringmodeld"),
      (sys.executable, "-m", "openpilot.selfdrive.monitoring.dmonitoringd"),
    ]

  for executable, *_ in commands:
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
    init_params = f"""
from openpilot.common.params import Params

params = Params()
params.put_bool("IsOffroad", True)
params.put_bool("IsDriverViewEnabled", {driver_view})
"""
    subprocess.run([sys.executable, "-c", init_params], cwd=ROOT, env=env, timeout=10, check=True)

    processes = []
    for command in commands:
      cwd = command[0].parent if isinstance(command[0], Path) else ROOT
      proc = subprocess.Popen(command, cwd=cwd, env=env)
      stack.callback(stop_process, proc)
      processes.append(proc)

    # The DM processes can stay alive while waiting indefinitely for camera data.
    if driver_view:
      monitor = subprocess.Popen([sys.executable, "-m", "openpilot.tools.agnos20.driver_view_check"], cwd=ROOT, env=env)
      stack.callback(stop_process, monitor)

    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
      for proc in processes:
        if proc.poll() is not None:
          raise RuntimeError(f"{proc.args} exited early with status {proc.returncode}.")
      if driver_view and monitor.poll() not in (None, 0):
        raise RuntimeError("The driver-view message check failed.")
      time.sleep(0.25)
    if driver_view and monitor.poll() != 0:
      raise RuntimeError("No valid driver-model output and driver monitoring update arrived before the deadline.")


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
  parser.add_argument("--confirm-disconnected", action="store_true", required=True,
                      help="confirm bench power only, with the vehicle harness and external Panda disconnected")
  parser.add_argument("--display", choices=("offscreen", "wayland"), default="offscreen")
  parser.add_argument("--driver-view", action="store_true", help="also start the camera and driver monitoring daemons")
  parser.add_argument("--seconds", type=int, choices=range(1, 121), metavar="1-120", default=30)
  args = parser.parse_args()
  check_bench_runtime()
  if args.driver_view and args.display != "wayland":
    parser.error("--driver-view requires a validated Qt5 Wayland and Qualcomm OpenCL stack")
  signal.signal(signal.SIGTERM, interrupted)
  run_bench(args.driver_view, args.display, args.seconds)


if __name__ == "__main__":
  try:
    main()
  except KeyboardInterrupt:
    sys.exit(130)
  except (OSError, RuntimeError, subprocess.SubprocessError) as error:
    sys.exit(f"AGNOS 20.6 bench: {error}")
