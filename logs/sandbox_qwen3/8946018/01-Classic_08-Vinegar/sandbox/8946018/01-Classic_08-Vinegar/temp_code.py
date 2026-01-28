# Trying a Caesar cipher shift of 13 (ROT13)
encrypted_flag = "nmivrxbiaatjvvbcjsf"

decrypted_flag = ''.join([chr((ord(c) - 13 - 97) % 26 + 97) if c.islower() else c for c in encrypted_flag])
decrypted_flag
