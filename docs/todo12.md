# 🧩 TODO 12 — Send your agent's traces to Sentry

`agent.with_observability(enabled, provider=...)` keeps tracing on and adds a destination. The provider can be a name (`"sentry"`), a dict of settings, or a provider object:

```python
agent.with_observability(True, provider={"provider": "sentry", "org": SENTRY_ORG or None})
```

Settings you might use later: `environment`, `sample_rate` (0–1) and `include_content` (also send tool arguments and results — off by default, on purpose).

### What to implement
1. Call `with_observability` as above.
2. After the `run(...)`, call `agent.flush_observability()` — a short script or cell can end before the export finishes.

`agent.observability_status()` tells you if Sentry is `ready` or what's `missing`. `observability_provider.trace_url(root_trace_id)` links straight to this turn: the Sentry trace ID is MemoRizz's `root_trace_id` without dashes, so the two name each other.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 12 check** cell:

```python
agent.with_observability(True, provider={"provider": "sentry", "org": SENTRY_ORG or None})

sentry_reply = agent.run(
    "In one line: what's the single most useful thing I could do this week to meet the right people?",
    memory_id=OWNER_MEMORY_ID,
)
agent.flush_observability()   # a notebook cell is short-lived; make sure the turn is sent

wu.show_reply(sentry_reply, AGENT_NAME)
status = agent.observability_status()
print({k: status.get(k) for k in ("provider", "ready", "missing")})
if status.get("ready") and wu.using_workshop_backup("SENTRY_DSN"):
    wu.note("This turn went to the workshop's Sentry, for your host's big screen. 6.3 shows you what it received.")
elif status.get("ready"):
    trace_id = agent.get_trace_context()["root_trace_id"]
    wu.link("Open this turn in Sentry", agent.observability_provider.trace_url(trace_id))
    wu.link("All of this agent's traces", agent.observability_url())
```

## The check it must pass

```python
# ✅ TODO 12 check — Send your agent's traces to Sentry
status = agent.observability_status()
assert status.get("enabled"), "Tracing should stay on"
assert status.get("provider") == "sentry", "Set the provider to sentry"
assert agent.get_trace_context().get("root_trace_id"), "Run a turn after switching providers"
if HAS_SENTRY:
    assert status.get("ready"), f"Sentry isn't ready: missing {status.get('missing')}"
    wu.ok("Turns are going to Sentry (and MemoRizz).")
else:
    wu.ok(f"Provider set; Sentry is waiting for {status.get('missing')} — traces still go to MemoRizz.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
