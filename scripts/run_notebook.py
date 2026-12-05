#!/usr/bin/env python3
"""Run a workshop notebook top to bottom, unattended (a dry run before the session).

    WORKSHOP_AUTOPILOT=1 OWNER_NAME="..." OWNER_LINKEDIN_URL="..." \\
        python scripts/run_notebook.py personal_networking_agent_complete.ipynb

Autopilot answers every question from its environment variable (see
.env.example) or its default, and plays a scripted chat. The executed copy is
written next to the notebook as <name>_executed.ipynb (git-ignored). Exits
non-zero at the first failing cell and prints which one.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("notebook", type=Path)
    parser.add_argument("--timeout", type=int, default=900, help="seconds per cell")
    parser.add_argument("--kernel", default="python3")
    args = parser.parse_args()

    os.environ.setdefault("WORKSHOP_AUTOPILOT", "1")
    path = args.notebook.resolve()
    nb = nbformat.read(path, as_version=4)
    client = NotebookClient(
        nb,
        timeout=args.timeout,
        kernel_name=args.kernel,
        resources={"metadata": {"path": str(path.parent)}},
    )
    out = path.with_name(path.stem + "_executed.ipynb")
    started = time.time()
    try:
        client.execute()
        status = 0
        print(f"✅ {path.name}: all {len(nb.cells)} cells ran in {time.time() - started:,.0f}s")
    except CellExecutionError as exc:
        status = 1
        print(f"❌ {path.name} failed after {time.time() - started:,.0f}s:\n{str(exc)[-3000:]}", file=sys.stderr)
    finally:
        nbformat.write(nb, out)
        print(f"Executed copy: {out}")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
