# Broker Queue Priority Demo

This sample demonstrates named broker queues and priority with one small app and
one command.

The sample uses SQLite, so no external service is required.
It pins the published `pynenc[monitor]==0.4.0` package from PyPI.

## Tasks

```text
default  -> send_email
payments -> charge_card, refund_customer
reports  -> build_report
```

[tasks.py](./tasks.py) contains the app builder and the task definitions:

```python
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
```

`refund_customer` uses a task-level priority override:

```python
@app.task(queue="payments", priority=100.0)
def refund_customer(order_id: str) -> str:
    refund_customer.logger.info(f"Refunding customer order={order_id}")
    return record(f"refund:{order_id}")
```

Pynenc priorities are public float values from `-100.0` to `100.0`. Higher
values run first within the same queue.

## What The Timeline Shows

![Pynmon timeline showing queued payment invocations ordered by queue priority](./named-queues-priority-timeline.png)

The payment invocations in this sample are all registered before the runner
starts. The timeline therefore makes the important guarantee visible:
`refund_customer` is selected before the normal-priority `charge_card`
invocations, even though the refund was registered last. The `payments`,
`default`, and `reports` queues remain separate routing scopes; Pynenc does not
promise one global ordering between different queues.

## Run It

```bash
uv sync
uv run python sample.py
```

The script starts a local `ThreadRunner`, runs the payment tasks, verifies that
`refund_customer` runs before `charge_card`, runs one default task and one
report task, then stops the runner.

The output includes Pynenc routing/status logs plus the task logs:

```text
... NEW task:tasks.refund_customer ...
... invocation:... status:running
... Refunding customer order=order-3
... invocation:... status:success
Payment execution order: refund:order-3 -> charge:order-1 -> charge:order-2
Other task results retrieved: email:welcome -> report:daily
Payments queue ran refund before normal charges.
Default and reports queues were also consumed by the same runner.
Open Pynmon to inspect completed invocation histories.
```

You may also see Pynenc's built-in recovery tasks in the logs or timeline. They
are registered by the runner as part of normal maintenance and do not change the
queue-priority guarantee being demonstrated here.

## Inspect With Pynmon

After running the sample:

```bash
uv run pynenc monitor
```

Open <http://127.0.0.1:8000>. The invocations timeline should show real
execution histories, including `PENDING`, `RUNNING`, and `SUCCESS` states.
You may also see Pynenc's built-in recovery tasks; the local runner executes
one normal service tick while it is running the sample work.
The runner page will not show an active runner after `sample.py` exits. That is
expected because the sample starts a local runner thread and stops it before
returning. The broker page should show an empty queue because all sample work
was consumed.

To experiment with a dedicated worker manually:

```bash
PYNENC__CONFIGRUNNER__QUEUES=payments uv run pynenc --app tasks.app runner start
```
