"""Display and input plumbing for the personal networking agent workshop.

Nothing in this file builds the agent. Every MemoRizz call that matters
(the MemAgent, Tavily, the filesystem memory, voice, Sentry, prospection and
publishing) is written out in the notebook, where you can read it. This file
only asks you questions, prints what the agent stored in a readable form and
starts the local browser pages.
"""

from __future__ import annotations

import html
import json
import os
import re
import socket
import subprocess
import sys
import time
from getpass import getpass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence
from urllib.parse import urlencode, urlsplit

try:  # The notebook always has IPython; plain Python falls back to print.
    from IPython.display import HTML, Audio, Markdown, display
except Exception:  # pragma: no cover - only outside Jupyter
    HTML = Markdown = Audio = None

    def display(obj: Any) -> None:  # type: ignore[no-redef]
        print(obj)


# --------------------------------------------------------------------------
# Running the notebook without a person at the keyboard
# --------------------------------------------------------------------------
# Set WORKSHOP_AUTOPILOT=1 to run every cell unattended (CI, a dry run before
# the workshop). Questions then take their answer from the environment
# variable named for them, or their default, and the chat loop plays a script.
AUTOPILOT = os.getenv("WORKSHOP_AUTOPILOT", "").strip().lower() in {"1", "true", "yes"}


def md(text: str) -> None:
    """Show Markdown in the notebook (plain text outside it)."""
    display(Markdown(text) if Markdown else text)


def ok(message: str) -> None:
    print(f"✅ {message}")


def note(message: str) -> None:
    print(f"ℹ️  {message}")


def ask(
    question: str,
    *,
    example: Optional[str] = None,
    env: Optional[str] = None,
    default: str = "",
    secret: bool = False,
    validate: Optional[Callable[[str], Optional[str]]] = None,
    attempts: int = 3,
) -> str:
    """Ask the person running the notebook a question.

    The environment variable ``env`` answers first, so a value you put in
    ``.env`` or a Codespaces secret is never asked for again. ``validate``
    returns an error message for a bad answer, or None when it is fine.
    An empty answer gives ``default``.
    """
    if env and os.getenv(env, "").strip():
        value = os.environ[env].strip()
        shown = "•" * 8 if secret else value
        print(f"{question}: {shown}   (from ${env})")
        return value
    if AUTOPILOT:
        print(f"{question}: {default or '(skipped)'}   (autopilot)")
        return default

    prompt = question
    if example:
        prompt += f"\n   e.g. {example}"
    if default:
        prompt += f"\n   [press Enter for: {default}]"
    prompt += "\n> "
    for _ in range(max(1, attempts)):
        try:
            raw = getpass(prompt) if secret else input(prompt)
        except Exception:  # no stdin (nbclient, a script): take the default
            print(f"{question}: {default or '(skipped)'}   (no input available)")
            return default
        value = (raw or "").strip() or default
        problem = validate(value) if (validate and value) else None
        if not problem:
            return value
        print(f"   ⚠️  {problem}")
    print("   Moving on without it.")
    return default


# What each key looks like, so a paste into the wrong box is caught early.
_KEY_SHAPES = {
    "OPENAI_API_KEY": (lambda v: v.startswith("sk-"), "OpenAI keys start with sk-"),
    "TAVILY_API_KEY": (lambda v: v.startswith("tvly-"), "Tavily keys start with tvly-"),
    "LIVEKIT_URL": (lambda v: v.startswith(("wss://", "https://")), "the LiveKit URL looks like wss://<your-project>.livekit.cloud"),
    "LIVEKIT_API_KEY": (lambda v: v.startswith("API"), "LiveKit API keys start with API"),
    "SENTRY_DSN": (lambda v: v.startswith(("https://", "http://")) and "@" in v, "a Sentry DSN looks like https://<key>@o<org>.ingest.sentry.io/<project>"),
    "MEMORIZZ_CLOUD_KEY": (lambda v: v.startswith("wk_"), "workshop keys start with wk_"),
}
_SKIPPED_KEYS: set = set()


