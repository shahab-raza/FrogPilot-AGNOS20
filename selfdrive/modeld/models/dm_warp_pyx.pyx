# distutils: language = c++
"""Warp the visible luma plane of a strided NV12 driver frame."""
import cython
from libc.math cimport isfinite, rintf


cdef inline int quantize(float coordinate, int limit) noexcept nogil:
  # Clamp before converting to int. Samples outside the image replicate the edge.
  if coordinate <= 0:
    return 0
  if coordinate >= limit:
    return limit
  if not isfinite(coordinate):
    return 0
  return <int>rintf(coordinate)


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

  # Match transform.cl: 5-bit subpixel positions and 15-bit bilinear weights.
  cdef int max_sx = (width - 1) << 5, max_sy = (height - 1) << 5
  cdef Py_ssize_t dy, dx, row0, row1
  cdef float fx, fy, w, scale
  cdef int x, y, x0, x1, y0, y1, ax, ay, value
  with nogil:
    for dy in range(dst.shape[0]):
      fy = <float>dy
      for dx in range(dst.shape[1]):
        fx = <float>dx
        w = projection[2, 0] * fx + projection[2, 1] * fy + projection[2, 2]
        scale = <float>32 / w if w != 0 else 0
        x = quantize((projection[0, 0] * fx + projection[0, 1] * fy + projection[0, 2]) * scale, max_sx)
        y = quantize((projection[1, 0] * fx + projection[1, 1] * fy + projection[1, 2]) * scale, max_sy)
        x0, y0 = x >> 5, y >> 5
        x1 = min(x0 + 1, width - 1)
        y1 = min(y0 + 1, height - 1)
        ax, ay = x & 31, y & 31
        row0 = <Py_ssize_t>y0 * stride
        row1 = <Py_ssize_t>y1 * stride
        # The full 32768 weight at integer positions saturates to 32767
        # in OpenCL. Both weights round to the input byte at those positions.
        value = ((32 - ay) * ((32 - ax) * src[row0 + x0] + ax * src[row0 + x1]) +
                 ay * ((32 - ax) * src[row1 + x0] + ax * src[row1 + x1]))
        dst[dy, dx] = <unsigned char>((value + 512) >> 10)
