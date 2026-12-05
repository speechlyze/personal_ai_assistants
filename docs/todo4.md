# 🧩 TODO 4 — Rebuild the agent on durable memory

Layers attach to a live agent with `with_*` methods, but memory is the foundation, so we rebuild the agent on it — same name, model, persona and instruction.

### What to implement
1. Pass two more arguments to `MemAgent(...)`:
   - `memory_provider=memory` — where every memory type is stored.
   - `memory_routing="auto"` — adds the `remember` tool and the router that files each memory.
2. `agent.with_entity_memory(True)` — facts about named people and organisations, with lookup tools.
3. `agent.save()` — persist the agent's configuration so `MemAgent.load(...)` can bring it back.

The stub already passes `skill_retrieval=True` and `tool_result_policy=...` (two more memory types, shown in 3.8) and `automations_enabled=False` (no scheduling tools).

`agent.describe_memory()` reports the active memory types and the memory tools the model can call — check that `remember`, `update_persona` and the `entity_memory_*` tools are there.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 4 check** cell:

```python
agent = MemAgent(
    name=AGENT_NAME,
    model=OpenAI(model=LLM_MODEL),
    persona=Persona(**PERSONA_FIELDS),
    instruction=NETWORKING_INSTRUCTION,
    memory_provider=memory,
    memory_routing="auto",
    skill_retrieval=True,                                  # procedures you state become skills
    tool_result_policy={"persist_all_results": True},      # keep every tool's full output
    automations_enabled=False,                             # no scheduled jobs in this workshop
)
agent.with_entity_memory(True)
agent.save()

print("Memory tools:", agent.describe_memory()["memory_tools"])
```

## The check it must pass

```python
# ✅ TODO 4 check — Rebuild the agent on durable memory
described = agent.describe_memory()
assert agent.memory_provider is memory, "Pass memory_provider=memory"
assert "remember" in described["memory_tools"], "Pass memory_routing=\"auto\" to get the remember tool"
assert described["entity_memory"], "Call agent.with_entity_memory(True)"
assert any(STORE_DIR.joinpath("agents").glob("*.json")), "Call agent.save() so the agent is stored"
assert agent.skillbox is not None and agent.tool_result_policy.persist_all_results, "Keep skill_retrieval=True and tool_result_policy from the stub"
wu.ok("Agent rebuilt on durable memory.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
