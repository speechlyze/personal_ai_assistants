# 🧩 TODO 16 — Approve or reject the outbound action

A tool declared `requires_approval=True` never runs inside `agent.run()`. The run pauses and stores a **proposal**: the tool name, its exact arguments and an id. A trusted host — here, you in the notebook — decides it:

- **Approve:** `agent.approve(proposal_id, approver_id=..., reason=...)` records the decision, then `agent.resume_approval(proposal_id, continue_model=False)` runs the tool **once**, with exactly the proposed arguments. The result has `.ok`, `.consumed` and `.proposal`.
- **Reject:** `agent.reject(proposal_id, approver_id=..., reason=...)`, then `agent.resume_rejection(proposal_id)` lets the agent know.

`continue_model=False` returns the tool's result without asking the model to comment on it — the right choice when a host just needs the action done.

### What to implement
Fill in both branches: approve + resume, or reject + resume_rejection.

> 💡 A consumed proposal can't be replayed, and its arguments can't be changed after the fact. Approval is for *this exact message*, not *"sending messages"* in general.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 16 check** cell:

```python
decision = "skip"
if pending:
    proposal_id = pending[0]["proposal_id"]
    decision = wu.ask("Send this message? (y/n)", env="APPROVE_SEND", default="y").strip().lower()[:1]
    if decision == "y":
        agent.approve(proposal_id, approver_id=OWNER_NAME, reason="Reviewed in the notebook")
        outcome = agent.resume_approval(proposal_id, continue_model=False)
        print("Executed:", outcome.ok, "| consumed:", outcome.consumed)
        print(json.loads(OUTBOX_FILE.read_text())[-1])
    else:
        agent.reject(proposal_id, approver_id=OWNER_NAME, reason="Not this one")
        outcome = agent.resume_rejection(proposal_id)
        print("Rejected; the agent was told.")
else:
    print("No pending proposal — run the cell above again (the model may have asked you to confirm first).")
```

## The check it must pass

```python
# ✅ TODO 16 check — Approve or reject the outbound action
if pending:
    decided = [p for p in agent.list_approval_proposals() if p["proposal_id"] == pending[0]["proposal_id"]]
    assert decided and decided[0].get("status") != "pending", "The proposal is still pending — approve or reject it"
    if decision == "y":
        assert outcome.ok and outcome.consumed, "resume_approval should run the tool once"
        assert OUTBOX_FILE.exists(), "The approved message should be in outbox.json"
    wu.ok(f"Decision recorded ({decided[0].get('status')}). Nothing outbound happened without you.")
else:
    print("⚠️  No proposal was created; rerun 6.5.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
