# Operating the release checks

Start with [platform installation](../../docs/deployment.md). Run commands from the directory containing `uv.lock`.

## 1. Verify the runtime

```sh
uv sync --locked
uv pip check
uv run python -m modules.m10_deployment.verify_setup
```

`environment_check.py` resolves assets relative to the source. It checks access to the nearest existing parent of the configured database. This preflight cannot guarantee free space, actual host permissions or persistence. Migrations run twice against a temporary file to test initialization and reopening. The Streamlit test uses a separate disposable database and starts only the guest screen.

## 2. Configure optional capabilities

| Variable | Default | Effect |
| --- | --- | --- |
| `GEMINI_API_KEY` | Empty | Optional Google API access. Presence checks cannot establish quota, permissions or model availability. |
| `TENDERAI_DB` | `data/tenderai.db` | Database file. Use an absolute path for a private persistent volume. |
| `TENDERAI_ENCODER` | `sentence-transformers/all-MiniLM-L6-v2` | Dashboard model identifier or trusted local directory. |
| `TENDERAI_SHARED_SAMPLE` | `0` | Keep disabled. Enabling it can expose locally extracted sample pages to visitors. |
| `TENDERAI_BATCH_TOKENS` | 12000 | Extraction budget per batch, bounded to 2048–30000. |
| `TENDERAI_MAX_BATCHES` | 80 | Batch cap, 1–200. Incomplete coverage needs review. |
| `TENDERAI_RETRIES` | 2 | Retry cap, 0–3. |
| `TENDERAI_TIMEOUT` | 60 | Request timeout in seconds, 10–120. |
| `TENDERAI_SEMANTIC_CALLS` | 12 | Cap for optional qualitative comparisons, 0–50. |

The root `.env` loader reads only the Gemini key on demand for supported paths. Export other variables before starting Streamlit. For example, a private absolute path can be set with `$env:TENDERAI_DB = Join-Path $HOME 'TenderAI-state/tenderai.db'` in PowerShell or `export TENDERAI_DB="$HOME/TenderAI-state/tenderai.db"` in a Unix shell.

## 3. Exercise the real model and the test suite

```sh
uv run python -m modules.m05_semantic_search.test_search
uv run python -m modules.m10_deployment.verify_setup --model --tests
uv run python -m unittest modules.m09_dashboard.test_control_ui -v
uv run python tests/check_reference.py
```

The first command can download weights. The second forces offline loading. The test subprocess enumerates namespace packages explicitly and selects developer toolbar mode so the existing guide tests can navigate the AI pipeline. The regular dashboard keeps its viewer configuration. The third command exercises that default separately. CI omits `--model` and exercises mocked model paths without model downloads.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Wrong interpreter or missing import | Confirm the current directory, install Python 3.12 via uv and repeat `uv sync --locked`. Use `uv run` to avoid an unrelated environment. |
| Import error for `prepare_pages` | Verify the full Module 02 file came from the same checkout. Avoid combining historical ZIP overlays. |
| Encoder warning or missing weights | Warm the cache once with the Module 05 exercise, or configure the trusted snapshot path. Run `--model` again. |
| FAISS or Torch wheel error | Check CPU architecture, Python compatibility and access to the configured CPU wheel index. On Linux verify the OpenMP runtime. |
| Port already in use | Read the actual printed URL. Set `STREAMLIT_SERVER_PORT` to an available port before starting the launcher. |
| Storage unavailable | Check permissions, available disk space, mounted paths and schema version. Preserve the file and restore only from a verified backup. |
| Gemini access or quota error | Check secret injection, authorized project, current model access and quota privately. Use local search while resolving access. |
| Incomplete report | Inspect page coverage, skipped chunks, OCR quality and limits. Confirm facts against the original before deciding. |

A bare-mode warning from Streamlit's test harness may appear during local verification. Check the exit status and actual assertions. A successful health endpoint alone cannot prove that the script rendered, so Module 10 also executes the UI with AppTest.
