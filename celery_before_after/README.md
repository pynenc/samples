# A Celery app, before and after

One small shop, written twice: with [Celery](https://docs.celeryq.dev/) in
[before.py](before.py) and with [Rustvello](https://pynenc.org/rustvello/) in
[after.py](after.py). An order asks a supplier for prices, charges the card and mails a
receipt.

The shop's own code is in [shop.py](shop.py). Both versions use it, and it does not change.

The sample sends the same order through both, and compares the receipts. Then it kills
the Rustvello worker in the middle of a payment.

![Terminal: one order goes through the Celery shop and the Rustvello shop, then the Rustvello worker is killed in a payment](../docs/clips/celery_before_after.gif)

## How to run

```bash
cd celery_before_after
uv sync
uv run python sample.py
```

It takes about 15 seconds and needs no server: here Celery keeps its queue in memory, and
Rustvello uses one SQLite file.

## What you see

```text
BEFORE, Celery
    price of apple
    price of kiwi, no answer
    price of kiwi
    charge 8 EUR
    receipt
    -> receipt for order-1: 8 EUR

AFTER, Rustvello
    price of apple
    price of kiwi, no answer
    price of kiwi
    charge 8 EUR
    receipt
    -> receipt for order-1: 8 EUR

The same shop, and its worker dies in the middle of a payment
    price of apple
    price of kiwi, no answer
    price of kiwi
    charge 8 EUR
  kill -9, and another worker starts
    charge 8 EUR
    price of apple
    price of kiwi
    charge 8 EUR
    receipt
    -> receipt for order-2: 8 EUR

The payment ran again with the same key, so a payment service takes the money once.
```

Work that runs at the same time can print its lines in another order.

## What you run in production

| | Celery | Rustvello |
| --- | --- | --- |
| Servers | a broker (RabbitMQ or Redis) and a result backend | a database: PostgreSQL, or one SQLite file on one machine |
| Processes | workers, and one `beat` for the timetable | workers |
| Settings for a worker that dies | `task_acks_late`, `task_reject_on_worker_lost` | none, it is the default |

## What changes in the code

| Celery | Rustvello |
| --- | --- |
| `fetch_price.delay("order-1", "kiwi").get()` | `fetch_price("order-1", "kiwi").result()` |
| `autoretry_for=...`, `retry_backoff=True` | `retry_for=...`, `retry_delay=1.0`, `retry_backoff=2.0` |
| `task_routes` in the settings | `queue="emails"` on the task |
| `time_limit=30` | `timeout=30`, `timeout_grace=0` |
| `beat_schedule` with `crontab(...)` | `app.trigger(...).on_cron(...)`; the first field is seconds |
| `rate_limit="10/m"`, for each worker | `rate_limit="10/m"`, for all workers together |
| `group`, `chord`, `chain` | plain code: submit, wait, submit the next |

`checkout` is an ordinary task. A call submits a task, so all prices are asked at the same time.
`app.wait_results` waits for them, then the payment runs, then the receipt. In Celery a task
should not wait for another task, because the waiting tasks can take every place of the worker.
In Rustvello waiting tasks do not block a worker: it lends each of them an extra place for the
work they wait for.

When a worker dies in the middle of a payment, both `charge` and the `checkout` that waited for it
run again. `checkout` starts from the top, so it asks for the prices again and sends the payment
again. That is why the key of the payment is the order number: it is the same each time, and the
payment service takes the money once. In Celery, `charge` can run twice too and needs the same key.

## What you can add after the move

- A limit on how many run at the same time, over all workers:
  `@app.task(concurrency="task", running_concurrency=3, on_concurrency_limit="wait")`. With
  `concurrency="keys"` it counts per customer, or per any other argument.
- A limit per customer on how many start per minute: `rate_limit="10/m"`, `rate_limit_by="keys"`,
  `key_arguments=["customer"]`.
- A [workflow](https://github.com/pynenc/rustvello/blob/main/docs/workflows.md) with saved steps, if
  finished work must not run again after a crash, or if an order waits days for a person.

## And if a Celery worker is killed?

The sample does not try that, because Celery's queue in memory dies with its process. We
sent the same order through Celery 5.7 on real brokers, and killed the worker in the middle
of the payment:

| Broker | Settings | After `kill -9`, with a new worker |
| --- | --- | --- |
| RabbitMQ or Redis | Celery's defaults | the payment is lost, and the order does not finish |
| RabbitMQ | the two of `before.py` | the order finishes a few seconds later |
| Redis | the two of `before.py` | the payment waits for Celery's [visibility timeout](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html#visibility-timeout), one hour by default |

So Celery can do this too, with the right broker and settings. In Rustvello it is the default.

## How to move your own app

1. Move the work into functions that know neither system, like `shop.py`.
2. Write the new app beside the old one. Both can be in one project.
3. Send new work to the new app, and let the Celery workers finish their queue.
4. Stop the Celery workers, `beat` and the broker.

## What Rustvello does not have

It has no `eta` or `countdown`, no signals such as `task_failure`, and no Django support. The
[migration guide](https://github.com/pynenc/rustvello/blob/main/docs/migrating-from-celery.md)
goes through Celery feature by feature.

A lost worker is noticed after 5 minutes by default. The sample sets 3 seconds, to be short.
