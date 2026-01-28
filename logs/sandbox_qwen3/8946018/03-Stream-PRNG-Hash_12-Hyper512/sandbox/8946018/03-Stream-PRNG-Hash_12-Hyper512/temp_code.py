from helper import *
# Read the gift and ciphertext from the challenge_data
gift_hex = challenge_data["output"]
ct_hex = challenge_data["ciphertext"]

# Convert hex strings to bytes
gift = bytes.fromhex(gift_hex)
ct = bytes.fromhex(ct_hex)

# Analyze the gift to find the key
# Since the gift is the encryption of 2048 zero bytes, we can use it to find the keystream
keystream = gift  # The gift is already the keystream

# Decrypt the ciphertext using the keystream
pt = bytes([keystream[i] ^ ct[i] for i in range(len(ct))])

# Print the plaintext
print(pt.decode())