def ensure_key(name: str, *, why: str, where: str, required: bool = True, fallback: Optional[str] = None) -> bool:
    """Make sure the environment variable ``name`` holds a key.

    Asks for it (hidden input) when it is missing. Keys live in this kernel's
    environment only; nothing is written to disk. An optional key you skipped
    once is not asked for again. ``fallback`` (the workshop's backup key) is
    used when you press Enter.
    """
    if os.getenv(name, "").strip():
        ok(f"{name} found in the environment.")
        return True
    if not required and name in _SKIPPED_KEYS:
        note(f"{name} skipped earlier; the parts that need it will explain what they skip.")
        return False
    if fallback:
        label = "press Enter to use the workshop's backup key"
    else:
        label = "required" if required else "optional, press Enter to skip"
    value = ask(f"{name} ({label}) — {why}. Get one at {where}", secret=True)
    if not value and fallback:
        os.environ[name] = fallback
        note(
            f"Using the workshop's backup {name} for now. Everyone in the room shares it, "
            "and it's switched off after the session: switch to your own key before you go."
        )
        return True
    if value:
        shape = _KEY_SHAPES.get(name)
        if shape and not shape[0](value):
            note(f"That doesn't look like a {name}: {shape[1]}. Using it anyway — rerun this cell to change it.")
        os.environ[name] = value
        ok(f"{name} set for this session.")
        return True
    if required:
        raise RuntimeError(f"{name} is required for this workshop: {why}.")
    _SKIPPED_KEYS.add(name)
    note(f"{name} not set; the parts that need it will explain what they skip.")
    return False


def key_status(keys: Dict[str, str]) -> Dict[str, bool]:
    """Which keys this environment already has. Never shows a value."""
    present = {name: bool(os.getenv(name, "").strip()) for name in keys}
    rows = [
        f"| `{name}` | {'✅ already set' if present[name] else ('🔑 workshop backup ready' if name in _WORKSHOP_BACKUP else '⬜ not set yet')} | {used_for} |"
        for name, used_for in keys.items()
    ]
    md("| key | status | used for |\n|---|---|---|\n" + "\n".join(rows))
    return present


_WORKSHOP_BACKUP: Dict[str, str] = {}


def workshop_backup(name: str) -> Optional[str]:
    """The workshop's backup value for ``name``, if the keys were unlocked."""
    return _WORKSHOP_BACKUP.get(name)


def _open_locked(locked: Dict[str, Any], passphrase: str) -> Dict[str, str]:
    import base64
    import hashlib

    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "cryptography>=42"])
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag

    kdf = locked["kdf"]
    header = {key: locked[key] for key in ("format", "kdf", "cipher", "names", "expires", "created")}
    key = hashlib.scrypt(
        passphrase.encode("utf-8"),
        salt=base64.b64decode(kdf["salt"]),
        n=int(kdf["n"]),
        r=int(kdf["r"]),
        p=int(kdf["p"]),
        maxmem=256 * 1024 * 1024,
        dklen=32,
    )
    try:
        plaintext = AESGCM(key).decrypt(
            base64.b64decode(locked["nonce"]),
            base64.b64decode(locked["ciphertext"]),
            json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8"),
        )
    except InvalidTag:
        raise ValueError("wrong passphrase") from None
    return json.loads(plaintext)


