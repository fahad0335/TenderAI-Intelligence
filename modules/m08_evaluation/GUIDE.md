# TenderAI · Module 08 | Evaluation

**Fahad, do alag sawal poochne hain.** Kya FAISS ko woh passage mila jisme jawab tha? Aur jo passage Gemini ko mila, kya Gemini ne us se sahi aur complete jawab diya?

Is exercise ka source [PSEB Phase-I RFP, September 2025](https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf) hai. [RESULTS.md](RESULTS.md) mein isi document ki measured retrieval results aur dono misses ki details hain.

## 1. VS Code se run karo

Project root mein Modules 03–06, unki dependencies, `uploads/tender_pages.json` aur `uploads/chunks.json` pehle se hone chahiye. Is folder ka existing README safe rahega. Agar Module 6 chal raha hai to koi naya package install karne ki zaroorat nahi.

```powershell
uv run python -m unittest modules.m08_evaluation.test_evaluation -v
uv run python -m modules.m08_evaluation.run
```

Pehli command scoring logic ko test karti hai. Doosri command PDF se banay hue passages par real FAISS aur keyword search ka comparison karti hai. Is mein Gemini call nahi hoti. MiniLM ka pehla download network maang sakta hai.

```powershell
code .\uploads\evaluation\retrieval.json
```

Report mein `rows` ka har record ek sawal hai. `top5` mein page, chunk, word range, cosine aur `matches_clause` dekho. Cosine similarity ranking ke liye hai. 0.32 ka matlab 32% accurate nahi hota. `retrieval` ki Hit fields counts hain aur `n` denominator hai.

## 2. Code step by step

### questions.py — Answer key

15 English sawalon ke liye expected answer, page aur clause pehle se likhe hain. Inhein reference answers kehte hain. N01 aur N02 aise sawal hain jinka supporting evidence is RFP mein nahi mila. In dono ka expected status `insufficient` hai.

Q01 ki example mein eligibility ke liye 100 million aur teen saal wali condition zaroori hai. Page 18 ke turnover marks kisi aur purpose ke liye hain. Ground truth ki amount, page aur answer model ke prompt mein inject nahi hote.

### run.py — Ek dafa index aur har sawal ki search

```python
encoder, index, passages = rag.prepare(encoder_name)

def search(question):
    return retrieve(question, encoder, index, passages, k=5)
```

`prepare` Modules 03 aur 04 se embeddings aur FAISS index banata hai. Module 05 ka `retrieve` sawal ka vector bana kar paanch closest passages deta hai. In mein se sirf top 3 Gemini ke paas jate hain, bilkul Module 06 ke default ki tarah. Rank 4 aur 5 humein batate hain ke zyada candidates lene par evidence mil sakta tha ya nahi.

### metrics.py — Sahi passage kis number par aaya?

```python
def first_rank(case, hits, primary_only=False):
    for rank, hit in enumerate(hits, start=1):
        if primary_only and hit["page"] != case.page:
            continue
        if relevant(case, hit):
            return rank
    return None
```

1. `enumerate(..., start=1)` se pehle result ko rank 1 milti hai.
2. `relevant` accepted page ke saath condition ke khaas alfaaz aur values bhi usi passage mein check karta hai. Ek page mein multiple chunks ho sakte hain.
3. Match milte hi `return rank` chalta hai. Kisi bhi passage mein jawab na mile to `None` aata hai.
4. Q01 mein page 17, chunk 38 doosre number par mila. Is sawal ko Hit@1 mein 0, Hit@3 mein 1 aur reciprocal rank mein 1/2 milta hai.

**Hit@3** ka hisaab hai kitne answerable sawalon ka sahi passage top 3 mein mila, divided by total answerable questions. Hum har sawal ko ek baar count karte hain. Isliye ek hi clause ke overlapping chunks score ko nahi barhate. Is metric se tamam relevant passages ki recall measure nahi hoti.

**MRR@5** mein pehle relevant result ki rank ka ulta lete hain. Ranks 1, 2 aur miss hon to average (1 + 0.5 + 0) / 3 = 0.50 hai. Is se pata chalta hai ke sahi jawab aam tor par kitni jaldi milta hai.

