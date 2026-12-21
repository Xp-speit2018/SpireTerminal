import ctypes
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
from pathlib import Path
import onnx,numpy as np
from cpu_model import Model
from onnx import numpy_helper as h
def candidate(bits,group,ff=False):
    src=Path('build/dcompact.onnx')
    m=onnx.load(src)
    payload=bytearray()
    for a in m.graph.initializer:
        if bits==8 or a.data_type!=3 or len(a.dims)!=2 or len(a.raw_data)<8192:continue
        if ff and sorted(a.dims)!=[384,1536]:continue
        x=h.to_array(a)
        trans=a.name.startswith('onnx::MatMul')
        y=x.T if trans else x
        if y.shape[1]%group:continue
        z=y.reshape(-1,group).astype('float32')
        lo=z.min(1,keepdims=True)
        hi=z.max(1,keepdims=True)
        mask=(1<<bits)-1
        q=np.rint((z-lo)*mask/np.maximum(hi-lo,1)).astype('uint8')
        shifts=np.arange(0,8,bits,dtype='uint8')
        packed=np.bitwise_or.reduce(q.reshape(-1,len(shifts))<<shifts,axis=1)
        payload.extend(lo.astype('int8').tobytes()+hi.astype('int8').tobytes()+packed.tobytes())
        q=((packed[:,None]>>shifts)&mask).reshape(z.shape)
        rebuilt=np.rint(lo+q*(hi-lo)/mask).astype('int8').reshape(y.shape)
        a.raw_data=(rebuilt.T if trans else rebuilt).tobytes()
    size=(m.ByteSize())/2**20
    if bits!=8:
        # Account for removing original buffers and storing the packed bytes.
        size-=len(payload)*(group/(2+group*bits/8)-1)/2**20
    dst=Path('build/precision.onnx')
    onnx.save(m,dst)
    model=Model(dst)
    return model,size

def trial(bits,group,ff=False):
    model,size=candidate(bits,group,ff)
    rows=[]
    for i in range(3):
        with np.load(f'build/d{i}.npz') as data:b=dict(data)
        out=model.predict(b)
        def win(x):return 100/(1+np.exp(-x['win'].item()))
        p=out['probabilities']
        ref=np.where(b['act_mask'],b['logits'],-np.inf)
        r=np.exp(ref-ref.max());r/=r.sum()
        rows.append((int(p.argmax()),round(win(out)-win(b),2),round(float(abs(p-r).sum()*50),2)))
    print(bits,group,ff,round(size,2),rows,flush=True)
if __name__=="__main__":
 for args in [(8,32),(4,32),(4,16),(2,32),(2,16),(4,32,True)]:trial(*args)