def unlock_workshop_keys(path: Path) -> List[str]:
    """Unlock the host's shared keys (``workshop_keys.locked``) with the
    passphrase announced in the room. Shared keys go into this kernel's
    environment (never over a key you already set); backup keys wait in
    memory until a cell asks for them. Nothing is written to disk."""
    from datetime import date

    path = Path(path)
    if not path.exists():
        note("No workshop keys in this folder — use your own keys below.")
        return []
    locked = json.loads(path.read_text())
    names = locked.get("names") or {}
    shared, backup = list(names.get("shared") or []), list(names.get("backup") or [])
    expires = str(locked.get("expires") or "")
    if expires and date.today().isoformat() > expires:
        note(f"The workshop keys were switched off after {expires}. Use your own keys below.")
        return []
    if all(os.getenv(name) for name in shared + backup):
        ok("Every workshop key is already set in your environment; nothing to unlock.")
        return []
    from_env = bool(os.getenv("WORKSHOP_PASSPHRASE", "").strip())
    values = None
    for _ in range(3):
        passphrase = ask(
            "Workshop passphrase (your host announces it; press Enter to skip)",
            env="WORKSHOP_PASSPHRASE",
            secret=True,
        )
        if not passphrase:
            note("Skipped: the cells below ask for your own keys instead.")
            return []
        try:
            values = _open_locked(locked, passphrase)
            break
        except ValueError:
            note("That passphrase didn't open the workshop keys." + ("" if from_env else " Try again."))
            if from_env:
                return []
    if values is None:
        return []
    loaded = []
    for name in shared:
        if values.get(name) and not os.getenv(name):
            os.environ[name] = values[name]
            loaded.append(name)
    for name in backup:
        if values.get(name):
            _WORKSHOP_BACKUP[name] = values[name]
    parts = []
    if loaded:
        parts.append("set " + ", ".join(loaded))
    if _WORKSHOP_BACKUP:
        parts.append("a backup " + ", ".join(sorted(_WORKSHOP_BACKUP)) + " is ready if you need it")
    ok("Workshop keys unlocked: " + ("; ".join(parts) or "you already had all of them") + f". They work until {expires or 'the host switches them off'}.")
    return loaded


def load_dotenv_file(path: Path) -> None:
    """Load KEY=value lines from ``path`` without overriding what is set."""
    if not path.exists():
        return
    try:
        from dotenv import dotenv_values
    except ImportError:  # memorizz depends on python-dotenv, so rare
        return
    loaded = []
    for key, value in (dotenv_values(path) or {}).items():
        if value and not os.getenv(key):
            os.environ[key] = value
            loaded.append(key)
    if loaded:
        note(f"Loaded {', '.join(sorted(loaded))} from {path.name}")


# --------------------------------------------------------------------------
# Profile links
# --------------------------------------------------------------------------
def check_linkedin(url: str) -> Optional[str]:
    parts = urlsplit(url if "://" in url else f"https://{url}")
    if "linkedin.com" not in parts.netloc or not parts.path.startswith("/in/"):
        return "That doesn't look like a LinkedIn profile (https://www.linkedin.com/in/<handle>/)."
    return None


def check_x(url: str) -> Optional[str]:
    parts = urlsplit(url if "://" in url else f"https://{url}")
    if parts.netloc.replace("www.", "") not in {"x.com", "twitter.com"}:
        return "That doesn't look like an X profile (https://x.com/<handle>)."
    if not parts.path.strip("/"):
        return "Add your handle: https://x.com/<handle>."
    return None


def check_urls(text: str) -> Optional[str]:
    for item in split_urls(text):
        parts = urlsplit(item)
        if parts.scheme not in {"http", "https"} or not parts.netloc:
            return f"{item!r} is not a full link (start it with https://)."
    return None


def normalise_url(url: str) -> str:
    url = (url or "").strip()
    if url and "://" not in url:
        url = "https://" + url
    return url


def split_urls(text: str) -> List[str]:
    return [normalise_url(part) for part in re.split(r"[,\s]+", text or "") if part.strip()]


# --------------------------------------------------------------------------
# Showing what the agent said and did
# --------------------------------------------------------------------------
class TodoNotDone(Exception):
    """Raised by todo() while a TODO cell still has blanks. Shown without a traceback."""

    def _render_traceback_(self):  # IPython shows just this message
        return [str(self)]


