import ctypes
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
import onnx,numpy as np
m=onnx.load('build/dynrun.onnx');g=m.graph
length=np.load('build/d0.npz')['tok_mask'].shape[1]
targets={'Reshape':1,'Equal':6,'Where':6}
seen=[]
for n in g.node:
 if n.op_type!='Constant':continue
 t=n.attribute[0].t
 a=onnx.numpy_helper.to_array(t).copy()
 if a.shape!=(2,) or a[0]!=length or a[1] not in (1,6):continue
 users=[u for u in g.node if n.output[0] in u.input]
 if len(users)!=1 or targets.get(users[0].op_type)!=a[1]:continue
 seen.append(users[0].op_type)
 a[0]=-1
 t.CopyFrom(onnx.numpy_helper.from_array(a))
assert sorted(seen)==sorted(targets),seen
onnx.save(m,'build/dynrun.onnx')
