# 🧩 TODO 2 — Build the bare MemAgent

A **`MemAgent`** is a model wrapped in MemoRizz's agent loop: on every turn it assembles context (persona, instruction, memory), calls the model, runs any tools the model asks for, and writes what happened back to memory.

### What to implement
Create `agent = MemAgent(...)` with four keyword arguments:
- `name=AGENT_NAME` — the name it's saved and addressed by.
- `model=OpenAI(model=LLM_MODEL)` — the reasoning engine.
- `persona=persona` — identity, from TODO 1.
- `instruction=NETWORKING_INSTRUCTION` — standing policy, from 1.1.

> 💡 You didn't pass a memory provider, and that's deliberate. MemoRizz gives every agent a zero-config filesystem store under `MEMORIZZ_HOME`; Part 3 replaces it with one you choose and can inspect.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 2 check** cell:

```python
agent = MemAgent(
    name=AGENT_NAME,
    model=OpenAI(model=LLM_MODEL),
    persona=persona,
    instruction=NETWORKING_INSTRUCTION,
)

print(f"Built {agent.name} (agent_id {agent.agent_id})")
```

## The check it must pass

```python
# ✅ TODO 2 check — Build the bare MemAgent
assert isinstance(agent, MemAgent), "agent should be a MemAgent"
assert agent.name == AGENT_NAME, "Pass name=AGENT_NAME"
assert agent.instruction and "networking agent" in agent.instruction, "Pass instruction=NETWORKING_INSTRUCTION"
wu.ok(f"{agent.name} is alive.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