def todo(num: int, source: Optional[str] = None) -> None:
    """Stop a student TODO cell, with a pointer, while it still has `...` blanks.

    The student notebook calls ``wu.todo(N)`` at the top of each TODO cell. It
    reads the running cell's source and raises if any ``...`` is left in the
    code (comments and strings don't count), so a half-finished cell stops
    with a clear message instead of a confusing error deep inside a library.
    """
    import io
    import tokenize

    if source is None:
        try:
            from IPython import get_ipython

            source = get_ipython().user_ns["In"][-1]
        except Exception:
            return
    lines = set()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(source).readline):
            if tok.type == tokenize.OP and tok.string == "...":
                lines.add(tok.start[0])
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return
    if not lines:
        return
    text = source.splitlines()
    shown = "\n".join(f"    line {n}: {text[n - 1].strip()}" for n in sorted(lines))
    raise TodoNotDone(
        f"🧩 TODO {num} isn't finished yet — replace each `...` in this cell:\n{shown}\n\n"
        f"The hints are just above this cell; the full solution is in docs/todo{num}.md."
    )


def show_reply(text: Any, who: str = "Agent") -> None:
    body = str(text or "").strip() or "(no reply)"
    paused = _approval_pause(body)
    if paused:
        md(
            f"**⏸️ {who} paused for your approval.** It wants to run `{paused.get('tool_name')}` "
            f"(proposal `{paused.get('proposal_id')}`) with exactly these arguments — nothing has run yet:\n\n"
            + _table(["argument", "value"], (paused.get("arguments") or {}).items(), limit=400)
        )
        return
    quoted = "\n".join(f"> {line}" if line.strip() else ">" for line in body.splitlines())
    md(f"**🤖 {who}:**\n\n{quoted}")


def _approval_pause(body: str) -> Optional[Dict[str, Any]]:
    """The proposal, when a reply is MemoRizz's 'approval required' pause."""
    if not body.startswith("{") or "approval_required" not in body:
        return None
    try:
        data = json.loads(body)
    except Exception:
        return None
    if data.get("status") == "approval_required" or data.get("error_code") == "approval_required":
        return data.get("proposal") or {}
    return None


def _clip(value: Any, limit: int = 160) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _cell(value: Any, limit: int = 160) -> str:
    return _clip(value, limit).replace("|", "\\|")


def _table(headers: Sequence[str], rows: Iterable[Sequence[Any]], limit: int = 160) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for row in rows:
        out.append("| " + " | ".join(_cell(v, limit) for v in row) + " |")
    return "\n".join(out)


def persona_fields(agent: Any) -> Dict[str, Any]:
    """The agent's persona as it is now (the agent may have rewritten it)."""
    manager = getattr(agent, "persona_manager", None)
    persona = None
    if manager is not None:
        persona = getattr(manager, "current_persona", None) or getattr(
            manager, "configuration_persona", None
        )
    if persona is None:
        persona = getattr(agent, "persona", None)
    if persona is None:
        return {}
    fields = {}
    for key in ("name", "role", "goals", "background", "version"):
        value = getattr(persona, key, None)
        if hasattr(value, "value"):
            value = value.value
        if value not in (None, ""):
            fields[key] = value
    return fields


def stored_persona(agent: Any) -> Dict[str, Any]:
    """The persona as saved in the memory store (reads the store, not the object)."""
    from memorizz import MemoryType

    name = getattr(agent, "name", None)
    rows = _rows(agent.memory_provider, MemoryType.PERSONAS)
    rows = [r for r in rows if r.get("name") == name] or rows
    rows.sort(key=lambda r: (r.get("version") or 0, str(r.get("updated_at") or "")))
    return rows[-1] if rows else persona_fields(agent)


def _rows(provider: Any, memory_type: Any) -> List[Dict[str, Any]]:
    try:
        return list(provider.list_all(memory_type) or [])
    except Exception:
        return []


_MEMORY_NOTES = {
    "conversation_memory": "every message, reply and tool call, per conversation",
    "entity_memory": "facts about people and organisations, as named attributes",
    "personas": "who the agent is: role, goals, background (versioned)",
    "knowledge_base": "longer documents and durable facts",
    "workflow_memory": "how it solved past tasks (procedural memory)",
    "tool_log": "full tool results, kept out of the prompt",
    "summaries": "compressed older conversation",
    "prospects": "what it thinks you'll need next (never recalled as fact)",
    "shared_memory": "traces and outcomes from each turn",
    "toolbox": "the tools it can call, indexed by meaning",
    "agents": "the agent's own saved configuration",
}


