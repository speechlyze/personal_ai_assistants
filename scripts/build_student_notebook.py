#!/usr/bin/env python3
"""Build the student notebook and docs/todoN.md from the complete notebook.

personal_networking_agent_complete.ipynb is the single source of truth. Each
cell tagged ``todo`` holds the reference solution as its source and, in its
metadata, the student stub, the teaching text and the hints. For each one this
script writes, into personal_networking_agent_student.ipynb:

  1. a markdown cell: "🧩 TODO N — title", what to implement, hints that
     unfold one at a time, and a link to docs/todoN.md;
  2. the stub code cell (the blanks to fill in);
  3. the ✅ check cell, copied through unchanged.

and docs/todoN.md with the explanation and the exact solution cell, so the
docs and the answer key can never drift. Outputs are cleared in the student
notebook. Re-run any time:

    python scripts/build_student_notebook.py
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPLETE = ROOT / "personal_networking_agent_complete.ipynb"
STUDENT = ROOT / "personal_networking_agent_student.ipynb"
DOCS = ROOT / "docs"

STUDENT_INTRO = """\
> ## 🎓 Student edition
> This notebook has **{count} TODOs**. Each one is a cell with blanks (`...`) to fill in, a set of hints that \
unfold one at a time, and a **✅ check** cell right after it that must pass before you continue. \
Fill in the cell, run it, then run the check. Every Part ends with a **🏁 checkpoint**.
>
> Stuck? Each TODO links to `docs/todoN.md` — the full explanation and solution. \
The finished answer key is `personal_networking_agent_complete.ipynb`.
"""

POINTER = """\
### 🧩 TODO {num} — {title}

{teach}

{hints}

<sub>Stuck? [docs/todo{num}.md](docs/todo{num}.md) has the walkthrough and the solution.</sub>
"""

DOC = """\
# 🧩 TODO {num} — {title}

{teach}

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO {num} check** cell:

```python
{solution}
```

## The check it must pass

```python
{check}
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
"""


def _source(cell: dict) -> str:
    src = cell.get("source", "")
    return "".join(src) if isinstance(src, list) else src


def _markdown(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text}


def _student_teach(teach: str) -> str:
    """The teaching text without its solution code: students type it themselves."""
    return re.sub(
        r"```python\n.*?```",
        "*(No code here on purpose — type it yourself. The hints below unfold one step at a time.)*",
        teach,
        flags=re.S,
    )


def _hints(hints: list) -> str:
    out = []
    for i, hint in enumerate(hints, 1):
        label = "💡 Hint" if len(hints) == 1 else f"💡 Hint {i}" + (" (nearly the answer)" if i == len(hints) and i > 1 else "")
        out.append(f"<details>\n<summary><b>{label}</b></summary>\n\n{hint}\n\n</details>")
    return "\n\n".join(out)


def _normalise(cells: list) -> None:
    """Write cells the way Jupyter and VS Code save them: every cell has an id
    and its source is a list of lines. Otherwise an editor rewrites the file
    the moment it opens it. New ids come from the cell's position and source,
    so a rebuild of an unchanged notebook gives the same ids."""
    taken = {c["id"] for c in cells if c.get("id")}
    for position, cell in enumerate(cells):
        source = cell.get("source", "")
        if isinstance(source, str):
            cell["source"] = source.splitlines(keepends=True)
        if cell.get("id"):
            continue
        seed = f"{position}:{_source(cell)}"
        new_id = hashlib.sha1(seed.encode()).hexdigest()[:8]
        while new_id in taken:
            seed += "+"
            new_id = hashlib.sha1(seed.encode()).hexdigest()[:8]
        cell["id"] = new_id
        taken.add(new_id)


def build() -> int:
    nb = json.loads(COMPLETE.read_text())
    cells = nb["cells"]
    todos = [c for c in cells if "todo" in c.get("metadata", {}).get("tags", [])]
    if not todos:
        print("No cells tagged 'todo' in the complete notebook.", file=sys.stderr)
        return 1

    DOCS.mkdir(exist_ok=True)
    out_cells = []
    seen = set()
    for index, cell in enumerate(cells):
        meta = cell.get("metadata", {})
        tags = meta.get("tags", [])
        if "todo" in tags:
            spec = meta["todo"]
            num = spec["num"]
            if num in seen:
                raise SystemExit(f"Duplicate TODO number {num}")
            seen.add(num)
            check_cell = cells[index + 1] if index + 1 < len(cells) else None
            if not check_cell or "todo-check" not in check_cell.get("metadata", {}).get("tags", []):
                raise SystemExit(f"TODO {num} has no check cell right after it")

            summary = spec.get("spec") or _student_teach(spec["teach"])
            out_cells.append(_markdown(POINTER.format(num=num, title=spec["title"], teach=summary, hints=_hints(spec["hints"]))))
            skip = f", skip={spec['skip_when']}" if spec.get("skip_when") else ""
            stub_cell = {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {"tags": ["todo-stub"], "todo_num": num},
                "outputs": [],
                "source": (
                    f"# 🧩 TODO {num} — {spec['title']}  (see docs/todo{num}.md)\n"
                    f"wu.todo({num}{skip})  # stops this cell with a pointer while any ... below is left\n\n"
                    + spec["stub"]
                ),
            }
            out_cells.append(stub_cell)

            (DOCS / f"todo{num}.md").write_text(
                DOC.format(
                    num=num,
                    title=spec["title"],
                    teach=spec["teach"],
                    solution=_source(cell).rstrip(),
                    check=_source(check_cell).rstrip(),
                )
            )
            continue

        clean = copy.deepcopy(cell)
        if clean["cell_type"] == "code":
            clean["outputs"] = []
            clean["execution_count"] = None
        out_cells.append(clean)

    # The student banner goes right after the title cell.
    out_cells.insert(1, _markdown(STUDENT_INTRO.format(count=len(todos))))
    expected = list(range(1, len(todos) + 1))
    if sorted(seen) != expected:
        raise SystemExit(f"TODO numbers should be 1..{len(todos)}, found {sorted(seen)}")

    _normalise(out_cells)
    student = copy.deepcopy(nb)
    student["cells"] = out_cells
    STUDENT.write_text(json.dumps(student, indent=1, ensure_ascii=False) + "\n")
    print(f"Wrote {STUDENT.name} ({len(out_cells)} cells, {len(todos)} TODOs) and docs/todo1..{len(todos)}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(build())
