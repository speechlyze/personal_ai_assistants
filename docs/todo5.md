# 🧩 TODO 5 — Write a memory yourself with agent.remember

`agent.remember(text, memory_id=...)` is the host-side twin of the agent's `remember` tool. The **memory router** reads the text and files it where it belongs — a fact about a person usually lands in **entity memory**, a durable note in the **knowledge base** — and returns a receipt: whether it was stored, which memory type, and the router's reason.

### What to implement
```python
receipt = agent.remember(f"{OWNER_NAME} is currently looking for: {LOOKING_FOR}", memory_id=OWNER_MEMORY_ID)
```

> 💡 Write the memory as a full sentence that names the subject (`OWNER_NAME`). "Looking for co-founders" with no subject is a fact about nobody; routers — like people — file it badly.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 5 check** cell:

```python
receipt = agent.remember(
    f"{OWNER_NAME} is currently looking for: {LOOKING_FOR}",
    memory_id=OWNER_MEMORY_ID,
)
agent.wait_for_memory_upkeep(30)
print("stored:", receipt.get("stored"), "| filed in:", receipt.get("memory_type"), "| why:", (receipt.get("decision") or {}).get("reason", receipt.get("reason", "")))
```

## The check it must pass

```python
# ✅ TODO 5 check — Write a memory yourself with agent.remember
assert isinstance(receipt, dict), "agent.remember returns a receipt dict"
assert receipt.get("stored"), f"The router didn't store it: {receipt}"
wu.ok(f"Remembered — filed in {receipt.get('memory_type')}.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
