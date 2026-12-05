# 🧩 TODO 15 — Run a prospection pass and read the prospects

Two calls, two questions:

- `agent.prospect(memory_id=..., force=True)` — *"think ahead now."* Runs one pass (waiting for a background pass already running) and returns the prospects it created or refreshed. `force=True` skips the cooldown and the change check.
- `agent.prospects(memory_id=..., status="proposed")` — *"what's waiting for me?"* Lists stored prospects, newest first. Statuses: `proposed`, `accepted`, `executed`, `rejected`, `deferred`, `expired`, `stale`.

A pass can legitimately find nothing new (the background pass after your last turn may already have proposed it), which is why we read both.

### What to implement
```python
new_prospects = agent.prospect(memory_id=OWNER_MEMORY_ID, force=True)
live_prospects = agent.prospects(memory_id=OWNER_MEMORY_ID, status="proposed")
```

Read the table: every prospect has a **risk** label, a **score**, a **confidence** and the number of memory records it **cites**. A prospect citing nothing can't exist — MemoRizz refuses to store it.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 15 check** cell:

```python
new_prospects = agent.prospect(memory_id=OWNER_MEMORY_ID, force=True)
live_prospects = agent.prospects(memory_id=OWNER_MEMORY_ID, status="proposed")
if not live_prospects:   # a pass can end quiet; one retry is cheap
    new_prospects = agent.prospect(memory_id=OWNER_MEMORY_ID, force=True)
    live_prospects = agent.prospects(memory_id=OWNER_MEMORY_ID, status="proposed")

print(f"This pass: {len(new_prospects)} new · waiting for you: {len(live_prospects)}")
wu.show_prospects(live_prospects, "What your agent thinks you'll need")
```

## The check it must pass

```python
# ✅ TODO 15 check — Run a prospection pass and read the prospects
assert isinstance(new_prospects, list) and isinstance(live_prospects, list)
assert all(p.source_memory_ids for p in live_prospects), "Every prospect must cite its sources"
if not live_prospects:
    print("⚠️  The loop stayed quiet twice — tell your agent about another plan in 7.3 and run this again.")
else:
    wu.ok(f"{len(live_prospects)} prospect(s) waiting for you, each citing its sources.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
