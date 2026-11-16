
import re
from pypdf import PdfReader

reader = PdfReader("data/tcs_annual_report_2025_26.pdf")

pattern = re.compile(
    r"\s(\d{1,2})\s{2,}([\d,]+)\s{2,}([\d,]+)\s*$"
)

tests = [
    (263, "S tand al one F i nanci al", False),
    (263, "17,56,500 INR 10 TRIL", True),
    (263, "93,34,600 INR 10 TRIL", True),
    (264, "16,48,90,800 INR 10 TRIL", True),
    (264, "87,67,24,500 INR 10 TRIL", True),
]

for index, (page, prefix, expected) in enumerate(tests, 1):
    text = reader.pages[page - 1].extract_text() or ""

    line = next(
        line.strip()
        for line in text.splitlines()
        if line.strip().startswith(prefix)
    )

    match = pattern.search(line)
    actual = match is not None

    assert actual == expected, (
        f"Test {index}: expected {expected}, got {actual}"
    )

    print(f"PASS Test {index}: {actual}")

    if match:
        print("Values:", match.groups())

print("All 5 layout tests passed.")
