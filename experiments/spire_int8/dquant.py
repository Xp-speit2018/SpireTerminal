import ctypes,sys
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
import onnx,numpy as np
from onnx import numpy_helper as h,helper
m=onnx.load('build/dynrun.onnx');g=m.graph
w={i.name:i for i in g.initializer}
used=set();nodes=[]
limit=int(sys.argv[1])
for i,n in enumerate(g.node):
 if n.op_type!='MatMul' or n.input[1] not in w or len(w[n.input[1]].dims)!=2:
  nodes.append(n);continue
 x,b=n.input
 if b not in used:
  a=h.to_array(w[b]);s=np.maximum(np.abs(a).max(axis=0)/limit,1e-10)
  g.initializer.extend([h.from_array(np.rint(a/s).astype('int8'),b+'_q'),h.from_array(s,b+'_s')]);used.add(b)
 p='q8_'+str(i)+'_'
 def add(k,ins,outs,**kw):nodes.append(helper.make_node(k,ins,outs,name=p+k+str(len(nodes)),**kw))
 add('DynamicQuantizeLinear',[x],[p+'a',p+'s',p+'z'])
 add('MatMulInteger',[p+'a',b+'_q',p+'z'],[p+'m'])
 add('Cast',[p+'m'],[p+'f'],to=1)
 add('Mul',[p+'s',b+'_s'],[p+'scale'])
 add('Mul',[p+'f',p+'scale'],n.output)
del g.node[:];g.node.extend(nodes)
unused=used-{a for n in nodes for a in n.input}
keep=[a for a in g.initializer if a.name not in unused]
del g.initializer[:];g.initializer.extend(keep)
print(len(used),len(unused))
onnx.save(m,'build/dq.onnx')
