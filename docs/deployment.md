# Installation and deployment

[Project](../README.md) · [Verification](../modules/m10_deployment/GUIDE.md) · [Release checklist](../modules/m10_deployment/deployment_checklist.md)

## Local installation

Use 64-bit Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/). The clone commands target the intended repository once published. With a local copy, open its root and start at `uv python install`. The root contains `pyproject.toml` and `uv.lock`.

### Windows PowerShell

```powershell
winget install --id astral-sh.uv -e
# Open a new PowerShell window after installation
git clone https://github.com/fahad0335/TenderAI-Intelligence.git
Set-Location TenderAI-Intelligence
uv python install 3.12
uv sync --locked --python 3.12
uv run python -m modules.m10_deployment.verify_setup
uv run python -m modules.m09_dashboard.run
```

### Linux and macOS

Install uv via the official instructions or use `brew install uv` on macOS with Homebrew. For Linux the standalone installer can be downloaded and reviewed before execution.

```sh
curl -LsSf https://astral.sh/uv/install.sh -o /tmp/tenderai-uv-install.sh
# Inspect the script before running it
sh /tmp/tenderai-uv-install.sh
export PATH="$HOME/.local/bin:$PATH"
```

Then run the following in a terminal.

```sh
git clone https://github.com/fahad0335/TenderAI-Intelligence.git
cd TenderAI-Intelligence
uv python install 3.12
uv sync --locked --python 3.12
uv run python -m modules.m10_deployment.verify_setup
uv run python -m modules.m09_dashboard.run
```

The lock selects CPU PyTorch on Windows and Linux. macOS depends on matching platform wheels for the locked PyTorch, FAISS and numerical packages. Verify the target architecture before use. Windows is the locally exercised platform. The Linux CI definition still needs a hosted run.

### VS Code

Open the repository root, run `uv sync --locked` in its terminal and use **Python → Select Interpreter** to choose `.venv/Scripts/python.exe` on Windows or `.venv/bin/python` on Unix. Start the module in the integrated terminal. Follow the URL printed by Streamlit. Stop it with Ctrl+C.

## Runtime configuration

First indexing downloads MiniLM unless it is cached. To prepare a trusted machine with Internet access, run `uv run python -m modules.m05_semantic_search.test_search` once. Validate offline with `uv run python -m modules.m10_deployment.verify_setup --model`. Model files are external to the Python lock. For controlled installations provision a reviewed model snapshot, point `TENDERAI_ENCODER` at its directory and set `HF_HUB_OFFLINE=1`.

For interactive Q&A, use the masked session key field or configure `GEMINI_API_KEY` through a private environment or host secret. Module 06 and automatic screening can also read the root `.env`. Copy [.env.example](../.env.example) only when no local .env exists. Use a private editor. The other variables must be exported into the process. See [configuration details](../modules/m10_deployment/GUIDE.md). Never expose a shared provider key through unrestricted public access.

## Hosting options

| Target | Entry and configuration | Constraints |
| --- | --- | --- |
| Streamlit Community Cloud | Select `streamlit_app.py` on `main`, Python 3.12. Check the [dependency selection order](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) for root `uv.lock`. | Check build logs for CPU wheels. Budget for cold starts and memory. Treat files and SQLite as ephemeral. Use restricted access and synthetic data. |
| Hugging Face Spaces | Prepare a separate [Docker Space](https://huggingface.co/docs/hub/spaces-sdks-docker) with Space metadata `sdk: docker` and `app_port: 7860`. The image runs as UID 1000. | Configure private access, runtime secrets and a writable persistent mount separately. Point `TENDERAI_DB` and `HF_HOME` at provisioned storage. A rebuild may otherwise discard both. |
| Docker on a controlled host | Use the [Dockerfile](../Dockerfile) and [locked uv installation](https://docs.astral.sh/uv/guides/integration/docker/). Bind to loopback for the initial smoke test. | Use one application instance, protect the volume, terminate TLS at a trusted gateway and impose request, disk and spending limits. |

```sh
docker build -t tenderai:local .
docker run --rm -p 127.0.0.1:7860:7860 -v tenderai-state:/state -v tenderai-cache:/home/tender/.cache tenderai:local
```

Check `http://127.0.0.1:7860/_stcore/health` and open the fictional sample. Confirm UID 1000 can write both mounted paths. Measure peak resident memory during a cold model load, concurrent uploads and password hashing. Weights, indexes, rendered pages and SQLite BLOBs add to package storage. An initial network download is required unless the model cache is prepopulated. OCR support is optional and the container does not install Tesseract.

Before accepting real documents, verify tenant isolation, deletion and retention policies, encrypted backups, restore, consent and provider terms. Restrict uploads and outbound traffic. Keep the Streamlit agent API disabled. Block anonymous access at the host boundary for private installations. No cloud deployment or container runtime certification is implied.
