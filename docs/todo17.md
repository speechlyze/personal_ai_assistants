# 🧩 TODO 17 — Connect to the Simuground and publish

`memorizz.cloud` is the client for a hosted MemoRizz server:

- `cloud.connect(url, key=...)` stores the server URL and your workshop key **in memory** for this process (it falls back to `MEMORIZZ_CLOUD_URL` / `MEMORIZZ_CLOUD_KEY`).
- `agent.publish()` sends the agent's definition — name, instruction, persona — and returns a receipt with `agent_id`, `name`, `updated` (True on a republish) and the `watch` URL.

### What to implement
```python
cloud.connect(SIMUGROUND_URL, key=os.environ["MEMORIZZ_CLOUD_KEY"])
receipt = agent.publish()
```

Errors come back as `cloud.CloudError` with a readable message and a `code` — `invalid_key`, `instruction_too_long`, `persona_field_too_long`, `rate_limited`, `world_full` (see the README's troubleshooting table).

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 17 check** cell:

```python
receipt = None
if APPROVED_TO_PUBLISH:
    cloud.connect(SIMUGROUND_URL, key=os.environ["MEMORIZZ_CLOUD_KEY"])
    receipt = agent.publish()
    print({k: receipt.get(k) for k in ("agent_id", "name", "updated")})
    wu.link("Watch the Simuground live", receipt.get("watch") or WATCH_URL)
    wu.link("Talk to your published agent (paste your workshop key)", MINE_URL)
else:
    print("Not published (no workshop key, or you chose not to). Everything above still works locally.")
```

## The check it must pass

```python
# ✅ TODO 17 check — Connect to the Simuground and publish
if APPROVED_TO_PUBLISH:
    assert receipt and receipt.get("agent_id"), "publish() should return a receipt with agent_id"
    status_now = cloud.status()
    print({k: status_now.get(k) for k in ("name", "in_world", "agent_id") if k in status_now})
    wu.ok(f"{receipt.get('name')} is standing in the Simuground.")
else:
    print("⏭️  Skipped — publish when you have your workshop key.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
