"""Read trusted G32 packages without ONNX protobuf or PyTorch."""
import hashlib,struct,zlib
from pathlib import Path
import numpy as np

HEADER=struct.Struct('<8sII32s')
ENTRY=struct.Struct('<IIII')
MAGIC=b'SPG32v01'

def unpack(path):
    data=Path(path).read_bytes()
    magic,n,start,digest=HEADER.unpack_from(data)
    if magic!=MAGIC or start<HEADER.size+n*ENTRY.size:
        raise ValueError('Invalid G32 header')
    graph=zlib.decompress(data[HEADER.size+n*ENTRY.size:start])
    out=bytearray()
    cur=0
    for i in range(n):
        gap,rows,cols,trans=ENTRY.unpack_from(data,HEADER.size+i*ENTRY.size)
        out.extend(graph[cur:cur+gap])
        cur+=gap
        groups=rows*cols//32
        lo=np.frombuffer(data,'i1',groups,start).astype('f4')[:,None]
        hi=np.frombuffer(data,'i1',groups,start+groups).astype('f4')[:,None]
        packed=np.frombuffer(data,'u1',groups*16,start+groups*2).reshape(groups,16)
        start+=groups*18
        q=np.empty((groups,32),'u1')
        q[:,0::2]=packed&15
        q[:,1::2]=packed>>4
        x=np.rint(lo+q*(hi-lo)/15).astype('i1').reshape(rows,cols)
        out.extend((x.T if trans else x).tobytes())
    out.extend(graph[cur:])
    if start!=len(data) or hashlib.sha256(out).digest()!=digest:
        raise ValueError('G32 reconstruction failed')
    return bytes(out)
