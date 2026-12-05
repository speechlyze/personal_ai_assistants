#!/usr/bin/env bash
# Runs once, when the codespace (or dev container) is created.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "▸ Installing MemoRizz from PyPI with the workshop extras (voice, sentry, filesystem, ui)…"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo "▸ Registering the notebook kernel…"
python -m ipykernel install --user --name python3 --display-name "Python 3.12 (workshop)" >/dev/null

python - <<'PY'
import memorizz
print(f"  memorizz {memorizz.__version__} installed")
PY

cat <<'EOF'

✓ Setup complete.
  • Open personal_networking_agent_student.ipynb from the Explorer. Its kernel is
    Python 3.12 (/usr/local/bin/python); if VS Code asks, pick that one. The answer key is personal_networking_agent_complete.ipynb.
  • Each TODO is explained, with its solution, in docs/todoN.md.
  • Keys: bring TAVILY_API_KEY (app.tavily.com, coupon TECHLETES).
    Part 1.3 unlocks the workshop's OpenAI and LiveKit keys (and backup Tavily and Sentry keys)
    with the passphrase your host announces. A free Sentry account of your own
    lets you open your traces: Part 6.2 shows you how.
  • Your Simuground key (wk_…) came from the claim page; Part 8 asks for it.
  • The Simuground opens in a new tab (ports 8000 and 8001).
EOF
