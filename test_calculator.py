import re


def extract_number(text, label_keyword):
    pattern = re.compile(
        rf'{re.escape(label_keyword)}.*?([\d,]+)\s*(crore|lakh|thousand|million|billion)',
        re.IGNORECASE
    )
    match = pattern.search(text)
    if match:
        number_str = match.group(1).replace(",", "")
        unit = match.group(2).lower()
        return int(number_str), unit
    return None, None

tcs_text = "Revenue from operations: 267,021 crore, 255,324 crore"
infosys_text = "Revenue from operations 2.18: 1,78,650 crore, 1,62,990 crore"

tcs_number, tcs_unit = extract_number(tcs_text, "Revenue from operations")
infosys_number, infosys_unit = extract_number(infosys_text, "Revenue from operations")

print(tcs_number, tcs_unit)
print(infosys_number, infosys_unit)

if tcs_unit == infosys_unit:
    if tcs_number > infosys_number:
        difference = tcs_number - infosys_number
        percent = round((difference / infosys_number) * 100, 1)
        result = f"TCS's revenue ({tcs_number} {tcs_unit}) is higher than Infosys's revenue ({infosys_number} {infosys_unit}) by {difference} {tcs_unit}, a difference of {percent}%."
    elif infosys_number > tcs_number:
        difference = infosys_number - tcs_number
        percent = round((difference / tcs_number) * 100, 1)
        result = f"Infosys's revenue ({infosys_number} {infosys_unit}) is higher than TCS's revenue ({tcs_number} {tcs_unit}) by {difference} {tcs_unit}, a difference of {percent}%."
    else:
        result = "TCS and Infosys reported the same revenue."
else:
    result = f"Cannot directly compare: TCS is in {tcs_unit}, Infosys is in {infosys_unit}."

print(result)