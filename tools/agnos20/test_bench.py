import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from openpilot.tools.agnos20 import bench


@pytest.mark.parametrize("display", ["offscreen", "eglfs"])
def test_driver_view_processes_are_isolated(display, monkeypatch, tmp_path):
  monkeypatch.setattr(bench, "ROOT", tmp_path)
  monkeypatch.setattr(bench, "MSGQ_SHM", tmp_path)
  monkeypatch.setattr(bench.os, "access", lambda *_: True)
  monkeypatch.setenv("ZMQ", "1")
  monkeypatch.setenv("SIMULATION", "1")
  monkeypatch.setenv("DISABLE_DRIVER", "1")
  monkeypatch.delenv("QT_QPA_EGLFS_INTEGRATION", raising=False)
  monkeypatch.setattr(bench, "process_cpu_seconds", lambda _pid: 0.0)
  monkeypatch.setattr(bench, "temperatures", lambda: {"cpu": 50.0})
  times = iter((0.0, 0.0, 1.0))
  monkeypatch.setattr(bench, "time", SimpleNamespace(monotonic=lambda: next(times), sleep=lambda _: None))
  monkeypatch.setattr(bench.subprocess, "run", lambda *args, **kwargs: None)

  models = tmp_path / "selfdrive/modeld/models"
  models.mkdir(parents=True)
  for artifact in ["dmonitoring_model_metadata.pkl", "dmonitoring_model_tinygrad.pkl"]:
    (models / artifact).touch()

  commands = []

  def spawn(argv, *, cwd, env):
    name = argv[2].rsplit(".", 1)[-1] if "-m" in argv else Path(argv[0]).name
    commands.append(name)
    assert env["QT_QPA_PLATFORM"] == display
    assert "ZMQ" not in env and "SIMULATION" not in env and "DISABLE_DRIVER" not in env
    assert env["DISABLE_ROAD"] == env["DISABLE_WIDE_ROAD"] == "1"
    assert env["OPENPILOT_PREFIX"].startswith("frogpilot-agnos20-")
    if display == "eglfs":
      assert env["QT_QPA_EGLFS_INTEGRATION"] == "eglfs_kms"
    if name == "driver_view_check":
      Path(argv[3]).touch()
      assert argv[4] == "--metrics"
    return SimpleNamespace(args=argv, pid=len(commands), poll=lambda: None, terminate=lambda: None, wait=lambda timeout: None)

  monkeypatch.setattr(bench.subprocess, "Popen", spawn)
  report = io.StringIO()
  bench.run_bench(True, display, 1, report)
  expected = ["ui"] if display == "eglfs" else []
  assert commands == expected + ["camerad", "dmonitoringmodeld", "dmonitoringd", "driver_view_check"]
  result = json.loads(report.getvalue())
  assert result["completed_smoke"] is True
  assert result["system_summary"]["temperatures_c"]["cpu"]["peak"] == 50.0
