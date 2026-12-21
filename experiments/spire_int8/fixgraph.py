import ctypes
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
import onnx
m=onnx.load('build/dyn.onnx');g=m.graph
nodes={o:n for n in g.node for o in n.output}
out=[]
for n in g.node:
 if n.op_type=='If' and nodes[n.input[0]].op_type=='Constant':
  branch='then_branch' if onnx.numpy_helper.to_array(nodes[n.input[0]].attribute[0].t) else 'else_branch'
  b=next(a.g for a in n.attribute if a.name==branch)
  out.extend(b.node)
  out.extend(onnx.helper.make_node('Identity',[a.name],[k]) for a,k in zip(b.output,n.output))
 else:out.append(n)
del g.node[:];g.node.extend(out)

types={v.name:v.type.tensor_type.elem_type for v in onnx.shape_inference.infer_shapes(m).graph.value_info}
out=[]
for n in g.node:
 k=n.output[0];t=types.get(k)
 if (n.op_type in ('Where','ScatterElements') and t in (2,5,9)) or (n.op_type=='Clip' and t==5):
  for i in (range(len(n.input)) if n.op_type=='Clip' else [1,2] if n.op_type=='Where' else [0,2]):
   if not n.input[i]:continue
   out.append(onnx.helper.make_node('Cast',[n.input[i]],[k+'in'+str(i)],to=6))
   n.input[i]=k+'in'+str(i)
  n.output[0]=k+'tmp'
  out.extend([n,onnx.helper.make_node('Cast',[k+'tmp'],[k],to=t)])
 else:out.append(n)
del g.node[:];g.node.extend(out)
onnx.save(m,'build/dynrun.onnx')
