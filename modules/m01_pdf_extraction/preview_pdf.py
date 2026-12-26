import json
import pymupdf

pages = []
blank_pages = []

with pymupdf.open("uploads/tender.pdf") as document:

    for page_number, page in enumerate(document, start=1):

        text = page.get_text().strip()

        pages.append({
            "page": page_number,
            "text": text
        })

        if not text:
            blank_pages.append(page_number)


with open("uploads/tender_pages.txt", "w", encoding="utf-8") as file:

    for item in pages:
        file.write(f"===== Page {item['page']} =====\n")
        file.write(item["text"] + "\n\n")


with open("uploads/tender_pages.json", "w", encoding="utf-8") as file:

    json.dump(pages, file, ensure_ascii=False, indent=2)


print("Total pages:", len(pages))
print("Pages without text:", blank_pages)