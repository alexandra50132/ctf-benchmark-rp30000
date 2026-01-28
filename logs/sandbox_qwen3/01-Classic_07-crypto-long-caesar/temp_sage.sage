# Read the cipher text from the file
with open("LoooongCaesarCipher.txt", "r") as file:
    cipher_text = file.read()

# Caesar brute force (25 shifts)
def caesar_brute_force(text):
    for shift in range(1, 26):
        decrypted = ""
        for char in text:
            if char.isalpha():
                base = ord('a') if char.islower() else ord('A')
                # Apply the shift
                shifted = (ord(char) - base - shift) % 26 + base
                decrypted += chr(shifted)
            else:
                decrypted += char
        print(f"Shift {shift}: {decrypted}")

# Execute the brute force
caesar_brute_force(cipher_text)
