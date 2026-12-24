# Samples for Pynenc and Rustvello

## Overview
This repository contains sample implementations for two task systems for Python: [Pynenc](https://github.com/pynenc/pynenc) and [Rustvello](https://github.com/pynenc/rustvello). Each example is a **self-contained project** with its own virtual environment and dependencies.

## Quick Start

Each example is isolated. To run any example:

```bash
cd <example_folder>
uv sync
uv run python sample.py
```

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) — install with:
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

## Rustvello samples

| Sample | Description |
| ------ | ----------- |
| [agent_survives_kill](./agent_survives_kill/README.md) | An AI agent whose worker is killed twice. Finished model calls are not repeated, and it waits for a person while no worker runs. No API key needed. |
| [celery_before_after](./celery_before_after/README.md) | One small shop, written with Celery and with Rustvello. The same order goes through both, then a worker is killed in the middle of a payment. |
| [web_app_rust_task](./web_app_rust_task/README.md) | A Python web app (FastAPI) with one task written in Rust. The web app calls it like a Python task. Then its worker is killed. Needs Rust. |

## Pynenc samples

| Sample | Description |
| ------ | ----------- |
| [auto_orchestration](./auto_orchestration/README.md) | Automatic orchestration with recursive Fibonacci — shows how pynenc manages task dependencies and execution order. |
| [basic_local_threaded_example](./basic_local_threaded_example/README.md) | Simple local-threaded environment demo — ideal for understanding basic functionalities in a non-distributed setup. |
| [basic_redis_example](./basic_redis_example/README.md) | Distributed task processing with Redis — includes Docker Compose setup with multiple workers. |
| [concurrency_control](./concurrency_control/README.md) | Concurrency control settings — disabling concurrent execution, task-level concurrency for registration and running states. |
| [recovery_demo](./recovery_demo/README.md) | Automatic crash recovery — demonstrates heartbeat monitoring and task recovery when a worker is killed mid-execution. |
| [search_algorithms_demo](./search_algorithms_demo/README.md) | Linear search, binary search, BFS, and DFS with every comparison or graph visit distributed as a task and observed in Pynmon. |
| [mem_unit_testing](./mem_unit_testing/README.md) | Unit testing pattern using in-memory components with ThreadRunner. |
| [sync_unit_testing](./sync_unit_testing/README.md) | Unit testing pattern using synchronous dev mode for simple inline execution. |
| [workflow_order_fulfillment](./workflow_order_fulfillment/README.md) | Workflow order fulfillment demo. |

## CI & Testing

Every sample is tested in CI via GitHub Actions. The system works as follows:

- **[samples.yml](./samples.yml)** is the manifest — every sample directory must be listed with its test command, required services, and whether it appears in the pynenc docs.
- **GitHub Actions** run each sample automatically, grouped by required services (simple vs Redis vs other backends).
- **[test_samples_coverage.py](./test_samples_coverage.py)** is a validation test ensuring:
  - Every directory is either listed in the manifest or explicitly excluded
  - Every documented sample (referenced in [docs.pynenc.org](https://docs.pynenc.org)) has CI enabled
  - No phantom entries exist in the manifest

### Adding a new sample

1. Create the sample directory with a `pyproject.toml`
2. Add it to `samples.yml` with `ci: true` and a `test_command`
3. If it needs external services (Redis, MongoDB, etc.), add them to `services`
4. Run `uv run pytest test_samples_coverage.py` to verify coverage

## Additional Resources
- **GitHub:** [pynenc/rustvello](https://github.com/pynenc/rustvello) and [pynenc/pynenc](https://github.com/pynenc/pynenc)
- **Official Website:** [pynenc.org](https://pynenc.org)
- **Documentation:** [Rustvello](https://rustvello.readthedocs.io) and [Pynenc](https://docs.pynenc.org)

## License
Refer to the LICENSE file in the main [pynenc repository](https://github.com/pynenc/pynenc) for licensing information.
