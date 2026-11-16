
from table_utils import drop_note_refs


def proposed_drop_note_refs(numbers):
    if numbers and numbers[0] == "0":
        return numbers.copy()

    return drop_note_refs(numbers.copy())


test_cases = [
    ["0", "0.003", "1.93"],
    ["0", "0", "3.84"],
]

for numbers in test_cases:
    actual = proposed_drop_note_refs(numbers)

    assert actual == numbers, (
        f"Expected {numbers}, got {actual}"
    )

    print("PASS:", actual)

print("All leading-zero tests passed.")
