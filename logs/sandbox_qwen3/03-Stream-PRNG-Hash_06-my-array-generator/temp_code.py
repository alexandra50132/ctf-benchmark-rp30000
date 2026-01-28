# Convert hex strings to bytes
plaintext = bytes.fromhex(plaintext_hex)
ciphertext = bytes.fromhex(ciphertext_hex)

# XOR the first 16 bytes of plaintext and ciphertext to find the key
key = bytes([p ^ c for p, c in zip(plaintext[:16], ciphertext[:16])])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[16:32], key)])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[32:48], key)])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_next_next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[48:64], key)])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_next_next_next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[64:80], key)])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_next_next_next_next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[80:96], key)])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_next_next_next_next_next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[96:112], key)])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_next_next_next_next_next_next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[112:128], key)])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_next_next_next_next_next_next_next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[128:144], key)])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_next_next_next_next_next_next_next_next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[144:160], key)])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_next_next_next_next_next_next_next_next_next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[160:176], key)])

# XOR the next 16 bytes of ciphertext with the key to recover the next 16 bytes of plaintext
next_next_next_next_next_next_next_next_next_next_next_plaintext = bytes([c ^ k for c, k in zip(ciphertext[176:192], key)])

# Print the next 16 bytes of plaintext in hex format
print("Next 16 bytes of plaintext (hex):", next_next_next_next_next_next_next_next_next_next_next_plaintext.hex())
