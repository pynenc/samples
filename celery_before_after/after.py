"""AFTER: the same shop on Rustvello.

In production it needs a database and workers. There is no beat process, the workers start
the nightly report:

    python -m rustvello.worker after:app --queues default emails
"""

import os

import shop
from rustvello import App, AppConfig

app = App(
    "after",
    # One file. For several machines: backend="postgres", postgres_url="postgresql://..."
    backend="sqlite",
    db_path=os.environ.get("SHOP_DB", "./shop.db"),
    config=AppConfig(
        app_id="after",
        broker_queues=["default", "emails"],
        # A worker counts as dead after 3 silent seconds, to keep the demo short. The default is 5 minutes.
        heartbeat_interval_seconds=1,
        runner_dead_after_seconds=3,
        recovery_check_interval_seconds=1,
    ),
)


@app.task(retry_for=(ConnectionError,), max_retries=3, retry_delay=1.0, retry_backoff=2.0)
def fetch_price(order: str, sku: str) -> int:
    return shop.ask_supplier(order, sku)


@app.task
def charge(order: str, amount: int) -> int:
    return shop.charge_card(order, amount)


@app.task(queue="emails", timeout=30, timeout_grace=0)
def send_receipt(order: str, amount: int) -> str:
    return shop.mail_receipt(order, amount)


@app.task
def nightly_report() -> str:
    return shop.write_report()


app.trigger(nightly_report).on_cron("0 0 7 * * *").register()  # the first field is seconds


@app.task
def checkout(order: str, skus: list[str]) -> str:
    """Ask for all prices at the same time, then charge, then send the receipt."""
    prices = [fetch_price(order, sku) for sku in skus]
    amount = sum(app.wait_results(prices, timeout=60))
    charge(order, amount).result(timeout=60)
    return send_receipt(order, amount).result(timeout=60)
