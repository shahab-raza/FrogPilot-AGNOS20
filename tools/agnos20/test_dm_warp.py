from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from openpilot.common.transformations.camera import _ar_ox_fisheye, _os_fisheye
from openpilot.common.transformations.model import dmonitoringmodel_intrinsics
from openpilot.selfdrive.modeld.models.dm_warp_pyx import warp_luma

ROOT = Path(__file__).resolve().parents[2]


def test_padded_luma_and_replicated_border():
  stride, uv_offset = 8, 40
  frame = np.full(56, 255, dtype=np.uint8)
  luma = np.arange(16, dtype=np.uint8).reshape(4, 4)
  frame[:32].reshape(4, stride)[:, :4] = luma
  transform = np.array([[1, 0, -1], [0, 1, 1], [0, 0, 1]], dtype=np.float32)
  output = np.empty((4, 4), dtype=np.uint8)
  warp_luma(frame, 4, 4, stride, uv_offset, transform, output)
  np.testing.assert_array_equal(output, [[4, 4, 5, 6], [8, 8, 9, 10], [12, 12, 13, 14], [12, 12, 13, 14]])


@pytest.mark.parametrize(("stride", "uv_offset", "error"), [
  (2, 40, "dimensions or stride"),
  (8, 20, "luma plane"),
  (8, 44, "chroma plane"),
])
def test_rejects_invalid_nv12(stride, uv_offset, error):
  with pytest.raises(ValueError, match=error):
    warp_luma(np.zeros(54, np.uint8), 4, 4, stride, uv_offset, np.eye(3, dtype=np.float32), np.empty((4, 4), np.uint8))


@pytest.fixture(scope="module")
def opencl_warp():
  cl = pytest.importorskip("pyopencl")
  try:
    context = cl.create_some_context(interactive=False)
  except cl.LogicError:
    pytest.skip("OpenCL platform unavailable")
  queue = cl.CommandQueue(context)
  kernel_src = (ROOT / "selfdrive/modeld/transforms/transform.cl").read_text()
  return cl, context, queue, cl.Program(context, kernel_src).build().warpPerspective


