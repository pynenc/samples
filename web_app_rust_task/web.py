"""The web app: it accepts a trip, and says how it is going."""

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from rustvello import Invocation, InvocationId
from rustvello.rustvello import InvocationNotFoundError  # 0.16.1 does not export it from `rustvello`
from tasks import app, plan_trip, text_driver

web = FastAPI()


class Stop(BaseModel):
    name: str
    x: int = Field(ge=-1000, le=1000)
    y: int = Field(ge=-1000, le=1000)


class NewTrip(BaseModel):
    driver: str
    stops: list[Stop] = Field(min_length=1, max_length=14)


@web.post("/trips", status_code=202)
def new_trip(new: NewTrip) -> dict[str, str]:
    trip = plan_trip([stop.model_dump() for stop in new.stops])  # runs in Rust
    app.chain(trip, (text_driver, {"driver": new.driver}), result_arg="trip")  # then this runs in Python
    return {"id": str(trip.id)}


@web.get("/trips/{trip_id}")
def get_trip(trip_id: str) -> dict[str, Any]:
    try:
        trip = Invocation(app, InvocationId.from_string(trip_id))
        status = str(trip.status)
    except (ValueError, InvocationNotFoundError):
        raise HTTPException(404, "no such trip") from None
    return {"status": status, "trip": trip.result() if status == "SUCCESS" else None}
