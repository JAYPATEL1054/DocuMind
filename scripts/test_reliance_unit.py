from table_utils import split_row

row = "O2C and E&P* Hazardous waste (disposed) ‘000 MT 17.10 17.40 14.80"

label, numbers = split_row(row)
parts = label.split()

non_money_units = {"mt", "kl", "gj", "kwh", "mwh", "mw", "tj", "tonnes", "nos"}

assert parts[-1].lower() in non_money_units
unit = parts.pop().upper()

if parts and parts[-1] in ("‘000", "’000", "'000"):
    parts.pop()
    unit = "thousand " + unit

assert numbers == ["17.10", "17.40", "14.80"]
assert unit == "thousand MT"

print("PASS: Correct values and unit detected")
print("Unit:", unit)
print("Values:", numbers)
