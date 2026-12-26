# Module 09 - Streamlit Dashboard

Use the **Dashboard** to see the next step for your active company. Use **Document workspace** to read the current tender.

## Roman Urdu walkthrough

Project ke main folder se PowerShell mein yeh command chalayein.

```powershell
uv run python -m modules.m09_dashboard.run
```

**PDF ke baghair try karein.** Guest mode mein **Open sample tender** dabayein. **How much bid security is required?** select karein. Page 2 par PKR 250,000 check karein. Yeh fictional misaal hai. Is search ke liye Gemini key ki zaroorat nahi hai. **Change PDF** se apna tender kholein.

1. **Sirf PDF mein koi shart dhoondni hai?** Guest mode mein **Tender Upload** kholein. PDF select karke **Open workspace** dabayein. **Hybrid search** mein `What documents must the bidder submit?` likhein. **View page** se asal page par wording check karein.
2. **Company check karni hai?** Pehle **Login / Register** kholein. Naye account ke liye **Register** mein email aur 12–128 characters ka password dein. Register karne ke baad **Login** karein. Sign in se naya session shuru hota hai.
3. **Create Company Profile** mein sirf company ka naam likhein aur **Save company profile** dabayein. Baqi maloomat baad mein **Company Profile → Edit → Optional company details** mein de sakte hain.
4. **Settings** mein data sharing ki tafseel parhein. Sirf ijazat hone par automatic Gemini analysis enable karein aur **Save preferences** dabayein. Is se API charges lag sakte hain. Doosra option technical facts share karne ke liye hai.
5. **Tender Upload** mein PDF select karein. Login ke baad workspace khud khul jata hai. Agar company active hai aur automatic analysis on hai, assessment shuru ho jata hai.
6. **Eligibility Analysis** mein lot select karein. Pehle **Fail** aur **Review** dekhein. **Compare requirements** mein koi lafz likh kar shart dhoondein. Search aur filter se score ya download change nahi hota. **Inspect evidence and original pages** khol kar asal shart parhein. **Report History** se report dobara khol sakte hain.

### Profile bharne ki misaal

Yeh sirf misaal hai. Apne records se tasdeeq ki hui values likhein.

| Field | Example | Kya likhna hai |
| --- | --- | --- |
| Company name | Example Software Ltd | Company ka asal naam. Sirf yeh field zaroori hai. |
| Industry | Software development | Company kis field mein kaam karti hai. |
| Establishment date | 2020-04-15 | Agar sirf saal yaad hai to khaali chhorein. Andazay se din aur mahina na likhein. |
| Reporting currency | PKR | Amount ki currency. 25 lakh ke liye amount mein `2500000` likhein. |
| Tax and legal declarations | Unknown | Pata na ho to **Unknown** rakhein. **No** tab chunein jab aapko yaqeen ho. |

**Review** ka matlab hai ke kuch maloomat ya saboot check karna baqi hai. **Profile completeness** sirf batati hai ke kitni fields bhari hain. **Compliance** tender ke laazmi checks ka hisaab hai.

## What each screen does

| Screen | Actions and boundaries |
| --- | --- |
| Dashboard | Start a profile, review processing consent, open a PDF or return to the active company's latest saved report. |
| Company Profile | View, create, edit or import a profile. Use the tabs for finances, taxes, experience and certifications. Supporting PDFs are private attachments. Their contents are not automatically verified. |
| Hybrid search | Compare semantic, keyword and hybrid results. Open a source page or inspect the passage and ranking. |
| Gemini Q&A | Send a single question and up to three passages. Check each answer against the supplied quotes. |
| Eligibility Analysis | Review the assessment by lot, filter individual clauses and inspect the evidence. Downloads include the full saved assessment across lots, regardless of the current filter. |
| Report History | Read an earlier profile version's assessment. Reopening its PDF with the active company can start a fresh comparison under your saved preferences. |
| Settings | Control automatic screening and optional technical matching. Technical matching requires screening. |

## Troubleshooting

- **Assessment paused** means processing could not finish. Check the displayed reason before using **Retry assessment**. Previously validated batches can be reused. A retry can incur charges.
- **Unreadable pages** need a check against the original. Use a searchable copy when OCR is unavailable.
- **A tender is already open** means you can return to **Document workspace** or choose **Change PDF** to clear the current document and its session results. Save any manual work first.
- **Only the keyword prototype is visible** means you may have launched the root `app.py`. Run the command above and use the URL it prints.

## Engineering entry points

The technical walkthrough is available only when Streamlit's `client.toolbarMode` is explicitly set to `developer`. Normal sessions omit the guide. Search, Gemini Q&A and eligibility checks work in both modes.

| File | Purpose |
| --- | --- |
| [dashboard.py](dashboard.py) | Upload, document state, search, Q&A and source preview. |
| [workspace.py](workspace.py) | PDF validation, chunk preparation, local indexes and matching word spans. |
| [pipeline_ui.py](pipeline_ui.py) | Workflow diagrams and read-only session statistics. |
| [navigation.py](../m09d_company_management/navigation.py) | Account routes, company selection and automatic analysis. |
| [profile_ui.py](../m09d_company_management/profile_ui.py) | Forms, optional fields and private attachments. |
| [report_ui.py](../m09c_dynamic_eligibility/report_ui.py) | Lot selection, filters, original pages, saved assessments and exports. |

[Project architecture and tests](../../README.md) · [Search demo](GUIDE.md) · [Automatic assessment](../m09c_dynamic_eligibility/GUIDE.md) · [Company management](../m09d_company_management/GUIDE.md)
