import json
import os

from openpilot.tools.agnos20.bench_metrics import driver_metrics, process_cpu_seconds, system_summary, temperatures


def test_process_and_thermal_samples(tmp_path):
  proc = tmp_path / "42"
  proc.mkdir()
  fields = ["S", *(["0"] * 10), "200", "150"]
  (proc / "stat").write_text("42 (name with a ) and spaces) " + " ".join(fields))
  assert process_cpu_seconds(42, tmp_path) == 350 / os.sysconf("SC_CLK_TCK")
  assert process_cpu_seconds(43, tmp_path) is None

  zone = tmp_path / "thermal_zone2"
  zone.mkdir()
  (zone / "type").write_text("cpu-0\n")
  (zone / "temp").write_text("58300\n")
  (tmp_path / "thermal_zone3").mkdir()
  assert temperatures(tmp_path) == {"thermal_zone2/cpu-0": 58.3}


def test_bench_report_summary(tmp_path):
  samples = [
    {"elapsed_seconds": 0.0, "cpu_seconds": {"camerad": 0.1}, "temperatures_c": {"cpu": 51}},
    {"elapsed_seconds": 1.0, "cpu_seconds": {"camerad": 0.6}, "temperatures_c": {"cpu": 53}},
    {"elapsed_seconds": 2.0, "cpu_seconds": {"camerad": 1.1}, "temperatures_c": {"cpu": 52}},
  ]
  assert system_summary(samples) == {
    "mean_cpu_percent_of_one_core": {"camerad": 50.0},
    "temperatures_c": {"cpu": {"first": 51, "peak": 53, "last": 52}},
  }

  measurements = [
    {"service": "driverCameraState", "frame": 9, "observed": 10.0, "published_ns": 3_000_000_000, "processing_ms": 20.0},
    {"service": "driverCameraState", "frame": 11, "observed": 10.05, "published_ns": 3_100_000_000, "processing_ms": 30.0},
    {"service": "driverStateV2", "frame": 11, "observed": 10.20, "processing_ms": 125.0},
  ]
  path = tmp_path / "metrics.jsonl"
  path.write_text("".join(json.dumps(sample) + "\n" for sample in measurements) + "{")
  result = driver_metrics(path)
  assert result["rates"]["driverCameraState"] == {
    "samples": 2, "observed_hz": 20.0, "published_hz": 10.0, "missing_frame_ids": 1,
    "publish_gap_ms": {"samples": 1, "p50_ms": 100.0, "p95_ms": 100.0, "max_ms": 100.0},
  }
  assert result["rates"]["driverStateV2"] == {"samples": 1, "observed_hz": None, "missing_frame_ids": 0}
  assert result["latency"]["camera_processing"] == {"samples": 2, "p50_ms": 25.0, "p95_ms": 30.0, "max_ms": 30.0}
  assert result["paired_frames"] == 1
  assert result["latency"]["camera_to_model_observed"]["max_ms"] == 150.0
