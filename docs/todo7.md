# 🧩 TODO 7 — Create the Tavily provider and look at the raw web

An **internet access provider** is MemoRizz's adapter for a web search/extract API. Tavily is one; Exa and Firecrawl are others, behind the same interface — so swapping providers is a one-line change.

### What to implement
1. `tavily = TavilyProvider(api_key=os.environ["TAVILY_API_KEY"])`.
2. `results = tavily.search(f"{OWNER_NAME} AI", max_results=3)` — any query about you works.

Each result is an `InternetSearchResult` with `.title`, `.url` and `.snippet`. (`tavily.fetch_url(url)` reads one page in full; the agent's `open_web_page` tool calls exactly that.)

> 💡 If your name is common, the results may be about someone else. That's the agent's problem too — and why, in a moment, you'll hand it your exact profile URLs instead of making it guess.

## ✅ Solution

Replace the placeholder cell in `personal_networking_agent_student.ipynb` with this, then run the **✅ TODO 7 check** cell:

```python
from memorizz.internet_access import TavilyProvider

tavily = TavilyProvider(api_key=os.environ["TAVILY_API_KEY"])

results = tavily.search(f"{OWNER_NAME} AI", max_results=3)
for result in results:
    print(f"• {result.title}\n  {result.url}\n  {(result.snippet or '')[:160]}…\n")
```

## The check it must pass

```python
# ✅ TODO 7 check — Create the Tavily provider and look at the raw web
assert isinstance(tavily, TavilyProvider), "tavily should be a TavilyProvider"
assert isinstance(results, list), "tavily.search(...) returns a list"
wu.ok(f"Tavily answered with {len(results)} result(s).")
```

_Generated from `personal_networking_agent_complete.ipynb` by `scripts/build_student_notebook.py` — the exact reference implementation._
