"""Require output from both layers of driver monitoring during a bench run."""
from cereal import messaging


def main() -> None:
  sm = messaging.SubMaster(["driverStateV2", "driverMonitoringState"])
  while True:
    sm.update(250)
    # Driver-view does not provide live controls/car/model inputs, so
    # driverMonitoringState.valid can be false even with a working pipeline.
    if sm.alive["driverStateV2"] and sm.valid["driverStateV2"] and sm.alive["driverMonitoringState"]:
      return


if __name__ == "__main__":
  main()
