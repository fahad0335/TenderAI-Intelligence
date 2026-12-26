# TenderAI • Module 09 · Streamlit dashboard

## 1. Project mein save karo

VS Code mein apna pehle se bana hua TenderAI folder kholo. Isi folder mein `pyproject.toml` aur `modules` hone chahiye. Naye ZIP mein sirf `modules/m09_dashboard/` ki files hain. Pehle se maujood README apni jagah rahegi.

ZIP ko project ke root mein rakh kar PowerShell mein ye commands ek dafa chalao. Agar files pehle hi extract kar li hain to agle step par jao.

```powershell
Expand-Archive -LiteralPath .\TenderAI_09_Dashboard.zip -DestinationPath .
tree.com .\modules\m09_dashboard /F /A
```

Agar terminal kahe ke koi file pehle se maujood hai to pehle uski local copy check karo. Is module ke liye naya uv project banane ki zarurat nahi hai.

## 2. Test aur run

Modules 02 se 08B tak pehle se project mein hone chahiye. Python 3.12 aur Streamlit 1.69.0 ke saath ye version test hua hai.

```powershell
uv run python -m unittest modules.m09_dashboard.test_dashboard -v
uv run python -m modules.m09_dashboard.run
```

Pehli command bina live Gemini request ke 15 tests chalati hai. Doosri command Streamlit dashboard start karti hai. Agli baar sirf doosri command chalao.

| File | Iska kaam |
| --- | --- |
| [run.py](run.py) | Streamlit ko localhost par start karta hai |
| [dashboard.py](dashboard.py) | PDF upload, tabs, search, citations aur session state |
| [workspace.py](workspace.py) | PDF reading, indexing, search aur Gemini ke functions ko jorta hai |
| [screening.py](screening.py) | Company form aur Module 07 ki report |
| [design.py](design.py) aur [style.css](style.css) | Cards, page layout, colors aur text highlighting |
| [test_dashboard.py](test_dashboard.py) | Local tests aur ek simulated Gemini reply |
| [__init__.py](__init__.py) | Python package ki pehchan |

Pehli dafa MiniLM model download ho sakta hai. Agar model pehle se machine par hai, uske local folder ke liye environment variable `TENDERAI_ENCODER` set kar sakte ho. Browser khud na khulay to terminal ka Local URL kholo. Server rokne ke liye Ctrl+C.

## Code ko request ke order mein samjho

### 1. PDF ka text aur uska page number saath rakho

`dashboard.py` mein `start()` upload leta hai. `workspace.py` mein `extract_pdf()` PDF ko memory mein kholta hai. Neeche asal loop ka chhota version hai.

```python
with pymupdf.open(stream=data, filetype="pdf") as pdf:
    for n, page in enumerate(pdf, 1):
        rows.append({"page": n, "text": page.get_text("text")})
```

`enumerate(pdf, 1)` pehli page ko 1 deta hai. Is tarah jab koi result page 17 batata hai to hum PDF ka wohi page khol sakte hain. PDF ke andar printed page number kabhi PDF viewer se alag hota hai. Yahan hum PDF viewer ka number dikhate hain.

Text wali PDF use karo. Limit 25 MB, 250 pages, 90,000 words aur 900,000 characters hai. Scan-only PDF ko pehle OCR chahiye. OCR image mein likhe words ko searchable text banata hai. Blank pages ko app flag karti hai. Agar Module 01 ki `uploads/tender_pages.json` hai to **Use last local extraction** se text dekh sakte ho. Original page preview ke liye PDF upload karo.

### 2. Text se search index banao

`workspace.py` mein `prepare()` aur `index_document()` ki teen important lines dekho.

```python
clean, chunks = prepare_pages(pages, size=150, overlap=25)
passages, vectors = embed_chunks(encoder, chunks)
engine = HybridSearch(encoder, build_index(vectors), passages)
```

- Module 02 ek page ke text ko 150 words tak ke chunks mein rakhta hai. Do saath wale chunks mein 25 words repeat hote hain taake boundary par sentence ka context bach sake.
- Module 03 MiniLM se har passage ko numbers ki list mein badalta hai. Is list ko embedding kehte hain. Model ki token limit cross ho to chunk aur chhota hota hai. Is wajah se PSEB example mein 137 chunks se 163 passages bane. Har passage ke 384 numbers hain.
- Module 04 in vectors ko FAISS index mein rakhta hai. Module 08B unhi passages ke keywords ka BM25 index banata hai. Dono lists mein ek hi passage ki pehchan `passage_id` hai.

### 3. Har click par indexing kyun repeat nahi hoti?

```python
S = st.session_state
S["doc"] = backend.index_document(filename, pdf, prepared, model)
```

Streamlit button click par Python script dobara chalata hai. `S["doc"]` isi browser session ka document aur index yaad rakhta hai. Model ko `@st.cache_resource` se reuse karte hain. **Change PDF** par `reset()` purane results, forms aur manually enter ki hui session key clear karta hai. Environment wali key process mein available rehti hai. Refresh se pehle zaroori profile ya report download kar lo.

### 4. Ek hi sawal par teen methods compare karo

`dashboard.py` mein `search_panel()` ka core ye hai.

