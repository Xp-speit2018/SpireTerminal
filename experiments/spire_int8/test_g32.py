import ctypes,time,sys
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
from cpu_model import Model,np
from g32 import unpack
t=time.perf_counter()
buf=unpack('build/defect.g32')
print('unpack',time.perf_counter()-t)
assert buf==open('build/reference4.onnx','rb').read()
del buf
t=time.perf_counter()
m=Model('build/defect.g32')
print('load',time.perf_counter()-t)
ref=Model('build/reference4.onnx')
for i in range(3):
    with np.load(f'build/d{i}.npz') as data:b=dict(data)
    a=m.predict(b)
    r=ref.predict(b)
    for k in r:np.testing.assert_array_equal(a[k],r[k])
    print(i,a['probabilities'].argmax())
assert 'torch' not in sys.modules and 'onnx' not in sys.modules
