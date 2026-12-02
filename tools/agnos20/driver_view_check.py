"""Watch cabin frame delivery and both layers of driver monitoring during a bench run."""
import argparse
import json
import math
from contextlib import nullcontext
import time
from pathlib import Path
from typing import TextIO

from cereal import messaging

SERVICES = ("driverCameraState", "driverStateV2", "driverMonitoringState")
MAX_GAP_SECONDS = 2.0
MIN_UPDATES = 3


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("ready_file", type=Path)
  parser.add_argument("--metrics", type=Path)
  args = parser.parse_args()
  with args.metrics.open("x", buffering=1) if args.metrics else nullcontext() as metrics:
    monitor(args.ready_file, metrics)


def monitor(ready_file: Path, metrics: TextIO | None) -> None:
  sm = messaging.SubMaster(list(SERVICES))
  samples = dict.fromkeys(SERVICES, 0)
  last_seen = dict.fromkeys(SERVICES, 0.0)
  last_frame = dict.fromkeys(SERVICES[:2], -1)
  ready = False

  while True:
    sm.update(250)
    now = time.monotonic()
    for service in SERVICES:
      if not sm.updated[service]:
        continue
      if service in last_frame:
        frame = sm[service].frameId
        if not sm.valid[service] or frame <= last_frame[service]:
          continue
        last_frame[service] = frame
      # The monitor's valid bit still depends on real driving inputs. This
      # bench test checks that it publishes without simulating those inputs.
      samples[service] += 1
      last_seen[service] = now
      if metrics is not None:
        sample = {"service": service, "observed": now}
        if service in last_frame:
          message = sm[service]
          duration = message.processingTime if service == "driverCameraState" else message.modelExecutionTime
          if not math.isfinite(duration) or duration < 0:
            raise SystemExit(f"Invalid processing time from {service}")
          sample.update(frame=last_frame[service], processing_ms=duration * 1000)
        metrics.write(json.dumps(sample) + "\n")

    stale = [service for service in SERVICES if now - last_seen[service] > MAX_GAP_SECONDS]
    if ready and stale:
      raise SystemExit(f"Driver view stopped receiving fresh data from {', '.join(stale)}")
    if not ready and not stale and min(samples.values()) >= MIN_UPDATES:
      ready_file.touch()
      ready = True


if __name__ == "__main__":
  main()
