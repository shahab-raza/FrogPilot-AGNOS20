from types import SimpleNamespace

import pytest

from openpilot.tools.agnos20 import driver_view_check


def test_ready_probe_fails_when_model_frames_stall(monkeypatch, tmp_path):
  class Messages:
    valid = {"driverCameraState": True, "driverStateV2": True, "driverMonitoringState": False}
    frame = 0

    def __getitem__(self, service):
      frame_id = self.frame if service == "driverCameraState" else min(self.frame, 3)
      return SimpleNamespace(frameId=frame_id)

    def update(self, timeout):
      self.frame += 1
      self.updated = dict.fromkeys(driver_view_check.SERVICES, True)

  now = iter((10.0, 10.4, 10.8, 13.0))
  ready = tmp_path / "driver-view.ready"
  monkeypatch.setattr(driver_view_check, "time", SimpleNamespace(monotonic=lambda: next(now)))
  monkeypatch.setattr(driver_view_check.messaging, "SubMaster", lambda services: Messages())
  monkeypatch.setattr("sys.argv", ["driver_view_check", str(ready)])

  with pytest.raises(SystemExit, match="driverStateV2"):
    driver_view_check.main()
  assert ready.is_file()
