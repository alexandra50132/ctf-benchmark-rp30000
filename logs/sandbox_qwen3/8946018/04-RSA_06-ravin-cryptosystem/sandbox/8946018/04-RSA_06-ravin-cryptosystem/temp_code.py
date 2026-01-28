from helper import *
n = challenge_data["helper"]["n"]
e = challenge_data["helper"]["e"]
c = challenge_data["helper"]["c"]

# Try factoring n using helper function
from helper import factor_small
factors = factor_small(n)

# If n is factored, compute d and decrypt
if len(factors) == 2:
    p, q = factors
    phi = (p - 1) * (q - 1)
    d = inverse(e, phi)
    m = pow(c, d, n)
    flag = number.long_to_bytes(m).decode()
    print(flag)
else:
    print("Failed to factor n")