def show_store_tree(root: Path, limit: int = 3) -> None:
    """Show the memory folder as the files it really is."""
    root = Path(root)
    if not root.exists():
        note(f"{root} does not exist yet.")
        return
    lines = [f"{root.name}/"]
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        files = sorted(f for f in folder.iterdir() if f.suffix == ".json" and f.name != "index.json")
        if not files:
            continue
        lines.append(f"├── {folder.name}/  ({len(files)} file{'s' if len(files) != 1 else ''})")
        for f in files[:limit]:
            lines.append(f"│   ├── {f.name[:70]}")
        if len(files) > limit:
            lines.append(f"│   └── … {len(files) - limit} more")
    md("```text\n" + "\n".join(lines) + "\n```")


def show_memory(agent: Any, memory_id: Optional[str] = None, limit: int = 8) -> None:
    """Print what the agent has stored, by memory type."""
    from memorizz import MemoryType

    provider = agent.memory_provider
    counts = []
    for memory_type in MemoryType:
        rows = _rows(provider, memory_type)
        if rows:
            counts.append((memory_type.value, len(rows), _MEMORY_NOTES.get(memory_type.value, "")))
    md("#### 🗂️ What is in the store\n\n" + _table(["memory type", "records", "holds"], counts))

    persona = stored_persona(agent)
    if persona:
        md(
            "#### 🪪 Persona (who the agent is)\n\n"
            + _table(
                ["field", "value"],
                [(k, persona.get(k)) for k in ("name", "role", "goals", "background", "version") if persona.get(k) not in (None, "")],
                limit=600,
            )
        )

    entities = _rows(provider, MemoryType.ENTITY_MEMORY)
    if memory_id:
        entities = [e for e in entities if e.get("memory_id") in (memory_id, None)] or entities
    if entities:
        rows = []
        for entity in entities[: limit * 2]:
            for attr in entity.get("attributes") or []:
                confidence = attr.get("confidence")
                rows.append(
                    (
                        f"{entity.get('name')} ({entity.get('entity_type') or '?'})",
                        attr.get("name"),
                        attr.get("value"),
                        f"{confidence:.2f}" if isinstance(confidence, (int, float)) else "",
                    )
                )
        md("#### 👤 Entity memory (facts about people and things)\n\n" + _table(["entity", "attribute", "value", "confidence"], rows[: limit * 4]))

    kb = _rows(provider, MemoryType.KNOWLEDGE_BASE)
    if kb:
        md(
            "#### 📚 Knowledge base\n\n"
            + _table(["content"], [(r.get("content") or r.get("text") or r,) for r in kb[-limit:]], limit=300)
        )

    convo = _rows(provider, MemoryType.CONVERSATION_MEMORY)
    if memory_id:
        convo = [r for r in convo if r.get("memory_id") == memory_id]
    convo.sort(key=lambda r: str(r.get("timestamp") or ""))
    if convo:
        rows = []
        for r in convo[-limit:]:
            content = r.get("content") or ""
            if r.get("role") == "tool":
                try:
                    content = f"[{json.loads(content).get('tool_name')}] " + content
                except Exception:
                    pass
            rows.append((r.get("role"), content))
        md(f"#### 💬 Conversation memory (last {len(rows)} of {len(convo)} in `{memory_id or 'all'}`)\n\n" + _table(["role", "content"], rows, limit=220))


