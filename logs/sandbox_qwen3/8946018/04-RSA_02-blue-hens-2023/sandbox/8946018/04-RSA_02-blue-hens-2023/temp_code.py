from helper import *
from sympy.ntheory.modular import crt
from sympy import integer_nthroot

# Read the values from the output.txt
N1 = int(output[0])
N2 = int(output[1])
N3 = int(output[2])
e = int(output[3])
ct1 = int(output[4])
ct2 = int(output[5])
ct3 = int(output[6])

# Apply the Chinese Remainder Theorem to recover the plaintext
moduli = [N1, N2, N3]
remainders = [ct1, ct2, ct3]

x, M = crt(moduli, remainders)

# Since e = 3, we can take the cube root of x to recover the plaintext
pt, is_perfect = integer_nthroot(x, 3)

# Convert the plaintext to bytes and then to a string
flag = long_to_bytes(pt).decode('utf-8')

# Submit the flag
submit_flag(flag)
