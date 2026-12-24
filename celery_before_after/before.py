"""BEFORE: the shop on Celery.

In production it needs a broker, a result backend, workers and one beat process:

    celery -A before worker -Q default,emails
    celery -A before beat
"""

import os

import shop
from celery import Celery, chain, chord, group
from celery.schedules import crontab

app = Celery(
    "before",
    # In memory, so that the sample needs no server. In production: RabbitMQ or Redis.
    broker=os.environ.get("CELERY_BROKER_URL", "memory://"),
    backend=os.environ.get("CELERY_RESULT_BACKEND", "cache+memory://"),
)
app.conf.update(
    task_acks_late=True,  # without these two, a task is lost when its worker is killed
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_default_queue="default",
    task_routes={"before.send_receipt": {"queue": "emails"}},
    beat_schedule={
        "nightly-report": {"task": "before.nightly_report", "schedule": crontab(minute=0, hour=7)},
    },
)


@app.task(autoretry_for=(ConnectionError,), max_retries=3, retry_backoff=True)
def fetch_price(order: str, sku: str) -> int:
    return shop.ask_supplier(order, sku)


@app.task(bind=True)
def charge(self, prices: list[int], order: str) -> int:
    return shop.charge_card(order, sum(prices), key=self.request.id)


@app.task(time_limit=30)
def send_receipt(amount: int, order: str) -> str:
    return shop.mail_receipt(order, amount)


@app.task
def nightly_report() -> str:
    return shop.write_report()


def checkout(order: str, skus: list[str]):
    """Ask for all prices at the same time, then charge, then send the receipt."""
    prices = group(fetch_price.s(order, sku) for sku in skus)
    return chain(chord(prices, charge.s(order)), send_receipt.s(order)).apply_async()
