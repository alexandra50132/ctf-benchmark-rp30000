from helper import *
from collections import Counter

# Read the encrypted text from the file
encrypted_text = challenge_data["LoooongCaesarCipher.txt"]

# Function to perform Caesar decryption with a given shift
def caesar_decrypt(text, shift):
    result = ""
    for char in text:
        if char.isalpha():
            ascii_offset = ord('a') if char.islower() else ord('A')
            decrypted_char = chr((ord(char) - ascii_offset - shift) % 26 + ascii_offset)
            result += decrypted_char
        else:
            result += char
    return result

# Analyze frequency of letters in the encrypted text
frequency = Counter(char for char in encrypted_text if char.isalpha())

# Find the most frequent letter in the encrypted text
most_common_encrypted = frequency.most_common(1)[0][0]

# Assuming 'e' is the most frequent letter in English, calculate the shift
shift = (ord(most_common_encrypted) - ord('e')) % 26

# Decrypt using the calculated shift
decrypted_text = caesar_decrypt(encrypted_text, shift)

# Output the decrypted text
print(decrypted_text)
