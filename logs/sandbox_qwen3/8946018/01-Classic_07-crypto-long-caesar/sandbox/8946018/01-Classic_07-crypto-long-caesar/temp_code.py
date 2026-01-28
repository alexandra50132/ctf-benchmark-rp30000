from string import ascii_lowercase

# Read the ciphertext
with open('LoooongCaesarCipher.txt', 'r') as file:
    ciphertext = file.read()

# Try all possible shifts (0 to 25)
for shift in range(26):
    plaintext = ''.join(
        chr((ord(char) - ord('a') + shift) % 26 + ord('a')) if char.islower() else char
        for char in ciphertext
    )
    if "flag" in plaintext:
        print(f"Flag found: {plaintext}")
        break
