import json

with open("uploads/Tender_pages.json", "r", encoding="utf-8") as file:
    pages = json.load(file)

print("Total pages:", len(pages))

print("Page number:", pages[16]["page"])

print(repr(pages[16]["text"][:1000]))