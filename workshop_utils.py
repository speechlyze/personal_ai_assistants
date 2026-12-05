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


def todo(num: int, source: Optional[str] = None, *, skip: bool = False) -> None:
    """Stop a student TODO cell, with a pointer, while it still has `...` blanks.

    ``skip=True`` lets a TODO the learner may leave out (publishing) run as it is.

    The student notebook calls ``wu.todo(N)`` at the top of each TODO cell. It
    reads the running cell's source and raises if any ``...`` is left in the
    code (comments and strings don't count), so a half-finished cell stops
    with a clear message instead of a confusing error deep inside a library.
    """
    import io
    import tokenize

    if skip:
        return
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


# --------------------------------------------------------------------------
# Small helpers for Parts 3, 6 and 8
# --------------------------------------------------------------------------
def next_weekday(day: str = "Thursday", today: Optional[Any] = None) -> str:
    """The next ``day`` after today as a calendar date, e.g. "Thursday 10 December".

    Agents can't see a calendar (MemoRizz doesn't tell the model today's date),
    so the notebook says dates as dates, never "next Thursday"."""
    from datetime import date, timedelta

    names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    today = today or date.today()
    ahead = (names.index(day.strip().lower()) - today.weekday()) % 7 or 7
    when = today + timedelta(days=ahead)
    return f"{when.strftime('%A')} {when.day} {when.strftime('%B')}"


def using_workshop_backup(name: str) -> bool:
    """True when ``name`` holds the workshop's shared backup value."""
    value = os.getenv(name, "").strip()
    return bool(value) and value == (_WORKSHOP_BACKUP.get(name) or "").strip()


def quote(text: Any, limit: int = 700) -> None:
    """Show text as a Markdown quote."""
    body = _clip(text, limit)
    md("\n".join("> " + line for line in body.splitlines() or [""]))


def wait_for_meetings(cloud: Any, minutes: float = 2.0) -> Dict[str, Any]:
    """Poll ``cloud.meetings()`` until your published agent has met someone,
    or ``minutes`` pass. Returns the last answer either way."""
    deadline = time.time() + max(0.0, minutes) * 60
    met = cloud.meetings()
    waited = False
    while not met.get("met") and time.time() < deadline:
        if not waited:
            print(f"Waiting up to {minutes:g} min for a first meeting", end="", flush=True)
            waited = True
        time.sleep(10)
        print(".", end="", flush=True)
        met = cloud.meetings()
    if waited:
        print()
    return met


# LiveKit 1.9 logs a deprecation for an argument MemoRizz 0.17.33 still passes
# (preemptive_generation). It's harmless; hide that one line, nothing else.
import logging as _logging


class _HideLiveKitDeprecation(_logging.Filter):
    def filter(self, record: Any) -> bool:
        return "preemptive_generation is deprecated" not in record.getMessage()


_logging.getLogger("livekit.agents").addFilter(_HideLiveKitDeprecation())


# --------------------------------------------------------------------------
# Memory, drawn: all fourteen kinds of memory MemoRizz keeps, in one picture
# --------------------------------------------------------------------------
# (group, what it holds, colour, [(memory type, label, what it holds, where it fills in)])
MEMORY_KINDS = [
    ("Identity", "who it is", "#00f5ff", [
        ("personas", "Persona", "role, goals, background; in every conversation", "3.2"),
        ("agents", "Agent record", "model, instruction, tools: what load() rebuilds", "3.2"),
    ]),
    ("Episodic", "what happened", "#ff2bd6", [
        ("conversation_memory", "Conversations", "every message and reply, per memory_id", "3.3"),
        ("summaries", "Summaries", "older conversation, compressed", "3.8"),
    ]),
    ("Semantic", "what it knows", "#39ff14", [
        ("knowledge_base", "Knowledge base", "durable facts and notes, found by meaning", "3.3"),
        ("entity_memory", "Entities", "people and organisations, as attributes", "3.3"),
    ]),
    ("Procedural", "how it does things", "#b026ff", [
        ("workflow_memory", "Workflows", "how it solved past tasks, step by step", "3.3"),
        ("skillbox", "Skills", "procedures it follows: yours, or learned", "3.8"),
        ("toolbox", "Toolbox", "the tools it can call, found by meaning", "3.2"),
    ]),
    ("Working", "the task at hand", "#ffb000", [
        ("short_term_memory", "Short-term", "scratch notes for the task in progress", "3.8"),
        ("semantic_cache", "Semantic cache", "answers it gave, keyed by meaning", "3.8"),
    ]),
    ("Operational", "how it ran, what's next", "#ff3355", [
        ("tool_log", "Tool log", "every tool's full output, for audit", "3.3"),
        ("shared_memory", "Traces", "each turn as a trace, with its outcome", "3.3"),
        ("prospects", "Prospects", "what it expects you'll need next", "Part 7"),
    ]),
]