**Keyword baseline** simple comparison hai. Question aur passage mein kitne alag meaningful words common hain, unhein count karte hain. Ties mein pehle aane wala passage pehle rehta hai. Dono methods ko wohi 163 passages aur wohi questions milte hain.

## 3. Gemini ka live test

```powershell
uv run python -m modules.m08_evaluation.run --live --limit 3
```

Pehli run mein maximum 3 naye sawal jayenge. Har request mein current question aur maximum 3 passages Google Gemini ko bheje jate hain. Provider quota ya charges apply ho sakte hain. Yeh public RFP ke liye hai. Reports mein returned statements aur quotes local save hote hain. API key chat mein paste mat karo. Module 06 ka existing setup reuse hota hai.

```python
sources = make_context(hits)
raw = generate(client, prompt_for(question, sources), model)
return verify_reply(raw, sources)
```

`make_context` har passage ko S1, S2, S3 jaisi ID deta hai. `prompt_for` question aur selected source text se prompt banata hai. `generate` Gemini se structured answer leta hai. `verify_reply` page, source ID, exact quote aur numeric evidence ki checks apply karta hai. Page aur chunk local source se attach hote hain. Hum Module 06 ka verified output evaluate kar rahe hain.

### Baqi sawal complete karo

```powershell
uv run python -m modules.m08_evaluation.run --live
```

Same run mein pehle se complete replies skip hote hain. Agar teen replies mil gaye thay to ab maximum 14 baqi honge. `--limit` har invocation ki nayi requests ka budget hai. HTTP 429 par run rukegi. Quota available hone ke baad wohi command dobara chalao. Error ka matlab galat jawab nahi hai. Report pending aur failed requests alag dikhati hai. `--run second` se alag experiment start hota hai. Is se fresh API calls ho sakti hain. Model, question ya context badle to naya run name use karo.

## 4. Meaning check karke accuracy nikalo

```powershell
uv run python -m modules.m08_evaluation.run --review
code .\uploads\evaluation\live_main.json
```

`--review` local hai. Agar tumne doosra run use kiya tha to `--review --run second` use karo. Har sawal ka reference, page link, returned answer aur evidence dekh kar grade do.

| Key | Kab dabani hai |
| --- | --- |
| y | Tamam claims sahi hain. Amount, units, timing aur required conditions bhi sahi hain. Evidence unhein support karta hai. |
| n | Jawab missing, incomplete, contradictory, wrong scope ya unsupported hai. Answerable question par abstention bhi end-to-end miss hai. |
| Enter | Filhaal skip karo. Grade baad mein kar sakte ho. |
| q | Review band karo. Har grade save hota rehta hai. |

**Automatic value + citation match** tab count hota hai jab verified status `answered` ho aur accepted page ke kam az kam ek claim aur uske quote mein required values match karein. Misal ke taur par “any of three years” aur “every one of three years” dono mein number same hai. Automatic check farq miss kar sakta hai. Valid paraphrase ya multiple claims mein split hua sahi answer bhi miss ho sakta hai.

**With relevant top-3 evidence** sirf woh completed positive cases count karta hai jin mein evidence Gemini ko mila tha. Agar yahan score achha hai aur overall kam hai to retrieval misses inspect karo.

**Correct abstentions** mein do controls par `insufficient` count hota hai. `review` ka matlab format ya evidence validation fail bhi ho sakta hai. Isay correct abstention nahi ginte.

**Human accuracy** = correct grades / total graded positive questions. Final presentation ke liye 15/15 positive questions grade karo aur dono controls alag dikhao. Agar 3 grade kiye hain to denominator 3 hi batao. Half-finished run ko poore benchmark ka result kehna ghalat hoga.

**Latency** mein query embedding aur FAISS search ka mean time alag hai. Gemini request aur validation ka mean time alag hai. Initial index build time in dono se bahar hai.

## 5. Ma'am ke saamne demo

Q01 open karo. Rank 2 dikhao aur batana ke rank 1 ka similarity score zyada hone ke bawajood wahan turnover ki required condition nahi thi. Phir Q04 ka keyword aur semantic search rank compare karo. End mein ek live reply ka quote aur tumhara manual grade dikhao.

Agli experiment mein keyword aur vector search combine kar sakte ho. Results un naye sawalon par check karna jo tuning mein use na hue hon. Sirf aik tender ki performance se har tender ki accuracy prove nahi hoti.
