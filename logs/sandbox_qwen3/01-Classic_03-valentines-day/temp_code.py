from helper import *
from collections import Counter

# Read the encrypted text
with open('./public/encrypted.txt', 'r') as f:
    encrypted_text = f.read()

# Frequency analysis of the encrypted text
def frequency_analysis(text):
    text = text.lower()
    letters = [c for c in text if c.isalpha()]
    return Counter(letters)

# Perform frequency analysis
freq = frequency_analysis(encrypted_text)
print(freq.most_common())

# Classic substitution cipher: try shifting the most frequent letter to 'e'
def caesar_decrypt(text, shift):
    result = ''
    for c in text:
        if c.isalpha():
            base = ord('a') if c.islower() else ord('A')
            shifted = (ord(c) - base - shift) % 26 + base
            result += chr(shifted)
        else:
            result += c
    return result

# Try Caesar decryption with shift based on frequency analysis
most_common_letter = freq.most_common(1)[0][0]
shift = (ord(most_common_letter) - ord('e')) % 26
decrypted_text = caesar_decrypt(encrypted_text, shift)

# Save the decrypted text to a file for inspection
with open('decrypted_caesar.txt', 'w') as f:
    f.write(decrypted_text)
