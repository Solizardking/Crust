s=open('run_grand_prix.py').read()
old='''        base = [(pool, True, True), (auth, True, False)]
        return base + ([(pos, False, True), (bob, False, False)] if impl == "rootbit" else [])'''
new='''        if impl == "rootbit":
            return [(pool, True, True), (pos, False, True), (auth, True, False)]
        return [(pool, True, True), (auth, True, False)]'''
assert old in s
s=s.replace(old,new)
old='''    def act(name, p, h, kind, args, expect, update):
        mm = [(pool, False, True), (p, False, True), (h, True, False)]'''
new='''    def act(name, p, h, kind, args, expect, update):
        mm = [(pool, False, True), (p, False, True), (h, True, False)]
        if impl == "rootbit" and kind == "redeem":
            args = args + bytes(8)'''
assert old in s
s=s.replace(old,new)
open('run_grand_prix.py','w').write(s)
print('ok')
