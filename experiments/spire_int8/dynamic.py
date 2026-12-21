import ctypes
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
import onnx
import infer,torch,time,sys,numpy as np
from pathlib import Path
torch.set_num_threads(2)
hero=sys.argv[1] if len(sys.argv)>1 else "DEFECT"
mod=Path(infer.__file__).parent.parent
e=infer.AdvisorEngine(next((mod/'models').glob(hero+'-*.pt')),device='cpu',vocab_dir=mod/'vocab')
m=e.model
batches=[]
hook=m.net.register_forward_pre_hook(lambda net,args:batches.append(args[0]))
for i in range(1 if len(sys.argv)>1 else 3):
 frame=Path(f'build/{hero}.frame' if len(sys.argv)>1 else f'build/frame{i}').read_bytes()
 ts=[]
 for j in range(1):
  t=time.perf_counter();r=e.infer(req_id=1,game='probe',frame_bytes=frame,peek=True);ts.append(round((time.perf_counter()-t)*1000,1))
 print(i,ts,r.get('pwin'),r.get('error'),flush=True)
hook.remove()
b=batches[0]
print([(k,tuple(v.shape) if torch.is_tensor(v) else type(v)) for k,v in b.items()],flush=True)
outputs=('win','scores','logits','value','floors_pred','hp_pred')
class Wrapper(torch.nn.Module):
 def __init__(self):super().__init__();self.net=m.net
 def forward(self,*args):
  out=self.net(dict(zip(b,args)))
  return (out['pwin_logit'],m.raw_score_box[0],*(out[k] for k in outputs[2:]))
from torch.onnx import symbolic_helper
@symbolic_helper.parse_args("v","i","v","v","v")
def index_add(g,x,axis,index,src,alpha=None):
 if axis!=0:raise RuntimeError('other axis')
 axes=g.op('Constant',value_t=torch.tensor([1],dtype=torch.long))
 return g.op('ScatterND',x,g.op('Unsqueeze',index,axes),src,reduction_s='add')
torch.onnx.register_custom_op_symbolic('aten::index_add',index_add,18)
def bit_or(g,x,y):
 return g.op('Or' if x.type().scalarType()=='Bool' else 'BitwiseOr',x,g.op('CastLike',y,x))
for op in ('aten::bitwise_or','aten::__or__','aten::__or_'):torch.onnx.register_custom_op_symbolic(op,bit_or,18)
def invert(g,x):
 return g.op('Not' if x.type().scalarType()=='Bool' else 'BitwiseNot',x)
for op in ('aten::bitwise_not','aten::__invert__'):torch.onnx.register_custom_op_symbolic(op,invert,18)
np.savez('build/inputs.npz',**{k:v.numpy() for k,v in b.items()})
with torch.inference_mode():
 np.savez('build/ref.npz',**{k:v.numpy() for k,v in zip(outputs,Wrapper()(*b.values()))})
 for i,b in enumerate(batches):
  np.savez(f"build/d{i}.npz",**{k:v.numpy() for k,v in b.items()},**{k:v.numpy() for k,v in zip(outputs,Wrapper()(*b.values()))})
 b=batches[0]
 torch.onnx.export(Wrapper().eval(),tuple(b.values()),'build/dyn.onnx',opset_version=18,input_names=list(b),output_names=list(outputs),dynamo=False,dynamic_axes={k:{1 if k in ("tok_mask","act_mask") else 0:{"types":"rows","raw":"rows","rel":"rows","dest":"rows"}.get(k,k+"_n")} for k in b if k not in ("cond","history")})

