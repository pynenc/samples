# A Python web app with one Rust task

A web app in Python plans delivery trips. One task finds the shortest trip through all
stops, and keeps a processor busy while it does. That task is written in Rust. Everything
else stays in Python.

| File | What it is |
| --- | --- |
| [web.py](web.py) | the web app, with [FastAPI](https://fastapi.tiangolo.com/): send a trip, ask how it is going |
| [tasks.py](tasks.py) | the two tasks: `plan_trip` is only declared here, `text_driver` is plain Python |
| [planner/src/main.rs](planner/src/main.rs) | `plan_trip` in Rust, and its worker |
| [sample.py](sample.py) | starts everything, and kills the Rust worker in the middle of a trip |

They share one queue, a SQLite file, with [Rustvello](https://pynenc.org/rustvello/).

![Terminal: the web app accepts two trips, the Rust worker is killed in the middle of the second, and another one plans it again](../docs/clips/web_app_rust_task.gif)

## How to run

You need [uv](https://docs.astral.sh/uv/) and Rust, installed with [rustup](https://rustup.rs).

```bash
cd web_app_rust_task
uv sync
uv run python sample.py
```

The first run builds the Rust worker, which takes a few minutes. After that the sample takes
about 10 seconds.

## What you see

```text
POST /trips, 8 stops for Ana
    Rust: plan a trip, 8 stops
    Python: text to Ana: 8 stops, 78 blocks
GET /trips/...: {'status': 'SUCCESS', 'trip': {'blocks': 78, 'stops': ['school', ...]}}

POST /trips, 14 stops for Ben
    Rust: plan a trip, 14 stops
  kill -9 for the Rust worker
GET /trips/...: {'status': 'RUNNING', 'trip': None}
  another Rust worker starts
    Rust: plan a trip, 14 stops
    Python: text to Ben: 14 stops, 108 blocks
GET /trips/...: {'status': 'SUCCESS', 'trip': {'blocks': 108, 'stops': ['museum', ...]}}

The web app kept answering. The plan ran again from the start, and Ben got one text.
```

## How Python calls Rust

Python declares the task: its name, its arguments and its result.

```python
@app.foreign_task(TaskLanguage.Rust, module="planner")
def plan_trip(stops: list[dict[str, Any]]) -> dict[str, Any]: ...
```

Rust has the code, under the same module and name:

```rust
#[rustvello::task(module = "planner", blocking = true)]
fn plan_trip(stops: Vec<Stop>) -> Trip {
```

The web app calls it like any other task, and gets an id back:

```python
trip = plan_trip([stop.model_dump() for stop in new.stops])  # runs in Rust
app.chain(trip, (text_driver, {"driver": new.driver}), result_arg="trip")  # then this runs in Python
```

- **Arguments and results travel as JSON.** Rust checks them when the task starts. If a field
  is missing or has the wrong type, the task fails and its error names the problem.
- **A worker takes only the tasks of its own language.** If no Rust worker runs, the trip
  waits in the queue, and the web app still accepts new ones.
- **The web app does not need Rust.** You deploy one more program, the Rust worker.
- **Settings are shared.** Both languages read the same `RUSTVELLO__...` environment variables.

## Run the parts yourself

Three terminals in this folder:

```bash
uv run uvicorn web:web                      # the web app, try it at http://127.0.0.1:8000/docs
uv run python -m rustvello.worker tasks:app # the Python worker
cd planner && cargo run --release           # the Rust worker
```

## Good to know

- After a crash a task runs again from the start. Here that is harmless, because planning a
  trip changes nothing. For a task that does, such as a payment, see
  [how to make side effects safe](https://github.com/pynenc/rustvello/blob/main/docs/idempotency.md).
- A lost worker is noticed after 5 minutes by default. The sample sets 3 seconds, to be short.
- The planner tries every order of the stops, so more than 14 take very long. For real trips
  use a library that finds a good order instead of the best one.
- For workers on several machines use PostgreSQL: change `backend` in `tasks.py`, `.sqlite(...)`
  to `.postgres(...)` in `main.rs`, and the feature in `Cargo.toml`.
