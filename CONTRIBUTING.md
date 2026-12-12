# Contributing to AeroLAB

Thanks for helping make AeroLAB better.

## Development Setup

### Prerequisites
- Python 3.13+ and [uv](https://docs.astral.sh/uv/)
- Node.js 20+ and npm
- `google-colab-cli` installed (optional for development; you can also run `--demo` mode)

### Run Tests and Build

```powershell
# Backend
cd backend
uv sync --extra dev
uv run pytest -v

# Frontend
cd ../frontend
npm ci
npm run build
```

### Run Locally in Demo Mode (No Google Account Needed)

```powershell
backend\.venv\Scripts\python.exe launcher.py --demo
```

## Contribution Rules

1. Keep `data/`, `models/`, and any personal tokens or emails out of commits (use RFC 2606 `@example.com` placeholders in tests).
2. Keep the repository 100% model-agnostic: never commit hardcoded personal models or private server integrations.
3. All code, UI text, docs, and commits follow Conventional Commits (`feat(...)`, `fix(...)`, `docs: ...`) with zero emojis.
4. Run `uv run pytest -v` and `npm run build` before opening a Pull Request.