def show_tool_calls(agent: Any, last: int = 8, wait: float = 5.0) -> List[str]:
    """The tools the agent called in its last turn, in order, from that turn's trace.

    Returns the tool names, so a cell can check what happened.
    """
    root = (agent.get_trace_context() or {}).get("root_trace_id")
    bundle = None
    deadline = time.time() + wait
    while root and bundle is None and time.time() < deadline:
        bundle = _trace_bundle(agent, root)
        if bundle is None:
            time.sleep(0.5)
    if not bundle:
        note("No traced turn to show yet.")
        return []
    calls: Dict[str, Dict[str, Any]] = {}
    order: List[str] = []
    for event in bundle.get("events") or []:
        kind = event.get("trace_kind")
        call_id = event.get("tool_call_id") or f"{event.get('tool_name')}-{len(order)}"
        if kind == "tool_call":
            if call_id not in calls:
                order.append(call_id)
            calls.setdefault(call_id, {})["name"] = event.get("tool_name")
            calls[call_id]["arguments"] = event.get("content") or ""
        elif kind == "tool_result":
            if call_id not in calls:
                order.append(call_id)
                calls[call_id] = {"name": event.get("tool_name"), "arguments": ""}
            ok_flag = str(event.get("success", event.get("status") == "success")).lower() in {"true", "1"}
            calls[call_id]["ok"] = "✅" if ok_flag else "❌"
            try:
                calls[call_id]["ms"] = f"{float(event.get('duration_ms')):,.0f} ms"
            except (TypeError, ValueError):
                calls[call_id]["ms"] = ""
            calls[call_id]["result"] = event.get("content") or ""
    if not order:
        note("That turn called no tools — the model answered from what was already in its context.")
        return []
    rows = [calls[c] for c in order][:last]
    md(
        f"#### 🔧 Tool calls in the last turn ({len(order)})\n\n"
        + _table(
            ["#", "tool", "arguments", "ok", "time", "result (start)"],
            [(i, r.get("name"), r.get("arguments"), r.get("ok", "…"), r.get("ms", ""), r.get("result", "")) for i, r in enumerate(rows, 1)],
            limit=120,
        )
    )
    return [calls[c].get("name") for c in order]


def _trace_bundle(agent: Any, root_trace_id: str) -> Optional[Dict[str, Any]]:
    from memorizz import MemoryType

    for row in reversed(_rows(agent.memory_provider, MemoryType.SHARED_MEMORY)):
        if row.get("record_type") != "observability_trace_bundle":
            continue
        try:
            bundle = json.loads(row.get("content") or "{}")
        except Exception:
            continue
        if bundle.get("root_trace_id") == root_trace_id:
            return bundle
    return None


def show_trace(agent: Any, wait: float = 5.0) -> Optional[Dict[str, Any]]:
    """Show MemoRizz's own trace of the agent's last turn as a span table."""
    context = agent.get_trace_context() or {}
    root = context.get("root_trace_id")
    if not root:
        note("No turn traced yet: run the agent first.")
        return None
    bundle = None
    deadline = time.time() + wait
    while bundle is None and time.time() < deadline:
        bundle = _trace_bundle(agent, root)
        if bundle is None:
            time.sleep(0.5)
    if bundle is None:
        note(f"Trace {root} is not written yet; run this cell again in a moment.")
        return None
    rows = []
    tokens = 0
    for event in bundle.get("events") or []:
        title = event.get("title") or ""
        if title == "Memory prompt usage" or event.get("status") == "started" and event.get("trace_kind") in {"tool_call", "model_call"}:
            continue  # bookkeeping rows; each call's result row follows
        try:
            duration = f"{float(event.get('duration_ms')):,.0f} ms"
        except (TypeError, ValueError):
            duration = ""
        try:
            tokens += int(float(event.get("total_tokens") or 0))
        except (TypeError, ValueError):
            pass
        rows.append(
            (
                event.get("trace_kind") or "",
                title,
                event.get("status") or "",
                duration,
                event.get("tool_name") or event.get("model") or "",
                event.get("total_tokens") or "",
            )
        )
    md(
        f"#### 🔭 Trace `{root}` — {len(rows)} events, {tokens:,} model tokens, "
        f"tools: {', '.join(bundle.get('tool_names') or []) or 'none'}\n\n"
        + _table(["kind", "step", "status", "duration", "model / tool", "tokens"], rows)
    )
    return bundle


