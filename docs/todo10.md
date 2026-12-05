# 🧩 TODO 10 — Give your agent a voice

`agent.with_voice(enabled, config=...)` switches voice on and picks the provider: `{"provider": "livekit"}` (the default), `"openai"`, `"elevenlabs"` or `"vapi"`. Optional keys tune it: `voice`, `tts_model`, `stt_model`, `language`, `speed`.

`agent.voice_status()` reports whether the provider is **ready** and what it can do (`tts`, `stt`, `realtime`), or names what's missing (`problem`). Credentials are never saved with the agent — they're read from the environment.

### What to implement
```python
agent.with_voice(True, config={"provider": VOICE_PROVIDER})
voice_status = agent.voice_status()
```

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 10 check** cell:

```python
agent.with_voice(True, config={"provider": VOICE_PROVIDER})
voice_status = agent.voice_status()
print({k: voice_status.get(k) for k in ("provider", "ready", "tts", "stt", "realtime", "problem")})
```

## The check it must pass

```python
# ✅ TODO 10 check — Give your agent a voice
assert voice_status.get("enabled"), "Voice should be enabled"
assert voice_status.get("provider") == VOICE_PROVIDER
assert voice_status.get("ready"), f"Voice isn't ready: {voice_status.get('problem')}"
wu.ok(f"{AGENT_NAME} has a voice ({VOICE_PROVIDER}).")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
