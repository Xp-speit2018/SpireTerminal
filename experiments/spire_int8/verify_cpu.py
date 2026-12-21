import ctypes,sys,time
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
from cpu_model import Model,np
t=time.perf_counter()
m=Model('build/dcompact.onnx')
print('load',time.perf_counter()-t)
for i in range(3):
    with np.load(f'build/d{i}.npz') as data:
        b=dict(data)
    out=m.predict(b)
    legal=np.isfinite(b['logits']) & b['act_mask']
    p=out['probabilities']
    assert np.array_equal(np.isfinite(out['logits']),np.isfinite(b['logits']))
    assert not p[~legal].any() and np.isclose(p.sum(),1)
    assert p.argmax()==np.where(legal,b['logits'],-np.inf).argmax()
    print(i,p.argmax(),[round(float(abs(out[k]-b[k]).max()),4) for k in ('value','floors_pred','hp_pred')])
assert 'torch' not in sys.modules
