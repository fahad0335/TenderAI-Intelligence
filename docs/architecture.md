# System architecture

[Project](../README.md) · [Pipeline](data_pipeline.md) · [Storage](database_schema.md) · [Deployment](deployment.md)

## Components and trust boundaries

```mermaid
flowchart TD
    Browser["Guest or signed-in browser"] --> App["Streamlit session"]
    App --> Input["PDF bytes and validation"]
    Input --> Prep["Page extraction and word spans"]
    Prep --> Encode["Shared CPU encoder"]
    Encode --> Dense["Document FAISS index"]
    Prep --> Lex["Document BM25 index over fitted passages"]
    Dense --> Fusion["Rank fusion"]
    Lex --> Fusion
    Fusion --> Evidence["Ranked passages and original pages"]
    Evidence --> App
    Evidence --> QA["Optional question and up to three passages"]
    QA --> Google["Google Gemini"]
    Google --> Verify["Schema and evidence checks"]
    Verify --> App
    App --> Account["Authenticated company context"]
    Account --> DB["Private SQLite file"]
    Account --> Auto["Opt-in screening of readable text"]
    Prep --> Auto
    Auto --> Google
    Google --> Validate["Requirement validation and comparisons"]
    Validate --> DB
    App --> Local["Template or manual review"]
```

The [dashboard](../modules/m09_dashboard/dashboard.py) orchestrates Streamlit widgets. The [workspace](../modules/m09_dashboard/workspace.py) owns the PDF, page mapping and document-specific retrieval engine. The encoder can be reused across sessions. Access to the encoder and PDF rendering is guarded by locks. Neither lock provides an authorization boundary. Authorization belongs to the [account layer](../modules/m09d_company_management/database.py).

The browser uploads to the Streamlit server. On a laptop, the server can be the same machine. On a hosted instance, even a local search transfers the file to that host. External Gemini processing is a separate transfer. Downloading model files can also require network access.

## Application request lifecycle

```mermaid
flowchart LR
    Event["Widget event"] --> Run["Streamlit rerun"]
    Run --> Session["Restore and validate session"]
    Session --> Route["Resolve route and active company"]
    Route --> State["Read current document state"]
    State --> Work["Run requested action"]
    Work --> Store["Update session or scoped records"]
    Store --> Render["Render evidence and controls"]
    Render --> Event
```

- The local launcher starts Streamlit on localhost. The hosted wrapper executes the same script, including its handling of expired sessions and storage errors.
- A guest can open the fictional tender without creating an account. Changing PDF discards the old document context. Opening a saved assessment reads the stored snapshot.
- Search ranks a single document. A bid decision may depend on multiple unrelated sections, so automatic analysis uses a separate batch path. See [eligibility](eligibility_engine.md).
- The legacy CLI exercises use files under `uploads/`. Their outputs are independent of the interactive workspace. In particular, Module 01 is an executable extraction script with file side effects. The checks avoid importing it.

## Design trade-offs

Exact vector search is easy to inspect at the scale of one document. Encoding, concurrent copies of indexes, PDF rendering and password hashing all consume memory. A shared model reduces repeated loading while its lock can serialize work. SQLite transactions keep local writes simple. Scaling across replicas would require coordinated storage, jobs, session management and access controls. The current release assumes a single trusted host.
