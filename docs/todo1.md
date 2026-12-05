# 🧩 TODO 1 — Define your agent's persona

A **persona** is your agent's identity, stored by MemoRizz as its own versioned memory: `name`, `role`, `goals`, `background`. It is separate from the instruction on purpose — the instruction is policy that rarely changes, the persona is identity that grows as the agent learns you.

### What to implement
Fill in `PERSONA_FIELDS` with three strings:
- `role` — what the agent is, mentioning who it acts for (an f-string with `OWNER_NAME` works well).
- `goals` — what it's trying to achieve for its owner.
- `background` — what it knows so far. Be honest: it hasn't read anything about you yet. Part 3 has the agent rewrite this field itself.

Each field must stay under **600 characters** — that's the limit the Simuground enforces when you publish.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 1 check** cell:

```python
from memorizz import MemAgent, OpenAI, Persona

PERSONA_FIELDS = dict(
    name=AGENT_NAME,
    role=f"Networking agent acting for {OWNER_NAME}",
    goals=(
        f"Learn who {OWNER_NAME} is and what they are looking for, represent them honestly "
        "to other people's agents, and point them to the people worth meeting, with a reason."
    ),
    background=(
        f"An AI agent that networks on behalf of {OWNER_NAME}. "
        "It has not read anything about its owner yet."
    ),
)

persona = Persona(**PERSONA_FIELDS)
print(f"Persona ready: {persona.name} — {persona.role}")
```

## The check it must pass

```python
# ✅ TODO 1 check — Define your agent's persona
for field in ("role", "goals", "background"):
    value = PERSONA_FIELDS[field]
    assert isinstance(value, str) and value.strip(), f"Fill in PERSONA_FIELDS['{field}'] with a string"
    assert len(value) <= 600, f"PERSONA_FIELDS['{field}'] is {len(value)} characters; the Simuground allows 600"
assert persona.name == AGENT_NAME
wu.ok("Persona defined.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
