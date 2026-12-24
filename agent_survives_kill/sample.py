"""Kill the agent's worker, let the agent wait with no worker at all, and look at the bill."""

import os
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path


def main(folder: Path) -> None:
    from agent import app, plan_trip
    from rustvello import InvocationStatus

    ran = folder / "ran.log"
    shown = 0

    def lines() -> list[str]:
        return ran.read_text().splitlines() if ran.exists() else []

    def show_until(done, what: str) -> None:
        """Print each thing that ran, until ``done()``."""
        nonlocal shown
        deadline = time.monotonic() + 60
        while True:
            finished = done()
            for line in lines()[shown:]:
                print("   ", line.split("|")[0], flush=True)
                shown += 1
            if finished:
                return
            if time.monotonic() > deadline:
                sys.exit(f"waited a minute for: {what}\n{(folder / 'workers.log').read_text()[-2000:]}")
            time.sleep(0.05)

    def worker(number: int) -> subprocess.Popen[bytes]:
        print(f"worker {number} starts", flush=True)
        with (folder / "workers.log").open("a") as log:
            return subprocess.Popen([sys.executable, "-m", "rustvello.worker", "agent:app"], stdout=log, stderr=log)

    def kill(process: subprocess.Popen[bytes]) -> None:
        process.kill()  # SIGKILL, the signal of `kill -9`
        process.wait()

    trip = plan_trip("A weekend in Lisbon, please")
    current = worker(1)
    try:
        show_until(lambda: any(line.startswith("compare_prices") for line in lines()), "compare_prices")
        kill(current)
        print("worker 1 was killed in the middle of compare_prices\n")

        current = worker(2)
        show_until(lambda: any(line.startswith("asked") for line in lines()), "the question")
        # A workflow that waits is stored with the status RETRY.
        show_until(lambda: trip.status == InvocationStatus.retry(), "the wait")
        kill(current)
        print("worker 2 was killed too. No worker runs now: the agent waits in the database\n")

        yes = not sys.stdin.isatty() or input("Book it? [Y/n] ").strip().lower() in ("", "y", "yes")
        app.send_signal(trip, "approval", {"ok": yes})
        print(f"you said {'yes' if yes else 'no'}")
        current = worker(3)
        show_until(lambda: trip.status.is_terminal(), "the end")
        print(f"\nThe agent: {trip.result(timeout=10)}\n")
    finally:
        kill(current)

    runs, keys = Counter(), {}
    for line in lines():
        what, key = line.split("|")
        runs[what] += 1
        keys.setdefault(what, set()).add(key)
    print("What ran, and how often:")
    for what, times in runs.items():
        print(f"    {times} x {what}" + (" (with the same key)" if times > 1 and len(keys[what]) == 1 else ""))
    again = {what for what, times in runs.items() if times > 1}
    if again != {"compare_prices"} or len(keys["compare_prices"]) != 1:
        sys.exit("Only compare_prices should have run twice, with the same key.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        os.environ["TRIP_FOLDER"] = folder
        os.environ["PYDANTIC_AI_NO_BANNER"] = "1"
        main(Path(folder))
