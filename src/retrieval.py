import re

FIELDS = {
    "Deadline": r"deadline|closing date|submit by",
    "Experience": r"experience",
    "Documents": r"certificate|registration|documents|NTN",
    "Security": r"bid security|earnest money",
    "Finance": r"turnover|revenue",
}


def search(pages, pattern):
    for number, page in enumerate(pages, 1):
        for line in page.splitlines():
            if re.search(pattern, line, re.I):
                yield {"page": number, "quote": line.strip()}


def baseline(pages):
    return {key: list(search(pages, pattern)) for key, pattern in FIELDS.items()}