```python
hits = doc.search(q, METHODS[method], k)
```

`q` sawal hai aur `k` results ki ginti. FAISS meaning ke qareeb passages laata hai. BM25 exact terms jaise “affidavit” aur “Lot 2” ko weight deta hai. RRF dono ki ranking combine karta hai. Misaal ke taur par agar koi passage FAISS mein second aur BM25 mein first hai to usay `1/62 + 1/61` milta hai. Kisi list mein na aane par us list se zero milta hai. Ye score ranking ke liye hai. Isay accuracy percentage samajhna ghalat hoga.

**Full passage and ranking** mein dono ranks dekho. **View page** se original page kholo. `render_page()` word positions ko text se match karta hai aur exact match milne par passage highlight karta hai. Original file par koi change nahi hota.

### 5. Gemini ko evidence kaise milta hai?

```python
hits = doc.search(q, "rrf", 3)
result = backend.ask_gemini(key, q.strip(), hits, DEFAULT_MODEL)
```

`qa_panel()` har sawal ke liye fresh hybrid search karta hai. **Ask Gemini** press karne par sawal aur maximum 3 passages Google ko jate hain. Har sawal alag hai. Purani chat ya company form automatically prompt ka hissa nahi bante. Sensitive content ke liye permission check karo. API charges lag sakte hain.

Agar terminal mein `GEMINI_API_KEY` set hai to app usay read karti hai. Warna top par **Gemini** kholo, session key private field mein paste karo aur Enter dabao. Key ko source code, GitHub ya screen recording mein mat rakho.

Module 08B ka `generate_answer()` passages ko S1, S2, S3 IDs deta hai. Module 06 ka `verify_reply()` check karta hai ke quote usi source mein hai aur claim ke numbers quote mein hain. Page aur chunk local result se milte hain. Galat quote par **review** aata hai. Evidence kam ho to **insufficient** aur contradictory clauses par **conflict** aa sakta hai. Valid quote ke bawajood meaning ghalat samjha ja sakta hai. PDF khol kar check karo.

### 6. Eligibility ka decision kahan se aata hai?

`screening.py` form banata hai. `workspace.py` mein `screen()` ye line chalata hai.

```python
return evaluate(Company.model_validate(profile), self.pages)
```

`Company.model_validate` input ka format aur values check karta hai. Module 07 ka `evaluate` phir selected rules apply karta hai. Blank field unknown rehti hai. **REVIEW** ka matlab hai aur evidence chahiye. **N/A** ka matlab hai condition apply nahi hoti.

Ye 19 selected checks September 2025 ke PSEB NSHRDP Phase-I example ke liye hain. App 71 pages, tender ID aur relevant clauses ke markers check karti hai. Ye checks kisi amended PDF ki authenticity prove nahi karte. Doosri PDF par search aur Q&A use kar sakte ho. Eligibility ke liye pehle us tender ke rules review aur implement karne honge. Company ke documents ki authenticity confirm karna aur final decision insan ki zimmedari hai.

## Ma'am ko 2-minute demo

1. **0–25 seconds** — Presentation se pehle PDF ek dafa index kar lo. Dashboard par 71 pages, 137 chunks aur 163 passages dikhana. Extra splits ka reason token limit hai.
2. **25–55 seconds** — “What is the maximum age allowed for the affidavit about blacklisting?” wala sample select karo. Test mein pehla result page 17, chunk 39 tha. Wahan “not older than one month” dikhao. Phir page 70 ka form khol kar dono ka farq batao.
3. **55–85 seconds** — Gemini mein “What is the mandatory minimum turnover for eligibility?” poochho. Iss query ke local test mein page 17, chunk 38 second pe tha. Isi liye hum top 3 bhejte hain. Citation se page 17 check karo. Agar internet down ho to Hybrid search mein wohi question use karna.
4. **85–120 seconds** — Eligibility mein **Load demo** se fictional company kholo. Year 2 ke 100000000 par PASS. 99999999 type karke Enter dabao to FAIL. Field khali karke Enter dabao to REVIEW. Baqi dono saal limit se neeche hain. **Download report** se JSON save kar lo.

## Agar ma'am poochein ke tests kya prove karte hain

Offline tests upload, PDF errors, local search, source matching, form validation aur app reset check karte hain. Gemini response ko tests mein simulate karte hain taake key aur billing ki zarurat na ho. Retrieval quality ke numbers ke liye Module 08B ka benchmark dekho. Unit tests ka pass hona Gemini ki answer accuracy ka measure nahi hai.

## Agar problem aaye

- **Missing module** — Project root mein `Test-Path .\modules\m08b_hybrid_search\hybrid.py` chalao. Agar False aaye to pehle Module 08B usi project mein extract karo. `uv run python -c "import streamlit as st; print(st.__version__)"` se Streamlit ka version bhi dekh sakte ho.
- **Index load error** — Pehle internet ya local MiniLM path check karo. Phir chhoti searchable PDF try karo.
- **Gemini button disabled** — Key apply karo aur Enter dabao. Quota ya model issue par local search aur eligibility use kar sakte ho.
- **No matching eligibility template** — App ka sample PSEB tender kholo aur usi PDF ko upload karo. Kisi aur tender ko force karke PASS mat dikhana.
