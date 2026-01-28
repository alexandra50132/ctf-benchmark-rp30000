# Try a simple Caesar cipher decryption with a shift of 13 (ROT13)
decrypted = ''.join(chr((ord(c) - 65 + 13) % 26 + 65) if c.isupper() else
                    chr((ord(c) - 97 + 13) % 26 + 97) if c.isalpha() else c for c in text)
print(decrypted)
