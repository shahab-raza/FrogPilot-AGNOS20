# FrogPilot AGNOS 20.6 experiment

**Use this branch only in host simulation or on a physically disconnected Comma 3X bench.** Power the 3X with a bench supply and leave the vehicle harness, external Panda, and any vehicle CAN connection unplugged. Run from a separate checkout with the production driving stack stopped. Independent validation is required before considering any vehicle-connected use.

Development base is `MAKE-PRS-HERE` at `13295d0cb3ee1ba67f41b71a7a6760119b8a42d4`. The comparison was `zoompilot/develop` at `9597764bc3083546b1c5c103b20f8cc57cb60838`. FrogPilot's Qt5 UI, theme sources, Toyota integration, vehicle safety code and driver-monitoring logic remain in the tree. The 3X bench build uses the Qt UI without the hardware video recorder, which requires legacy Qualcomm libraries.

## Launch restrictions

- The default launcher requires an explicit mode. The on-device mode checks `/AGNOS`, the exact Comma 3X device-tree model `comma tizi`, and installed `/VERSION` equal to `20.6`. It checks native ARM64 and Python 3.12.3–3.12.x before it starts any application processes. An exported `AGNOS_VERSION` cannot change the required version.
- Bench launches only the offroad Qt UI by default. Optional driver view starts camerad, the stock FrogPilot driver model and the stock driver-monitoring daemon. The smoke check requires valid driver-model output and a driver-monitoring message. It does not exercise onroad engagement, alert enforcement or actuator output. The run has a time limit and uses temporary Params and MSGQ namespaces.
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

Use an independently provisioned AGNOS 20.6 Comma 3X and an isolated build environment. Stock AGNOS 20.6 supplies Python 3.12 and a native ZeroMQ archive in `comma-deps-zeromq`. The build can use that package's headers and archive, or the system libzmq development files. The Python bindings and generated native extensions must be built and run with the same interpreter. Keep `pycapnp` 2.1.0 per the project lock.

For a UI-only build, supply the normal native build prerequisites, a matching Qt5 SDK including its private QtGui headers, the offscreen Qt5 plugin, and an OpenCL loader for linking. A generic OpenCL loader is sufficient for link resolution only. Use a separate checkout and dependency environment. Keep the OS graphics libraries and boot configuration intact.

```sh
scons -j2 --minimal selfdrive/ui/ui common/params_pyx.so
./launch_openpilot.sh --disconnected-bench --confirm-disconnected --seconds 30
```

The default `offscreen` platform exercises Qt startup without a compositor. It does not display the UI on the panel. After independently checking a separate Qt5 Wayland and compatible camera/OpenCL setup, use `--display wayland` to test the panel and `--driver-view` to test cabin input. Driver view also needs the camerad binary, VisionIPC and monitoring extensions, and the matching compiled driver-model artifacts. Use the physical disconnect throughout. A successful driver-view smoke establishes message delivery only.

## Verification

- Host launch guards passed 10 tests, including the exact model/version check, missing confirmation, and rejection of the unnamespaced ZeroMQ simulation backend.
- Host SCons built Params, MSGQ and VisionIPC using Python 3.12 and native libzmq 4.3.5. The ZeroMQ suite passed all 9 cases with one retry. Native messaging passed 426 of 427 cases. The same synchronized fake-socket test also failed on the base revision. The 14-case fake-socket subset passed on a focused rerun.
- Driver monitoring passed all 10 host tests with fresh Params per test. A separate fixture verified right-side driver data selection with saved RHD.
- Toyota host verification on the base ran 16 interface tests and 190 subtests, plus 657 safety tests, 251 skips and 15 safety subtests. A synthetic Camry TSS2 fixture matched its firmware table and exercised Hybrid flags and the Toyota safety model.
- No physical Comma 3X or vehicle was attached. A host simulation launch reached the native driving-model import, which needs the generated model extensions from a full build. A complete MetaDrive session remains unverified.

## Outstanding work

| Area | Status and validation needed |
| --- | --- |
| Native graphics and UI | Stock AGNOS 20.6 removed the legacy Qt/Weston stack and replaced portions of the Qualcomm Wayland stack. Validate the isolated Qt5 SDK, an ARM64 link, offscreen initialization, and panel rendering with a supported display stack. Verify theme activation with the FrogPilot process in simulation. |
| Cameras and driver monitoring | FrogPilot still relies on Qualcomm OpenCL ION-buffer import and the OpenCL-to-tinygrad handoff. Stock AGNOS 20.6 removed that provider. ZoomPilot uses a different direct-NV12 pipeline. A future camera port needs cabin frame and model-output parity, LHD/RHD checks, and latency and fault tests with independent review. |
| Firmware and power | The internal Panda protocol differs between FrogPilot and the reference. Verify protocol, boot slots, and firmware provenance separately before considering any firmware change. The branch discovers the INA231 by its sysfs name. Validate voltage, current, fan, and thermal behavior on a disconnected device. |
| Networking | AGNOS 20.6 still supplies NetworkManager, but no longer runs the legacy ModemManager service used for some FrogPilot data. UI networking, modem/eSIM, peripherals, and sustained resource usage need bench verification. |
| Toyota Camry Hybrid and RHD | The vendored Camry TSS2 firmware fingerprints and Toyota safety flags remain available. Host fixtures exercise Camry Hybrid detection and RHD face selection. A reviewed vehicle log and cabin camera capture would be needed to verify behavior for the target configuration. |

The ZoomPilot and upstream openpilot AGNOS 20.6 manifests match byte for byte. The SHA-256 of that reference manifest is `1fedf676bdbbb58d515b55ba4b1f9e1779b4a593636419187eb7bcfc8c851839`. [ZoomPilot manifest](https://github.com/zoompilot/zoompilot/blob/9597764bc3083546b1c5c103b20f8cc57cb60838/openpilot/common/hardware/comma/agnos.json) · [Upstream manifest](https://github.com/commaai/openpilot/blob/4772a40c909d2d14b9d5f147f20d4936d093f60b/openpilot/common/hardware/comma/agnos.json) · [AGNOS graphics changes](https://github.com/commaai/agnos-builder/commit/e3fce9eb257cc31e7da30a5628abe2a568386f29)
