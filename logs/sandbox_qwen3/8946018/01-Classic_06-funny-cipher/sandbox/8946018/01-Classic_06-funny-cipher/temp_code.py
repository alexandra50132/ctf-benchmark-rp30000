# Trying frequency analysis approach
from collections import Counter

# Count character frequencies in the cipher
freq = Counter(cipher)
# Most common letters in English
english_freq = "ETAOINSHRDLUCMFWYPVBGKJQXZ"

# Create a mapping based on frequency
cipher_chars = [c for c in freq if c.isalpha()]
sorted_cipher_chars = sorted(cipher_chars, key=lambda x: freq[x], reverse=True)
mapping = {cipher: english for cipher, english in zip(sorted_cipher_chars, english_freq)}

# Apply the mapping to the cipher
plain = ''.join(mapping.get(c, c) for c in cipher)
print(plain)
