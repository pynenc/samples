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
    receipt
    -> receipt for order-2: 8 EUR

Only the payment ran twice, with the same key, so a payment service takes the money once.
```

The prices are asked at the same time, so their lines can come in another order.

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
| `group`, `chord`, `chain` | `app.group`, `app.chord`, `app.chain` |
| `self.request.id` as the key of a payment | `app.current_invocation().invocation_id` |

`checkout` has the same shape in both. In Rustvello a call submits the task, so the prices start
at once. `charge` runs when the last price is there and gets all of them in `results`.
`send_receipt` gets the amount in `result`. No worker waits in between.

When a worker dies in the middle of the payment, the payment runs again. No system can avoid that
for work outside its own database: send the key to your payment service, so that it can tell that
it is the same payment.

## What you can add after the move

- A limit on how many run at the same time, over all workers:
  `@app.task(concurrency="task", running_concurrency=3, on_concurrency_limit="wait")`. With
  `concurrency="keys"` it counts per customer, or per any other argument.
- [Workflows](https://github.com/pynenc/rustvello/blob/main/docs/workflows.md), for work where the
  next step depends on an answer, or waits days for a person.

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

It has no `eta` or `countdown`, no `rate_limit` (it limits how many run at the same time, not how
many start per minute) and no Django support. The
[migration guide](https://github.com/pynenc/rustvello/blob/main/docs/migrating-from-celery.md)
goes through Celery feature by feature.

A lost worker is noticed after 5 minutes by default. The sample sets 3 seconds, to be short.
