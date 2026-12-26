# Contributing to TenderAI

Use the [installation guide](docs/deployment.md) and a separate branch. Keep each proposal focused on one workflow. Explain the observed problem, the example input and how to check the result. Confirm licensing and permission to share any contributed material before submission.

## Local checks

```sh
uv sync --locked
uv pip check
uv run python -m compileall -q modules src streamlit_app.py app.py __main__.py tests
uv run python -m modules.m10_deployment.verify_setup --tests
uv run python -m unittest modules.m09_dashboard.test_control_ui -v
uv run python tests/check_reference.py
```

- Use the fictional sample or small in-memory fixtures. Mock paid services. Test guest access and account isolation where relevant.
- Preserve original page and word positions. For ranking changes include the evaluation settings, first-hit disagreements and a reason for any label change.
- For eligibility changes include a passing case, a failing case and an unknown case. Cover incomplete evidence and relevant lot boundaries.
- Keep dependency changes in `pyproject.toml` with the matching `uv.lock`. Explain why the change is required.
- Review staged files and binary assets for credentials, identifiers, private PDFs, report data and generated artifacts. Use the pull request template to record commands and results.

Report vulnerabilities privately using [the security guide](SECURITY.md).
