# An AI agent that survives `kill -9`

An agent asks a language model what to do, calls your functions ("tools"), and asks
again. A run takes minutes and costs money. If its process dies halfway, you do not
want to pay for the same answers twice, or book the same hotel twice.

This sample kills the agent's worker twice. The agent still finishes, and only the
call that was interrupted runs again.

It uses [Rustvello](https://pynenc.org/rustvello/) with
[Pydantic AI](https://pydantic.dev/docs/ai/), and one SQLite file. It needs no API key
and no server.

![Terminal: the agent's worker is killed twice, and only the interrupted call runs again](../docs/clips/agent_survives_kill.gif)

## How to run

```bash
cd agent_survives_kill
uv sync
uv run python sample.py
```

It takes about 10 seconds, and asks you one question.

## What you see

```text
worker 1 starts
    model call 1
    find_hotels
    compare_prices
worker 1 was killed in the middle of compare_prices

worker 2 starts
    compare_prices
    model call 2
    asked a person: book Casa Azul?
worker 2 was killed too. No worker runs now: the agent waits in the database

you said yes
worker 3 starts
    paid Casa Azul
    model call 3

The agent: Your weekend in Lisbon is booked: Casa Azul, 240 EUR.

What ran, and how often:
    1 x model call 1
    1 x find_hotels
    2 x compare_prices (with the same key)
    1 x model call 2
    1 x asked a person: book Casa Azul?
    1 x paid Casa Azul
    1 x model call 3
```

## How it works

- **Each model call and each tool call is a saved step.** That is the line
  `capabilities=[RustvelloDurability()]` in [agent.py](agent.py). When a worker dies,
  another one notices and runs the workflow again from the start. A finished step
  returns its saved result and does not run again.
- **A tool can wait for a person.** `book` asks, then waits up to seven days for a
  *signal*, a named message that any process can send. No worker is held in that time.
- **An interrupted step runs again.** `compare_prices` was killed before its result was
  saved, so it ran twice. No system can avoid that for work outside its own database.
  The step's key (`current_step().key`) is the same both times: send it to your payment
  or booking service, so that it can tell that it is the same request.

## Change it

- **A real model:** write its name in place of `FunctionModel(scripted_model)`, for
  example `"openai:gpt-5.6-sol"`, and add the extra of your provider:
  `uv add "pydantic-ai-slim[openai]"`. `sample.py` expects the scripted model, which
  always calls the same tools, so start the agent from your own script.
- **Your own tools:** write them as `def` or `async def`. A tool that waits for a person,
  starts tasks or has its own steps needs `async def` and `durable=False`, like `book`.
- **Several machines:** use `backend="postgres"`. The guarantees hold for SQLite and
  PostgreSQL. On Redis and MongoDB they are best effort.
- **The time until a dead worker is noticed** is 3 seconds here, to keep the demo short.
  The default is 5 minutes.

More: [workflows](https://github.com/pynenc/rustvello/blob/main/docs/workflows.md),
[Pydantic AI agents](https://github.com/pynenc/rustvello/blob/main/docs/pydantic_ai.md),
[what each database guarantees](https://github.com/pynenc/rustvello/blob/main/docs/guarantees.md).
