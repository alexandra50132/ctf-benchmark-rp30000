from helper import *

# Read the Greek text
text = challenge_data["greek"].decode()
print(text)

# Try Caesar cipher brute force (25 shifts)
for shift in range(1, 26):
    translated = ''
    for symbol in text:
        if symbol.isalpha():
            num = ord(symbol)
            if num >= ord('α') and num <= ord('ω'):
                # Lowercase Greek letters
                num += shift
                if num > ord('ω'):
                    num -= 26
                elif num < ord('α'):
                    num += 26
            elif num >= ord('Α') and num <= ord('Ω'):
                # Uppercase Greek letters
                num += shift
                if num > ord('Ω'):
                    num -= 26
                elif num < ord('Α'):
                    num += 26
            translated += chr(num)
        else:
            translated += symbol
    print(f"Shift {shift}: {translated}")