@pytest.mark.parametrize("matrix", [
  [[1, 0, -0.015625], [0, 1, 3.015625], [0, 0, 1]],
  [[-2, 0, 14.0625], [0, 1.5, -0.5], [0, 0, 2]],
  [[1, 0.125, -1], [-0.125, 1, 1], [0.03125, 0, 1]],
])
def test_warp_rounding_and_projective_fallback(opencl_warp, matrix):
  cl, context, queue, kernel = opencl_warp
  width, height, stride, uv_offset = 8, 6, 12, 80
  frame = np.random.default_rng(87).integers(0, 256, uv_offset + height // 2 * stride, dtype=np.uint8)
  projection = np.array(matrix, dtype=np.float32)
  actual = np.empty((10, 12), np.uint8)
  expected = np.empty_like(actual)
  warp_luma(frame, width, height, stride, uv_offset, projection, actual)

  src = cl.Buffer(context, cl.mem_flags.READ_ONLY | cl.mem_flags.COPY_HOST_PTR, hostbuf=frame)
  dst = cl.Buffer(context, cl.mem_flags.WRITE_ONLY, expected.nbytes)
  transform = cl.Buffer(context, cl.mem_flags.READ_ONLY | cl.mem_flags.COPY_HOST_PTR, hostbuf=projection)
  iw, ih, row = map(np.int32, (width, height, stride))
  ow, oh, zero, one = map(np.int32, (12, 10, 0, 1))
  kernel(queue, (12, 10), None, src, row, one, zero, ih, iw, dst, ow, zero, oh, ow, transform)
  cl.enqueue_copy(queue, expected, dst).wait()
  np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize(("camera", "stride", "uv_offset"), [
  (_ar_ox_fisheye, 2048, 2490368),
  (_os_fisheye, 1408, 1081344),
])
def test_matches_legacy_opencl_for_cabin_sensors(opencl_warp, camera, stride, uv_offset):
  cl, context, queue, kernel = opencl_warp
  width, height = camera.width, camera.height
  frame = np.random.default_rng(12).integers(0, 256, uv_offset + height // 2 * stride, dtype=np.uint8)
  matrix = np.linalg.inv(dmonitoringmodel_intrinsics @ np.linalg.inv(camera.intrinsics)).astype(np.float32)
  actual = np.empty((960, 1440), np.uint8)
  expected = np.empty_like(actual)
  warp_luma(frame, width, height, stride, uv_offset, matrix, actual)

  src = cl.Buffer(context, cl.mem_flags.READ_ONLY | cl.mem_flags.COPY_HOST_PTR, hostbuf=frame)
  dst = cl.Buffer(context, cl.mem_flags.WRITE_ONLY, expected.nbytes)
  projection = cl.Buffer(context, cl.mem_flags.READ_ONLY | cl.mem_flags.COPY_HOST_PTR, hostbuf=matrix)
  iw, ih, row = map(np.int32, (width, height, stride))
  ow, oh, zero, one = map(np.int32, (1440, 960, 0, 1))
  kernel(queue, (1440, 960), None, src, row, one, zero, ih, iw, dst, ow, zero, oh, ow, projection)
  cl.enqueue_copy(queue, expected, dst).wait()
  np.testing.assert_array_equal(actual, expected)


def test_driver_model_accepts_native_luma():
  from openpilot.selfdrive.modeld.dmonitoringmodeld import (
    METADATA_PATH, MODEL_PKL_PATH, ModelState, get_driverstate_packet, parse_model_output, slice_outputs,
  )
  if not (METADATA_PATH.is_file() and MODEL_PKL_PATH.is_file()):
    pytest.skip("driver monitoring model targets have not been built")
  frame = SimpleNamespace(width=1344, height=760, stride=1408, uv_offset=1081344)
  frame.data = np.full(frame.uv_offset + frame.stride * frame.height // 2, 128, dtype=np.uint8)
  model = ModelState(None)
  result, _ = model.run(frame, np.zeros(3, np.float32), np.eye(3, dtype=np.float32))
  assert np.isfinite(result).all()
  parsed = parse_model_output(slice_outputs(result, model.output_slices))
  parsed['raw_pred'] = b''
  event = get_driverstate_packet(parsed, 17, 0, 0.0, 0.0)
  assert event.valid
  assert event.driverStateV2.frameId == 17
  for side in (event.driverStateV2.leftDriverData, event.driverStateV2.rightDriverData):
    assert 0 <= side.faceProb <= 1


@pytest.mark.parametrize(("camera", "stride", "uv_offset"), [
  (_ar_ox_fisheye, 2048, 2490368),
  (_os_fisheye, 1408, 1081344),
])
def test_same_driver_predictions_through_visionipc(opencl_warp, camera, stride, uv_offset, monkeypatch):
  from tempfile import TemporaryDirectory

  from msgq.visionipc import VisionIpcClient, VisionIpcServer, VisionStreamType
  from openpilot.selfdrive.modeld.dmonitoringmodeld import METADATA_PATH, MODEL_PKL_PATH, ModelState
  from openpilot.selfdrive.modeld.models.commonmodel_pyx import CLContext

  if not (METADATA_PATH.is_file() and MODEL_PKL_PATH.is_file()):
    pytest.skip("driver monitoring model targets have not been built")
  stream = VisionStreamType.VISION_STREAM_DRIVER
  width, height = camera.width, camera.height
  frame = np.random.default_rng(129).integers(0, 256, uv_offset + height // 2 * stride, dtype=np.uint8)
  matrix = np.linalg.inv(dmonitoringmodel_intrinsics @ np.linalg.inv(camera.intrinsics)).astype(np.float32)
  calib = np.array([0.01, -0.02, 0.03], dtype=np.float32)
  inverted = np.bitwise_xor(frame, 255)
  inputs = [(frame, calib), (inverted, calib), (inverted, -calib), (frame, -calib), (frame, calib)]

  with TemporaryDirectory(prefix="msgq_dm-parity-", dir="/dev/shm") as ipc_dir:
    monkeypatch.delenv("ZMQ", raising=False)
    monkeypatch.setenv("OPENPILOT_PREFIX", Path(ipc_dir).name.removeprefix("msgq_"))
    context = CLContext()
    server = VisionIpcServer("camerad")
    server.create_buffers_with_sizes(stream, 4, width, height, frame.size, stride, uv_offset)
    server.start_listener()
    client = VisionIpcClient("camerad", stream, True, context)
    assert client.connect(True)
    legacy, direct = ModelState(context), ModelState(None)
    predictions = []
    for frame_id, (image, rpy) in enumerate(inputs, start=17):
      server.send(stream, image, frame_id=frame_id, timestamp_sof=100, timestamp_eof=125)
      buf = client.recv(1000)
      assert buf is not None
      assert (buf.width, buf.height, buf.stride, buf.uv_offset) == (width, height, stride, uv_offset)
      assert (client.frame_id, client.timestamp_sof, client.timestamp_eof) == (frame_id, 100, 125)

      old, _ = legacy.run(buf, rpy, matrix)
      new, _ = direct.run(buf, rpy, matrix)
      assert np.isfinite(new).all()
      np.testing.assert_array_equal(new, old)
      predictions.append(new.copy())
    np.testing.assert_array_equal(predictions[0], predictions[-1])
    assert not np.array_equal(predictions[0], predictions[1])
    assert not np.array_equal(predictions[1], predictions[2])
    del buf, client, server
