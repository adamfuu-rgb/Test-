# CLAUDE.md

This file provides guidance to AI assistants (Claude and others) working in this repository.

## Repository Overview

- **Repository**: `adamfuu-rgb/Test-`
- **Project**: Real estate inquiry agent — reads Gmail for new inquiries, generates AI replies matching the agent's tone, and schedules in-person property tours via Google Calendar.
- **Language**: Python 3.10+
- **Key dependencies**: `anthropic`, `google-api-python-client`, `python-dotenv`, `pyyaml`
- **Remote**: Configured via local proxy (`http://local_proxy@127.0.0.1:53492/git/adamfuu-rgb/Test-`)

---

## Project Structure

```
/
├── agent.py               # Main entry point — polling loop and orchestration
├── email_handler.py       # Gmail API: read inquiries, send replies, save drafts
├── calendar_handler.py    # Google Calendar API: find slots, create tour events
├── reply_generator.py     # Anthropic Claude API: analyze emails, generate replies
├── tone_loader.py         # Load user's past email history to match their tone
├── config.yaml            # Non-secret configuration (polling interval, hours, etc.)
├── .env.example           # Template for required secrets — copy to .env
├── requirements.txt       # Python dependencies
├── history/
│   ├── README.txt         # Instructions for adding email history
│   └── my_emails.txt      # (gitignored) Your past email replies for tone matching
├── .gitignore
└── CLAUDE.md              # This file
```

---

## Development Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set up environment variables
cp .env.example .env
# Edit .env and fill in:
#   ANTHROPIC_API_KEY    — from console.anthropic.com
#   AGENT_EMAIL          — your Gmail address
#   GOOGLE_CREDENTIALS_FILE — path to OAuth credentials JSON from Google Cloud Console
#   GOOGLE_TOKEN_FILE    — token.json (auto-created on first run)
#   GOOGLE_CALENDAR_ID   — "primary" or a specific calendar ID
#   AGENT_NAME           — your name
#   AUTO_SEND            — false (drafts) or true (auto-send)

# 3. Add your past email replies for tone matching
#    See history/README.txt for format instructions

# 4. Run the agent
python agent.py
```

On first run, a browser window will open for Google OAuth authorization (Gmail + Calendar). After approving, a `token.json` file is saved locally for future runs.

---

## Key Conventions

### Data flow
1. `agent.py` calls `email_handler.py` to fetch unread, unprocessed Gmail messages
2. `reply_generator.py` uses Claude to analyze the email (tour request? inquiry type?)
3. If a tour is requested, `calendar_handler.py` fetches available slots
4. `reply_generator.py` generates a reply (with slots embedded if applicable)
5. `email_handler.py` sends the reply or saves it as a draft
6. The email is marked with the `agent/processed` label to prevent duplicate replies

### Configuration vs. secrets
- **`config.yaml`**: Non-sensitive settings (polling interval, working hours, etc.) — commit this
- **`.env`**: Secrets (API keys, credentials paths) — **never commit this**
- **`credentials.json`** and **`token.json`**: Google OAuth files — **never commit these**

### Tone matching
- The agent reads `history/my_emails.txt` at startup to extract past email examples
- This file is gitignored — it stays local and is never pushed
- Format: paste your past email bodies separated by `---` lines
- More examples = better tone matching (aim for 10–20)

### AUTO_SEND mode
- `AUTO_SEND=false` (default): replies are saved as Gmail drafts for manual review
- `AUTO_SEND=true`: replies are sent automatically — **test thoroughly before enabling**

---

## Git Workflow

### Branch Naming
- AI-generated branches: `claude/<description>-<session-id>`
  - Example: `claude/add-claude-documentation-XzQAt`
- All Claude Code branches **must** start with `claude/` — pushes to other branches fail with HTTP 403
- Human feature branches: `feature/<description>`, `fix/<description>`

### Pushing Changes
```bash
git push -u origin <branch-name>
```

Retry up to 4 times with exponential backoff (2s, 4s, 8s, 16s) on network failures.

### Commit Conventions
- Imperative mood: "Add tour slot filtering" not "Added tour slot filtering"
- SSH commit signing is enabled — do not use `--no-gpg-sign`
- Never use `--no-verify`

### Protected Branches
- Never force-push or push directly to `main`/`master` without explicit user permission

---

## AI Assistant Instructions

1. **Branch**: Develop on your designated `claude/` branch. Create it locally if needed.
2. **Secrets**: Never commit `.env`, `credentials.json`, `token.json`, or `history/my_emails.txt`.
3. **Minimal changes**: Only touch files directly related to the task. Don't refactor unrelated code.
4. **Config vs. code**: Prefer adding new settings to `config.yaml` rather than hardcoding values.
5. **Error handling**: The main loop in `agent.py` catches per-email exceptions so one bad email doesn't crash the loop — preserve this pattern.
6. **Google auth**: Both `email_handler.py` and `calendar_handler.py` handle OAuth independently with separate scope sets. Keep them decoupled.
7. **Tone**: The `tone_loader.py` → `reply_generator.py` pipeline is intentionally simple. If improving it, keep the interface (`build_tone_block` → system prompt) stable.
8. **Update this file**: When new patterns, files, or conventions are added, update the relevant sections above.

---

## Common Commands

```bash
# Run the agent
python agent.py

# Install / update dependencies
pip install -r requirements.txt

# Check for credential issues (dry run — no emails sent)
AUTO_SEND=false python agent.py

# Manually test tone loading
python -c "from tone_loader import load_examples, build_tone_block; print(build_tone_block(load_examples('history/my_emails.txt')))"
```

---

*Last updated: 2026-02-25*
