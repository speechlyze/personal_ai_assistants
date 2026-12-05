# 🧩 TODO 6 — Prove the memory survives a restart

`MemAgent.load(agent_id, memory_provider=...)` rebuilds an agent from what's in the store: its configuration, persona, tools and providers (keys are read from the environment again, never from disk). If the reloaded agent knows you, the memory is real.

### What to implement
1. `reloaded = MemAgent.load(agent.agent_id, memory_provider=memory)`
2. Ask it about its owner with `memory_id=OWNER_MEMORY_ID`.

> 💡 Compare this answer with the bare agent's in Part 2.4. Same model, a brand-new object — the only difference is the memory layer.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 6 check** cell:

```python
agent.save()
reloaded = MemAgent.load(agent.agent_id, memory_provider=memory)

restart_reply = reloaded.run(
    "Who is your owner, what do they work on, and what are they looking for right now?",
    memory_id=OWNER_MEMORY_ID,
)
wu.show_reply(restart_reply, f"{reloaded.name} (reloaded from disk)")
```

## The check it must pass

```python
# ✅ TODO 6 check — Prove the memory survives a restart
assert isinstance(reloaded, MemAgent) and reloaded is not agent, "reloaded should be a new MemAgent from MemAgent.load(...)"
assert reloaded.agent_id == agent.agent_id
assert isinstance(restart_reply, str) and restart_reply.strip()
first_name = OWNER_NAME.split()[0].lower()
if OWNER_NAME != "Workshop Attendee":
    assert first_name in restart_reply.lower() or first_name in str(wu.stored_persona(reloaded)).lower(), (
        "The reloaded agent should know your name. Did 3.3 save facts and update the persona?"
    )
wu.ok("Memory survived the restart.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
