# 🧩 TODO 8 — Give the agent internet access

Layers attach to a live agent through `with_*` methods. `agent.with_internet_access_provider(provider)` stores the provider on the agent and registers two tools the model can call: `internet_search` and `open_web_page`. The memory you built in Part 3 stays exactly as it was.

### What to implement
Two lines: `agent.with_internet_access_provider(tavily)`, then `agent.save()`.

> 💡 Tools are how a model *acts*. The model never touches Tavily itself — it asks for a tool call, MemoRizz runs it, and the result goes back into the context. That indirection is where every safeguard in Part 7 will live.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 8 check** cell:

```python
agent.with_internet_access_provider(tavily)
agent.save()

tools = agent.tool_manager.list_tools()
print("Internet tools:", [name for name in tools if name in ("internet_search", "open_web_page")])
```

## The check it must pass

```python
# ✅ TODO 8 check — Give the agent internet access
tools = set(agent.tool_manager.list_tools())
assert {"internet_search", "open_web_page"} <= tools, "The agent should now have internet_search and open_web_page"
assert "remember" in agent.describe_memory()["memory_tools"], "Memory should still be on — attach to the Part 3 agent, don't rebuild it"
wu.ok("Internet access attached — on top of memory.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
