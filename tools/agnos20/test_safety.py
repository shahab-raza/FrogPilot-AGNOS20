import os
import subprocess
import sys
from pathlib import Path

import pytest

from openpilot.tools.agnos20 import safety


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def device(tmp_path):
  model = tmp_path / safety.MODEL_PATH
  model.parent.mkdir(parents=True)
  model.write_bytes(b"comma tizi\0")
  (tmp_path / "AGNOS").touch()
  (tmp_path / "VERSION").write_text("20.6\n")
  return tmp_path


def test_installed_comma_3x(device):
  safety.check_device(device)


def test_version_mismatch_cannot_be_overridden(device, monkeypatch):
  (device / "VERSION").write_text("20.5\n")
  monkeypatch.setenv("AGNOS_VERSION", "20.6")
  with pytest.raises(RuntimeError, match="requires installed AGNOS 20.6"):
    safety.check_device(device)


@pytest.mark.parametrize("model", [b"comma tici\0", b"comma tizi-other\0", b"comma mici\0"])
def test_unexpected_device(device, model):
  (device / safety.MODEL_PATH).write_bytes(model)
  with pytest.raises(RuntimeError, match="requires a Comma 3X"):
    safety.check_device(device)


def test_missing_version(device):
  (device / "VERSION").unlink()
  with pytest.raises(FileNotFoundError):
    safety.check_device(device)


def test_simulation_refuses_device(device):
  with pytest.raises(RuntimeError, match="non-AGNOS"):
    safety.check_simulation_host(device)
  (device / "AGNOS").unlink()
  with pytest.raises(RuntimeError, match="non-comma"):
    safety.check_simulation_host(device)


def test_simulation_requires_namespace(monkeypatch, tmp_path):
  monkeypatch.setattr(safety, "check_simulation_host", lambda: None)
  monkeypatch.setattr(safety, "MSGQ_SHM", tmp_path)
  monkeypatch.delenv("ZMQ", raising=False)
  monkeypatch.delenv("OPENPILOT_PREFIX", raising=False)
  monkeypatch.delenv("PARAMS_ROOT", raising=False)
  monkeypatch.setenv("FROGPILOT_SIM_ROOT", str(tmp_path / "runtime"))
  safety.setup_simulation()
  assert os.environ["OPENPILOT_PREFIX"] == "frogpilot-agnos20-sim"
  assert (tmp_path / "msgq_frogpilot-agnos20-sim").is_dir()
  assert os.environ["PARAMS_ROOT"] == str(tmp_path / "runtime" / "params")

  monkeypatch.setenv("OPENPILOT_PREFIX", "../misconfigured")
  with pytest.raises(RuntimeError, match="OPENPILOT_PREFIX"):
    safety.setup_simulation()

  monkeypatch.setenv("ZMQ", "1")
  with pytest.raises(RuntimeError, match="Unset ZMQ"):
    safety.setup_simulation()


@pytest.mark.parametrize(("args", "message"), [
  ([], "requires --simulation"),
  (["--disconnected-bench"], "--confirm-disconnected"),
])
def test_launcher_requires_explicit_mode_and_bench_confirmation(args, message):
  env = {**os.environ, "PATH": f"{Path(sys.executable).parent}:{os.environ['PATH']}"}
  result = subprocess.run([str(ROOT / "launch_openpilot.sh"), *args], env=env,
                          text=True, capture_output=True, check=False)
  assert result.returncode != 0
  assert message in result.stderr
