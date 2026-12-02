# FrogPilot AGNOS 20.6 experiment

**Use this branch only in host simulation or on a physically disconnected Comma 3X bench.** Power the 3X with a bench supply and leave the vehicle harness, external Panda, and any vehicle CAN connection unplugged. Run from a separate checkout with the production driving stack stopped. Independent validation is required before considering any vehicle-connected use.

Development base is `MAKE-PRS-HERE` at `13295d0cb3ee1ba67f41b71a7a6760119b8a42d4`. The comparison was `zoompilot/develop` at `9597764bc3083546b1c5c103b20f8cc57cb60838`. FrogPilot's Qt5 UI, theme sources, Toyota integration, vehicle safety code and driver-monitoring logic remain in the tree. The 3X bench build uses the Qt UI without the hardware video recorder, which requires legacy Qualcomm libraries.

## Launch restrictions

- The default launcher requires an explicit mode. The on-device mode checks `/AGNOS`, the exact Comma 3X device-tree model `comma tizi`, and installed `/VERSION` equal to `20.6`. It checks native ARM64 and Python 3.12.3–3.12.x before it starts any application processes. An exported `AGNOS_VERSION` cannot change the required version.
- Bench launches only the offroad Qt UI by default. Driver view starts the cabin camera, FrogPilot's existing driver model and the existing driver-monitoring daemon. A supervised probe checks that cabin and inference frame IDs advance and that monitoring messages continue to arrive. It tests that pipeline without onroad engagement, alert enforcement or actuator output. The run has a time limit and uses temporary Params and MSGQ namespaces.
- Simulation runs on a non-Comma host with a dedicated MSGQ namespace. The simulation manager excludes Panda, the updater, and the native bridge that can forward CAN messages over TCP. The Python MetaDrive bridge uses the same namespace as the manager. The application-level Panda reflash action is disabled.
- The supported launch paths do not flash AGNOS or Panda, mark or switch boot slots, install staged software updates, or restart the system. Leave the installed firmware in place. The legacy updater source and manifests are present for reference and verification tests. The legacy `agnos.py --verify` command can switch boot slots when verification succeeds.

## Host simulation

Build with the repository's locked Python environment and standard Linux dependencies. The Qt build needs Qt5 development headers and libraries, `qmake`, `moc`, `rcc`, and `lrelease` from the same Qt5 installation. Set `QMAKE` to the full path of a Qt5 qmake when multiple installations coexist. Keep SCons at the locked 4.9.1 since newer releases removed the Qt automoc tool used here. ZeroMQ C++ code needs native libzmq headers and libraries separately from the Python `pyzmq` package.

Run these from the repository root on a host with no connected Panda or vehicle. Both commands must use the same `OPENPILOT_PREFIX` if you choose a custom one. Unset `ZMQ` for simulation because its TCP backend does not support MSGQ namespaces. If you set `FROGPILOT_SIM_ROOT` to a writable directory, export the same value in both shells. It defaults to the namespaced `~/.comma` directory and contains simulation Params and FrogPilot data and cache directories.

```sh
./launch_openpilot.sh --simulation
# In another shell using the same Python environment and checkout:
PYTHONPATH="$PWD" python3 tools/sim/run_bridge.py --dual_camera
```

The bundled MetaDrive setup uses its existing simulated Honda configuration. Toyota coverage here is from host tests and synthetic fixtures.

## Disconnected bench

Use an independently provisioned AGNOS 20.6 Comma 3X and an isolated build environment. Check out `experimental/agnos-20.6-bench` in a separate directory. With bench power only, confirm that `cat /VERSION` prints `20.6` and stop the production driving stack before starting the experiment. Stock AGNOS 20.6 supplies Python 3.12 and a native ZeroMQ archive in `comma-deps-zeromq`. The build can use that package's headers and archive, or the system libzmq development files. The Python bindings and generated native extensions must be built and run with the same interpreter. Keep `pycapnp` 2.1.0 per the project lock.

The SCons configuration expects an isolated Qt5 SDK. The Qt UI needs its offscreen plugin. For panel testing, also supply the Qt5 EGLFS KMS integration plugin and its DRM/GBM and GLES dependencies. Use the DRM device selected by the bench's EGLFS configuration and give the experiment exclusive access to the camera and display. Keep the installed graphics libraries and boot configuration intact.

