# 🧩 TODO 3 — Create the filesystem memory provider

A **memory provider** is the storage substrate behind every memory type. `FileSystemProvider` stores each memory as a JSON file under one root folder, with vector indexes beside them for semantic search.

### What to implement
`memory = FileSystemProvider(FileSystemConfig(root_path=STORE_DIR))`

`FileSystemConfig` also takes `use_faiss` (fast vector search, on by default when FAISS is installed) and `lazy_vector_indexes` (build indexes on first use). The defaults are right for this workshop.

> 💡 This is the one line that changes in production: a database memory provider instead, same agent code.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 3 check** cell:

```python
from memorizz import FileSystemConfig, FileSystemProvider, MemoryType

memory = FileSystemProvider(FileSystemConfig(root_path=STORE_DIR))
print("Memory store:", memory.root_path)
```

## The check it must pass

```python
# ✅ TODO 3 check — Create the filesystem memory provider
assert isinstance(memory, FileSystemProvider), "memory should be a FileSystemProvider"
assert Path(memory.root_path).resolve() == STORE_DIR.resolve(), "Point root_path at STORE_DIR"
wu.ok(f"Memory provider ready at {STORE_DIR.name}/")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