def _latest(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    def when(row: Dict[str, Any]) -> str:
        return str(row.get("updated_at") or row.get("timestamp") or row.get("created_at") or "")

    return sorted(rows, key=when, reverse=True)


def _memory_rows(agent: Any, kind: str) -> List[Dict[str, Any]]:
    from memorizz import MemoryType

    rows = _rows(agent.memory_provider, MemoryType(kind))
    mine = [r for r in rows if r.get("agent_id") in (None, "", agent.agent_id)]
    if kind == "prospects":
        mine = [r for r in mine if r.get("title")]  # the store keeps one bookkeeping row
    return mine


def _memory_samples(kind: str, rows: List[Dict[str, Any]]) -> List[str]:
    rows = _latest(rows)
    if not rows:
        return []
    first = rows[0]
    if kind == "personas":
        return [first.get("role") or "", first.get("background") or ""]
    if kind == "agents":
        model = (first.get("llm_config") or {}).get("model") or ""
        return [f"{first.get('name')} on {model}".strip(), f"{len(first.get('tools') or [])} tools configured"]
    if kind == "conversation_memory":
        threads = sorted({str(r.get("memory_id")) for r in rows if r.get("memory_id")})
        return [f"{len(threads)} memory_id(s): {', '.join(threads[:3])}", f"{first.get('role')}: {first.get('content')}"]
    if kind == "entity_memory":
        out = []
        for row in rows:
            for attr in row.get("attributes") or []:
                out.append(f"{row.get('name')}: {attr.get('name')} = {attr.get('value')}")
        return out[:2]
    if kind == "workflow_memory":
        return [re.sub(r"^Workflow tracking tool usage for:\s*", "", str(first.get("description") or first.get("name") or ""))]
    if kind == "skillbox":
        return [f"{r.get('name')} ({r.get('status')})" for r in rows[:2]]
    if kind == "toolbox":
        return [", ".join(sorted(str(r.get("name")) for r in rows))]
    if kind == "semantic_cache":
        return [f'"{r.get("query") or r.get("query_text")}"' for r in rows[:2]]
    if kind == "tool_log":
        return [f"{r.get('tool_name')} -> {r.get('outcome') or ('ok' if r.get('success') else 'failed')}" for r in rows[:2]]
    if kind == "shared_memory":
        traces = sum(r.get("record_type") == "observability_trace_bundle" for r in rows)
        outcomes = sum(r.get("record_type") == "observability_outcome" for r in rows)
        return [f"{traces} turn trace(s), {outcomes} outcome(s)"]
    if kind == "prospects":
        return [f"{r.get('title')} ({r.get('status')})" for r in rows[:2]]
    return [str(first.get("content") or first.get("text") or "")]


def _wrap(text: Any, width: int, lines: int) -> List[str]:
    words, out, current = str(text or "").split(), [], ""
    for word in words:
        if len(word) > width:
            word = word[: width - 1] + "…"
        if current and len(current) + 1 + len(word) > width:
            out.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        out.append(current)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][: width - 1].rstrip() + "…"
    return out


def _svg_text(x: float, y: float, text: str, *, size: float, fill: str, weight: str = "normal", anchor: str = "start", italic: bool = False) -> str:
    style = ' font-style="italic"' if italic else ""
    return (
        f'<text x="{x:.0f}" y="{y:.0f}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
        f'text-anchor="{anchor}"{style}>{html.escape(text)}</text>'
    )


def _show_svg(svg: str) -> None:
    if HTML is None:
        print("(the picture shows in the notebook)")
        return
    display({"image/svg+xml": svg}, raw=True)