```sh
scons -j2 --minimal selfdrive/ui/ui common/params_pyx.so
./launch_openpilot.sh --disconnected-bench --confirm-disconnected --seconds 30
# With the isolated EGLFS KMS stack and the panel available:
./launch_openpilot.sh --disconnected-bench --confirm-disconnected --display eglfs --seconds 30 --report /tmp/frogpilot-eglfs.json
```

The driver-view path reads ISP-produced NV12 buffers through VisionIPC. It warps the visible luma plane with FrogPilot's existing crop and border geometry, then runs the same driver model weights on the CPU. These targets can build without Qualcomm OpenCL or the old compositor. Build the CPU pickle on the target architecture with SCons and the matching Python and tinygrad runtime. The build needs the model source and a supported host CPU compiler.

```sh
scons -j2 --minimal common/params_pyx.so msgq_repo/msgq/ipc_pyx.so \
  msgq_repo/msgq/visionipc/visionipc_pyx.so system/camerad/camerad \
  selfdrive/modeld/models/dm_warp_pyx.so selfdrive/modeld/models/dmonitoring_model_metadata.pkl \
  selfdrive/modeld/models/dmonitoring_model_tinygrad.pkl
./launch_openpilot.sh --disconnected-bench --confirm-disconnected --driver-view --seconds 30 --report /tmp/frogpilot-cabin.json
```

The default driver-view run is headless. Add `--display eglfs` to include the Qt5 panel preview. Use controlled visible lighting for cabin tests. The guarded bench leaves Panda stopped, so it provides no application control of the Comma 3X IR emitter or fan. The CPU backend is suitable for diagnostic frame delivery. Host inference was below the nominal 20 Hz driver-monitoring cadence, and timing on a physical 3X is outstanding.

Specify a new path for each JSON report. Use `rates.driverStateV2.published_hz` and `publish_gap_ms` to compare inference cadence with 20 Hz and a 50 ms frame period. Compare these fields with `driverCameraState` and `driverMonitoringState`, and check the frame ID gaps and number of camera frames matched to model output. `observed_hz` and `camera_to_model_observed` include message delivery and probe scheduling. The remaining fields report camera and model processing latency, mean CPU use per process as a percentage of one core, and first, peak and last readings from available thermal zones. `completed_smoke` confirms that messages kept arriving. Assess cadence separately from that flag.

For physical validation, capture comparable headless and EGLFS reports under controlled lighting. Record the sensor, ambient temperature, power supply and whether each run started cold or warm. Repeat up to the 120-second limit to compare steady-state CPU use, frame cadence and temperature across runs. Check panel orientation, touch alignment, camera colors, theme rendering and any graphics errors during the EGLFS run. Use consented recordings and matching calibration to compare raw predictions, LHD/RHD selection, alerts, lockout and recovery in a separate offline replay.

## Verification

