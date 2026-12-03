"""Compare native base/candidate builds using the optional I2C core placement check."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from flapsim.process import stop_group


def expected_result(variant, checked, returncode, serial):
    """Require the intended mismatch, rather than accepting any failed base run.

    The core numbers assume the firmware's layout: bus1Move and Wire on core 1, and bus2Move and
    Wire1's begin() (WIRE1_CORE after Split-Flap-Display#90) on core 0. Update them with it.
    """
    if checked and variant == "base":
        return returncode != 0 and (
            "I2C core mismatch: bus=1 init=1 movement=0 task=bus2Move" in serial
        )
    if returncode != 0 or "I2C core mismatch" in serial:
        return False
    return not checked or all(
        f"I2C core match: bus={bus} init={core} movement={core} task=bus{bus + 1}Move" in serial
        for bus, core in ((0, 1), (1, 0))
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-build", required=True, type=Path)
    parser.add_argument("--candidate-build", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--scenario", default="release-smoke-16")
    # The scenario's own limit is 300 s of guest time; the rest is boot and runner overhead.
    parser.add_argument("--timeout", type=float, default=660, help="wall seconds per run")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=False)
    builds = {"base": args.base_build.resolve(), "candidate": args.candidate_build.resolve()}
    results = []
    for variant, checked in (("base", False), ("base", True), ("candidate", True)):
        name = f"{variant}-{'checked' if checked else 'control'}"
        build = builds[variant]
        info = json.loads((build / "build-info.json").read_text())
        directory = args.out / name
        command = [
            "flapsim",
            "run",
            "--mode",
            "native",
            "--native-build",
            str(build),
            "--hardware",
            "esp32-16-dual",
            "--scenario",
            args.scenario,
            "--seed",
            "7",
            "--var",
            f"FIRMWARE_VERSION={info['firmware']['version']}",
            "--out",
            str(directory),
        ]
        environment = os.environ.copy()
        environment.pop("FLAPSIM_CHECK_I2C_CORE", None)
        if checked:
            environment["FLAPSIM_CHECK_I2C_CORE"] = "1"
        with (args.out / f"{name}.log").open("w") as log:
            process = subprocess.Popen(
                command,
                env=environment,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                code = process.wait(timeout=args.timeout)
            except subprocess.TimeoutExpired:
                # flapsim run stops the firmware it spawned on SIGTERM; the firmware sits in its
                # own session, so only fall back to killing flapsim's group if that stalls.
                process.terminate()
                try:
                    process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    stop_group(process)
                code = 124
        serial_path = directory / "serial.log"
        serial = serial_path.read_text(errors="replace") if serial_path.exists() else ""
        # A timeout is an infrastructure/scenario failure even if a mismatch was logged.
        passed = code != 124 and expected_result(variant, checked, code, serial)
        results.append(
            {
                "name": name,
                "command": command,
                "firmware": info["firmware"],
                "exit": code,
                "expected_result": passed,
                "core_diagnostics": [line for line in serial.splitlines() if "I2C core" in line],
            }
        )
        print(f"{'PASS' if passed else 'FAIL'} {name} (runner exit {code})", flush=True)
    (args.out / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
    return int(any(not result["expected_result"] for result in results))


if __name__ == "__main__":
    sys.exit(main())