def draw_memory_map(agent: Any, title: Optional[str] = None) -> Dict[str, int]:
    """Draw every kind of memory MemoRizz keeps, lit where this agent has
    stored something, with a real sample from each. Returns the counts."""
    if getattr(agent, "memory_provider", None) is None:
        note("This agent has no memory provider yet: nothing to draw (that's Part 3).")
        return {}
    counts: Dict[str, int] = {}
    samples: Dict[str, List[str]] = {}
    for _group, _sub, _colour, kinds in MEMORY_KINDS:
        for kind, *_ in kinds:
            rows = _memory_rows(agent, kind)
            counts[kind] = len(rows)
            samples[kind] = [s for s in _memory_samples(kind, rows) if str(s).strip()]
    used = sum(1 for n in counts.values() if n)
    total = sum(counts.values())

    width, col_w, gap, top = 1240, 192, 10, 214
    left = (width - 6 * col_w - 5 * gap) / 2
    card_h, card_gap = 136, 12
    height = 694
    font = "JetBrains Mono, Menlo, Consolas, DejaVu Sans Mono, monospace"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'style="max-width:100%;height:auto" font-family="{font}">',
        f'<rect width="{width}" height="{height}" fill="#000"/>',
        _svg_text(width / 2, 34, title or f"{agent.name}'s memory", size=19, fill="#fffb00", weight="bold", anchor="middle"),
        f'<rect x="{width / 2 - 230}" y="56" width="460" height="42" rx="21" fill="#001f24" stroke="#00f5ff" stroke-width="2"/>',
        _svg_text(width / 2, 83, f"{used} of 14 kinds in use · {total:,} records", size=15, fill="#e8fbff", weight="bold", anchor="middle"),
    ]
    for index, (group, sub, colour, kinds) in enumerate(MEMORY_KINDS):
        x = left + index * (col_w + gap)
        cx = x + col_w / 2
        lit = any(counts[k] for k, *_ in kinds)
        parts.append(
            f'<path d="M{width / 2:.0f},98 C{width / 2:.0f},124 {cx:.0f},124 {cx:.0f},150" fill="none" '
            f'stroke="{colour if lit else "#444"}" stroke-width="1.6" opacity="0.8"/>'
        )
        parts.append(f'<rect x="{x:.0f}" y="150" width="{col_w}" height="50" rx="8" fill="#000" stroke="{colour}" stroke-width="2"/>')
        parts.append(_svg_text(cx, 172, group, size=15, fill=colour, weight="bold", anchor="middle"))
        parts.append(_svg_text(cx, 190, sub, size=11, fill="#9fb3c8", anchor="middle"))
        for row, (kind, label, holds, when) in enumerate(kinds):
            y = top + row * (card_h + card_gap)
            n = counts[kind]
            stroke = f'stroke="{colour}" stroke-width="1.6"' if n else 'stroke="#555" stroke-width="1.2" stroke-dasharray="5 4"'
            parts.append(f'<rect x="{x:.0f}" y="{y}" width="{col_w}" height="{card_h}" rx="8" fill="#05070a" {stroke}/>')
            parts.append(_svg_text(x + 10, y + 22, label, size=13, fill=colour if n else "#8a8a8a", weight="bold"))
            parts.append(_svg_text(x + col_w - 10, y + 24, f"{n:,}", size=19, fill="#e8fbff" if n else "#666", weight="bold", anchor="end"))
            parts.append(_svg_text(x + 10, y + 36, kind, size=9.5, fill="#5f7385"))
            for i, line in enumerate(_wrap(holds, 26, 2)):
                parts.append(_svg_text(x + 10, y + 52 + i * 13, line, size=10.5, fill="#9fb3c8"))
            parts.append(f'<line x1="{x + 10:.0f}" y1="{y + 76}" x2="{x + col_w - 10:.0f}" y2="{y + 76}" stroke="#1c2630"/>')
            if not n:
                parts.append(_svg_text(x + 10, y + 98, f"empty: fills in {when}", size=11, fill="#777", italic=True))
                continue
            lines: List[str] = []
            for sample in samples[kind][:2]:
                room = 3 - len(lines)
                if room <= 0:
                    break
                wrapped = _wrap(sample, 23, 2 if room >= 2 and len(samples[kind]) == 1 else 1)
                lines += ["› " + wrapped[0]] + ["  " + more for more in wrapped[1:]]
            for i, line in enumerate(lines[:3]):
                parts.append(_svg_text(x + 10, y + 95 + i * 15, line, size=11, fill="#e8fbff"))
    parts.append(
        _svg_text(
            width / 2, height - 16,
            "solid card = in use, with the newest record · dashed = empty so far (it says where it fills in)",
            size=11, fill="#7d8a96", anchor="middle",
        )
    )
    parts.append("</svg>")
    _show_svg("".join(parts))
    return counts


