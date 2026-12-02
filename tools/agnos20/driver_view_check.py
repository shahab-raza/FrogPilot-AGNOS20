"""Watch cabin frame delivery and both layers of driver monitoring during a bench run."""
import argparse
import json
import math
import time
from contextlib import nullcontext
from pathlib import Path
from typing import TextIO

from cereal import messaging

SERVICES = ("driverCameraState", "driverStateV2", "driverMonitoringState")
MAX_GAP_SECONDS = 2.0
MIN_UPDATES = 3
POLL_INTERVAL_MS = 10


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("ready_file", type=Path)
  parser.add_argument("--metrics", type=Path)
  args = parser.parse_args()
  with args.metrics.open("x", buffering=1) if args.metrics else nullcontext() as metrics:
    monitor(args.ready_file, metrics)


def monitor(ready_file: Path, metrics: TextIO | None) -> None:
  poller = messaging.Poller()
  for service in SERVICES:
    messaging.sub_sock(service, poller=poller, conflate=False)
  samples = dict.fromkeys(SERVICES, 0)
  last_seen = dict.fromkeys(SERVICES, 0.0)
  last_frame = dict.fromkeys(SERVICES[:2], -1)
  ready = False

  while True:
    for socket in poller.poll(POLL_INTERVAL_MS):
      event = messaging.recv_one_or_none(socket)
      if event is None:
        continue
      service = event.which()
      if service not in samples:
        continue
      now = time.monotonic()
      if service in last_frame:
        message = getattr(event, service)
        frame = message.frameId
        if not event.valid or frame <= last_frame[service]:
          continue
        last_frame[service] = frame
      # The monitor's valid bit still depends on real driving inputs. This
      # bench test checks that it publishes without simulating those inputs.
      samples[service] += 1
      last_seen[service] = now
      if metrics is not None:
        sample = {"service": service, "observed": now, "published_ns": event.logMonoTime}
        if service in last_frame:
          duration = message.processingTime if service == "driverCameraState" else message.modelExecutionTime
          if not math.isfinite(duration) or duration < 0:
            raise SystemExit(f"Invalid processing time from {service}")
          sample.update(frame=last_frame[service], processing_ms=duration * 1000)
        metrics.write(json.dumps(sample) + "\n")

    now = time.monotonic()
    stale = [service for service in SERVICES if now - last_seen[service] > MAX_GAP_SECONDS]
    if ready and stale:
      raise SystemExit(f"Driver view stopped receiving fresh data from {', '.join(stale)}")
    if not ready and not stale and min(samples.values()) >= MIN_UPDATES:
      ready_file.touch()
      ready = True


if __name__ == "__main__":
  main()
