# Module 09C · Tender ka khudkar muqabla

## Aik misaal

Aap ki company ka 2025 ka turnover PKR 30 million hai. Tender mein kam az kam PKR 25 million likha hai. Gemini asal line, page, chunk, amount aur field identify karta hai. Python pehle line check karta hai, phir dono raqam ka muqabla karta hai. Agar currency aur saal sahi hon to yeh check PASS hai. Agar minimum 50 million ho to FAIL hai. Agar turnover ya saal maloom na ho to REVIEW hai. Yeh sirf is shart ka jawab hai.

## Demo

1. `uv run python -m modules.m09_dashboard.run` chalayein. Login karein aur profile save karein.
2. Settings mein privacy aur Gemini ka kharch samajh kar automatic analysis ki ijazat dein. Doosra option sirf zaroori technical facts bhejne ke liye hai. Agar ijazat nahin hai to private PDF upload kar ke AI processing na chalayein.
3. **Tender Upload** se file dein. Aap ko har shart, number ya formula khud select karne ki zaroorat nahin.
4. **Eligibility Analysis** mein pehle coverage dekhein. Phir lot, failed aur pending checks dekhein. **Inspect evidence and original pages** mein asal jumla aur PDF ka page milta hai.
5. PDF, CSV ya JSON report download karein. Company ki information badlein. System pehle se nikali hui sharaait se dobara muqabla karega. Purani report Report History mein apni purani halat mein hogi.

## File aur function ka kaam

| File | Kaam |
| --- | --- |
| __init__.py | Package ko import karne par koi PDF ya API request nahin chalti. |
| schemas.py | Citation mein page, chunk aur quote hain. Requirement mein field, shart, value, lot aur operator hain. Extraction aik batch ka jawab hai. Checked mein local verification ka nateeja hai. Interpretation technical muqable ka jawab hai. |
| requirement_extractor.py | Limits kharch aur waqt ki had rakhta hai. local_ocr blank pages par local OCR azmata hai. windows poori PDF ke chunks banata hai. Gemini SDK ko JSON schema deta hai. request galat jawab par mahdood retry karta hai. fingerprint se aik hi file ko pehchante hain. |
| evidence_validator.py | problem aur validate asal quote, raqam, currency, page aur chunk milate hain. reconcile dohrayi hui shart ko aik karta hai. Aik hi scope ki mukhtalif sharaait hon to conflict hota hai. |
| profile_mapper.py | FIELDS se tay hota hai ke Gemini kis field ka naam de sakta hai. amount crore, lakh aur million ko asal raqam banata hai. profile_slice sirf muqable se mutaliq values rakhta hai. |
| comparison_engine.py | check aik shart dekhta hai. turnover saalon ka average ya doosra diya gaya hisaab lagata hai. projects aur certification tareekh aur evidence dekhte hain. decide har lot ka nateeja aur percentage banata hai. |
| eligibility_service.py | analyze login aur ijazat check karta hai, cache dekhta hai, Gemini se sharaait leta hai, unhein validate kar ke result save karta hai. semantic_match sirf ijazat wali chhoti technical detail compare karta hai. |
| report_generator.py | pdf_bytes, csv_bytes aur json_bytes saved report ko download ki file mein badalte hain. Har download par Gemini nahin chalta. |
| report_ui.py | summary cards, show_report ki table, chart aur asal PDF ka page dikhte hain. history_page se purane results khulte hain. |
| test_dynamic_eligibility.py | Nakli model ke jawab se check karte hain ke farzi quote, ghalat number, timeout, doosra user aur cache sahi handle hon. |

## Andar kya hota hai?

Module 02 har page par 150 alfaaz ka chunk banata hai. Agle chunk mein pichle 25 alfaaz phir aate hain. Aik batch mein kai chunks hote hain. Aakhri chunk agle batch mein bhi shamil ho sakta hai. Agar aik shart do pages tak jaye to Gemini dono ke hawale deta hai. Python asal PDF ke matn se hawale milata hai. Sirf teen search results se poore tender ka faisla nahin kiya jata.

Gemini zaban aur maqsad samajhta hai. Misal ke taur par annual turnover ka talluq company ke financial records se hai. Gemini ko poori company file bhejne ki zaroorat nahin. Python Decimal se paison ka hisaab karta hai. Agar 2% security ho to base amount bhi tender mein hona chahiye. Currency mukhtalif ho ya base na mile to REVIEW hota hai.

Har lot ka muqabla alag hota hai. AND mein har laazmi shart poori honi chahiye. OR ki misaal mein do qabool shuda documents mein se aik kafi ho sakta hai. Optional marks khud se bidder ko disqualify nahin karte. Agar member-wise consortium rule samajh na aaye to system REVIEW rakhta hai.

## Presentation ke sawal

**Kya Gemini final faisla karta hai?** Gemini shart samajhta hai aur ijazat par technical fact ka matlab dekhta hai. Python verified rules, company facts aur coverage se nateeja banata hai. Aakhri faisla tender authority ka hota hai.

**Hallucination ko kaise kam kiya?** JSON schema format check karta hai. Asal page, chunk, quote, raqam aur currency local code check karta hai. Ghalat hawala automatic PASS nahin ban sakta. Sahih quote ka matlab samajhne mein phir bhi ghalti ho sakti hai.

**Agar 3 laazmi checks mein 2 PASS aur 1 REVIEW ho?** 2 ko 3 se divide kar ke 100 se zarb dein. Compliance 66.7% hai. Overall INSUFFICIENT INFORMATION hai. Yeh tender jeetne ka chance nahin.

**Agar Gemini ki quota khatam ho?** Jo batches theek ho chuke hain woh SQLite mein reh jate hain. Baqi batches ke liye retry milta hai. Jab tak coverage poori nahin hoti positive result band rehta hai.

**Cache aur history mein kya farq hai?** Cache dobara extraction ka kharch bachata hai. History purane muqable ki dated copy bachati hai. User, PDF aur model ka hisaab alag rehta hai. Aik user doosre user ka cache ya report nahin dekh sakta.

**Kya har PDF chalegi?** Text wali PDF sab se behtar hai. Scan par local OCR ki zaroorat ho sakti hai. Khaali pages, mushkil tables aur bohat pecheeda clauses par asal tender dobara dekhna zaroori hai.
