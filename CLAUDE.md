# CLAUDE.md

This file provides guidance to AI assistants (Claude and others) working in this repository.

## Repository Overview

- **Repository**: `adamfuu-rgb/Test-`
- **Status**: Initial / early-stage — no source code has been added yet
- **Remote**: Configured via local proxy (`http://local_proxy@127.0.0.1:53492/git/adamfuu-rgb/Test-`)

> **Note**: This CLAUDE.md was created when the repository was empty. Update each section as the project evolves.

---

## Git Workflow

### Branch Naming
- AI-generated branches follow the pattern: `claude/<description>-<session-id>`
  - Example: `claude/add-claude-documentation-XzQAt`
- All Claude Code branches **must** start with `claude/` — pushes to other branch names will fail with HTTP 403.
- Human feature branches: use descriptive names (e.g., `feature/user-auth`, `fix/login-bug`)

### Pushing Changes
Always use the `-u` flag when pushing a branch for the first time:
```bash
git push -u origin <branch-name>
```

If push fails due to network errors, retry up to 4 times with exponential backoff (2s, 4s, 8s, 16s).

### Commit Conventions
- Write clear, descriptive commit messages in the imperative mood (e.g., "Add user authentication", not "Added user authentication")
- SSH commit signing is enabled in this repository's git config — do not bypass it (`--no-gpg-sign`)
- Never use `--no-verify` to skip hooks unless explicitly instructed

### Protected Branches
- **Never** force-push or push directly to `main`/`master` without explicit user permission
- Always develop on a designated feature branch

---

## AI Assistant Instructions

1. **Branch**: Always develop on the designated `claude/` branch for your session. Create it locally if it doesn't exist.
2. **Commit**: Make focused, atomic commits with descriptive messages.
3. **Push**: Push to your designated branch when changes are complete using `git push -u origin <branch-name>`.
4. **No assumptions**: Do not invent conventions — if the project structure is unclear, ask before proceeding.
5. **Minimal changes**: Only modify files directly related to the task at hand. Avoid refactoring unrelated code.
6. **Security**: Never commit secrets, credentials, or `.env` files with real values.
7. **Update this file**: When new conventions, tools, or patterns are established, update the relevant sections of this CLAUDE.md.

---

## Project Structure

> TBD — update this section once source code is added.

```
/
├── CLAUDE.md          # This file
└── (project files TBD)
```

---

## Development Setup

> TBD — update with installation and setup instructions once the project stack is decided.

```bash
# Example (update when applicable):
# npm install        # Install dependencies
# npm run dev        # Start development server
# npm test           # Run tests
```

---

## Testing

> TBD — document the test framework, how to run tests, and any test conventions once established.

---

## Linting & Formatting

> TBD — document linters, formatters, and how to run them once established.

---

## Key Conventions

> TBD — add language/framework-specific conventions (naming, file structure, patterns) as the project grows.

---

## Common Commands

> TBD — populate with the most frequently used commands for this project.

---

*Last updated: 2026-02-25. This file was auto-generated when the repository contained no source code. Please keep it up to date as the project evolves.*
