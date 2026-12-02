import io
import json
from types import SimpleNamespace

import pytest

from openpilot.tools.agnos20 import driver_view_check


def test_ready_probe_fails_when_model_frames_stall(monkeypatch, tmp_path):
  times = iter((10.0, 10.4, 10.8, 13.0))
  now = 0.0

  class Poller:
    def __init__(self):
      self.services = []
      self.frame = 0

    def poll(self, timeout):
      nonlocal now
      now = next(times)
      self.frame += 1
      for service in self.services:
        event = driver_view_check.messaging.new_message(service, valid=service != "driverMonitoringState", logMonoTime=round(now * 1e9))
        if service == "driverCameraState":
          event.driverCameraState.frameId = self.frame
        elif service == "driverStateV2":
          event.driverStateV2.frameId = min(self.frame, 3)
        yield event.as_reader()

  def subscribe(service, *, poller, conflate):
    assert conflate is False
    poller.services.append(service)

  ready = tmp_path / "driver-view.ready"
  metrics = io.StringIO()
  monkeypatch.setattr(driver_view_check, "time", SimpleNamespace(monotonic=lambda: now))
  monkeypatch.setattr(driver_view_check.messaging, "Poller", Poller)
  monkeypatch.setattr(driver_view_check.messaging, "sub_sock", subscribe)
  monkeypatch.setattr(driver_view_check.messaging, "recv_one_or_none", lambda event: event)

  with pytest.raises(SystemExit, match="driverStateV2"):
    driver_view_check.monitor(ready, metrics)
  assert ready.is_file()
  samples = [json.loads(line) for line in metrics.getvalue().splitlines()]
  model_samples = [sample for sample in samples if sample["service"] == "driverStateV2"]
  assert [(sample["frame"], sample["published_ns"]) for sample in model_samples] == [
    (1, 10_000_000_000), (2, 10_400_000_000), (3, 10_800_000_000),
  ]
