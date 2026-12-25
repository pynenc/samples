"""Send one order through both versions of the shop, then kill a worker in the middle of a payment."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def show(log: Path, order: str) -> list[str]:
    """Print what ran for an order, without the keys."""
    lines = [line.removeprefix(f"{order}: ") for line in log.read_text().splitlines() if line.startswith(order)]
    for line in lines:
        print("   ", line.split(", key")[0], flush=True)
    return lines


def with_celery(log: Path) -> str:
    os.environ["SHOP_LOG"] = str(log)
    from before import app, checkout
    from celery.contrib.testing.worker import start_worker

    print("BEFORE, Celery", flush=True)
    with start_worker(app, pool="solo", perform_ping_check=False, queues=["default", "emails"]):
        receipt = checkout("order-1", ["apple", "kiwi"]).get(timeout=60)
    show(log, "order-1")
    print(f"    -> {receipt}\n", flush=True)
    return receipt


def worker(folder: Path) -> subprocess.Popen[bytes]:
    with (folder / "workers.log").open("a") as out:
        command = [sys.executable, "-m", "rustvello.worker", "after:app", "--queues", "default", "emails"]
        return subprocess.Popen(command, stdout=out, stderr=out)


def with_rustvello(folder: Path, log: Path) -> str:
    os.environ["SHOP_LOG"], os.environ["SHOP_DB"] = str(log), str(folder / "shop.db")
    from after import checkout

    print("AFTER, Rustvello", flush=True)
    current = worker(folder)
    try:
        receipt = checkout("order-1", ["apple", "kiwi"]).result(timeout=60)
        show(log, "order-1")
        print(f"    -> {receipt}\n", flush=True)

        print("The same shop, and its worker dies in the middle of a payment", flush=True)
        order = checkout("order-2", ["apple", "kiwi"])
        deadline = time.monotonic() + 60
        while "order-2: charge" not in log.read_text():
            if time.monotonic() > deadline:
                sys.exit("waited a minute for the payment\n" + (folder / "workers.log").read_text()[-2000:])
            time.sleep(0.02)
        current.kill()  # SIGKILL, the signal of `kill -9`
        current.wait()
        before_the_kill = len(show(log, "order-2"))
        print("  kill -9, and another worker starts", flush=True)
        current = worker(folder)
        second = order.result(timeout=60)
    finally:
        current.kill()
        current.wait()
    lines = [line for line in log.read_text().splitlines() if line.startswith("order-2")]
    for line in lines[before_the_kill:]:
        print("   ", line.removeprefix("order-2: ").split(", key")[0])
    print(f"    -> {second}\n")

    charges = [line for line in lines if "charge" in line]
    if len(charges) < 2 or len(set(charges)) != 1 or lines.count("order-2: receipt") != 1:
        sys.exit(f"The payment should run again with the same key, and one receipt should go out: {lines}")
    print("The payment ran again with the same key, so a payment service takes the money once.")
    return receipt


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        before = with_celery(folder / "celery.log")
        after = with_rustvello(folder, folder / "rustvello.log")
        if before != after:
            sys.exit(f"The receipts differ: {before!r} and {after!r}")
