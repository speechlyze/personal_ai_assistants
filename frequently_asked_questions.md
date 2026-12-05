# Frequently asked questions

## ✅ Before you run a single cell

1. The terminal shows **`✓ Setup complete.`** — the codespace finished installing MemoRizz.
2. The notebook's kernel (top right) is **Python 3.12** at `/usr/local/bin/python`, not *Select Kernel*.
3. You have the workshop passphrase (it unlocks OpenAI and LiveKit in Part 1.3) and your own `TAVILY_API_KEY`, as a Codespaces secret or ready to paste.

---

### 0. GitHub says this repo doesn't exist (404)

The repo is private. Claim your seat on the [claim page](https://platform.memorizz.dev/simuground/claim) first, then accept the invite (the page links to it, and GitHub emails it too). The 404 goes away once you've accepted.

### 1. Which kernel do I pick?

*Select Kernel ▸ Python Environments ▸ Python 3.12 (`/usr/local/bin/python`)* — the one marked ★ Recommended. That's where `postCreate.sh` installed `memorizz`. If the list is empty, the build hasn't finished: wait for `✓ Setup complete.` and open the picker again.

### 2. The diagrams show as raw ```` ```mermaid ```` text

In a Codespace the *Markdown Preview Mermaid Support* extension (`bierner.markdown-mermaid`) is preinstalled; reload the window if it was still installing. Locally, install that extension in VS Code, or use JupyterLab 4.1+, which renders mermaid natively.

### 3. I set a Codespaces secret but the notebook still asks for it

Secrets are read when the codespace starts. After adding one, run **Codespaces: Rebuild Container** from the command palette (or just paste the key when asked — it stays in the kernel's memory only).

### 4. Why does the notebook set `MEMORIZZ_HOME`?

So this workshop never touches a MemoRizz store you already have. Everything it creates — settings, logs, the agent's memory — lives inside this folder (`.memorizz_home/` and `agent_memory/`). Delete both to start over.

### 5. My agent describes the wrong person

Your name is common, or a profile URL points at someone else. Give exact profile URLs in Part 4.3 (a LinkedIn `/in/<handle>/` link beats a name search), then rerun 4.4. You can also correct it in the chat (3.6): *"That's not me — I'm the one at …"*.

### 6. How do I hear the voice in a Codespace?

The audio players in the notebook play in your browser — no setup. For a **live call**, the LiveKit Meet link in Part 5.2 opens in a new tab and asks for your microphone (it's an https page, so the browser allows it). The MemoRizz playground's waveform button (Part 3.9) works the same way.

### 7. I don't have a LiveKit account

Skip the three `LIVEKIT_*` questions in Part 1.6: Part 5 switches to MemoRizz's OpenAI voice provider (turn-by-turn speech with the OpenAI key you already have). Only the live call in 5.2 needs LiveKit; a [LiveKit Cloud](https://cloud.livekit.io) project is free to start.

### 8. I don't have a Sentry account

Make one: Part 6.2 walks you through it in about three minutes, on the free plan, and it's the only way to open your own traces in Sentry. Or press Enter there to use the workshop's backup: your traces go to the host's Sentry (you can't open them, but 6.3 draws exactly what Sentry received). Without a passphrase, Enter skips Sentry.

Skipping it entirely is fine too. The agent still traces every turn into MemoRizz (Part 6.1 shows one), and `agent.observability_status()` names what's missing. For Sentry without an account, install the Sentry CLI and run the notebook server under its local dev server:

```bash
curl -fsSL https://cli.sentry.dev/install | bash
sentry local run -- jupyter lab
```

With `SENTRY_SPOTLIGHT` set by `sentry local run`, the provider sends each turn to the local server and the terminal prints one line per turn.

### 9. The prospection loop returned nothing

That's normal now and then — a pass can end quiet even when there's an obvious next step, and a background pass may already have proposed it (look at `agent.prospects(...)`). Give it more to work with: a plan, a deadline, a person (Part 7.3), then rerun 6.4. If `agent.prospection_status()["tokens_used_today"]` is above `token_budget_per_day`, raise the budget.

### 10. 7.5 didn't create a pending approval

Some models ask you to confirm the draft before calling `send_intro_message`. Run the cell again, or reply in the chat: *"Yes, send it with send_intro_message."* The approval still happens — the tool itself can't run without one.

### 11. Was a message really sent?

No. `send_intro_message` writes to `outbox.json` in this folder. The point is the approval flow: swap the body for email or Slack in your own project, and keep `requires_approval=True`.

### 12. Publishing fails

| Error | Fix |
|---|---|
| `invalid_key` / `401` | Paste the full `wk_…` key, no spaces. |
| `key_expired` / `key_revoked` | Ask the host for a fresh key. |
| `instruction_too_long` | The instruction must be ≤ 4,000 characters. |
| `persona_field_too_long` | Ask your agent to shorten its background (≤ 600), or edit it. |
| `rate_limited` (429) | Up to 10 publishes a minute — wait a moment. |
| `world_full` (409) | Tell the host. |
| `not_published` / `not_in_world` | Run `agent.publish()` again. |

### 13. The Simuground tabs didn't open

Your browser may have blocked them. Open the **Ports** panel and click the globe next to *Simuground · watch the world* (8000) or *Simuground · your agent* (8001), or go straight to <https://platform.memorizz.dev/simuground/watch>. The launch pages' log is `/tmp/simuground-launchpad.log`; restart them with `bash .devcontainer/postAttach.sh`.

### 14. Can I use another model?

Yes: set `WORKSHOP_LLM_MODEL` (any OpenAI chat model) before Part 1.4. Smaller models are cheaper but call tools less reliably — you'll notice in 3.3, 4.4 and Part 7.

### 15. How do I reset everything?

Delete `agent_memory/`, `.memorizz_home/`, `follow_ups.json` and `outbox.json`, then *Restart Kernel* and run from the top.

### 16. Tavily says I'm out of credits, or returns 429

This notebook uses about 30–45 credits a run. Redeem the coupon **`TECHLETES`** under **Coupon** on Tavily's Overview page (8,000 credits), then rerun the cell. On the workshop's backup key, everyone draws from one shared pool: switch to your own. A `429` means the account went over its requests-per-minute limit (100 on the free plan, shared by all its keys): wait a minute and rerun.

### 17. The workshop passphrase doesn't work

Check it with your host — it's case-sensitive and spaces count. Rerun the cell in 1.3 to try again (three tries per run). After the workshop the keys are switched off, so the cell says so and you use your own: the guides in 1.4–1.6 take about ten minutes.

### 18. I lost my `wk_…` key, or the claim page says it's already claimed

The claim page gives each GitHub account one key and shows it once. If you saved it as a Codespaces secret or in `.env`, it's still there. Otherwise ask your host: they can revoke the old key and give you a new one.
