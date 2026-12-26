# From PDF to a traceable hit

[Architecture](architecture.md) · [Hybrid retrieval](hybrid_search.md)

## Reading a document

```mermaid
flowchart TD
    Upload["Uploaded bytes"] --> Guard["Size and PDF signature"]
    Guard --> Open["Open with PyMuPDF"]
    Open --> Limits["Check lock and page and text limits"]
    Limits --> Pages["Extract in original page order"]
    Pages --> Clean["Normalize whitespace per page"]
    Clean --> Window["150 words with 25 words of overlap"]
    Window --> Meta["Carry page and inclusive positions"]
    Meta --> Index["Fit passages and build indexes"]
```

[Workspace validation](../modules/m09_dashboard/workspace.py) checks a 25 MiB file ceiling, a PDF marker in the first 1,024 bytes, 1–250 pages, 900,000 characters and a 90,000-word cap. Encrypted PDFs requiring a password need an authorized unlocked copy. Reading order in complex tables, multi-column layouts and scans can differ from what a human sees. Missing text remains a coverage concern. Optional OCR belongs to the automatic screening path.

## Word windows

[Module 02](../modules/m02_text_preparation/prepare_text.py) keeps each page independent. It normalizes whitespace, preserves paragraph boundaries and uses the original page ordinal. A blank middle page cannot shift later evidence onto the wrong page. Chunk IDs identify sequential chunks across the document.

For a 300-word page the windows are **1–150**, **126–275** and **251–300**. The 125-word stride repeats 25 words of context at each boundary. The last window finishes at the final word. A clause spanning pages may still require manually checking both pages.

## Encoder and index

```mermaid
flowchart LR
    Chunk["Page-local chunk"] --> Count["Count model tokens"]
    Count --> Check{"Within token limit?"}
    Check -->|No| Split["Bisect at a word boundary and adjust offsets"]
    Split --> Count
    Check -->|Yes| Fit["Fitted passage"]
    Fit --> Mini["MiniLM on CPU"]
    Mini --> Matrix["Normalized float32 matrix"]
    Matrix --> Flat["FAISS IndexFlatIP"]
    Fit --> Map["Passage metadata and BM25"]
```

The [encoder](../modules/m03_embeddings/embeddings.py) defaults to `sentence-transformers/all-MiniLM-L6-v2` on CPU with remote code disabled. It counts tokens before encoding. A procurement identifier can consume many tokens even when it is a single word. Splitting oversize passages preserves the parent chunk reference and adjusts page offsets. The default produces 384 features per passage with batches of 16. [FAISS](../modules/m04_vector_database/vector_index.py) keeps normalized vectors in passage order.

## Visual evidence

The PDF viewer slices the page's extracted words using `start_word - 1` and `end_word`. A highlight is drawn only when the sliced tokens equal the passage's tokens. Matching word rectangles are merged by line on a temporary page. A mismatch leaves the page unmarked. Keep the original file for checking table headings, exceptions and addenda.

[See a real page preview generated from the fictional example](../assets/diagrams/sample-evidence.png).
