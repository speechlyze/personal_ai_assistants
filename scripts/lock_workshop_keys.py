"""Lock the host's shared keys into ``workshop_keys.locked`` for a session.

Run by the workshop host, before pushing the repo:

    python scripts/lock_workshop_keys.py --from ~/.memorizz/.env --expires 2026-12-31

It reads the keys below from that file (or from your environment), asks for a
passphrase, and writes ``workshop_keys.locked``: the keys encrypted with
AES-256-GCM under a key derived from the passphrase with scrypt. Attendees type
the passphrase in Part 1.3 of the notebook. Nothing here prints a key.

What it protects against, and what it doesn't: the file is safe to commit to a
public repo as long as the passphrase is long and only said in the room. Anyone
who has the passphrase can read every key in it. So after the workshop, rotate
every key in the file (new OpenAI key, Tavily key, LiveKit key and Sentry DSN) and
delete the file.
"""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import json
import os
import secrets
import sys
from datetime import date, datetime, timezone
from pathlib import Path

# Shared with the room for the session: set for every attendee who unlocks.
SHARED = ["OPENAI_API_KEY", "LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET"]
# Backups only: used when an attendee presses Enter instead of using their own
# (Tavily in Part 1.5, Sentry in Part 6.2, where the org slug goes with the DSN).
BACKUP = ["TAVILY_API_KEY", "SENTRY_DSN", "SENTRY_ORG"]

FORMAT = "memorizz-workshop-keys/1"
SCRYPT = {"n": 2**17, "r": 8, "p": 1}  # ~128 MB and ~0.5 s per guess: slow to brute-force


def derive_key(passphrase: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        passphrase.encode("utf-8"), salt=salt, n=n, r=r, p=p, maxmem=256 * 1024 * 1024, dklen=32
    )


def header_bytes(header: dict) -> bytes:
    """The authenticated metadata: changing names or expiry breaks decryption."""
    return json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8")


def read_values(source: Path | None) -> dict:
    values = {}
    if source:
        from dotenv import dotenv_values  # memorizz depends on python-dotenv

        values.update({k: v for k, v in (dotenv_values(source) or {}).items() if v})
    for name in SHARED + BACKUP:
        if os.getenv(name) and name not in values:
            values[name] = os.environ[name]
    return {name: values[name] for name in SHARED + BACKUP if values.get(name)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from", dest="source", type=Path, help="a .env file holding the keys (default: environment only)")
    parser.add_argument("--expires", required=True, help="last day the notebook should use these keys, YYYY-MM-DD")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "workshop_keys.locked")
    parser.add_argument("--passphrase-env", help="read the passphrase from this environment variable instead of asking")
    args = parser.parse_args()

    date.fromisoformat(args.expires)  # fails loudly on a bad date
    values = read_values(args.source.expanduser() if args.source else None)
    missing = [name for name in SHARED + BACKUP if name not in values]
    if not values:
        print("No keys found. Pass --from <.env> or export them first.", file=sys.stderr)
        return 1

    if args.passphrase_env:
        passphrase = os.getenv(args.passphrase_env, "")
    else:
        passphrase = getpass.getpass("Passphrase (say it in the room; 16+ characters): ")
        if getpass.getpass("Again: ") != passphrase:
            print("The passphrases don't match.", file=sys.stderr)
            return 1
    if len(passphrase) < 16:
        print("Use a passphrase of 16 or more characters (four random words works well).", file=sys.stderr)
        return 1

    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    header = {
        "format": FORMAT,
        "kdf": {"name": "scrypt", **SCRYPT, "salt": base64.b64encode(salt).decode()},
        "cipher": "AES-256-GCM",
        "names": {
            "shared": [name for name in SHARED if name in values],
            "backup": [name for name in BACKUP if name in values],
        },
        "expires": args.expires,
        "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    key = derive_key(passphrase, salt, **SCRYPT)
    plaintext = json.dumps(values).encode("utf-8")
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, header_bytes(header))
    locked = {
        **header,
        "nonce": base64.b64encode(nonce).decode(),
        "ciphertext": base64.b64encode(ciphertext).decode(),
    }
    args.out.write_text(json.dumps(locked, indent=2) + "\n")
    print(f"Wrote {args.out.name}: shared {header['names']['shared']}, backup {header['names']['backup']}, expires {args.expires}.")
    if missing:
        print(f"Not found, so not included: {missing}")
    print("After the workshop: rotate every key above and delete the file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
