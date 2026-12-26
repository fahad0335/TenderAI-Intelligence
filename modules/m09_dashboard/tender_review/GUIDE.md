# TenderAI • Module 09B | Doosre tenders ki eligibility

## Setup

Dashboard chal raha ho to uske terminal mein Ctrl+C dabao. ZIP ko TenderAI ke root folder mein rakho, jahan `pyproject.toml` aur `modules` maujood hain. PowerShell mein ye commands order se chalao. Error aaye to us step par ruk jao.

```powershell
Expand-Archive -LiteralPath .\TenderAI_09B_Eligibility.zip -DestinationPath .
uv run python -m modules.m09_dashboard.tender_review.enable
uv run python -m unittest modules.m09_dashboard.tender_review.test_review modules.m09_dashboard.test_dashboard -v
uv run python -m modules.m09_dashboard.run
```

Extract aur enable sirf pehli dafa chahiye. Agli dafa sirf aakhri command chalao. Terminal mein jo Local URL aaye usay kholo. Agar 8501 pehle se busy ho to naya URL alag ho sakta hai.

## Kya change hua?

PSEB Phase-I ka reviewed template match ho to pehle wale 19 checks chalte hain. Baqi PDFs par **Eligibility** tab mein do panels milte hain. **Tender requirements** uploaded PDF ke pages se possible clauses dikhata hai. **Company comparison** tumhari enter ki hui company values aur saved checks dikhata hai. Original Module 07 profile ka data automatically doosre tender mein apply nahi hota.

- `enable.py` sirf `screening.py` mein purana unsupported message replace karta hai. Pehle original ki `screening.py.before_review.bak` copy banata hai. Tumhara `workspace.py` aur Module 02 ka local fix untouched rehta hai.
- `rules.py` text ko locally scan karta hai. Ye kuch common English phrases aur keywords dekhta hai, jaise turnover, NTN, experience aur bid security. Mandatory wording ko pehle dikhata hai. Aik waqt mein 80 suggestions tak dikh sakti hain.
- `panel.py` selected quote aur company ka input leta hai. Har saved check ka page aur quote verify hota hai. Company ki is screen ka data Gemini ko nahi bheja jata.
- `test_review.py` comparison, missing inputs, quote validation, Windows line endings aur backup restore ko test karta hai.

## Apni PDF se check kaise banao?

1. **Change PDF** se apni downloaded tender PDF upload karo. **Open workspace** aur phir **Eligibility** kholo.
2. Company ka naam aur lot likho. Har lot ko alag check karo. Pehla check save hone ke baad naam aur lot lock ho jate hain.
3. **Choose a clause** se ek suggestion lo. **Read full page** aur original tender dekh kar confirm karo ke condition mandatory hai aur isi lot par apply hoti hai. Scoring ke marks ko eligibility threshold samajhne se ghalat result aa sakta hai.
4. Agar misal ke taur par minimum turnover PKR 25 million hai, **Comparison** mein **At least** lo. Quote se 25 million wala number select karo. Unit aur period likho, jaise PKR in the last financial year. Apni company ki value poore rupees mein do. 25000000 barabar hai, 24999999 kam hai.
5. NTN jaisi condition ke liye **Document / condition** select karo. Yes, No ya Unknown choose karo. Jo wording confirm kar sako us par checkbox tick karo aur **Save check** dabao. Agar meaning clear nahi to **Keep for review** save karo.
6. **Add a clause from any page** mein page number chuno, extraction se 12–1500 characters ka exact quote copy karo aur short title de kar add karo. Combined clause ke alag parts ko alag check mein rakh sakte ho. Quote sirf usi page ka hona chahiye.
7. **Download comparison** se JSON report save karo. **Evidence and edit** se saved check edit kar sakte ho. Company ya lot badalne se pehle report download karo, phir **Change company or start over** kholo.

## Result ka matlab

| Status | Meaning |
| --- | --- |
| PASS | Is saved condition par company ki di hui value requirement meet karti hai. |
| FAIL | Is saved condition par entered value requirement se match nahi karti. |
| REVIEW | Wording, evidence ya company value adhoori hai. |
| OPEN | Suggested clauses jo abhi save nahi hue. |

Yeh initial screening hai. Kabhi ek clause multiple lines, pages ya tables mein split ho sakta hai. Suggestions mein numbers, section IDs aur saal bhi aa sakte hain. Sahi number, currency, period, proof aur rule tum confirm karte ho. Multiple years ka average, alag currencies, lots aur bid security percentage ki calculation khud check karo. Percentage ke liye 2% ko 2 likho. Complex ya conflicting requirements ko REVIEW par rakho. Sirf saved clauses ki comparison report banti hai. Final eligibility ka faisla full tender aur documents verify karke hota hai.

## Undo aur custom code

Agar purana behaviour wapas chahiye to server band karke ye chalao.

```powershell
uv run python -m modules.m09_dashboard.tender_review.enable --undo
```

Agar installer kahe ke unsupported branch different hai to usne local file change nahi ki. Apne local Codex ko ye instruction de sakte ho.

> Open modules/m09_dashboard/screening.py. In screening(doc), route only the branch for an unsupported document to show(doc) from modules.m09_dashboard.tender_review.panel. Keep the supported PSEB branch, the local Module 02 compatibility fix, test files, uploads and all other modules unchanged. Back up screening.py before editing. Run the dashboard and tender_review unit tests. Report changes and failures.
