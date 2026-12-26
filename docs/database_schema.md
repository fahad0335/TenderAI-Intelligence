# SQLite data model

[Schema and transactions](../modules/m09d_company_management/database.py) · [Authentication](../modules/m09d_company_management/authentication.py) · [Security](../SECURITY.md)

The local default is `data/tenderai.db` under the project root. Set `TENDERAI_DB` to an absolute file path for a mounted private volume. The application creates the parent directory when needed and applies versioned migrations through `PRAGMA user_version`. A database from a newer schema is rejected.

```mermaid
erDiagram
    users ||--o{ sessions : authenticates
    users ||--o{ companies : owns
    users ||--o{ tender_documents : uploads
    users ||--o{ jobs : starts
    companies ||--o{ financial_records : declares
    companies ||--o{ company_projects : lists
    companies ||--o{ company_certifications : holds
    companies ||--o{ company_attributes : adds
    companies ||--o{ company_documents : supports
    tender_documents ||--o{ extracted_requirements : supplies
    tender_documents ||--o{ eligibility_reports : evaluated
    companies ||--o{ eligibility_reports : assessed
    eligibility_reports ||--o{ eligibility_results : contains
```

| Group | Integrity and retention |
| --- | --- |
| Users and sessions | Unique case-insensitive email, Argon2id password hash, processing preferences, failed attempts and lock expiry. Session rows store a SHA-256 token digest, absolute expiry and idle expiry. |
| Companies | Names are unique per user. A partial unique index limits each owner to one active company. The profile has a version and structured child rows keyed by owner, company and position. |
| Documents | Company and tender documents contain raw BLOBs. Fingerprints are scoped to company or owner. The database can contain the entire original PDF. |
| Extractions and jobs | Extraction keys include owner, tender, configuration and batch. Job keys combine owner and fingerprint with a lease token and expiry. |
| Reports and results | Each report references both a company and tender under the same owner. Its dated snapshot records the company and version. Results preserve ordered rows. |

## Operational implications

Foreign keys are enabled inside the transaction wrapper. Composite keys bind child rows to the same owner. The application resolves the authenticated account before accessing records. A successful login creates a token with a 12-hour absolute lifetime and 30-minute idle window. Five failed attempts trigger a temporary lock. These checks should be retested after any changes to account switching, caching or deployment.

`BEGIN IMMEDIATE` serializes writers. Keep a single persistent instance and test contention, backup and restore before accepting operational data. Treat the database and sidecar files as confidential. Password hashing protects passwords only. Document bytes and snapshots need storage-level protection. Stop writes or use a consistent SQLite backup, encrypt it, and test restore to an isolated path. Module 10 uses a disposable file for schema checks.
