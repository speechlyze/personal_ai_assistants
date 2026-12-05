# 🧩 TODO 9 — Research yourself and remember what's new

This is prompt design for an agent that has both reach (`open_web_page`, `internet_search`) and recall (`remember`, `update_persona`). Your prompt decides whether it uses them well.

### What to implement
1. Build `RESEARCH_PROMPT` as an f-string that:
   - says who you are (`OWNER_NAME`) and lists your links (`sources`),
   - tells the agent to **read each one with `open_web_page`**,
   - asks for **three bullets**, each ending with **the link it came from**,
   - asks it to **save what's new with `remember`**, one fact per call, link included,
   - asks it to **update its persona background with `update_persona`** (third person, under 600 characters).

   In the `else` branch (no links), ask it to search for one recent development relevant to your work, cite it, and remember it.
2. Run it in the owner conversation: `agent.run(RESEARCH_PROMPT, memory_id=OWNER_MEMORY_ID)`.

> 💡 Name tools explicitly. "Read each one with open_web_page" gets a page read; "look me up" gets whatever the model feels like.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 9 check** cell:

```python
persona_before_web = wu.stored_persona(agent).get("background", "")

if PROFILE_URLS:
    sources = "\n".join(f"- {url}" for url in PROFILE_URLS)
    RESEARCH_PROMPT = (
        f"I'm {OWNER_NAME}, your owner. These are my public profiles:\n{sources}\n\n"
        "1. Read each one with open_web_page.\n"
        "2. Tell me, in three bullets, who I am and what I've been talking about lately. "
        "End each bullet with the link it came from.\n"
        "3. Save the facts that are new to you with remember — one fact per call, with the link it came from.\n"
        "4. Update your persona background with update_persona so it combines what you already knew with what "
        "you read: two or three sentences, third person, under 600 characters."
    )
else:
    RESEARCH_PROMPT = (
        f"I'm {OWNER_NAME}, your owner. Search the web for one recent, public development relevant to the work "
        "I told you about. Tell me about it in three bullets, each ending with its link, and save what matters "
        "with remember, including the link."
    )

research_reply = agent.run(RESEARCH_PROMPT, memory_id=OWNER_MEMORY_ID)
agent.wait_for_memory_upkeep(60)
wu.show_reply(research_reply, AGENT_NAME)
```

## The check it must pass

```python
# ✅ TODO 9 check — Research yourself and remember what's new
assert isinstance(RESEARCH_PROMPT, str) and OWNER_NAME in RESEARCH_PROMPT, "RESEARCH_PROMPT should be a string that names you"
if PROFILE_URLS:
    assert all(url in RESEARCH_PROMPT for url in PROFILE_URLS), "Include every profile URL in the prompt"
    assert "open_web_page" in RESEARCH_PROMPT, "Name the tool in the prompt: open_web_page"
assert "remember" in RESEARCH_PROMPT, "Ask the agent to remember what it finds"
assert isinstance(research_reply, str) and research_reply.strip(), "The agent should have replied"
wu.ok("Research done — and remembered.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