# --------------------------------------------------------------------------
# Sentry, drawn: the exact transaction Sentry received for a turn
# --------------------------------------------------------------------------
def _epoch(value: Any) -> Optional[float]:
    from datetime import datetime

    if isinstance(value, (int, float)):
        return float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


_SPAN_COLOURS = {"gen_ai.invoke_agent": "#00f5ff", "gen_ai.chat": "#b026ff", "gen_ai.execute_tool": "#39ff14"}


def show_sentry_record(agent: Any, wait: float = 5.0) -> Optional[Dict[str, Any]]:
    """Rebuild, with the function MemoRizz sends it with, the Sentry
    transaction for the agent's last turn, and draw it as Sentry's trace view
    would. Works whether or not you can open Sentry yourself."""
    from memorizz.observability.providers.sentry import build_sentry_events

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
    config = getattr(getattr(agent, "observability_provider", None), "config", None)
    built = build_sentry_events(
        context,
        bundle.get("events") or [],
        agent_name=agent.name,
        include_content=bool(getattr(config, "include_content", False)),
        environment=getattr(config, "environment", None),
    )
    tx = built["transaction"]
    trace = (tx.get("contexts") or {}).get("trace") or {}
    start, end = _epoch(tx.get("start_timestamp")), _epoch(tx.get("timestamp"))
    spans = sorted(tx.get("spans") or [], key=lambda s: _epoch(s.get("start_timestamp")) or 0)[:22]
    rows = [{"op": trace.get("op") or "gen_ai.invoke_agent", "description": tx.get("transaction"), "start_timestamp": tx.get("start_timestamp"), "timestamp": tx.get("timestamp"), "data": trace.get("data") or {}}] + spans
    total = max((end or 0) - (start or 0), 0.001)

    width, row_h, top = 1240, 26, 92
    height = top + len(rows) * row_h + 30
    bar_x, bar_w = 560, 490
    font = "JetBrains Mono, Menlo, Consolas, DejaVu Sans Mono, monospace"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'style="max-width:100%;height:auto" font-family="{font}">',
        f'<rect width="{width}" height="{height}" fill="#000"/>',
        _svg_text(20, 30, f"What Sentry received: transaction “{tx.get('transaction')}”", size=17, fill="#fffb00", weight="bold"),
        _svg_text(
            20, 54,
            f"trace {trace.get('trace_id')} · {total * 1000:,.0f} ms · status {trace.get('status') or 'ok'} · {len(spans)} span(s)"
            + (" · plus an error event" if built.get("error") else ""),
            size=12, fill="#9fb3c8",
        ),
        _svg_text(20, 80, "op", size=11, fill="#5f7385"),
        _svg_text(220, 80, "description", size=11, fill="#5f7385"),
        _svg_text(bar_x, 80, "0 ms", size=11, fill="#5f7385"),
        _svg_text(bar_x + bar_w, 80, f"{total * 1000:,.0f} ms", size=11, fill="#5f7385", anchor="end"),
    ]
    for i, span in enumerate(rows):
        y = top + i * row_h
        op = str(span.get("op") or "")
        colour = _SPAN_COLOURS.get(op, "#ffb000" if op.startswith("memorizz.") else "#9fb3c8")
        s, e = _epoch(span.get("start_timestamp")) or start or 0, _epoch(span.get("timestamp")) or end or 0
        x0 = bar_x + bar_w * max(0.0, (s - (start or s)) / total)
        w = max(2.0, bar_w * max(0.0, e - s) / total)
        indent = 0 if i == 0 else 12
        if i % 2:
            parts.append(f'<rect x="10" y="{y - 2}" width="{width - 20}" height="{row_h}" fill="#070b10"/>')
        parts.append(_svg_text(20 + indent, y + 15, _clip(op, 26), size=11.5, fill=colour, weight="bold" if i == 0 else "normal"))
        parts.append(_svg_text(220, y + 15, _clip(span.get("description"), 44), size=11.5, fill="#e8fbff"))
        parts.append(f'<rect x="{x0:.1f}" y="{y + 4}" width="{min(w, bar_x + bar_w - x0):.1f}" height="14" rx="3" fill="{colour}" opacity="0.85"/>')
        data = span.get("data") or {}
        tokens = data.get("gen_ai.usage.total_tokens") or (
            (data.get("gen_ai.usage.input_tokens") or 0) + (data.get("gen_ai.usage.output_tokens") or 0)
        )
        label = f"{max(0.0, e - s) * 1000:,.0f} ms" + (f" · {int(tokens):,} tok" if tokens else "")
        parts.append(_svg_text(width - 14, y + 15, label, size=10.5, fill="#9fb3c8", anchor="end"))
    parts.append(
        _svg_text(
            20, height - 12,
            "cyan = the agent turn · violet = model calls (gen_ai.chat) · green = tools (gen_ai.execute_tool) · amber = MemoRizz memory steps",
            size=11, fill="#7d8a96",
        )
    )
    parts.append("</svg>")
    _show_svg("".join(parts))

    root_data = trace.get("data") or {}
    kept = {k: v for k, v in root_data.items() if k.startswith("gen_ai.")}
    content_sent = any(
        key in (span.get("data") or {})
        for span in spans
        for key in ("gen_ai.tool.call.arguments", "gen_ai.tool.call.result", "memorizz.content")
    )
    md(
        "**Attributes on the turn:** "
        + ", ".join(f"`{k}` = `{_clip(v, 60)}`" for k, v in list(kept.items())[:6])
        + "\n\n"
        + (
            "**Content sent:** tool arguments and results are included (`include_content=True`)."
            if content_sent
            else "**Content sent:** none. Prompts, replies and tool arguments stayed in your process; Sentry got names, timings, token counts and statuses."
        )
    )
    return tx


