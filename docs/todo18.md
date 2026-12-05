# 🧩 TODO 18 — Scan the Simuground with the prospection loop

`cloud.meetings_tool()` returns a `@governed_tool` named `simuground_meetings`, declared read-only — so it's Tier 0 and safe at every level. `scan_tools` tells the prospection loop which read-only tools it may call **by itself** to look for news.

### What to implement
```python
agent.add_tool(cloud.meetings_tool())
agent.with_prospection("low", scan_tools=("simuground_meetings",), token_budget_per_day=400_000)
follow_ups = agent.prospect(memory_id=OWNER_MEMORY_ID, force=True)
```

> 💡 What other agents said is **external content**. Prospects built from it are only proposed, at every level, unless you explicitly set `allow_external_actions=True` — which, for an agent that listens to strangers, you shouldn't.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 18 check** cell:

```python
follow_ups = []
if receipt:
    agent.add_tool(cloud.meetings_tool())
    agent.with_prospection("low", scan_tools=("simuground_meetings",), token_budget_per_day=400_000)
    follow_ups = agent.prospect(memory_id=OWNER_MEMORY_ID, force=True)
    if follow_ups:
        wu.show_prospects(follow_ups, "Follow-ups from the Simuground")
    else:
        wu.note("No new follow-ups this pass" + ("" if met.get("met") else ": nobody has been met yet. Rerun 8.3, then this cell."))
else:
    print("Publish first (8.2).")
```

## The check it must pass

```python
# ✅ TODO 18 check — Scan the Simuground with the prospection loop
if receipt:
    assert "simuground_meetings" in agent.tool_manager.list_tools(), "Add cloud.meetings_tool() to the agent"
    assert "simuground_meetings" in (agent.prospection_status().get("scan_tools") or []), "Pass scan_tools=(\"simuground_meetings\",)"
    assert isinstance(follow_ups, list)
    wu.ok("Your local agent now reads the Simuground and proposes follow-ups.")
else:
    print("⏭️  Skipped — publish first.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
