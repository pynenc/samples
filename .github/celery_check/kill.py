"""Temporary, removed before the merge: kill a real Celery worker in the middle of the payment."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

name, ack, visibility, target, broker, backend, wait = sys.argv[1:]
log = Path(f"{name}.log").resolve()
os.environ.update(SHOP_LOG=str(log), CELERY_BROKER_URL=broker, CELERY_RESULT_BACKEND=backend, ACK=ack, VIS=visibility)
import before_env  # noqa: E402

WAIT = int(wait)


def worker(number: int) -> subprocess.Popen[bytes]:
    command = [sys.executable, "-m", "celery", "-A", "before_env", "worker", "-Q", "default,emails", "-c", "2"]
    with open(f"{name}.out", "a") as out:
        return subprocess.Popen(command + ["-n", f"{name}{number}@%h"], stdout=out, stderr=out, start_new_session=True)


current = worker(1)
result = before_env.checkout("order-1", ["apple", "kiwi"])
started = time.monotonic()
while not (log.exists() and "charge" in log.read_text()):
    time.sleep(0.02)
    if time.monotonic() - started > 60:
        os.killpg(current.pid, signal.SIGKILL)
        sys.exit(f"{name}: never charged\n" + Path(f"{name}.out").read_text()[-3000:])
if target == "worker":
    os.killpg(current.pid, signal.SIGKILL)
    current = worker(2)
else:
    subprocess.run(["pkill", "-9", "-P", str(current.pid)], check=False)
killed = time.monotonic()
outcome = f"not finished {WAIT} s after the kill"
while time.monotonic() - killed < WAIT:
    if result.ready():
        outcome = f"finished {time.monotonic() - killed:.1f} s after the kill"
        break
    time.sleep(0.1)
os.killpg(current.pid, signal.SIGKILL)
charges = [line for line in log.read_text().splitlines() if "charge" in line]
state = result.parent.state if result.parent else "?"
with before_env.app.connection() as connection:
    channel = connection.default_channel
    left = [channel.queue_declare(queue, passive=True).message_count for queue in ("default", "emails")]
    unacked = channel.client.hlen("unacked") if broker.startswith("redis") else "-"
print(f"{name:32} {outcome}; charges {len(charges)}, keys {len(set(charges))}; payment is {state}")
print(f"{name:32} left in queues {left}, unacked {unacked}")
