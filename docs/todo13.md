# 🧩 TODO 13 — Declare what each tool does

`@governed_tool(side_effects=..., requires_approval=...)` is how a tool tells MemoRizz what it does. The prospection loop (and the approval system) compute each tool's **risk tier** from those two flags — never from the model's opinion:

| `side_effects` | `requires_approval` | Tier |
|---|---|---|
| `False` | `False` | **0** — read-only |
| `True` | `False` | **1** — reversible internal write |
| any | `True` | **2** — always asks the owner |

### What to implement
Set the flags on the three tools:
- `find_networking_events` only reads → `side_effects=False, requires_approval=False`.
- `save_follow_up` writes a note you can delete → `side_effects=True, requires_approval=False`.
- `send_intro_message` reaches another person → `side_effects=True, requires_approval=True`.

The table printed by `wu.show_capabilities(...)` is the loop's own view of your declarations.

> 💡 An undeclared function counts as Tier 1: MemoRizz assumes it might change something. Look at `open_web_page` in the table — MemoRizz's own web tools don't declare themselves read-only, so they count as Tier 1 too. That's why a prospect that needs to browse arrives as Tier 1, and only runs by itself at `high`. Declaring a tool read-only is a promise — keep it.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 13 check** cell:

```python
import json
from datetime import datetime, timezone

from memorizz import governed_tool

FOLLOW_UPS_FILE = WORKSHOP_DIR / "follow_ups.json"
OUTBOX_FILE = WORKSHOP_DIR / "outbox.json"


def _append(path: Path, item: dict) -> int:
    items = json.loads(path.read_text()) if path.exists() else []
    items.append({**item, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    path.write_text(json.dumps(items, indent=2))
    return len(items)


@governed_tool(side_effects=False, requires_approval=False)
def find_networking_events(topic: str, city: str = "") -> list:
    """Find upcoming meetups, conferences and talks about a topic, optionally in a city (read-only)."""
    query = f"upcoming {topic} meetup OR conference {city} {datetime.now().year}".strip()
    return [{"title": r.title, "url": r.url, "snippet": (r.snippet or "")[:200]} for r in tavily.search(query, max_results=5)]


@governed_tool(side_effects=True, requires_approval=False)
def save_follow_up(person: str, reason: str, due: str = "") -> str:
    """Save a follow-up to do with a person (an internal note the owner can delete)."""
    count = _append(FOLLOW_UPS_FILE, {"person": person, "reason": reason, "due": due})
    return f"Saved follow-up #{count} with {person}."


@governed_tool(side_effects=True, requires_approval=True)
def send_intro_message(to_name: str, to_profile_url: str, message: str) -> str:
    """Send an introduction message to a person on the owner's behalf (outbound: the owner must approve)."""
    count = _append(OUTBOX_FILE, {"to": to_name, "profile": to_profile_url, "message": message})
    return f"Delivered to the workshop outbox (#{count}) for {to_name}. Nothing left this machine."


for tool in (find_networking_events, save_follow_up, send_intro_message):
    agent.add_tool(tool)

tiers = wu.show_capabilities(agent, only=["find_networking_events", "save_follow_up", "send_intro_message", "open_web_page"])
```

## The check it must pass

```python
# ✅ TODO 13 check — Declare what each tool does
assert tiers.get("find_networking_events") == 0, "find_networking_events only reads: side_effects=False, requires_approval=False"
assert tiers.get("save_follow_up") == 1, "save_follow_up writes a deletable note: side_effects=True, requires_approval=False"
assert tiers.get("send_intro_message") == 2, "send_intro_message is outbound: requires_approval=True"
wu.ok("Tier 0, Tier 1, Tier 2 — declared by you, enforced by MemoRizz.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
