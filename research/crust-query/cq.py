"""Research adapter: JSON parsing in Python, checked accumulation in native Crust."""
import argparse, ctypes, json, sys

p=argparse.ArgumentParser()
p.add_argument('--library',required=True)
p.add_argument('filter',choices=['add'])
p.add_argument('input')
a=p.parse_args()
with open(a.input,encoding='utf-8') as f: data=json.load(f)
if not isinstance(data,list) or any(type(x) is not int or not 0<=x<2**53 for x in data):
    p.error('only arrays of nonnegative exact JSON integers are supported')
if not data:
    print('null');sys.exit(0)
lib=ctypes.CDLL(a.library)
f=lib.crust_checked_add
f.argtypes=[ctypes.c_uint64,ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)];f.restype=ctypes.c_int
out=ctypes.c_uint64(0)
if hasattr(lib,'cq_sum'):
    batch=lib.cq_sum
    batch.argtypes=[ctypes.POINTER(ctypes.c_uint64),ctypes.c_uint64,ctypes.POINTER(ctypes.c_uint64)]
    batch.restype=ctypes.c_int
    values=(ctypes.c_uint64*len(data))(*data)
    if batch(values,len(data),ctypes.byref(out)):
        p.error('sum exceeds supported exact integer range')
else:
    for x in data:
        if f(out.value,x,ctypes.byref(out)) or out.value>=2**53:
            p.error('sum exceeds supported exact integer range')
print(out.value)
