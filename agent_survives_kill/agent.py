"""A travel agent. Every model call and every tool call is a saved step."""

import os
import time
from datetime import timedelta
from pathlib import Path

from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from rustvello import App, AppConfig, current_step, workflow_root
from rustvello.pydantic_ai import RustvelloDurability

FOLDER = Path(os.environ.get("TRIP_FOLDER", "."))

app = App(
    "trips",
    backend="sqlite",
    db_path=str(FOLDER / "trips.db"),
    # A worker counts as dead after 3 silent seconds, to keep the demo short. The default is 5 minutes.
    config=AppConfig(
        app_id="trips",
        heartbeat_interval_seconds=1,
        runner_dead_after_seconds=3,
        recovery_check_interval_seconds=1,
    ),
)


def note(what: str) -> None:
    """Write down what really ran, with the key of its step."""
    with (FOLDER / "ran.log").open("a") as log:
        log.write(f"{what}|{current_step().key}\n")


def scripted_model(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    """Play the part of a language model, so that the sample needs no API key."""
    turn = sum(isinstance(message, ModelResponse) for message in messages) + 1
    note(f"model call {turn}")
    if turn == 1:
        return ModelResponse([ToolCallPart("find_hotels", {"city": "Lisbon"}), ToolCallPart("compare_prices")])
    if turn == 2:
        return ModelResponse([ToolCallPart("book", {"hotel": "Casa Azul"})])
    if "is booked" in str(messages[-1].parts[0].content):  # what the `book` tool returned
        return ModelResponse([TextPart("Your weekend in Lisbon is booked: Casa Azul, 240 EUR.")])
    return ModelResponse([TextPart("I did not book anything.")])


# With a real model, write its name here in place of the function, for example "openai:gpt-5.6-sol".
agent = Agent(FunctionModel(scripted_model), name="travel", capabilities=[RustvelloDurability()])


@agent.tool_plain
def find_hotels(city: str) -> list[str]:
    """Find hotels in a city."""
    note("find_hotels")
    return ["Casa Azul", "Hotel Rossio"]


@agent.tool_plain
def compare_prices() -> dict[str, int]:
    """Compare the prices. It is slow, and sample.py kills the worker in the middle of it."""
    note("compare_prices")
    time.sleep(2)
    return {"Casa Azul": 240, "Hotel Rossio": 310}


def ask_person(hotel: str) -> None:
    """Send your mail or chat message here."""
    note(f"asked a person: book {hotel}?")


def pay(hotel: str) -> str:
    """Pay here, and send `current_step().key` as the idempotency key."""
    note(f"paid {hotel}")
    return f"{hotel} is booked"


@agent.tool_plain(durable=False)  # its parts are saved one by one, because it waits in the middle
async def book(hotel: str) -> str:
    """Book a hotel, after a person said yes."""
    root = workflow_root()
    root.step("ask", ask_person, hotel)
    answer = await root.wait_signal_async("approval", timeout=timedelta(days=7))
    if not answer["ok"]:
        return "The person said no."
    return root.step("pay", pay, hotel)


@app.workflow(max_retries=3)
async def plan_trip(wish: str) -> str:
    """Run the agent. A second attempt gets every finished step from the database."""
    result = await agent.run(wish)
    return result.output