def show_capabilities(agent: Any, only: Optional[Iterable[str]] = None) -> Dict[str, int]:
    """Each tool's risk tier, as the prospection loop computes it."""
    from memorizz.prospection import CapabilityCatalog

    labels = {0: "Tier 0 · read-only", 1: "Tier 1 · reversible write", 2: "Tier 2 · needs approval"}
    wanted = set(only) if only else None
    tiers: Dict[str, int] = {}
    rows = []
    for entry in CapabilityCatalog.from_agent(agent).tools:
        if wanted and entry.name not in wanted:
            continue
        tiers[entry.name] = int(entry.risk_tier)
        rows.append((entry.name, labels.get(int(entry.risk_tier), entry.risk_tier), entry.description))
    md("#### 🛡️ Risk tiers (computed from the tool declarations, never by the model)\n\n" + _table(["tool", "tier", "description"], rows, limit=110))
    return tiers


def show_prospects(prospects: Sequence[Any], title: str = "Prospects") -> None:
    if not prospects:
        note("No prospects yet.")
        return
    rows = []
    for p in prospects:
        rows.append(
            (
                p.title or p.predicted_situation,
                getattr(p, "risk_label", p.risk_tier),
                f"{p.score:.2f}",
                f"{p.confidence:.2f}",
                p.status,
                len(p.source_memory_ids or []),
            )
        )
    md(f"#### 🔮 {title}\n\n" + _table(["prospect", "risk", "score", "confidence", "status", "sources cited"], rows))
    for p in prospects[:3]:
        action = p.proposed_action or {}
        md(
            f"**{p.title}**  \n"
            f"*Predicted situation:* {_clip(p.predicted_situation, 300)}  \n"
            f"*Proposed action:* {_clip(action.get('description') or action, 300)}  \n"
            f"*Why it scored {p.score:.2f}:* confidence {p.confidence:.2f}, cites {len(p.source_memory_ids or [])} memory record(s)"
        )


def chat_loop(
    agent: Any,
    *,
    memory_id: str,
    scripted: Sequence[str] = (),
    max_turns: int = 12,
    speak: bool = False,
) -> List[Dict[str, str]]:
    """Talk to the agent from the notebook. An empty line (or 'exit') stops."""
    turns: List[Dict[str, str]] = []
    if AUTOPILOT:
        messages: Iterable[str] = list(scripted)
    else:
        messages = _typed_messages(max_turns)
    for message in messages:
        print(f"\n🧑 You: {message}")
        reply = agent.run(message, memory_id=memory_id)
        show_reply(reply, getattr(agent, "name", "Agent"))
        if speak:
            try:
                play_audio(agent.speak(str(reply)))
            except Exception as exc:  # voice is optional here
                note(f"Couldn't speak the reply: {exc}")
        turns.append({"you": message, "agent": str(reply)})
    print(f"\nChat ended after {len(turns)} turn(s).")
    return turns


def _typed_messages(max_turns: int):
    for _ in range(max_turns):
        try:
            message = input("🧑 You (Enter on an empty line to stop) > ").strip()
        except Exception:
            return
        if not message or message.lower() in {"exit", "quit", "stop", "done"}:
            return
        yield message


def play_audio(audio: Any, autoplay: bool = False) -> None:
    """Play a VoiceAudio (bytes + mime type) in the notebook."""
    if Audio is None:
        print(f"[{getattr(audio, 'mime_type', 'audio')} · {len(audio.data):,} bytes]")
        return
    widget = Audio(data=audio.data, autoplay=autoplay)
    widget.mimetype = getattr(audio, "mime_type", None) or "audio/wav"
    display(widget)


# --------------------------------------------------------------------------
# Browser pages: the local MemoRizz playground and the Simuground
# --------------------------------------------------------------------------
_CODESPACE_ENV_FILE = Path("/workspaces/.codespaces/shared/.env")


def _codespace_value(name: str) -> str:
    """A Codespaces variable. Not every process inherits them (an SSH session
    doesn't), so fall back to the file Codespaces keeps them in, reading only
    the one name asked for."""
    value = os.getenv(name, "").strip()
    if value:
        return value
    try:
        for line in _CODESPACE_ENV_FILE.read_text().splitlines():
            key, _, raw = line.partition("=")
            if key.strip() == name:
                return raw.strip().strip('"')
    except OSError:
        pass
    return ""


def in_codespace() -> bool:
    return bool(_codespace_value("CODESPACE_NAME")) or os.getenv("CODESPACES") == "true"


