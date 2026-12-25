# Verified Agent Harness

Small, dependency-free Python primitives for making computer-use agent
actions fail closed instead of reporting optimistic success.

## Why

An agent clicking a button is not proof that the intended state changed.
This library provides a narrow verification boundary around caller-supplied
actions:

- **Exact readback** — an action succeeds only when an independent readback
  returns exactly the expected value.
- **Shared Stop with generation fencing** — stopping advances a generation,
  so late callbacks from an older run cannot commit mutations or report
  completion after Stop.
- **Latency ledger** — monotonic samples with count, median, and nearest-rank
  p95. With no samples, latency is reported as unmeasured (`None`), never as
  zero.

The library does not control a browser or desktop, store credentials, or make
network requests. Platform-specific actions and readbacks remain the caller's
responsibility.

## Example

```python
from verified_agent_harness import ReadbackVerifier, SharedStop

stop = SharedStop()
verifier = ReadbackVerifier(stop)
state = {"display": ""}

result = verifier.execute(
    expected="49",
    action=lambda: state.update(display="49"),
    readback=lambda: state["display"],
)

assert result.verified
assert result.value == "49"
```

If readback returns anything else, or Stop is pressed during the action,
`VerificationError` is raised and completion is not reported.

## Install for development

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

Python 3.10 or newer is required. There are no runtime dependencies.

## Project status

Early-stage alpha maintained by Chase Taylor. The API is intentionally small
and may change before 1.0. Issues and pull requests are welcome, especially
negative-control tests showing how an unverified action could slip through.

## License

MIT. See [LICENSE](LICENSE).
