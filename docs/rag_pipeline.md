# Evidence-grounded question answering

[Retrieval](hybrid_search.md) · [Evidence validator](../modules/m06_rag_pipeline/evidence.py) · [Gemini client](../modules/m06_rag_pipeline/gemini.py)

```mermaid
flowchart TD
    Ask["Question"] --> Retrieve["Rank passages"]
    Retrieve --> Has{"Any evidence?"}
    Has -->|No| Abstain["Insufficient evidence"]
    Has -->|Yes| Prompt["Question and at most three labeled sources"]
    Prompt --> Gemini["Gemini structured response"]
    Gemini --> Schema["Pydantic reply validation"]
    Schema --> Quotes["Check source IDs and exact quotes"]
    Quotes --> Numbers["Check numeric support and conflicts"]
    Numbers --> Display["Show validated claims with local page metadata"]
    Schema --> Review["Review unverifiable output"]
    Quotes --> Review
    Numbers --> Review
```

## Request contract

The workspace calls [generate_answer](../modules/m08b_hybrid_search/answers.py). It bounds context to three hits, associates each with a source ID and serializes text as untrusted data. The system instructions ask for supported claims and contiguous evidence. The default model identifier in the code is `gemini-3.1-flash-lite`. Actual access depends on the configured Google project. Search and manual review work independently of that access.

## Response contract

1. Check completion and parse the structured reply. Treat an unusable generation as an error or a review case.
2. Accept an explicit insufficient-evidence outcome with no claims. Silence on one page cannot establish that a rule is absent everywhere.
3. Resolve each cited ID against the exact contexts sent. Normalize whitespace and require the quote to occur in its source.
4. Check numerical tokens against the quote. Require distinct evidence for a conflict. Attach page and chunk IDs from the local mapping.
5. Review the page, including nearby exceptions. Validating a quotation cannot prove that the interpretation follows logically.

For example, a claim that changes the sample security amount to PKR 500,000 should fail numerical support if its quote contains only PKR 250,000. A correct amount attached to the wrong lot can still mislead a reader. That is why the page viewer matters.

## Failure analysis

Start with retrieval. If the correct page was absent from the top three, compare BM25 with FAISS and inspect nearby windows. If evidence was present, examine the verification outcome and any conflicting clauses. For an access or quota failure, use the local search tab while checking configuration. Never log prompts or private replies to a public issue. The automated suite exercises mocked responses and invalid evidence without live generation.
