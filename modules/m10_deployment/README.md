# Module 10 · Deployment verification

[Operator guide](GUIDE.md) · [Checklist](deployment_checklist.md) · [Platform comparison](../../docs/deployment.md)

This module checks the release from a clean Python environment. It uses the existing dashboard and exercises SQLite migrations against disposable storage. It sends no Gemini requests.

| Command from the repository root | What it checks |
| --- | --- |
| `uv sync --locked` | Resolve the environment exactly from the committed project and lock |
| `uv run python -m modules.m10_deployment.environment_check` | Python, imports, files, configuration, path feasibility, SQLite migrations and local model configuration |
| `uv run python -m modules.m10_deployment.verify_setup` | All preflight checks, Streamlit guest UI and HTTP health on a temporary loopback port |
| `uv run python -m modules.m10_deployment.verify_setup --model --tests` | Also require real offline sample retrieval and run the complete unittest suite |
| `uv run python tests/check_reference.py` | Recalculate retrieval metrics from recorded ranks |
| `uv run python -m modules.m09_dashboard.run` | Start the regular local dashboard |

A missing Gemini key is expected for a search-only setup. Missing model files produce a warning until `--model` is requested. Import failures, missing release files, unsafe shared-sample settings and failed checks produce a nonzero exit. The model check uses the existing sample PDF, expected first pages and rendered PNG output.

**Roman Urdu** — Module 10 app chalane se pehle Python, packages aur zaroori files check karta hai. Ye alag temporary database bana kar dekhta hai ke setup sahi hai. Phir Streamlit khol kar upload screen check karta hai. `--model` se sample PDF mein teen sawal dhoondta hai. Is ke liye Gemini key ki zaroorat nahi hoti.
