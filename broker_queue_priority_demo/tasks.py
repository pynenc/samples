"""Named broker queues and priority demo for Pynenc."""

from __future__ import annotations

from pathlib import Path

from pynenc import PynencBuilder

DB_PATH = Path(__file__).with_name("broker_queue_priority_demo.db")
EXECUTIONS: list[str] = []

app = (
    PynencBuilder()
    .app_id("broker_queue_priority_demo")
    .sqlite(str(DB_PATH))
    .thread_runner(min_threads=1, max_threads=1)
    .custom_config(
        queues=("default", "payments", "reports"),
        priority_rules=(
            {"task_id": "tasks.charge_card", "priority": 50.0},
            {"task_id": "tasks.build_report", "priority": -10.0},
        ),
    )
    .logging_stream("stdout")
    .logging_level("info")
    .logging_colors(False)
    .argument_print_mode("truncated", truncate_length=80)
    .build()
)


def record(label: str) -> str:
    EXECUTIONS.append(label)
    return label


@app.task
def send_email(message_id: str) -> str:
    """Default-queue work."""
    send_email.logger.info(f"Sending email message={message_id}")
    return record(f"email:{message_id}")


@app.task(queue="payments")
def charge_card(order_id: str) -> str:
    """Payment work whose priority comes from the broker rule above."""
    charge_card.logger.info(f"Charging card order={order_id}")
    return record(f"charge:{order_id}")


@app.task(queue="payments", priority=100.0)
def refund_customer(order_id: str) -> str:
    """Urgent payment work with a task-level priority override."""
    refund_customer.logger.info(f"Refunding customer order={order_id}")
    return record(f"refund:{order_id}")


@app.task(queue="reports")
def build_report(report_id: str) -> str:
    """Report work whose low priority comes from the broker rule above."""
    build_report.logger.info(f"Building report report={report_id}")
    return record(f"report:{report_id}")
