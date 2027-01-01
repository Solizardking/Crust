s=open('run_grand_prix.py').read()
s=s.replace('''    o = c.off()
    return {"owner": data[o:o + 32]''','''    o = 8
    return {"owner": data[o:o + 32]''')
s=s.replace('''def decode_pool(c, data):
    o = c.off()''','''def decode_pool(c, data):
    o = 8''')
s=s.replace('''def decode_pos(c, data):
    o = c.off()''','''def decode_pos(c, data):
    o = 8''')
old1='''    dep("deposit by wrong holder (bob on alice position)", pos, bob, 1000, 100000, "sh")'''
new1='''    r = send(vm, c.pid, [(pool, False, True), (pos, False, True), (bob, True, False)], c.data("deposit", struct.pack("<2Q", 1000, 100000)), watch)
    record("lp", impl, "deposit by wrong holder (bob on alice position)", r, False, check(r))'''
old2='''    red("redeem by wrong holder (alice on bob position)", pos2, auth, 1, "sh2")'''
new2='''    r = send(vm, c.pid, [(pool, False, True), (pos2, False, True), (auth, True, False)], c.data("redeem", struct.pack("<Q", 1)), watch)
    record("lp", impl, "redeem by wrong holder (alice on bob position)", r, False, check(r))'''
assert old1 in s and old2 in s
s=s.replace(old1,new1).replace(old2,new2)
open('run_grand_prix.py','w').write(s)
print("patched")
