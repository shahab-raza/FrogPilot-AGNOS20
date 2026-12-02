# distutils: language = c++
"""Warp the visible luma plane of a strided NV12 driver frame."""
import cython
from libc.math cimport isfinite, rintf
from libc.string cimport memcpy
from libcpp.vector cimport vector


cdef inline int quantize(float coordinate, int limit) noexcept nogil:
  # Clamp before converting to int. Samples outside the image replicate the edge.
  if coordinate <= 0:
    return 0
  if coordinate >= limit:
    return limit
  if not isfinite(coordinate):
    return 0
  return <int>rintf(coordinate)


cdef inline unsigned char interpolate(const unsigned char* src, Py_ssize_t row0, Py_ssize_t row1,
                                      int x, int max_col, int ay) noexcept nogil:
  cdef int x0 = x >> 5
  cdef int x1 = min(x0 + 1, max_col)
  cdef int ax = x & 31
  # The full 32768 weight at integer positions saturates to 32767
  # in OpenCL. Both weights round to the input byte at those positions.
  cdef int value = ((32 - ay) * ((32 - ax) * src[row0 + x0] + ax * src[row0 + x1]) +
                    ay * ((32 - ax) * src[row1 + x0] + ax * src[row1 + x1]))
  return <unsigned char>((value + 512) >> 10)


@cython.boundscheck(False)
@cython.wraparound(False)
def warp_luma(const unsigned char[::1] src, int width, int height, int stride, Py_ssize_t uv_offset,
              const float[:, ::1] projection, unsigned char[:, ::1] dst):
  # Check the visible extent of both planes. The UV offset can include padded rows.
  if not (0 < width <= 32768 and 0 < height <= 32768) or width % 2 or height % 2 or stride < width or stride % 2:
    raise ValueError("Invalid NV12 frame dimensions or stride")
  if uv_offset < <Py_ssize_t>(height - 1) * stride + width or uv_offset > src.shape[0]:
    raise ValueError("NV12 luma plane overlaps or exceeds the buffer")
  if <Py_ssize_t>(height // 2 - 1) * stride + width > src.shape[0] - uv_offset:
    raise ValueError("Truncated NV12 chroma plane")
  if projection.shape[0] != 3 or projection.shape[1] != 3:
    raise ValueError("Expected a 3 by 3 perspective transform")

  cdef int i, j
  for i in range(3):
    for j in range(3):
      if not isfinite(projection[i, j]):
        raise ValueError("Non-finite perspective transform")

  cdef Py_ssize_t out_height = dst.shape[0], out_width = dst.shape[1]
  if out_height == 0 or out_width == 0:
    return

  # The cabin intrinsics give either an integer crop or a separable
  # resample. Both shortcuts use the same coordinates as the OpenCL warp.
  cdef bint separable = (projection[0, 1] == 0 and projection[1, 0] == 0 and
                          projection[2, 0] == 0 and projection[2, 1] == 0)
  cdef float tx = projection[0, 2], ty = projection[1, 2]
  cdef Py_ssize_t dy, dx, row0, row1
  cdef int crop_x, crop_y
  if (separable and projection[0, 0] == 1 and projection[1, 1] == 1 and projection[2, 2] == 1 and
      0 <= tx <= width - out_width and 0 <= ty <= height - out_height and
      tx == <int>tx and ty == <int>ty):
    crop_x, crop_y = <int>tx, <int>ty
    with nogil:
      for dy in range(out_height):
        memcpy(&dst[dy, 0], &src[(crop_y + dy) * stride + crop_x], out_width)
    return

  # Match transform.cl's 5-bit subpixel positions and 15-bit bilinear weights.
  cdef int max_sx = (width - 1) << 5, max_sy = (height - 1) << 5
  cdef const unsigned char* luma = &src[0]
  cdef float fx, fy, w, scale
  cdef int x, y, y0, y1, ay
  cdef vector[int] columns
  if separable:
    columns.resize(out_width)
    w = projection[2, 2]
    scale = <float>32 / w if w != 0 else 0
    with nogil:
      for dx in range(out_width):
        columns[dx] = quantize((projection[0, 0] * <float>dx + tx) * scale, max_sx)
      for dy in range(out_height):
        y = quantize((projection[1, 1] * <float>dy + ty) * scale, max_sy)
        y0 = y >> 5
        y1 = min(y0 + 1, height - 1)
        ay = y & 31
        row0, row1 = <Py_ssize_t>y0 * stride, <Py_ssize_t>y1 * stride
        for dx in range(out_width):
          dst[dy, dx] = interpolate(luma, row0, row1, columns[dx], width - 1, ay)
    return

  with nogil:
    for dy in range(out_height):
      fy = <float>dy
      for dx in range(out_width):
        fx = <float>dx
        w = projection[2, 0] * fx + projection[2, 1] * fy + projection[2, 2]
        scale = <float>32 / w if w != 0 else 0
        x = quantize((projection[0, 0] * fx + projection[0, 1] * fy + tx) * scale, max_sx)
        y = quantize((projection[1, 0] * fx + projection[1, 1] * fy + ty) * scale, max_sy)
        y0 = y >> 5
        y1 = min(y0 + 1, height - 1)
        ay = y & 31
        row0, row1 = <Py_ssize_t>y0 * stride, <Py_ssize_t>y1 * stride
        dst[dy, dx] = interpolate(luma, row0, row1, x, width - 1, ay)
