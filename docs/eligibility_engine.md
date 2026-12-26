# Eligibility and company screening

[Architecture](architecture.md) · [Companies](../modules/m09d_company_management/README.md) · [Automatic workflow](../modules/m09c_dynamic_eligibility/README.md)

| Mode | Scope | Evidence |
| --- | --- | --- |
| Module 07 | Specific September 2025 PSEB Phase-I tender | Source anchors and 19 predefined checks with a structured company profile |
| Module 09B | Other documents | A reviewer selects and records conditions using the [manual panel](../modules/m09_dashboard/tender_review/panel.py) |
| Module 09C + 09D | Signed-in user, active company and authorized processing | Batch extraction, verified clauses, local comparison and versioned reports |

## Automatic assessment

```mermaid
flowchart TD
    Start["Signed-in upload"] --> Gate{"Active profile and consent?"}
    Gate -->|No| Setup["Offer setup and local tools"]
    Gate -->|Yes| Read["Prepare readable pages and track gaps"]
    Read --> Batches["Batch by token budget"]
    Batches --> Reuse["Reuse matching extraction or call Gemini"]
    Reuse --> Evidence["Verify clauses and coverage"]
    Evidence --> Facts["Map requirements to company facts"]
    Facts --> Compare["Compare by lot and alternative group"]
    Compare --> Decision["Count mandatory outcomes and apply coverage gate"]
    Decision --> Report["Save dated snapshot and offer exports"]
```

### Why use a separate extraction pass?

A top-three answer could overlook a disqualifying clause on the last page. The [service](../modules/m09c_dynamic_eligibility/eligibility_service.py) tracks page and chunk coverage, uses bounded batches and reuses compatible results. Unreadable pages, omitted chunks, exhausted limits or unverified model evidence require attention. Local OCR requires a working Tesseract setup. Compare OCR output with the original scan.

### Decision rules

- Only the company name is required to create a profile. Blank and unknown facts can leave a check pending. A missing value cannot establish a confirmed negative.
- [Evidence validation](../modules/m09c_dynamic_eligibility/evidence_validator.py) precedes [profile mapping](../modules/m09c_dynamic_eligibility/profile_mapper.py) and [comparison](../modules/m09c_dynamic_eligibility/comparison_engine.py). Check units, currency, financial period, expiry, project dates and lot scope before interpreting the result.
- Alternative routes in an OR group count as a single obligation. Optional conditions stay outside the mandatory denominator. For example, one passed and five pending mandatory checks give **1/6 = 16.7%**. With no mandatory checks the percentage is undefined.
- A score measures recorded outcomes. Incomplete or uncertain coverage blocks a positive decision even when all known checks pass. Review missing pages, pending facts and the reason attached to each result.
- Qualitative matching is a separate opt-in that can share selected profile evidence with Gemini. It has its own call limit. Keep it disabled when disclosure is unsuitable.

### Reports

The [report generator](../modules/m09c_dynamic_eligibility/report_generator.py) supports PDF, CSV and JSON. History retains the original company version and outcome. Reopening a saved assessment works without another Gemini request. Reopening the PDF with a different active company can start a new comparison. Protect exports like the underlying tender. A reviewer remains responsible for the final bid decision.
