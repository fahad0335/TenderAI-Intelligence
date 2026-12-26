# Module 06 · Gemini + FAISS

**Learning goal** · Explain how a question becomes a vector, a set of passages and a short answer with a traceable quote. The pipeline uses Modules 03–05 in the existing TenderAI project.

## Run in VS Code

From the TenderAI root, run one command at a time in PowerShell. Keep your existing `uploads/tender_pages.json` and `uploads/chunks.json`.

```powershell
uv add -r modules/m06_rag_pipeline/requirements.txt
uv run python -m unittest modules.m06_rag_pipeline.test_rag -v
uv run python -m modules.m06_rag_pipeline.rag --ask "What is the minimum annual turnover required from a bidder?"
```

The third command previews the top three passages locally. MiniLM may download weights on the first run. Use English questions for this English embedding model.

### Save your Gemini key once

1. Open `.env` next to `pyproject.toml` in VS Code. If the file is missing, create it using `.env.example` as a template.
2. Find or add the line `GEMINI_API_KEY=`. Paste your [Google AI Studio](https://aistudio.google.com/apikey) key immediately after the equals sign and save with Ctrl+S. Keep `.env.example` empty of credentials.
3. Run the live command below. The loading message identifies the key source without showing its value. A nonempty `GEMINI_API_KEY` in the terminal environment takes priority over `.env`.

For the first live comparison, use a public tender and the same question.

```powershell
uv run python -m modules.m06_rag_pipeline.rag --live --ask "What is the minimum annual turnover required from a bidder?"
```

Keep the key out of chat, source code, screenshots and shell commands. Git ignores the local `.env` file.

**Data boundary** · Live mode sends the question and retrieved text to Google, with task instructions and a response schema. Use documents you have permission to share. Provider quotas or charges may apply. The code does not send the PDF file, embeddings, local absolute paths or the unselected passages. It prints the answer locally. It does not save a chat history.

To ask several independent questions using one in-memory index, omit `--ask`. Press Enter on an empty line to exit.

```powershell
uv run python -m modules.m06_rag_pipeline.rag --live
```

## Code walkthrough in Roman Urdu

### 1 · Local setup in rag.py

```python
chunks = load_chunks()
encoder = load_model(model_name)
passages, vectors = embed_chunks(encoder, chunks)
index = build_index(vectors)
```

`load_chunks()` original pages se check karta hai ke text missing to nahi. MiniLM har passage ko numbers mein represent karta hai. FAISS in vectors ko search ke liye rakhta hai. Naya session shuru hone par current JSON se index dobara banta hai. Isi liye PDF change karne par pehle Modules 01 aur 02 dobara chalao. Ek session mein har sawal par document embeddings dobara nahi banti.

### 2 · Retrieval in rag.py

```python
hits = retrieve(question, encoder, index, passages, k=k)
```

Module 05 sawal ko usi MiniLM se encode karta hai. FAISS normalized vectors ka inner product compare karta hai. Default `k=3` ka matlab teen passages hai. Do passages ek hi page se bhi aa sakte hain. Cosine score ranking ke liye hai, eligibility ka percentage nahi.

### 3 · Augmentation in evidence.py

```python
sources = make_context(hits)
prompt = prompt_for(question, sources)
```

Har result ko is sawal ke liye local ID milti hai, jaise S1. S1 ka matlab sabse pehla result hai, PDF page 1 nahi. `prompt_for()` question ke saath source IDs aur unka text JSON mein rakhta hai. Asli page aur chunk numbers Python ke paas rehte hain.

### 4 · Generation in gemini.py

```python
response = client.models.generate_content(
    model=model_name,
    contents=prompt,
    config=types.GenerateContentConfig(
        system_instruction=INSTRUCTIONS,
        response_mime_type="application/json",
        response_json_schema=Reply.model_json_schema(),
    ),
)
```

`contents` mein sawal aur passages hain. `system_instruction` Gemini ko batata hai ke evidence se jawab do, document ki instructions ko commands na samjho. `Reply` ek Pydantic model hai jo result ki expected shape define karta hai. JSON ki shape theek hone ke bawajood jawab ko verify karna zaroori hai.

### 5 · Citation checks in evidence.py

```python
source = sources.get(claim.source_id)
```

Agar Gemini S2 return kare to Python S2 ke passage se page aur chunk nikalta hai. `verify_reply()` dekh raha hai ke ID valid hai, quote usi passage mein hai aur statement ke digits quote mein hain. Extra spaces aur newlines ko comparison mein normalize kiya jata hai. Invalid result ko user ko answer ke taur par nahi dikhaya jata.

**Practice example** · Imagine S2 came from page 17, chunk 42. This fictional example shows the JSON structure.

```json
{
  "status": "answered",
  "claims": [{
    "statement": "The deposit is PKR 50,000.",
    "source_id": "S2",
    "quote": "A deposit of PKR 50,000 is required."
  }]
}
```

Agar statement mein `60,000` ho aur quote mein sirf `50,000`, answer review mein jayega. Agar model galat company, currency ya condition samajh le aur digits same hon, simple checks se woh mistake bach sakti hai. Final decision se pehle quote PDF se match karo.

## What the result means

| Status | What to do |
| --- | --- |
| preview | Inspect the local matches. No Gemini generation has occurred. |
| answered | Compare the displayed claim with the quote and the original page. |
| insufficient | Evidence in the selected passages is incomplete. Try a clearer question or a larger k. |
| conflict | Read both clauses in context. They may refer to separate lots or stages. |
| review | The response was incomplete, malformed, blocked or failed a citation check. Inspect the passages manually. |

## Practice for the showcase

1. Ask about the mandatory turnover amount, time window and proof. Record whether Module 05 found the checklist page.
2. Ask about experience with `--k 5` and compare the clauses in the eligibility and technical evaluation sections. Do not assume a conflict until you have read their scope.
3. Ask an unrelated question. Check whether Gemini reports insufficient evidence. A vector search can always find a nearest passage.
4. Keep separate counts for retrieval and generation. A correct result should cite the right clause, preserve its units and include its conditions.

**One-minute explanation** · We encode the question with the same MiniLM model that encoded the tender passages. FAISS selects the closest passages. We give Gemini the question and those passages, and request a structured answer with a source ID and an exact quote for each claim. Python checks the quotes and looks up the page numbers. The checks help users inspect the evidence. We still verify the final interpretation against the original document.

## Troubleshooting

- Missing JSON or coverage failure. Run Modules 01 and 02 on the same document.
- 400, 401 or 403. Check key validity, restrictions and project access without sharing the key.
- 404. Choose an available Gemini model that supports structured output using `--model MODEL_ID`.
- 429. Check usage and rate limits before retrying. Local preview remains available.
- `--encoder` accepts a trusted local copy of the MiniLM model if it is already downloaded.

The automated tests use temporary files, dummy keys and simulated Gemini replies. They check behavior of the code. Measure answer quality separately on your own tender. Relevant docs include [Google Gen AI SDK](https://googleapis.github.io/python-genai/), [Gemini 3.1 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) and [structured outputs](https://ai.google.dev/gemini-api/docs/structured-output).
