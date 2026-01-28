from helper import *
from Crypto.Util.number import long_to_bytes, bytes_to_long

# The main.py code is a stream cipher with 16-byte key q
# The state y is updated as the previous ciphertext byte
# We can recover the full flag by using the known key bytes and continuing the decryption

ciphertext = challenge_data['passage.enc']
key = b'\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'  # Placeholder for the actual key
y = 0

# Decryption function
def decrypt(ciphertext, key):
    plaintext = b''
    y = 0
    for c in ciphertext:
        plaintext += bytes([c ^ key[y % 16]])
        y = c
    return plaintext

# Try to find the flag format in the encrypted data
flag_start = b'FLAG{'
for i in range(len(ciphertext) - len(flag_start)):
    if ciphertext[i:i+len(flag_start)] == flag_start:
        # Found potential flag location
        key = [ciphertext[i+j] ^ flag_start[j] for j in range(len(flag_start))]
        key = key * 2  # Extend to 16 bytes (assuming the key is repeated)
        plaintext = decrypt(ciphertext, key)
        print(f"Recovered plaintext: {plaintext}")
        break
