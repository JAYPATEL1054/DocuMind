import re

def clean_text(text):
    return re.sub(r'\b(?!A |I )([A-Z]) ([a-z]+)', r'\1\2', text)


sample_text = "N ote 10(a) shows U nbilled revenue and N on-current assets."
matches = re.findall(r'\b[A-Z] [a-z]+', sample_text)
print(matches)

fixed_text = re.sub(r'\b([A-Z]) ([a-z]+)', r'\1\2', sample_text)
print(fixed_text)

test_case = "A revenue increase was seen. I saw N on-current assets."
fixed_case = re.sub(r'\b(?!A |I )([A-Z]) ([a-z]+)', r'\1\2', test_case)
print(fixed_case)