
import re
from table_utils import SKIP_PHRASES


def is_note_table_header(line):
    return bool(
        re.search(r"\bParticulars\b", line, re.IGNORECASE)
        and re.search(r"\bNotes?\b", line, re.IGNORECASE)
    )


def should_skip(line):
    if is_note_table_header(line):
        return False

    return any(phrase in line for phrase in SKIP_PHRASES)


tests = [
    ("Particulars Note Year ended March 31,", False),
    ("Particulars Note As at March 31,", False),
    ("Reliance Industries Limited Integrated Annual Report 2025-26", True),
    ("As at March 31, 2026", True),
]


for line, expected in tests:
    actual = should_skip(line)

    assert actual == expected, (
        f"FAILED: {line}, expected {expected}, got {actual}"
    )

    print("PASS:", line)


print("All header-filter tests passed.")
