# 🧩 TODO 11 — Speak, listen and take a spoken turn

Voice in MemoRizz is turn by turn or live. Turn by turn needs three methods:

- `agent.speak(text)` → a `VoiceAudio` with `.data` (bytes) and `.mime_type`.
- `agent.listen(audio_bytes, mime_type)` → the transcript as text.
- `agent.run_voice(audio_bytes, mime_type, memory_id=...)` → a dict with `heard` (transcript), `text` (the agent's answer from a normal `run()`) and `audio` (that answer, spoken).

### What to implement
1. `audio = agent.speak(intro)` and `heard = agent.listen(audio.data, audio.mime_type)`.
2. `turn = agent.run_voice(question.data, question.mime_type, memory_id=OWNER_MEMORY_ID)`.

> 💡 `run_voice` passes extra keywords to `run()`, so a spoken turn uses the same memory, tools and traces as a typed one. Voice is an interface, not a separate agent.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 11 check** cell:

```python
intro = agent.run(
    "In two sentences, introduce yourself the way you would to another person's agent at a meetup.",
    memory_id=OWNER_MEMORY_ID,
)
wu.show_reply(intro, AGENT_NAME)

audio = agent.speak(intro)
wu.play_audio(audio)
heard = agent.listen(audio.data, audio.mime_type)
print("🎧 Heard back:", heard)

question = agent.speak("What should I focus on at my next meetup?")
turn = agent.run_voice(question.data, question.mime_type, memory_id=OWNER_MEMORY_ID)
print("🎧 It heard:", turn["heard"])
wu.show_reply(turn["text"], AGENT_NAME)
if turn.get("audio"):
    wu.play_audio(turn["audio"])
```

## The check it must pass

```python
# ✅ TODO 11 check — Speak, listen and take a spoken turn
assert audio is not None and len(audio.data) > 1000, "speak() should return audio bytes"
assert isinstance(heard, str) and heard.strip(), "listen() should return the transcript"
assert isinstance(turn, dict) and turn.get("heard") and turn.get("text"), "run_voice() should return heard + text"
wu.ok("Voice round trip works.")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
