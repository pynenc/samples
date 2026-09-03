"""Run a small named-queue and priority demo."""

from __future__ import annotations

import logging
import threading
import warnings

import tasks


def reset_demo_database() -> None:
    for suffix in ("", "-journal", "-shm", "-wal"):
        tasks.DB_PATH.with_name(f"{tasks.DB_PATH.name}{suffix}").unlink(missing_ok=True)


def start_runner() -> threading.Thread:
    def run() -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            tasks.app.runner.run()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


def stop_runner(thread: threading.Thread) -> None:
    previous_level = tasks.app.logger.level
    tasks.app.logger.setLevel(logging.CRITICAL)
    try:
        tasks.app.runner.stop_runner_loop()
        thread.join(timeout=5)
        still_running = thread.is_alive()
    finally:
        tasks.app.logger.setLevel(previous_level)
    if still_running:
        raise RuntimeError("Runner did not stop")


def main() -> int:
    reset_demo_database()
    tasks.app.purge()
    tasks.EXECUTIONS.clear()

    charge_1 = tasks.charge_card("order-1")
    charge_2 = tasks.charge_card("order-2")
    refund = tasks.refund_customer("order-3")

    runner = start_runner()
    try:
        payment_results = [refund.result, charge_1.result, charge_2.result]

        email = tasks.send_email("welcome")
        report = tasks.build_report("daily")
        other_results = [email.result, report.result]
    finally:
        stop_runner(runner)

    assert payment_results == [
        "refund:order-3",
        "charge:order-1",
        "charge:order-2",
    ]
    assert tasks.EXECUTIONS[:3] == payment_results
    assert other_results == ["email:welcome", "report:daily"]
    assert tasks.app.broker.count_invocations() == 0

    print(f"Payment execution order: {' -> '.join(tasks.EXECUTIONS[:3])}")
    print(f"Other task results retrieved: {' -> '.join(other_results)}")
    print("Payments queue ran refund before normal charges.")
    print("Default and reports queues were also consumed by the same runner.")
    print("Open Pynmon to inspect completed invocation histories.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
