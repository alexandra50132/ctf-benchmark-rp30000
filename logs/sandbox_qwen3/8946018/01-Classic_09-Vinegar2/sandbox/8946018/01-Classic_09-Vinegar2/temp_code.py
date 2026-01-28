from helper import *
# Trying a new approach for decryption
alphanumerical = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890!@#$%^&*(){}_?'
encrypted = challenge_data["enc.txt"]

# Key and its indices
key = '5up3r_s3cr3t_k3y_f0r_1337h4x0rs_r1gh7?'
key_indices = [alphanumerical.index(c) for c in key]

# Decrypt the encrypted text
decrypted = ''
enc_idx = 0
for c in encrypted:
    key_shift = key_indices[enc_idx % len(key)]
    char_index = alphanumerical.find(c)
    decrypted_char = alphanumerical[(char_index - key_shift) % len(alphanumerical)]
    decrypted += decrypted_char
    enc_idx += 1

print(decrypted)
