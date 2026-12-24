"""The background work of the web app. One of the two tasks is written in Rust."""

import os
from typing import Any

from rustvello import App, TaskLanguage

# One file. For several machines: backend="postgres", postgres_url="postgresql://..."
app = App("deliveries", backend="sqlite", db_path=os.environ.get("DELIVERIES_DB", "./deliveries.db"))


@app.foreign_task(TaskLanguage.Rust, module="planner")
def plan_trip(stops: list[dict[str, Any]]) -> dict[str, Any]:
    """The shortest trip through all stops. The code is in planner/src/main.rs."""
    raise NotImplementedError


@app.task
def text_driver(trip: dict[str, Any], driver: str) -> None:
    print(f"Python: text to {driver}: {len(trip['stops'])} stops, {trip['blocks']} blocks", flush=True)