# --------------------------------------------------------------------------
# Plumbing moved out of the notebook's cells, so each cell stays short
# --------------------------------------------------------------------------
def ensure_memorizz(min_version: str, requirement: str) -> Any:
    """Import memorizz, installing ``requirement`` first if it's missing or older than ``min_version``."""
    import importlib.metadata

    def as_tuple(raw: str) -> tuple:
        return tuple(int("".join(ch for ch in part if ch.isdigit()) or 0) for part in str(raw).split(".")[:3])

    try:
        installed = importlib.metadata.version("memorizz")
    except importlib.metadata.PackageNotFoundError:
        installed = None
    if installed is None or as_tuple(installed) < as_tuple(min_version):
        print(f"Installing {requirement} (found {installed or 'nothing'})…")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "-U", requirement])
    import memorizz

    if as_tuple(memorizz.__version__) < as_tuple(min_version):
        raise RuntimeError(f"Loaded memorizz {memorizz.__version__}. Restart the kernel and run from the top so the new version loads.")
    return memorizz


def ask_profile_urls() -> List[str]:
    """Ask for the owner's LinkedIn, X and other public pages; returns the links given."""
    linkedin = normalise_url(ask("Your LinkedIn profile URL", example="https://www.linkedin.com/in/satyanadella/", env="OWNER_LINKEDIN_URL", validate=check_linkedin))
    x_url = normalise_url(ask("Your X profile URL (optional — press Enter to skip)", example="https://x.com/satyanadella", env="OWNER_X_URL", validate=check_x))
    others = split_urls(ask("Other public pages about you, comma-separated (optional)", example="https://github.com/your-handle, https://your-site.dev/about", env="OWNER_OTHER_URLS", validate=check_urls))
    return [url for url in [linkedin, x_url, *others] if url]


