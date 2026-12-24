"""Start the web app and its two workers, plan a trip, then kill the Rust worker in the middle of the next one."""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
CITY = {
    "museum": (8, -3),
    "school": (-6, 2),
    "bakery": (3, 7),
    "station": (-2, -9),
    "library": (5, 5),
    "harbour": (-9, -4),
    "theatre": (1, -6),
    "hospital": (7, 9),
    "market": (-4, 6),
    "park": (9, 2),
    "zoo": (-7, -8),
    "stadium": (4, -8),
    "airport": (-10, 9),
    "castle": (0, 10),
}


def build_rust_worker() -> str:
    if shutil.which("cargo") is None:
        sys.exit("This sample needs Rust. Install it from https://rustup.rs and try again.")
    print("Building the Rust worker. The first time takes a few minutes.\n", flush=True)
    subprocess.run(["cargo", "build", "--release", "--locked", "--quiet"], cwd=HERE / "planner", check=True)
    return str(HERE / "planner/target/release/planner")


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_until(what: str, done: Callable[[], Any]) -> Any:
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if value := done():
            return value
        time.sleep(0.02)
    sys.exit(f"Waited 90 seconds for {what}.")


class Demo:
    """The web app and the workers, as processes. What the tasks print goes to one file."""

    def __init__(self, folder: Path) -> None:
        self.rust_worker = build_rust_worker()
        self.printed, self.errors = folder / "printed", folder / "errors"
        self.processes: list[subprocess.Popen[bytes]] = []
        self.shown = 0
        self.url = f"http://127.0.0.1:{free_port()}/trips"
        self.env = os.environ | {
            "DELIVERIES_DB": str(folder / "deliveries.db"),
            # Both languages read these. A worker counts as dead after 3 silent seconds, to keep the demo short.
            "RUSTVELLO__HEARTBEAT_INTERVAL_SECONDS": "1",
            "RUSTVELLO__RUNNER_DEAD_AFTER_SECONDS": "3",
            "RUSTVELLO__RECOVERY_CHECK_INTERVAL_SECONDS": "1",
        }

    def start(self, *command: str) -> subprocess.Popen[bytes]:
        with self.printed.open("a") as out, self.errors.open("a") as err:
            process = subprocess.Popen(command, cwd=HERE, env=self.env, stdout=out, stderr=err)
        self.processes.append(process)
        return process

    def post(self, driver: str, stops: int) -> str:
        chosen = [{"name": name, "x": x, "y": y} for name, (x, y) in list(CITY.items())[:stops]]
        body = json.dumps({"driver": driver, "stops": chosen}).encode()
        request = urllib.request.Request(self.url, body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            return json.load(response)["id"]

    def get(self, trip: str) -> dict[str, Any]:
        with urllib.request.urlopen(f"{self.url}/{trip}") as response:
            return json.load(response)

    def web_app_answers(self) -> bool:
        try:
            self.get("unknown")
        except urllib.error.HTTPError:
            return True
        except urllib.error.URLError:
            return False
        return True

    def show(self, until: str) -> list[str]:
        """Print the new lines of the tasks, up to the first one that starts with `until`."""

        def new_lines() -> list[str]:
            lines = self.printed.read_text().splitlines()[self.shown :]
            return lines if any(line.startswith(until) for line in lines) else []

        lines = wait_until(f"the line {until!r}", new_lines)
        self.shown += len(lines)
        for line in lines:
            print("   ", line, flush=True)
        return lines


def run(demo: Demo) -> None:
    port = demo.url.split(":")[2].split("/")[0]
    demo.start(sys.executable, "-m", "uvicorn", "web:web", "--port", port, "--log-level", "warning")
    demo.start(sys.executable, "-m", "rustvello.worker", "tasks:app")
    rust = demo.start(demo.rust_worker)
    wait_until("the web app", demo.web_app_answers)

    print("POST /trips, 8 stops for Ana", flush=True)
    trip = demo.post("Ana", 8)
    demo.show(until="Python: text to Ana")
    print(f"GET /trips/...: {demo.get(trip)}\n", flush=True)

    print("POST /trips, 14 stops for Ben", flush=True)
    trip = demo.post("Ben", 14)
    first = demo.show(until="Rust: plan")
    rust.kill()  # SIGKILL, the signal of `kill -9`
    rust.wait()
    print("  kill -9 for the Rust worker", flush=True)
    print(f"GET /trips/...: {demo.get(trip)}", flush=True)
    print("  another Rust worker starts", flush=True)
    demo.start(demo.rust_worker)
    second = demo.show(until="Python: text to Ben")
    answer = demo.get(trip)
    print(f"GET /trips/...: {answer}\n", flush=True)

    if [*first, *second] != ["Rust: plan a trip, 14 stops"] * 2 + ["Python: text to Ben: 14 stops, 108 blocks"]:
        sys.exit("The plan should have run twice, and the text once.")
    if sorted(answer["trip"]["stops"]) != sorted(CITY):
        sys.exit("The trip should visit every stop.")
    print("The web app kept answering. The plan ran again from the start, and Ben got one text.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as name:
        demo = Demo(Path(name))
        try:
            run(demo)
        except BaseException:
            print(demo.errors.read_text()[-3000:] if demo.errors.exists() else "", file=sys.stderr)
            raise
        finally:
            for process in demo.processes:
                process.kill()
                process.wait()
