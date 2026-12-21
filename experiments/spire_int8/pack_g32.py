import ctypes,sys,hashlib,zlib
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
from pathlib import Path
import onnx,numpy as np
from g32 import HEADER,ENTRY,MAGIC,unpack

def pack(src,dst):
    data=src.read_bytes()
    model=onnx.load_model_from_string(data)
    graph=bytearray()
    payload=bytearray()
    entries=bytearray()
    cur=0
    for a in model.graph.initializer:
        if a.data_type!=3 or len(a.dims)!=2 or len(a.raw_data)<8192:continue
        x=onnx.numpy_helper.to_array(a)
        trans=a.name.startswith('onnx::MatMul')
        y=x.T if trans else x
        if y.shape[1]%32:continue
        pos=data.index(a.raw_data,cur)
        # Refuse ambiguous payload locations instead of modifying unrelated bytes.
        if data.find(a.raw_data,pos+1)!=-1:continue
        graph.extend(data[cur:pos])
        entries.extend(ENTRY.pack(pos-cur,*y.shape,trans))
        cur=pos+len(a.raw_data)
        z=y.reshape(-1,32).astype('f4')
        lo=z.min(1,keepdims=True)
        hi=z.max(1,keepdims=True)
        q=np.rint((z-lo)*15/np.maximum(hi-lo,1)).astype('u1')
        payload.extend(lo.astype('i1').tobytes())
        payload.extend(hi.astype('i1').tobytes())
        payload.extend((q[:,::2]|(q[:,1::2]<<4)).tobytes())
        a.raw_data=np.rint(lo+q*(hi-lo)/15).astype('i1').reshape(y.shape).tobytes('F' if trans else 'C')
    graph.extend(data[cur:])
    compressed=zlib.compress(graph,6)
    reference=model.SerializeToString()
    header=HEADER.pack(MAGIC,len(entries)//ENTRY.size,HEADER.size+len(entries)+len(compressed),hashlib.sha256(reference).digest())
    dst.write_bytes(header+entries+compressed+payload)
    assert unpack(dst)==reference
    print('bytes original, residual, compressed residual, payload, package',len(data),len(graph),len(compressed),len(payload),dst.stat().st_size)
if __name__=='__main__':pack(Path(sys.argv[1]),Path(sys.argv[2]))
