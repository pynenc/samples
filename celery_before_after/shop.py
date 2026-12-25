"""The shop's own code. It knows neither Celery nor Rustvello, and the move does not change it."""

import os
import time
from pathlib import Path

PRICES = {"apple": 3, "kiwi": 5}


def note(what: str) -> None:
    """Write down what really ran. sample.py reads it."""
    with Path(os.environ["SHOP_LOG"]).open("a") as log:
        log.write(what + "\n")


def noted(what: str) -> bool:
    log = Path(os.environ["SHOP_LOG"])
    return log.exists() and what in log.read_text().splitlines()


def ask_supplier(order: str, sku: str) -> int:
    """Get a price. The first question about a kiwi gets no answer."""
    unanswered = f"{order}: price of {sku}, no answer"
    if sku == "kiwi" and not noted(unanswered):
        note(unanswered)
        raise ConnectionError("the supplier did not answer")
    note(f"{order}: price of {sku}")
    return PRICES[sku]


def charge_card(order: str, amount: int) -> int:
    """Take the money. A real payment service gets the order number as the key, and charges once per key."""
    note(f"{order}: charge {amount} EUR, key {order}")
    time.sleep(1)
    return amount


def mail_receipt(order: str, amount: int) -> str:
    note(f"{order}: receipt")
    return f"receipt for {order}: {amount} EUR"


def write_report() -> str:
    return "report"
