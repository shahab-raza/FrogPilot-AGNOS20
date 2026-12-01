import os
import platform
import re
import sys
from pathlib import Path

AGNOS_VERSION = "20.6"
DEVICE_MODEL = b"comma tizi"
MODEL_PATH = "sys/firmware/devicetree/base/model"
MSGQ_SHM = Path("/dev/shm")


def check_device(root: Path = Path("/")) -> None:
  """Validate an already provisioned Comma 3X without touching the boot slots."""
  if not (root / "AGNOS").is_file():
    raise RuntimeError("The disconnected bench launcher requires an AGNOS device.")
  if (root / MODEL_PATH).read_bytes().rstrip(b"\0") != DEVICE_MODEL:
    raise RuntimeError("The disconnected bench launcher requires a Comma 3X (tizi).")
  if (root / "VERSION").read_text().rstrip("\n") != AGNOS_VERSION:
    raise RuntimeError(f"The disconnected bench launcher requires installed AGNOS {AGNOS_VERSION}.")


def check_bench_runtime() -> None:
  check_device()
  if platform.machine() != "aarch64":
    raise RuntimeError("The disconnected bench launcher requires a native aarch64 environment.")
  if not ((3, 12, 3) <= sys.version_info[:3] < (3, 13)):
    raise RuntimeError("Activate Python 3.12.3 or later in the Python 3.12 series.")


def check_simulation_host(root: Path = Path("/")) -> None:
  if any((root / marker).exists() for marker in ("AGNOS", "TICI")):
    raise RuntimeError("Simulation must run on a non-AGNOS host.")
  try:
    model = (root / MODEL_PATH).read_bytes()
  except FileNotFoundError:
    return
  if model.startswith(b"comma "):
    raise RuntimeError("Simulation must run on a non-comma host.")


def setup_simulation() -> None:
  check_simulation_host()
  if "ZMQ" in os.environ:
    raise RuntimeError("Simulation requires MSGQ with a separate namespace. Unset ZMQ before starting.")
  prefix = os.environ.get("OPENPILOT_PREFIX") or "frogpilot-agnos20-sim"
  if not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", prefix):
    raise RuntimeError("OPENPILOT_PREFIX must be 1–48 letters, digits, underscores or hyphens.")
  (MSGQ_SHM / f"msgq_{prefix}").mkdir(mode=0o700, exist_ok=True)
  os.environ["OPENPILOT_PREFIX"] = prefix
  runtime = os.environ.get("FROGPILOT_SIM_ROOT") or str(Path.home() / f".comma{prefix}")
  os.environ["FROGPILOT_SIM_ROOT"] = runtime
  os.environ.setdefault("PARAMS_ROOT", str(Path(runtime) / "params"))
