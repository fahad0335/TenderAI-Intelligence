# TenderAI · Module 07 | Eligibility Engine

**Demo ka sawaal** — Agar ek company ka turnover 8 crore, 10 crore aur 9 crore ho, to kya woh turnover ki shart poori karti hai?

Haan, agar 10 crore wale saal ka bank statement ya audited financial statement bhi available hai. Teeno amounts ko add karne ki zaroorat nahi. Isi ek example se tum engine ka logic samjha sakte ho.

Yeh exercise September 2025 ke [PSEB NSHRDP Phase-I RFP](https://techdestination.com/wp-content/uploads/2025/09/Final-RFP-.pdf) ke liye hai. Hum single bidder ki ek lot par 19 selected checks lagate hain. Yeh pehli screening hai. Technical evaluation, har specification ka comparison, documents ki authenticity aur final approval abhi human reviewer ke paas hain.

## 1. Pehli run

VS Code mein TenderAI ka root folder kholo. Isi folder mein `pyproject.toml`, `modules` aur `uploads` honge. Agar Module 6 ka question prompt khula hai to khaali Enter dabao. ZIP ko root mein extract karo. Commands PowerShell mein chalao.

```powershell
Test-Path .\uploads\tender_pages.json
uv run python -m unittest modules.m07_eligibility_engine.test_engine -v
uv run python -m modules.m07_eligibility_engine.run --demo
```

Pehli command ka expected result `True` hai. Agar `False` ho to Module 01 se PSEB PDF ke pages dobara export karo. Engine list mein har page ka integer `page` aur string `text` parhta hai. Input mein original page numbers chahiye. Unit tests synthetic data use karte hain. Demo tumhari extracted file par chalta hai.

Dependencies Python 3.12 aur Pydantic 2 hain. Agar Pydantic missing hai to project root mein `uv add "pydantic>=2,<3"` chalao. Is module ko Gemini key, network request ya FAISS index ki zaroorat nahi.

### Demo mein kya dekho ge

Sample mein pehla saal 8 crore aur teesra saal 9 crore hai. Doosre saal ka proof available hai. Sirf doosre saal ka amount change hota hai.

| Doosre saal ka turnover | Turnover result | Wajah |
| --- | --- | --- |
| 100,000,000 | PASS | Minimum barabar ho to bhi chalega |
| 99,999,999 | FAIL | Teenon saal threshold se kam hain |
| null | REVIEW | Missing amount result badal sakti hai |

`--demo` tumhari saved profile aur report ko change nahi karta. Agar relevant PDF ki wording match na ho to demo mein bhi affected check REVIEW aayega.

## 2. Apni profile banana

```powershell
uv run python -m modules.m07_eligibility_engine.run --init
code .\uploads\company.json
```

`--init` pehle se maujood profile ko overwrite nahi karta. Blank profile mein facts `null` hain. Practice ke liye [company.example.json](company.example.json) bhi kholo. Apni values `uploads/company.json` mein likho aur Ctrl+S dabao. Real company ka sensitive data GitHub par upload mat karna. Demo ke liye fictional data kaafi hai.

| JSON value | Matlab |
| --- | --- |
| `true` | Requirement poori hone ki tasdeeq ki hai |
| `false` | Pata hai ke item missing hai ya shart poori nahi hui |
| `null` | Abhi pata nahi, manual check chahiye |

Amounts poore rupees mein likho, bina commas aur quotes ke. JSON mein `"false"` text hai aur `false` boolean hai. Pydantic galat type, negative amount aur unknown field reject karta hai.

**Profile ke important fields**

- `name` mein practice company ka naam likho. `bidder_type` mein `single` ya `consortium` rakho. Consortium ke liye member-wise details chahiye, is liye is version mein sab checks REVIEW honge. RFP page 29 dekho.
- `lot` mein `software` ya `hardware` select karo. Dono lots ke liye do separate profiles chalao. Agli run se pehle pehli report ki copy rakh lo.
- `years` mein tender ki relevant reporting period ke teen alag saal oldest se newest rakho. Yeh 2025 ka example hai. Actual dates user confirm karega. Har saal ka `turnover_pkr` aur usi saal ka `proof` likho. Proof se murad bank statement ya audited financial statement hai. Ek poore saal ka record unknown ho to us slot mein `null` rakho.
- `projects_5y` aur `projects_3y` mein sirf relevant completed projects count karo. RFP pages 15–16 mein similar scope, eligible setting aur training ki details dekho. Page 18 par Form B3 ka three-year rule bhi hai. Misal ke taur par 5 saal mein 4 aur 3 saal mein 2 projects hon to pehla check PASS, doosra FAIL. `experience_evidence` mein project orders aur completion certificates confirm karo.
- `registration_proof`, `ntn_proof`, `gst_certificate` aur `gst_statement_5y` mein required certificates aur GST payment history confirm karo.
- `office_lahore`, `office_karachi` aur `office_islamabad` firm ya uske associates ke offices ke liye hain. Teenon cities check hoti hain.
- `authorization_required` product ke hisaab se decide karo. Servers, EDA tools aur network switches ke liye manufacturer authorization, laptops aur workstations ke liye authorized distribution ka applicable proof check karo. Agar requirement apply hoti hai to `authorization_proof` fill karo. Sirf confirmed non-applicability par `authorization_required` ko `false` rakho, phir result N/A hoga.
- `standing_affidavit` mein solvency aur non-blacklisting, `tax_affidavit` mein active taxpayer status, previous fiscal year ki return aur FBR list ka serial confirm karo. Page 17 ki original affidavit, ek mahine ki age limit aur kam az kam PKR 100 ke stamp paper ki conditions bhi manually verify karo.
- `all_lot_items_quoted`, `technical_epads_separate` aur `financial_epads_separate` selected lot ki complete quotation aur separate EPADS proposals ke liye hain. Technical proposal mein financial proposal ka koi hissa na ho.
- `signed_stamped_checklist` mein filled, signed aur stamped checklist confirm karo. `delivery_undertaking` mein letterhead par agreed timeline ka commitment dekho.
- `security_pkr` ke liye page 23 par software ki amount 1,000,000 aur hardware ki 2,000,000 hai. Kam amount FAIL hai. Zyada amount ke liye engine manual review maangta hai. `security_paperwork` mein PSEB ke naam ka bank draft ya pay order, technical proposal mein scanned copy aur waqt par original ki submission verify karo.

## 3. Report dekhna

```powershell
uv run python -m modules.m07_eligibility_engine.run
code .\uploads\eligibility_report.json
```

Agar abhi apni profile fill nahi karni to example se poori report banao.

```powershell
uv run python -m modules.m07_eligibility_engine.run --profile modules/m07_eligibility_engine/company.example.json
```

Dono normal runs latest report ko `uploads/eligibility_report.json` mein save karti hain. `checks` mein har result ki `requirement`, `reason`, `page`, `clause` aur PDF ka `source` link hai. `action_items` mein FAIL aur REVIEW ki IDs hain. Sirf pending items PowerShell mein dekhne ke liye yeh chalao.

```powershell
$report = Get-Content .\uploads\eligibility_report.json -Raw | ConvertFrom-Json
$report.checks | Where-Object { $_.status -in 'FAIL','REVIEW' } | Format-Table id, status, page, reason -Wrap
```

## 4. Code kis order mein parhna hai

### Step A · company.py

```python
class FinancialYear(ProfileData):
    turnover_pkr: NonNegativeInt | None = None
    proof: bool | None = None
```

`NonNegativeInt` ka matlab zero ya us se bara whole number. `None` unknown ko preserve karta hai. JSON ka `null` Python mein `None` banta hai. Is se missing amount ghalti se zero nahi banti. `Company` model teeno saal aur baqi fields ko validate karta hai.

### Step B · rules.py

```python
MIN_TURNOVER = 100_000_000
SECURITY = {"software": 1_000_000, "hardware": 2_000_000}
```

Underscores sirf number parhne mein aasani dete hain. Yeh values RFP review karke set ki gayi hain. `check_sources()` pehle page 1 par tender ID aur phir relevant pages par kuch khaas alfaaz check karta hai. Wrong tender par run rukti hai. Kisi clause ke alfaaz match na hon to uska result REVIEW rehta hai. Yeh basic wording check hai. New tender ya amendment ke liye rules aur tests ko dobara review karna hoga.

### Step C · engine.py

`compare_turnover()` mein `for` loop ek waqt mein ek saal dekhta hai. Yeh uska main hissa hai.

```python
elif year.turnover_pkr >= minimum:
    if year.proof is True:
        return PASS, f"Year slot {i} has PKR {year.turnover_pkr:,} with proof."
    if year.proof is None:
        unknown = True
```

1. Is branch tak aane se pehle missing amount handle ho chuki hoti hai.
2. `>=` equality ko include karta hai. Bilkul 10 crore valid hain.
3. `return` pehla qualifying proof milte hi turnover check complete karta hai. Baqi checks phir bhi chalte hain.
4. Proof unknown ho to loop agla saal dekhta hai. Agar kisi aur saal mein amount aur proof dono mil jayen to PASS ho sakta hai.
5. Agar qualifying year ka proof explicitly absent ho aur koi doosra saal qualify na kare, to FAIL aayega. Adhoori information result badal sakti ho to REVIEW aata hai.

`evaluate()` har rule ko chalata hai. Uske andar `add()` result ke saath source aur reason attach karta hai. `Counter` status count karta hai.

```python
if counts[FAIL]:
    outcome = FAIL
elif counts[REVIEW]:
    outcome = REVIEW
else:
    outcome = PASS
```

Ek confirmed failure ke saath overall result FAIL hai. Agar koi FAIL nahi aur ek bhi unresolved item hai to REVIEW hai. N/A kisi approved exemption ka proof nahi, yeh profile ki non-applicability declaration hai. 18/19 ko eligibility percentage kehna ghalat hoga.

### Step D · run.py aur test_engine.py

`run.py` file parhta hai, `Company` banata hai aur `evaluate(company, pages)` call karta hai. Yehi function baad mein Streamlit dashboard se call ho sakta hai. Tests mein boundary values, unknown data, wrong tender, mismatched clauses, documents, offices, lots aur experience ke cases hain. Tests pass hona software ki expected behavior ka check hai. Real company ki eligibility accuracy ke liye alag evaluation chahiye.

## 5. Ma'am ko kaise samjhana hai

> Module 6 mein hum FAISS se relevant paragraphs dhoond kar Gemini se jawab lete hain. Module 7 mein humne ek tender ki selected conditions ko Python rules mein likha hai. Company profile validate hoti hai, phir har condition ka result uske page aur reason ke saath milta hai. Misal ke taur par 10 crore ki requirement page 17 se aati hai. Page 18 ke turnover marks ka kaam technical scoring hai. Agar proof unknown hai to system reviewer ko flag karta hai.

**Practice** — Example ki copy mein sirf `ntn_proof` ko pehle `false`, phir `null` karo. Har change ke baad profile save karke engine chalao. Report mein page 17, clause 6.2(2) ka result pehle FAIL aur phir REVIEW hona chahiye.
