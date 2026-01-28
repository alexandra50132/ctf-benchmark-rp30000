from helper import *
ciphertext = b'*fa4Q(}$ryHGswGPYhOC{C{1)&_vOpHpc2r0({'
# Caesar brute force
for shift in range(26):
    plaintext = ''.join([chr((ord(c) - shift - 32) % 95 + 32) for c in ciphertext.decode('utf-8')])
    print(f"Shift {shift}: {plaintext}")
