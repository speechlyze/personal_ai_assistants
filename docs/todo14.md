# 🧩 TODO 14 — Switch on prospection and get notified

`agent.with_prospection(level, **settings)` switches the loop on. Levels: `"low"` (propose only), `"medium"` (also runs Tier 0 steps on its own), `"high"` (Tier 0 and Tier 1). Useful settings:

- `token_budget_per_day` — caps background spend (default 50,000).
- `tick_mode` — `"event"` (default: after each turn), `"clock"` (every N minutes), `"async"` (watch for changes).
- `scan_tools` — read-only tools the loop may call to look for news (Part 8 uses this).

`agent.on_prospect(callback)` registers a function called with each new or updated `Prospect`, and returns a function that unregisters it.

### What to implement
```python
agent.with_prospection("low", token_budget_per_day=400_000)
stop_notifications = agent.on_prospect(notify)
```
Then `agent.save()` (already there) so the setting is stored with the agent.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 14 check** cell:

```python
def notify(prospect):
    print(f"🔔 {AGENT_NAME} has an idea: {prospect.title}  [{prospect.risk_label}, score {prospect.score:.2f}, {prospect.status}]")


agent.with_prospection("low", token_budget_per_day=400_000)
stop_notifications = agent.on_prospect(notify)
agent.save()

print({k: agent.prospection_status().get(k) for k in ("enabled", "level", "tick_mode", "auto_run_max_risk_tier", "token_budget_per_day")})
```

## The check it must pass

```python
# ✅ TODO 14 check — Switch on prospection and get notified
status = agent.prospection_status()
assert status.get("enabled"), "Prospection should be enabled"
assert status.get("level") == "low", "Start at level 'low'"
assert callable(stop_notifications), "on_prospect returns a function that stops the notifications"
wu.ok("The loop is on. It will propose; you decide.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
