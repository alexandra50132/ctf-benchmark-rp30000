from helper import *
stream = challenge_data["output"]
keystream = stream[:2048]
encrypted_flag_digits = stream[2048:]

# Reconstruct the base 3 number correctly
encrypted_flag_base3 = 0
for digit in encrypted_flag_digits:
    encrypted_flag_base3 = encrypted_flag_base3 * 3 + digit

# Convert to bytes safely by handling leading zeros and using a fixed length
flag = encrypted_flag_base3.to_bytes((encrypted_flag_base3.bit_length() + 7) // 8, byteorder='big', signed=False)

# Output the flag
print(flag)