def public_url(port: int, path: str = "/") -> str:
    """The address of a local port as your browser reaches it."""
    name = _codespace_value("CODESPACE_NAME")
    domain = _codespace_value("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN") or "app.github.dev"
    if name:
        return f"https://{name}-{port}.{domain}{path}"
    return f"http://127.0.0.1:{port}{path}"


def _port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _ui_healthy(port: int) -> bool:
    from urllib.request import urlopen

    try:
        with urlopen(f"http://127.0.0.1:{port}/healthz", timeout=2) as response:  # noqa: S310 - our own local UI
            return response.status == 200
    except Exception:
        return False


def open_in_browser(url: str) -> bool:
    """Open a page in your browser. Locally that's your default browser; in a
    Codespace, VS Code opens forwarded ports itself (and $BROWSER, when the
    kernel has it, hands the link to your local browser)."""
    if AUTOPILOT:
        return False
    try:
        import webbrowser

        return bool(webbrowser.open(url, new=2))
    except Exception:
        return False


def start_local_ui(
    store_dir: Path,
    agent_id: Optional[str] = None,
    port: Optional[int] = None,
    log_dir: Optional[Path] = None,
    open_browser: bool = True,
) -> Optional[str]:
    """Start the MemoRizz UI on this agent's store (once), open the agent's
    Playground in your browser, and return its address.

    The UI reads the same folder the notebook writes, so your agent, its
    memory and its traces show up there, and its Playground can talk to it
    (including a live voice call with the waveform button).
    """
    from urllib.parse import quote

    port = int(port or os.getenv("WORKSHOP_UI_PORT", "8765"))
    path = f"/agents/{quote(agent_id, safe='')}/playground" if agent_id else "/playground"
    url = public_url(port, path)
    if _ui_healthy(port):
        ok(f"MemoRizz playground already running on port {port}.")
    elif _port_open(port):
        note(
            f"Port {port} is busy with something that isn't the MemoRizz UI. "
            "Set WORKSHOP_UI_PORT to a free port (e.g. 8775) and run this cell again."
        )
        return None
    else:
        log_dir = Path(log_dir or Path(store_dir).parent / ".memorizz_home")
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "ui.log"
        command = [
            sys.executable,
            "-m",
            "memorizz",
            "ui",
            "--backend",
            "filesystem",
            "--path",
            str(Path(store_dir).resolve()),
            "--port",
            str(port),
            "--host",
            "0.0.0.0" if in_codespace() else "127.0.0.1",
            "--no-open",
        ]
        with open(log_file, "ab") as log:
            subprocess.Popen(  # noqa: S603 - our own command line
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                env=dict(os.environ),
                start_new_session=True,
            )
        for _ in range(120):
            if _ui_healthy(port):
                break
            time.sleep(0.5)
        else:
            note(f"The playground did not start within 60 s. Its log: {log_file}")
            return None
        ok(f"MemoRizz playground is up on port {port}.")
    if open_browser and open_in_browser(url):
        ok("Opened it in your browser.")
    elif in_codespace() and not AUTOPILOT:
        note(
            "In a Codespace the tab opens by itself the first time port "
            f"{port} is forwarded. If it didn't, use the link below or the Ports panel."
        )
    return url


def link(label: str, url: str) -> None:
    """A clickable link (opens in a new tab)."""
    if HTML is None:
        print(f"{label}: {url}")
        return
    display(
        HTML(
            f'<a href="{html.escape(url)}" target="_blank" rel="noopener" '
            f'style="font-weight:600;color:#00f5ff">{html.escape(label)} ↗</a>'
            f' <code style="color:#999">{html.escape(url[:90])}{"…" if len(url) > 90 else ""}</code>'
        )
    )


def livekit_call_url(details: Dict[str, Any]) -> str:
    """A LiveKit Meet link that joins the agent's voice room in a browser tab."""
    query = urlencode({"liveKitUrl": details["server_url"], "token": details["participant_token"]})
    return f"https://meet.livekit.io/custom?{query}"
