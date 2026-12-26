# TenderAI | Module 08B · Hybrid Search

**Aaj ka experiment** — Kya FAISS aur BM25 ki rankings mila kar hum Gemini ko zyada dafa sahi passage de sakte hain?

Pehle [RESULTS.md](RESULTS.md) dekh sakte ho. Measured retrieval results ke saath original sawal, expected pages aur har method ki top 5 list `reference` folder mein hai.

## 1. VS Code mein start karo

ZIP ko TenderAI ke root mein extract karo. Modules 03–06 aur 08, unka environment, `uploads/tender_pages.json` aur `uploads/chunks.json` use honge. BM25 aur RRF plain Python mein likhe hain. Koi naya package install nahi karna.

```powershell
uv run python -m unittest modules.m08b_hybrid_search.test_hybrid -v
uv run python -m modules.m08b_hybrid_search.run
```

Pehli command 22 automated tests chalati hai. Doosri command dono sets par retrieval compare karti hai. MiniLM ka pehla download internet maang sakta hai. Gemini request sirf `--live` ke saath jati hai.

| File | VS Code mein kya dekhna hai |
| --- | --- |
| [hybrid.py](hybrid.py) | `tokens`, `BM25`, `fuse` aur `HybridSearch` |
| [questions.py](questions.py) | 20 naye reference answers, pages, evidence ke markers aur 2 controls |
| [benchmark.py](benchmark.py) | Wohi sawal chaar methods ko dena aur rank check karna |
| [answers.py](answers.py) | Optional Gemini calls, saved progress aur grading |
| [run.py](run.py) | Terminal commands aur report paths |
| [test_hybrid.py](test_hybrid.py) | Chhoti examples par code ki checking |

## 2. FAISS aur BM25 kya alag karte hain?

FAISS wale path mein MiniLM sawal ko numbers ki list mein convert karta hai. Module 05 ka `retrieve` FAISS se woh passages leta hai jinke vectors query vector ke qareeb hain. Similar meaning wale sentences mil sakte hain chahe exact words alag hon.

BM25 exact terms ko importance deta hai. Misaal ke liye `CAT6A` ya `QLED` bahut specific terms hain. Har passage mein aane wala word kam useful hota hai. Module 08 ka purana keyword baseline sirf common words count karta tha.

### Step A · Passage ID

```python
self.passages = [dict(p, passage_id=i) for i, p in enumerate(passages)]
self.bm25 = BM25(self.passages)
```

137 chunks mein se kuch encoder ke liye lambe thay. Splitting ke baad 163 passages bane. Do passages ka chunk number same ho sakta hai. Isliye ek hi run mein BM25 aur FAISS dono vector row ka zero-based ID use karte hain. Rank 1 se shuru hoti hai. PDF ki page numbering bhi 1 se shuru hoti hai.

### Step B · BM25 index

```python
for word, frequency in Counter(words).items():
    self.postings[word].append((pid, frequency))
```

Agar passage 54 mein koi word do dafa aaya ho to us word ki list mein `(54, 2)` store hota hai. Is list ko inverted index kehte hain. Query ke waqt har passage dobara parhne ki zaroorat nahi hoti.

```python
self.idf[word] = math.log1p((n - df + 0.5) / (df + 0.5))
```

- `n` total passages hain. `df` woh passages hain jahan word kam az kam ek dafa aata hai.
- `idf` rare terms ko zyada weight deta hai. `log1p(x)` ka matlab `log(1 + x)` hai.
- `tf` us ek passage mein word ki frequency hai. Ek word bohat baar repeat ho to har extra occurrence ka faida kam hota jata hai.
- `k1 = 1.2` repetition ka effect control karta hai. `b = 0.75` passage length ka adjustment control karta hai.

```python
weight = tf * (self.k1 + 1) / (tf + self.length_term[pid])
scores[pid] += self.idf[word] * weight
```

Query ka har unique term ek dafa use hota hai. Jahan koi term match na ho, BM25 us passage ko vote nahi deta.

### Step C · Reciprocal Rank Fusion

FAISS ki similarity aur BM25 ki raw score ki scales alag hain. RRF dono lists mein passage ki position use karta hai. Har list se maximum 30 candidates lete hain.

```python
totals[pid] += 1.0 / (k + rank)
```

Yahan `k = 60` RRF ki constant hai. Top 3 ka matlab Gemini ke paas jane wale passages ki tadaad hai. Dono alag settings hain.

**Real example B06** — Blacklisting affidavit kitna purana ho sakta hai? Relevant evidence page 17, chunk 39 mein hai. Dono methods ne isi passage ko rank 4 di.

```python
faiss_vote = 1 / (60 + 4)
bm25_vote = 1 / (60 + 4)
rrf_score = faiss_vote + bm25_vote  # 0.03125
```

Baaki candidates ko dono lists se itna combined score nahi mila. Isliye woh passage RRF mein rank 1 par aa gaya. 0.03125 ranking score hai. Isay percentage ya probability mat samajhna.

Agar passage kisi ek list ke pehle 30 results mein na ho to us list se zero vote milta hai. Ek hi list mein duplicate ID ko dobara vote nahi milta. Exact tie ho to pehle best individual rank aur phir smaller passage ID use hoti hai.