- Host launch guards passed 10 tests. The driver-view probe also passed a regression test that stops it when driver-model frame IDs stall.
- All 12 host warp and inference tests passed. The optimised direct-NV12 warp matched all 1,382,400 output pixels per padded cabin frame against the legacy OpenCL kernel in PoCL, including separate rounding and perspective cases. VisionIPC tests at both resolutions matched raw driver-model predictions exactly while changing pixels and calibration independently, then recovered the original predictions after the input buffers cycled.
- Five focused tests passed for the bench runner, probe and metrics. A separate isolated MSGQ run retained all eight model messages delivered in a burst, measured the injected 100 ms publication gap and missing frame ID, and detected the model stall while the other two streams continued.
- Host SCons built Params, MSGQ and VisionIPC using Python 3.12 and native libzmq 4.3.5. The ZeroMQ suite passed all 9 cases with one retry. Native messaging passed 426 of 427 cases. The same synchronized fake-socket test also failed on the base revision. The 14-case fake-socket subset passed on a focused rerun.
- Both camera exposure tests passed, including the padded-row regression.
- The focused host regression run at `f0f4fa6` passed 50 tests and 190 subtests. It covered driver monitoring, the Toyota interface, launch guards, latency and thermal report calculations, and the native luma and VisionIPC tests. Driver monitoring passed all 10 policy tests with fresh Params per case. A separate fixture verified right-side driver data selection with saved RHD.
- The Toyota host interface suite passed 16 tests and 190 subtests. A synthetic Camry TSS2 fixture matched its firmware table and exercised Hybrid flags and the Toyota safety model.
- The unchanged vendored opendbc safety unit suite passed 4,133 tests and 9,275 subtests, with 2,112 skips. Hardware-in-the-loop and vehicle verification remain outstanding. The experimental branch retains driver monitoring, excessive-actuation checks, and the base vehicle safety and override paths. [comma.ai safety requirements](https://github.com/commaai/openpilot/blob/3154dcfcd1b0cd6ccd04e1de9f692cce13e4ba92/docs/SAFETY.md)
- The pinned Cppcheck 2.18.3 MISRA scan passed on the vendored safety source. The regenerated coverage table matched the checked-in table, and both sampled MISRA mutation tests passed.
- The complete x86-64 SCons build passed at `f0f4fa6`, including the Qt5 UI and Panda firmware compilation. The incremental `scons -j4 --minimal` build also passed with the optimised driver model. The Qt UI ran in a 10-second offscreen smoke test. The host lacks a DRM device for EGLFS testing. Camera and Qt bench code compiled with the bench preprocessor flags on the host. The camera and ION objects had no undefined OpenCL symbols. No firmware was flashed.
- The stock MetaDrive integration test reached simulated ignition and CAN, then failed because the bundled FrogPilot driving pickle requires `/dev/kgsl-3d0`. The same integration test passed with temporary CPU artifacts built from SHA-256-verified openpilot v0.10.3 ONNX inputs. It met the 100-active-step check and finished without a reported lane or vehicle failure. The result was 1 pass and 1 skip. That test used a local model catalog and a temporary host BLASFEO copy with its executable-stack marker cleared. [Vision ONNX source](https://github.com/commaai/openpilot/blob/dfd7a8c8d74b822a15738a2afedc8159990cd042/selfdrive/modeld/models/driving_vision.onnx) · [Policy ONNX source](https://github.com/commaai/openpilot/blob/dfd7a8c8d74b822a15738a2afedc8159990cd042/selfdrive/modeld/models/driving_policy.onnx)

### Driver-monitoring throughput

The earlier host runs at `f0f4fa6` measured 4.39–6.32 Hz. This matched comparison interleaved baseline and optimised runs in the same two-vCPU host process with the same CPU model artifact, frames and calibration. Each test used 50 warp timings and 16 full inference cycles per revision and resolution. Raw outputs matched exactly across the three frame and calibration inputs used for the comparison.

| Cabin input | Median warp, before → after | Median pipeline, before → after | Pipeline p95 after | Inference rate, before → after | CPU after |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1928×1208 | 15.516 → 0.119 ms | 138.558 → 121.171 ms | 161.498 ms | 7.06 → 8.05 Hz | 99.7% of one core |
| 1344×760 | 14.950 → 3.331 ms | 140.270 → 124.967 ms | 131.669 ms | 7.02 → 7.97 Hz | 99.6% of one core |

CPU inference dominates both resolutions and exceeds the 50 ms period for 20 Hz. Exploratory host runs with ONNX Runtime and the Tinygrad Clang backend changed raw model outputs. The published optimisation uses the original model and CPU runtime. Device timing, CPU use and temperature remain unmeasured.

### Native Qualcomm runtime and driving-model compatibility

ZoomPilot uses Tinygrad's Qualcomm backend to submit work to `/dev/kgsl-3d0`. Its standalone compiler binds `libllvm-qcom.so` directly through the `cl_compiler_*` API. Its model loader uses out-of-band compiled artifacts and native camera preprocessing. The reference driver model uses a different graph and a luma warp with constant border fill. FrogPilot's driver model uses its existing weights, calibration and edge replication. [ZoomPilot model loader](https://github.com/zoompilot/zoompilot/blob/9597764bc3083546b1c5c103b20f8cc57cb60838/openpilot/selfdrive/modeld/helpers.py) · [ZoomPilot Qualcomm compiler](https://github.com/sunnypilot/tinygrad/blob/f8a103318fbeb3c1b42e843bc03247485c50cdc7/tinygrad/runtime/support/compiler_qcom.py)

Under AArch64 QEMU, the AGNOS 20.6 standalone compiler regenerated all 87 embedded Cheddar kernel binaries byte for byte, including image kernels. The test extracted sources and binaries without loading the pickle. The Cheddar artifact SHA-256 was `af00d4fd37209038031718f2e787c00ba50fc78ba1be733ce8f37ddec173a10d`. The compiler library SHA-256 was `fb7e6390cc25700d6935b2eef3acad85a43f247206bdf84cb4d37bd48a60b093`. This establishes compiler binary compatibility for that artifact. The test covered compilation only.

| Model | Compatibility on AGNOS 20.6 |
| --- | --- |
| Bundled Cheddar Tinygrad | The existing pickle contains compiled QCOM programs and uses FrogPilot's two image inputs and recurrent buffers. A native replay needs a backport that keeps the vendored Tinygrad serialization and removes its eager dependency on `CLDevice`. The complete driving pipeline also needs a native road and wide NV12 warp and buffers with verified plane layout, history and synchronization. ZoomPilot's artifact format and image and recurrent inputs require a separate adapter. |
| Downloadable split and legacy Tinygrad models | Verify the serialized backend and input and output schema for each artifact. Matching trusted ONNX sources are needed to build equivalent CPU artifacts for host simulation. The temporary upstream simulation artifacts establish simulation wiring for their own weights. |
| Legacy `.thneed` models | Execution depends on the legacy Qualcomm OpenCL stack. Compatibility requires the original model source and a validated rebuild, or a separately validated runtime for these artifacts. |

The next native runtime test requires a disconnected 3X. Feed deterministic preprocessed tensors to the preserved Cheddar runner, then compare raw outputs and recurrent state over successive frames with the same artifact on a known-good FrogPilot runtime. Follow that with paired road and wide NV12 replay to validate preprocessing, temporal history and GPU buffer ownership before drawing conclusions about model compatibility. The bench launcher currently starts only the isolated UI and optional cabin pipeline.

## Outstanding work

| Area | Status and validation needed |
| --- | --- |
| Native graphics and UI | Validate the native ARM64 Qt5 SDK and EGLFS KMS plugin against the installed DRM/GBM stack. Check panel orientation, touch alignment, GPU context creation, camera colors, refresh, and theme rendering. |
| Cameras and driver monitoring | Measure capture and inference cadence and inspect ISP buffer layout, frame IDs and timestamps on both supported sensors. Compare consented LHD/RHD replay with matching weights and calibration, including pose, probabilities, alerts, lockout, recovery, stalls and restarts. A native driver-model port needs GPU output equivalence with the same weights and crop geometry, then device timing and thermal tests. |
| Firmware and power | The internal Panda protocol differs between FrogPilot and the reference. Verify protocol, boot slots, and firmware provenance separately before considering any firmware change. The branch discovers the INA231 by its sysfs name. Validate voltage, current, fan, and thermal behavior on a disconnected device. |
| Networking | AGNOS 20.6 still supplies NetworkManager, but no longer runs the legacy ModemManager service used for some FrogPilot data. UI networking, modem/eSIM, peripherals, and sustained resource usage need bench verification. |
| Toyota Camry Hybrid and RHD | The vendored Camry TSS2 firmware fingerprints and Toyota safety flags remain available. Host fixtures exercise Camry Hybrid detection and RHD face selection. A reviewed vehicle log and cabin camera capture would be needed to verify behavior for the target configuration. |

The ZoomPilot and upstream openpilot AGNOS 20.6 manifests match byte for byte. The SHA-256 of that reference manifest is `1fedf676bdbbb58d515b55ba4b1f9e1779b4a593636419187eb7bcfc8c851839`. [ZoomPilot manifest](https://github.com/zoompilot/zoompilot/blob/9597764bc3083546b1c5c103b20f8cc57cb60838/openpilot/common/hardware/comma/agnos.json) · [Upstream manifest](https://github.com/commaai/openpilot/blob/4772a40c909d2d14b9d5f147f20d4936d093f60b/openpilot/common/hardware/comma/agnos.json) · [AGNOS graphics changes](https://github.com/commaai/agnos-builder/commit/e3fce9eb257cc31e7da30a5628abe2a568386f29)
