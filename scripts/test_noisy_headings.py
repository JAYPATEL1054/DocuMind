
import re
from table_utils import clean_text, split_row


def is_noisy_heading(line, line_position):
    cleaned = clean_text(line)
    label, numbers = split_row(cleaned)

    fragments = [
        word for word in label.split()
        if word.isalpha() and len(word) <= 2
    ]

    return (
        line_position <= 5
        and len(numbers) in (2, 3)
        and all(
            re.fullmatch(r"\d{1,2}", n)
            for n in numbers
        )
        and len(fragments) >= 3
    )


tests = [
    (
        "M anag em ent D i scussi on and Anal y si s 9 1",
        2,
        True
    ),
    (
        "Total assets 12 15",
        2,
        False
    ),
    (
        "Revenue from operations 267,021 250,000",
        2,
        False
    ),
    (
        "M anag em ent D i scussi on and Anal y si s 9 1",
        20,
        False
    ),
    (
        "B usi ness Responsi b i l i ty and S ustai nab i l i ty Report 1 45",
        2,
        True
    ),
    (
        "S tand al one F i nanci al S tatem ents 2 9 3",
        4,
        True
    )
]


for index, (line, position, expected) in enumerate(tests, 1):
    actual = is_noisy_heading(line, position)

    assert actual == expected, (
        f"Test {index}: expected {expected}, got {actual}"
    )

    print(f"PASS Test {index}: {actual}")


print(f"All {len(tests)} tests passed.")
