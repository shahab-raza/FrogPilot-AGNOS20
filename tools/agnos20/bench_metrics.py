"""Read-only measurements for a disconnected bench run."""
import json
import math
import os
from collections import defaultdict
from pathlib import Path
from statistics import median


def process_cpu_seconds(pid: int, proc_root: Path = Path("/proc")) -> float | None:
  try:
    # The command field is parenthesized and can contain spaces or parentheses.
    fields = (proc_root / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
  except (OSError, IndexError, ValueError):
    return None


def temperatures(thermal_root: Path = Path("/sys/class/thermal")) -> dict[str, float]:
  results = {}
  for zone in sorted(thermal_root.glob("thermal_zone*")):
    try:
      name = (zone / "type").read_text().strip()
      results[f"{zone.name}/{name}"] = int((zone / "temp").read_text()) / 1000
    except (OSError, ValueError):
      continue
  return results


def latency_summary(values: list[float]) -> dict:
  if not values:
    return {"samples": 0}
  ordered = sorted(values)
  return {
    "samples": len(ordered),
    "p50_ms": round(median(ordered), 3),
    "p95_ms": round(ordered[math.ceil(0.95 * len(ordered)) - 1], 3),
    "max_ms": round(ordered[-1], 3),
  }


def driver_metrics(path: Path) -> dict:
  services: dict[str, list[float]] = defaultdict(list)
  publication_times: dict[str, list[int]] = defaultdict(list)
  latency: dict[str, list[float]] = defaultdict(list)
  camera_times: dict[int, float] = {}
  model_times: dict[int, float] = {}
  if path.is_file():
    for line in path.read_text().splitlines(keepends=True):
      if not line.endswith("\n"):
        continue
      sample = json.loads(line)
      service, observed = sample["service"], sample["observed"]
      services[service].append(observed)
      if sample.get("published_ns", 0) > 0:
        publication_times[service].append(sample["published_ns"])
      if service == "driverCameraState":
        camera_times[sample["frame"]] = observed
        latency["camera_processing"].append(sample["processing_ms"])
      elif service == "driverStateV2":
        model_times[sample["frame"]] = observed
        latency["model_execution"].append(sample["processing_ms"])

  paired = camera_times.keys() & model_times.keys()
  latency["camera_to_model_observed"] = [
    (model_times[frame] - camera_times[frame]) * 1000
    for frame in paired if model_times[frame] >= camera_times[frame]
  ]
  rates = {}
  for service, times in services.items():
    span = times[-1] - times[0]
    rate = {"samples": len(times), "observed_hz": round((len(times) - 1) / span, 2) if span > 0 else None}
    published = publication_times[service]
    # Compare producer timestamps only within the same service.
    gaps = [later - earlier for earlier, later in zip(published, published[1:], strict=False)]
    if gaps and min(gaps) > 0:
      rate["published_hz"] = round(len(gaps) * 1e9 / (published[-1] - published[0]), 2)
      rate["publish_gap_ms"] = latency_summary([gap / 1e6 for gap in gaps])
    rates[service] = rate

  for service, frame_times in (("driverCameraState", camera_times), ("driverStateV2", model_times)):
    if frame_times:
      rates[service]["missing_frame_ids"] = max(frame_times) - min(frame_times) + 1 - len(frame_times)

  return {
    "rates": rates,
    "latency": {name: latency_summary(values) for name, values in latency.items()},
    "paired_frames": len(paired),
  }


def system_summary(snapshots: list[dict]) -> dict:
  process_ticks: dict[str, list[tuple[float, float]]] = defaultdict(list)
  thermal: dict[str, list[float]] = defaultdict(list)
  for sample in snapshots:
    for process, cpu_seconds in sample["cpu_seconds"].items():
      if cpu_seconds is not None:
        process_ticks[process].append((sample["elapsed_seconds"], cpu_seconds))
    for zone, temperature in sample["temperatures_c"].items():
      thermal[zone].append(temperature)

  cpu = {}
  for process, samples in process_ticks.items():
    wall_seconds = samples[-1][0] - samples[0][0]
    if wall_seconds > 0:
      core_percent = 100 * (samples[-1][1] - samples[0][1]) / wall_seconds
      cpu[process] = round(core_percent, 1)
  return {
    "mean_cpu_percent_of_one_core": cpu,
    "temperatures_c": {zone: {"first": values[0], "peak": max(values), "last": values[-1]} for zone, values in thermal.items()},
  }
