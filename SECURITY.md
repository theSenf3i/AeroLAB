# Security Policy

## Local Credentials and Data Isolation

AeroLAB runs locally on `127.0.0.1` and never includes pre-configured accounts, API keys, or model weights.

- **Hugging Face Token:** Saved strictly locally under `data/hf_config.json` (or `~/.aerolab/data/hf_config.json` in packaged Windows builds). It is masked in HTTP responses (`GET /api/v1/settings/huggingface`) and redacted automatically from the Live Logs SSE stream.
- **Google Colab Auth:** Handled directly through the official `google-colab-cli` OAuth2 flow with a strict single-tab auto-open guard.
- **Model Manifests:** User `.colab-model.json` files reside in `models/` (ignored by `.gitignore`). Never put personal tokens or passwords inside model manifests.

## Reporting a Vulnerability

If you discover a security issue (path traversal, command injection, credential exposure, or XSS):

1. Do **not** open a public issue with exploit details or real tokens.
2. Use GitHub Private Vulnerability Reporting on this repository (or contact the maintainer directly via GitHub).
3. Include clear reproduction steps, affected file paths, and impact.
