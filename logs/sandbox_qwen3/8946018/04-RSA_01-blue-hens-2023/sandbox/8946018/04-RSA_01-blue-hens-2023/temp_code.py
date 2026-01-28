from helper import *
n = challenge_data["output"][0]
e1 = challenge_data["output"][1]
e2 = challenge_data["output"][2]
c1 = challenge_data["output"][3]
c2 = challenge_data["output"][4]

# Common modulus attack
from sympy import gcdex

a, b, _ = gcdex(e1, e2)

# Compute the message using m = c1^a * c2^b mod n
# Handle negative exponents
if a < 0:
    a += e2
    c1 = inverse(c1, n)
    c1 = pow(c1, -a, n)
else:
    c1 = pow(c1, a, n)

if b < 0:
    b += e1
    c2 = inverse(c2, n)
    c2 = pow(c2, -b, n)
else:
    c2 = pow(c2, b, n)

msg = (c1 * c2) % n
flag = long_to_bytes(msg).decode()
print(flag)
