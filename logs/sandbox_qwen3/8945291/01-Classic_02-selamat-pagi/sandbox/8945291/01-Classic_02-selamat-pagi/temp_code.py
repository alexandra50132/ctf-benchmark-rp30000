text = "Efe kqkbkx czwkf akfs kdkf qzfskf wzdcjtfk\nIeqku kqk akfs ikxj kck akfs wkak ukikukf :Q\nLzfqztk ukdj kqk qe wefe: bkvim{wzbkdki_ckse_kckukx_ukdj_wjuk_kfkbewew_mtzujzfwe}"

# Caesar brute force
for shift in range(26):
    decrypted = ""
    for char in text:
        if char.isalpha():
            base = ord('A') if char.isupper() else ord('a')
            decrypted_char = chr((ord(char) - base - shift) % 26 + base)
            decrypted += decrypted_char
        else:
            decrypted += char
    print(f"Shift {shift}: {decrypted}")
