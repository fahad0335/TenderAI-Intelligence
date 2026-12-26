# TenderAI 09D · Local company management

A bidder can reuse a single profile across procurement exercises, switch between companies, and retain dated assessments after editing a declaration. The original dashboard still serves guest search and Q&A. The account layer owns persistent data. [Module 09C](../m09c_dynamic_eligibility/README.md) uses only the active profile for comparison.

## Run on Windows

Use the project's Python 3.12 environment. From PowerShell in the TenderAI root run

```powershell
uv run python -m modules.m09_dashboard.run
```

1. Choose **Login / Register**, select **Register**, and enter a unique email and a 12–128 character passphrase. Select **Login** after registration. Signing in starts a fresh private session. Sign in before uploading a private tender.
2. Choose **Create Company Profile**. Only the company name is mandatory. Use the row controls in the financial, project, certificate and attribute tables to enter multiple records. Save. The sidebar's **Active company** selection persists across restarts.
3. Under **Settings**, authorize automatic Gemini processing once if permitted. Qualitative technical comparisons have a separate switch. Review the costs and privacy notice before enabling either. The existing server environment, session key control and on-demand Module 06 local key loader are supported for automatic analysis.
4. Choose **Tender Upload**. A signed-in upload opens the workspace automatically. If a company is created after opening the PDF, saving it triggers the pending comparison. The search and Q&A tabs remain independent. **Change PDF** clears document state while preserving your login.
5. Use **Report History** to read or download a dated report. With no document open, **Reopen PDF with active company** loads the saved original for a fresh comparison against the active profile. Earlier reports remain separate. **Logout** revokes the current session and clears the workspace.

## Recording facts accurately

- A blank declaration means unknown. Select No only when the answer is explicitly negative. Zero employees, zero turnover and a missing entry are different facts.
- Financial records use the year in which the financial year ends. Enter full amounts without separators and a three-letter currency code. A row's currency overrides the reporting currency. Specify the last completed year for rolling periods. Do not enter an estimate as an audited amount.
- Enter completed project dates as YYYY-MM-DD, unique project names and exact categories. A qualifying project count uses declared completion certificates. Only mark the history complete if it contains all relevant work. Use a distinct name for each certificate. Include expiry or indicate perpetual validity.
- Enter branch cities separated by commas. Custom facts use a name, value, unit and optional currency. Use the unit boolean and value Yes or No for a declared condition. Never store credentials.
- Completeness is the fraction of populated top-level profile fields, excluding the optional legacy snapshot. A nonempty collection counts once. This is a data-entry measure and conveys no assurance that a bid will qualify.
- **Import JSON** creates a new company. Export a profile first to see the current format. Module 07 files are validated by the existing Company model. The original relative years and lot-specific statements stay in a separate reviewed snapshot. The general profile receives the company name, bidder type, currency and positively declared locations. Enter actual fiscal years before using historic figures on a new tender. A registration certificate is distinct from a declaration of registration. **Export original Module 07 profile** retrieves the unchanged imported facts.
- A supporting PDF is an owner-only attachment. It is neither transmitted as company evidence nor independently authenticated by this app. Recheck documents externally. Files are limited to 10 MB and 250 pages. Locked PDFs and embedded attachments are rejected. The uploader is not a malware scanner.

## Architecture and persistence

The entry point delegates account navigation to `navigation.py`. Form data flows through `profile_ui.py`, Pydantic models in `company_schema.py` and the `Companies` service. `database.py` initializes SQLite on first account use. Each operation opens a short transaction with foreign keys enabled. The database defaults to `data/tenderai.db` under the repository root. Set the server-side `TENDERAI_DB` environment variable to an absolute private path for another installation. Do not point two installations at the same writable file over a network share.

| Relation | Purpose and boundaries |
| --- | --- |
| users, sessions | Unique canonical email, password hash, lockout state, preferences and expiring, revocable session digests |
| companies | Owner, name, scalar JSON, original Module 07 snapshot, revision and a unique active flag per owner |
| financial_records, company_projects, company_certifications, company_attributes | Ordered Pydantic-validated records linked through the pair of owner ID and company ID |
| company_documents | Deduplicated private PDF BLOBs per company |
| tender_documents | Original PDF bytes and fingerprints unique per user. No user filenames become filesystem paths |
| extracted_requirements | Successful structured batches and separately keyed qualitative answers for a particular owner, PDF and configuration |
| eligibility_reports, eligibility_results | Immutable dated headers, relevant facts, coverage and ordered clause decisions |
| jobs | Expiring, renewable lease per user and tender to prevent concurrent duplicate requests |

An update checks the saved company version and atomically replaces that company's ordered child rows. An outdated edit rolls back. Report rows never reference mutable profile values for rendering. History records the version used for the initial calculation. Changes to irrelevant fields such as contact information can reuse that snapshot. Per-user document and company constraints prevent foreign records being linked by ID. All user values are parameters. The table names for child records come exclusively from a fixed internal map.

Schema upgrades use an ordered list of transactional migrations and SQLite user_version. An unknown newer version is refused. Back up the private database with SQLite's backup API, or copy it after all processes using it are stopped. Protect backups under the same access policy.

## Privacy and operational limits

`authentication.py` stores a salted Argon2id hash using the locked cryptography package, with 64 MiB memory, three iterations and one lane. Passwords are never written to SQLite. Five invalid attempts lock the account for a minute. Session tokens are random and stored in memory, with only a digest in SQLite. Idle expiry is 30 minutes and the absolute limit is 12 hours. See the [cryptography API](https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/) and [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

This is a local, single-host application. The database and downloads are not encrypted by this application. Use Windows account permissions and disk encryption. Host administrators can access local files. The shared Module 01 extraction is hidden by default because it has no owner. A trusted operator can set `TENDERAI_SHARED_SAMPLE=1` before starting the server to share that file with all visitors. Only do so for an intentionally public sample. Private uploads are never written to the shared uploads folder. The shared Streamlit resource cache contains only the encoder. Session state and owner-scoped database queries handle private records.

For hosted use, add managed identity, email verification and account recovery, TLS, an encrypted storage and backup policy, rate limiting at the service boundary, malware scanning, retention controls and per-account API budgets. The existing server key can incur charges for opted-in accounts. Never share this localhost installation publicly.

## Verification

From the project root run

```powershell
uv run python -m unittest modules.m09d_company_management.test_company_management modules.m09d_company_management.test_workflow modules.m09c_dynamic_eligibility.test_dynamic_eligibility -v
```

Tests use temporary SQLite databases, generated PDFs and mocked inference. They exercise owner checks, schema startup, stale edits, logout, import, private attachments, uploads before profile creation, company switching, report downloads, reopening a saved tender and regression paths. [Roman Urdu walkthrough](GUIDE.md).
