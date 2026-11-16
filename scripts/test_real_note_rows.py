
import re
from pypdf import PdfReader
from table_utils import clean_text, split_row

YEAR = re.compile(r"\b(?:FY\s*)?(?:19|20)\d{2}\b", re.I)
NOTE = re.compile(r"\d{1,2}(?:\.\d{1,2}){1,2}")
AMOUNT = re.compile(r"\(?-?(?:\d{1,3}(?:,\d{3})+|\d+)\)?")


def test_real_row(page, row_start, expected):
    reader = PdfReader("data/infosys-ar-26.pdf")
    text = clean_text(reader.pages[page - 1].extract_text() or "")
    lines = [line.strip() for line in text.splitlines()]

    header = None

    for i in range(len(lines) - 1):
        if (
            re.search(r"\bParticulars\b", lines[i], re.I)
            and re.search(r"\bNote\b", lines[i], re.I)
            and len(YEAR.findall(lines[i + 1])) == 2
        ):
            header = lines[i] + " " + lines[i + 1]
            break

    assert header is not None, f"Header missing on page {page}"

    row = next(line for line in lines if line.startswith(row_start))
    label, numbers = split_row(row)

    if (
        re.search(r"\bNote\b", header, re.I)
        and len(YEAR.findall(header)) == 2
        and len(numbers) == 3
        and NOTE.fullmatch(numbers[0])
        and all(AMOUNT.fullmatch(n) for n in numbers[1:])
    ):
        numbers = numbers[1:]

    assert numbers == expected, (
        f"{row_start}: expected {expected}, got {numbers}"
    )

    print(f"PASS page {page}: {row_start} -> {numbers}")


test_real_row(216, "Income tax expense", ["9,546", "9,873"])
test_real_row(216, "Stock compensation expense", ["846", "712"])
test_real_row(285, "Loans 2.6", ["6", "16"])

print("All real-PDF note tests passed.")