def append_record(path: Path, item: Dict[str, Any]) -> int:
    """Append ``item`` (with a timestamp) to a JSON list file; returns the new length."""
    from datetime import datetime, timezone

    path = Path(path)
    items = json.loads(path.read_text()) if path.exists() else []
    items.append({**item, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    path.write_text(json.dumps(items, indent=2))
    return len(items)


def show_instruction(text: str) -> None:
    """Show the agent's instruction as formatted text, with its length."""
    md(text)
    print(f"{len(text):,} characters (the Simuground accepts up to 4,000)")


def last_record(path: Path) -> Optional[Dict[str, Any]]:
    """The newest item in a JSON list file written by ``append_record``, or None."""
    path = Path(path)
    items = json.loads(path.read_text()) if path.exists() else []
    return items[-1] if items else None


# --------------------------------------------------------------------------
# Memory as pandas DataFrames
# --------------------------------------------------------------------------
def _pd() -> Any:
    """pandas, installed on first use if this environment doesn't have it."""
    try:
        import pandas as pd
    except ImportError:
        print("Installing pandas…")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "pandas>=2.0"])
        import pandas as pd
    pd.set_option("display.max_colwidth", 140)
    return pd


def _short(value: Any, limit: int = 140) -> Any:
    if isinstance(value, str):
        value = " ".join(value.split())
        return value if len(value) <= limit else value[: limit - 1] + "…"
    return value


def _when(row: Dict[str, Any]) -> str:
    return str(row.get("updated_at") or row.get("timestamp") or row.get("created_at") or "")[:19].replace("T", " ")


def memory_frame(agent: Any) -> Any:
    """One row per kind of memory: its group, how many records, what it holds, the newest one, and where it fills in."""
    pd = _pd()
    rows = []
    for group, _subtitle, _colour, kinds in MEMORY_KINDS:
        for kind, label, holds, where in kinds:
            records = _memory_rows(agent, kind)
            sample = " · ".join(s for s in _memory_samples(kind, records) if s)
            rows.append({"kind": kind, "group": group, "label": label, "records": len(records),
                         "holds": holds, "newest": _short(sample, 110), "fills_in": where})
    return pd.DataFrame(rows).set_index("kind")


def memory_records(agent: Any, kind: str, limit: int = 12) -> Any:
    """The records of one kind of memory, newest first, as a DataFrame with the columns worth reading."""
    pd = _pd()
    rows = _latest(_memory_rows(agent, kind))
    out: List[Dict[str, Any]] = []
    for row in rows:
        if kind == "entity_memory":
            for attr in row.get("attributes") or []:
                out.append({"entity": row.get("name"), "type": row.get("entity_type"), "attribute": attr.get("name"),
                            "value": attr.get("value"), "confidence": attr.get("confidence")})
            continue
        if kind == "personas":
            item = {k: row.get(k) for k in ("name", "role", "goals", "background", "version")}
        elif kind == "agents":
            item = {"name": row.get("name"), "model": (row.get("llm_config") or {}).get("model"),
                    "tools": len(row.get("tools") or []), "instruction": row.get("instruction")}
        elif kind in ("conversation_memory", "summaries", "short_term_memory"):
            item = {"when": _when(row), "memory_id": row.get("memory_id"), "role": row.get("role"),
                    "content": row.get("content") or row.get("summary") or row.get("text")}
            if kind != "conversation_memory":
                item.pop("role")
        elif kind == "knowledge_base":
            item = {"when": _when(row), "namespace": row.get("namespace"), "content": row.get("content") or row.get("text")}
        elif kind == "skillbox":
            item = {k: row.get(k) for k in ("name", "status", "version", "description", "content")}
        elif kind == "toolbox":
            item = {"name": row.get("name"), "description": row.get("description") or row.get("docstring")}
        elif kind == "workflow_memory":
            item = {"when": _when(row), "name": row.get("name"), "description": row.get("description")}
        elif kind == "semantic_cache":
            item = {"when": _when(row), "query": row.get("query") or row.get("query_text"), "response": row.get("response")}
        elif kind == "tool_log":
            item = {"when": _when(row), "tool": row.get("tool_name"), "outcome": row.get("outcome") or ("ok" if row.get("success") else "failed"),
                    "result": row.get("result")}
        elif kind == "shared_memory":
            item = {"when": _when(row), "record": row.get("record_type"), "name": row.get("name") or row.get("root_trace_id")}
        elif kind == "prospects":
            item = {k: row.get(k) for k in ("title", "status", "risk_tier", "score", "confidence")}
        else:
            item = {k: v for k, v in row.items() if isinstance(v, (str, int, float, bool)) and "embedding" not in k}
        out.append({k: _short(v) for k, v in item.items()})
    frame = pd.DataFrame(out)
    return frame.head(limit) if limit else frame
