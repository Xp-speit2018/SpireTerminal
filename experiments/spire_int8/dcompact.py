import ctypes
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
import onnx,numpy as np
from onnx import numpy_helper as h,helper
m=onnx.load('build/dqopt.onnx');g=m.graph
keep=[];nodes=[]
for a in g.initializer:
 if a.data_type!=1 or len(a.dims)!=2 or len(a.raw_data)<16384:
  keep.append(a);continue
 v=h.to_array(a)
 s=np.maximum(np.abs(v).max(axis=1)/127,1e-10)
 b=a.name
 keep.extend([h.from_array(np.rint(v/s[:,None]).astype('int8'),b+'__q'),h.from_array(s,b+'__s'),h.from_array(np.zeros_like(s,dtype='int8'),b+'__z')])
 nodes.append(helper.make_node('DequantizeLinear',[b+'__q',b+'__s',b+'__z'],[b],axis=0))
del g.initializer[:];g.initializer.extend(keep)
nodes.extend(g.node);del g.node[:];g.node.extend(nodes)
# Exported scatter guards can return either scalars or matrices.
for node in g.node:
 if node.op_type=='If':
  for branch in node.attribute:
   for output in branch.g.output:
    output.type.tensor_type.ClearField('shape')
onnx.save(m,'build/dcompact.onnx')
