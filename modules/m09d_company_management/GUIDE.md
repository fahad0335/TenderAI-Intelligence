# Module 09D · Company ka record aur login

## Demo ka tareeqa

PowerShell mein TenderAI ka folder khol kar `uv run python -m modules.m09_dashboard.run` chalayein. Browser mein **Login / Register** kholein. Pehli dafa **Register** karein, phir **Login** karein. Demo ke liye farzi company aur apni alag test email rakhein.

1. **Create Company Profile** mein naam likhein. Agar baqi maloomat abhi nahin hai to khaali rehne dein. **Unknown** ka matlab hai ke jawab abhi maloom nahin. **No** ka matlab hai ke aap ne ghair mojoodgi ki tasdeeq ki hai.
2. Financial table mein har saal ke liye alag row banayein. Misal ke taur par agar financial year June 2025 mein khatam hua to 2025 likhein. Amount poore rupon mein likhein. Currency PKR aur last completed year bhi dein.
3. Projects mein naam, category, completion date aur certificate ka jawab dein. ISO certificate ke liye asal naam, issue aur expiry date dein. Naye facts ke liye Additional attributes use karein. Date ki misaal 2025-06-30 hai.
4. Save karne ke baad **Settings** mein kharch aur privacy ka paigham parhein. Ijazat dene se tender ka matn Gemini ko jata hai. Technical details ki ijazat alag hai. API key profile mein kabhi na likhein.
5. **Tender Upload** mein PDF dein. Report tayyar hone par **Eligibility Analysis** dekhein. Company badalne par naya muqabla khud hota hai. Purani report **Report History** mein rahegi. Kaam khatam hone par **Logout** karein.

## Har file ka kaam

| File | Asaan tashreeh |
| --- | --- |
| __init__.py | Python ko package ki pehchan deta hai. Import par database nahin banata. |
| database.py | Database.transaction ek saath tabdeeliyan save karta hai. Error ho to rollback hota hai. Account.scope session se asli user ID nikalta hai. MIGRATIONS schema ko tartib se aage barhata hai. |
| authentication.py | register email aur password check karta hai. Argon2id se salted hash banta hai. login hash ko verify kar ke waqt ki had wala token deta hai. logout token aur session saaf karta hai. |
| company_schema.py | Profile, FinancialYear, Project, Certification aur Attribute input ko validate karte hain. import_profile purani Module 07 JSON ko bhi samajhta hai. completeness sirf bhare huay fields ka hissa hai. |
| company_service.py | Companies.list, get, select aur save apne user ki companies sambhalte hain. Saved mein ID, version aur profile hoti hai. attach aur document se PDF sirf uske malik ko milti hai. |
| profile_ui.py | sign_in aur settings forms dikhate hain. editor profile banata hai. table mein nayi rows add hoti hain. profile_page se JSON import aur export hota hai. |
| navigation.py | sidebar login aur active company dekhta hai. automatic document aur profile tayyar hone par 09C chalata hai. retry nakam koshish dobara chalata hai. restore_document purani PDF kholta hai. |
| report_history.py | History.lease aik PDF par aik waqt mein do jobs rokta hai. cached aur cache Gemini ka pehle se mila jawab sambhalte hain. save aur get dated report ko likhte aur parhte hain. |
| test_company_management.py | Nakli users se login, ownership, version, private files aur restart check hote hain. |
| test_workflow.py | AppTest se registration se logout tak screen ka flow chalta hai. Gemini aur encoder ki jagah test doubles lagte hain. |

## Database ka rishta

Aik user ki kai companies ho sakti hain. Aik waqt mein sirf aik active hoti hai. Har financial year, project, certificate, custom fact aur supporting file ka rishta user aur company dono se hai. Tender PDF user ki hoti hai. Usi PDF ko doosri company se compare karne ke liye dobara extract karna zaroori nahin. Har report apne waqt ke relevant facts aur check ki copy rakhti hai.

SQLite file data/tenderai.db mein hoti hai. Password ka asli matn save nahin hota. Database ki file khud encrypted nahin hai, is liye Windows par apne folder aur backups ko private rakhein. Logout se browser ka record saaf hota hai, database ki saved companies mehfooz rehti hain.

## Instructor ke sawal

**Do users ki company ka naam aik ho to kya hoga?** Naam ki uniqueness har user ke andar hai. Do users aik hi naam rakh sakte hain. Database query owner bhi check karti hai.

**Agar do tabs se profile edit ho?** Har save version check karta hai. Purana version doosri tab ki tabdeeli overwrite nahin kar sakta.

**Kya PDF upload karna proof ki tasdeeq hai?** Nahin. File sirf private record hai. Is nuskhe mein document ki authenticity khud check karni hoti hai.

**Module 07 ki turnover history ko 2023, 2024 aur 2025 kyun nahin kaha?** Purani JSON mein saal ki asal tareekh nahin thi. Ghalat saal lagane se ghalat faisla ho sakta hai. Purani PSEB values alag mehfooz rehti hain.

**Report dobara kaise dekhein?** Login ke baad Report History kholein. Purana result dekhne ke liye Gemini ki zaroorat nahin. Wohi tender active company se phir dekhne ke liye pehle Change PDF aur phir Reopen PDF with active company dabayein.
