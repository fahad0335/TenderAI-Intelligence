# Security and private data

TenderAI is designed for local review on a trusted machine. Additional operational controls are required before hosting real bids.

## Reporting an issue

Use GitHub private vulnerability reporting if enabled for this project. Otherwise arrange a private channel with the maintainer through the [author profile](https://github.com/fahad0335) before sharing details. Never post keys, exploit details, unredacted logs, company data, private PDFs or database contents in public issues. Reproduce with synthetic inputs.

## Data boundaries

| Activity | Exposure |
| --- | --- |
| Upload and search | The Streamlit host receives the PDF. Search runs there. Initial model download can reach Hugging Face. |
| Ask Gemini | The question and up to three passages can be transmitted to Google. |
| Automatic screening | Opt-in extraction can send readable tender text across batches. Optional semantic comparison can share selected facts. |
| Company history | The SQLite file contains account information, profile records, file contents, cached results and reports. Downloads produce additional copies. |

## Operator controls

- Treat PDFs and model output as untrusted. Review source wording and page coverage. Restrict network access, upload size, storage, concurrency and API usage.
- Inject secrets at runtime. Disable shared samples from local uploads. Keep agent access disabled and never embed keys in examples, images, URLs or CI logs.
- Protect the database directory and sidecars with host permissions, encrypted storage, retention controls and tested backups. Use a TLS gateway and authenticated, restricted access for hosted demonstrations.
- Verify account isolation, session expiry, logout and report ownership on every deployment. Use synthetic records in shared demos.
- Keep a written response plan. If a secret may have been shared, revoke or rotate it at its provider, inspect usage, replace the private configuration and review all distributed copies. Removing a line from a later revision cannot revoke a credential.

See the [deployment checklist](modules/m10_deployment/deployment_checklist.md) for launch conditions.
