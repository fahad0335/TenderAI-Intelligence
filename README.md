# TenderAI

**Find the clause, inspect the source page and compare a tender with a company profile.**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-234968)](pyproject.toml)
[![Streamlit 1.69.0](https://img.shields.io/badge/Streamlit-1.69.0-b4343a)](streamlit_app.py)
[![FAISS and BM25](https://img.shields.io/badge/Retrieval-FAISS%20%2B%20BM25-006e60)](docs/hybrid_search.md)
[![Gemini optional](https://img.shields.io/badge/Gemini-optional-4254ab)](docs/rag_pipeline.md)
[![SQLite](https://img.shields.io/badge/Storage-SQLite-286086)](docs/database_schema.md)

A bid team may find a submission deadline on one page, a security amount on another and an exception buried in a lot-specific schedule. TenderAI lets a reviewer search a single PDF, check the wording in context and record which mandatory conditions still need evidence.

Built by [Shah Fahad](https://github.com/fahad0335) for the **PSEB AI Engineering Bootcamp**. The project follows the path from page extraction to a working Streamlit application, with retrieval benchmarks, evidence validation and deployment checks.

[Quick start](#quick-start) · [Walkthrough](#walkthrough) · [Screenshots](#screenshots) · [Architecture](#architecture) · [Modules](#modules) · [Evaluation](#evaluation) · [Verification](#verification) · [Deployment](#deployment) · [Limits and security](#limits-and-security) · [Author](#author)

[![TenderAI upload page with the fictional campus network tender and the PDF uploader](assets/screenshots/upload.png)](assets/screenshots/upload.png)

## Quick start

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and open the repository root. See the [Windows, Linux, macOS and VS Code guide](docs/deployment.md) for cloning and platform requirements.

```sh
uv python install 3.12
uv sync --locked
uv run python -m modules.m09_dashboard.run
```

Follow the local URL printed in the terminal. Select **Open sample tender**. The first search session needs the MiniLM model download or a trusted local snapshot. No API key or account is required for local retrieval.

## Walkthrough

### Find the bid security clause

Open the fictional [Campus network upgrade PDF](modules/m09_dashboard/assets/metro-connectivity.pdf) and ask **How much bid security is required?** with hybrid search. The first result points to **page 2**. Check clause 2.1 for **PKR 250,000**, the type of guarantee and its validity period. Switch to BM25 or FAISS to compare the order of results.

[![Three hybrid search results alongside the original PDF with the bid security clause highlighted on page 2](assets/screenshots/hybrid-search.png)](assets/screenshots/hybrid-search.png)

Try the submission deadline on page 1 and payment schedule on page 3. [Inspect the rendered evidence at full resolution](assets/diagrams/sample-evidence.png).

### Screenshots

These captures come from a local Streamlit session using the bundled sample PDF and a fictional company, Harbor Networks. Automatic screening was off. Select any image to see it at full size.

| [Bid dashboard](assets/screenshots/dashboard.png) | [Company profile](assets/screenshots/company-profile.png) |
| --- | --- |
| [![Bid dashboard for Harbor Networks showing profile progress and local search](assets/screenshots/dashboard.png)](assets/screenshots/dashboard.png) | [![Company profile with fictional company details and financial records](assets/screenshots/company-profile.png)](assets/screenshots/company-profile.png) |

<details>
<summary><strong>Manual eligibility review and export</strong></summary>

The reviewer saved the bank guarantee clause for further review. Four other suggestions remain open. The comparison can be downloaded even while the evidence is incomplete.

[![Manual eligibility review with one pending check, four open suggestions and a download control](assets/screenshots/manual-review.png)](assets/screenshots/manual-review.png)

</details>

### Choose a workflow

| User | Task | What to inspect |
| --- | --- | --- |
| Bid coordinator | Upload a searchable PDF and locate deadlines, forms and bid security | Ranking mode, page number, excerpt and original wording |
| Procurement analyst | Ask an optional Gemini question | Quoted evidence, conflicting clauses, missing information and source pages |
| Company administrator | Register, sign in, select a company and maintain its profile | Financial periods, projects, certifications and unknown values |
| Eligibility reviewer | Compare mandatory conditions and revisit reports | Lot scope, coverage warnings, pending checks and recommended actions |

For private work, sign in **before** uploading. Select **Login / Register**, register with a 12–128 character passphrase and log in. Start a company profile with its name. Leave unknown facts blank. Enable automatic processing in **Settings** only when authorized to share the content with Google. Review a saved assessment in **Report History** or export PDF, CSV or JSON.

### Configure optional AI

Use the masked session field or set `GEMINI_API_KEY` privately in the server environment. Module 06 and automatic assessment can also read a root `.env`. Use the [blank template](.env.example) only for a new local file. Keep existing secrets private. [Configuration guide](modules/m10_deployment/GUIDE.md)

## Architecture

```mermaid
flowchart LR
    PDF["Tender PDF"] --> Pages["Numbered pages and word windows"]
    Pages --> Passages["Token-safe passages"]
    Passages --> Dense["MiniLM and FAISS"]
    Passages --> Sparse["BM25"]
    Dense --> Fuse["Reciprocal rank fusion"]
    Sparse --> Fuse
    Fuse --> Viewer["Search and page viewer"]
    Fuse --> QA["Optional Gemini Q and A"]
    QA --> Cite["Validate evidence and citations"]
    Pages --> Screen["Opt-in requirement extraction"]
    Profile["Active company"] --> Check["Compare mandatory conditions"]
    Screen --> Check
    Check --> History["SQLite report history and exports"]
```

- **Extraction and indexing.** PyMuPDF reads numbered pages. Python creates 150-word windows with 25 words of overlap and preserves inclusive positions. Sentence Transformers splits oversize passages for the model and produces normalized 384-dimensional CPU embeddings. NumPy and FAISS keep passage rows aligned.
- **Retrieval.** BM25 rewards matching terms. FAISS searches by inner product. Reciprocal rank fusion combines rank positions across both lists. The viewer highlights a span only when the original PDF words agree.
- **Grounded answers.** Google Gen AI receives the question and at most three passages. Pydantic validation and local checks constrain the returned citations, quotations and numbers.
- **Screening.** Automatic assessment reads batches across the document independently of the Q&A cutoff. A local comparison checks profile facts by lot. Missing coverage prevents a positive outcome.
- **Persistence.** SQLite stores accounts, profiles, documents, reusable extractions and versioned assessments. Passwords use Argon2id. Owner-scoped relationships link reports to companies and tenders.

[System and request lifecycle](docs/architecture.md) · [PDF pipeline](docs/data_pipeline.md) · [Hybrid search](docs/hybrid_search.md) · [Gemini RAG](docs/rag_pipeline.md) · [Eligibility](docs/eligibility_engine.md) · [Schema](docs/database_schema.md)

## Modules

| Module | Responsibility |
| --- | --- |
| [01 · PDF extraction](modules/m01_pdf_extraction/README.md) | Extract pages and identify empty text in the original CLI exercise |
| [02 · Preparation](modules/m02_text_preparation/prepare_text.py) | Clean text and create traceable page-local chunks |
| [03 · Embeddings](modules/m03_embeddings/README.md) | Check token length and encode passages on CPU |
| [04 · Vector database](modules/m04_vector_database/README.md) | Build and inspect a flat FAISS index |
| [05 · Semantic search](modules/m05_semantic_search/README.md) | Retrieve passages and test a fictional corpus |
| [06 · RAG](modules/m06_rag_pipeline/README.md) | Generate and validate evidence-backed claims |
| [07 · Eligibility](modules/m07_eligibility_engine/README.md) | Apply a fixed 19-condition template to the matching PSEB document |
| [08 · Evaluation](modules/m08_evaluation/RESULTS.md) | Evaluate retrieval against labeled questions and controls |
| [08B · Hybrid retrieval](modules/m08b_hybrid_search/RESULTS.md) | Compare dense, keyword, BM25 and fused rankings |
| [09 · Dashboard](modules/m09_dashboard/README.md) | Upload, search, inspect PDF evidence and ask questions |
| [09B · Manual review](modules/m09_dashboard/tender_review/panel.py) | Review conditions for other tenders |
| [09C · Dynamic eligibility](modules/m09c_dynamic_eligibility/README.md) | Extract conditions, validate coverage, compare and export |
| [09D · Company management](modules/m09d_company_management/README.md) | Manage accounts, multiple profiles, settings and history |
| [10 · Deployment](modules/m10_deployment/README.md) | Verify imports, environment, model, database, UI and server readiness |

The earlier keyword prototype remains in [app.py](app.py) and [src](src). The main application uses Module 09. Older course guides describe standalone exercises and ZIP updates. A complete checkout already includes those modules. Use the root lockfile and the startup command above.

## Evaluation

The saved Module 08B benchmark used **one 71-page PSEB RFP**. The table reports first supporting passage ranks for **20 new answerable questions**. Two unsupported controls are excluded.

| Retriever | Hit@1 | Hit@3 | Hit@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: |
| MiniLM + FAISS | 15/20 | 16/20 | 19/20 | 0.8125 |
| Keyword overlap | 16/20 | 19/20 | 19/20 | 0.8667 |
| BM25 | 17/20 | 18/20 | 19/20 | 0.8875 |
| RRF hybrid | 17/20 | 19/20 | 20/20 | 0.9100 |

At the three-passage Q&A cutoff, hybrid retrieval tied keyword overlap. Hybrid ranked the first supporting passage higher on average on this set. On the earlier 15 questions, keyword overlap achieved the highest MRR. These measurements evaluate retrieval only. [Method, both sets and limitations](docs/evaluation.md) · [Recorded ranks](modules/m08b_hybrid_search/reference/new.json)

## Verification

```sh
uv run python -m modules.m10_deployment.verify_setup --tests
uv run python tests/check_reference.py
uv run python -m modules.m05_semantic_search.test_search
uv run python -m modules.m10_deployment.verify_setup --model
```

The suite uses synthetic data, temporary SQLite files and mocked external responses. The Module 05 exercise can fetch weights. The final command requires cached weights and checks three real searches and page previews. See [CI](.github/workflows/ci.yml) and [troubleshooting](modules/m10_deployment/GUIDE.md).

## Deployment

[streamlit_app.py](streamlit_app.py) runs the same dashboard on Streamlit hosts. The [Dockerfile](Dockerfile) uses port 7860 and a non-root user. Check [deployment options](docs/deployment.md) and the [release checklist](modules/m10_deployment/deployment_checklist.md) before hosting. Prefer local use with synthetic documents for demonstrations.

## Limits and security

- A PDF can contain up to 250 pages, 25 MiB, 90,000 words and 900,000 characters. Scans, tables and reading order can affect evidence. Verify all material decisions against the original.
- Gemini requests can incur charges and disclose selected text. Automatic extraction can send much more of the document than individual questions.
- Uploaded records and saved PDFs may be present in SQLite. Protect the host, backups and exports. Ephemeral hosts may lose data on restart.
- Future work includes cross-document evaluation, richer table extraction, pinned model distribution and operational testing of concurrent users.

[Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## Author

**[Shah Fahad](https://github.com/fahad0335)** · Bachelor of Software Engineering, City University

Professional focus in AI Engineering · PSEB AI Engineering Bootcamp