## 3. Live demo se pehle khud dekho

```powershell
uv run python -m modules.m08b_hybrid_search.run --ask "What is the maximum age allowed for the affidavit about blacklisting?"
```

Pehle passage mein page 17 aur chunk 39 dekho. Us mein affidavit ki one-month limit bhi verify karo. Phir B08 try karo.

```powershell
uv run python -m modules.m08b_hybrid_search.run --ask "What share of the contract can be paid as a mobilization advance against an unconditional bank guarantee?"
```

Is query par top 3 RRF results page 71 par bank guarantee ke baare mein thay. Sahi payment clause page 24 par rank 5 mein aaya. BM25 ke paas woh rank 1 par tha. Compare karne ke liye command mein `--method bm25` lagao.

Module 06 ki pehle wali command ab bhi FAISS use karegi. Hybrid answer ke liye Module 08B ki command chalao.

```powershell
uv run python -m modules.m08b_hybrid_search.run --ask "How much bid security must a supplier provide for Lot 2 hardware?" --live
```

## 4. Evaluation kaise hoti hai?

1. Naye questions aur expected answers retrieval run se pehle likhe gaye. Sab ke expected passages ka text PDF se match kiya gaya.
2. `engine.search(case.question)` ko sirf sawal milta hai. Expected answer ya page ranking ko nahi milta.
3. Pehle paanch results mein `first_rank` correct page, clause ke markers aur facts ko ek hi passage mein check karta hai. Ek sawal ko maximum ek point milta hai.
4. Hit@3 mein sahi evidence pehle teen results mein hona chahiye. 19/20 ka matlab 95% hai. MRR@5 har sawal ke pehle hit ki reciprocal rank ka average hai. Top 5 miss ka contribution zero hota hai.
5. Do extra questions ka reference answer available nahi hai. Inhein retrieval ke 20 mein shamil nahi karte. Live run mein in par `insufficient` check karte hain.

```powershell
code .\uploads\evaluation_8b\new.json
code .\uploads\evaluation_8b\original.json
```

`ranks` mein null ka matlab primary top-5 evaluation mein hit nahi mila. `top5.rrf` ke andar `faiss_rank` aur `bm25_rank` 30 tak ja sakti hain. Wahan null ka matlab us branch ne top 30 mein vote nahi diya. Raw accuracy ke liye sirf automatic value match par depend mat karo.

## 5. Gemini par naye sawal test karo

Pehle 3 requests ka budget rakho. Har live request mein sawal aur zyada se zyada teen retrieved passages Google Gemini ko jayenge. Module 06 ka existing key setup use hota hai. API quota ya charges apply ho sakte hain. Key chat ya source file mein mat likhna.

```powershell
uv run python -m modules.m08b_hybrid_search.run --live --limit 3
```

Agar teen successful replies aa chuke hain to same run mein 19 baqi hain. Agli command baqi questions complete karegi.

```powershell
uv run python -m modules.m08b_hybrid_search.run --live
uv run python -m modules.m08b_hybrid_search.run --review
```

- Sirf naye 20 positive aur 2 control sawal live benchmark mein hain. Progress `uploads/evaluation_8b/live_rrf_main.json` mein save hoti hai.
- Answerable sawal par koi verified jawab na aaye to automatically miss count hota hai. API error ek alag cheez hai. Pehle API error par run rukti hai. Masla theek hone par wahi command resume karegi.
- Grading mein `y` tab jab poora jawab aur evidence sahi hon. `n` galat ya incomplete jawab ke liye. Enter skip karta hai aur `q` rokta hai. Conflict ke case mein warning aur dono claims ko evaluate karo. 20 mein se kitne grade hue woh zaroor report karo.
- Automatic check ek claim aur uske quote mein required facts dekhta hai. Correct paraphrases miss ho sakti hain. Aik number match ho jana poore jawab ko verify nahi karta.
- Same naye questions par live FAISS answers alag compare karne ke liye `--live --method faiss` aur phir `--review --method faiss` chala sakte ho. Yeh additional maximum 22 requests hongi. Purani Module 08 ki Gemini accuracy alag questions ki thi.
- Same method, model, context aur run name ke completed replies reuse hote hain. Naya experiment shuru karne ke liye `--run second` use karo. Is se fresh requests ho sakti hain.

## 6. Ma'am ko 30 seconds mein

> We compared four retrieval methods on the same 20 new questions. Our existing MiniLM and FAISS pipeline found the right evidence in the top three for 16 questions. BM25 found it for 18. Combining the rankings with RRF raised that to 19. Simple keyword overlap also reached 19, so we checked ranking quality and failure cases too. RRF had the highest MRR on this set. We still need separate evidence for answer accuracy and performance on other tenders.

### References

- [PSEB Phase-I RFP, September 2025](https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf)
- [Lucene BM25 parameters and inverse document frequency](https://lucene.apache.org/core/9_12_3/core/org/apache/lucene/search/similarities/BM25Similarity.html)
- [Cormack, Clarke and Büttcher, Reciprocal Rank Fusion, SIGIR 2009](https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf)
