import ctypes,time,sys
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
import numpy as np,onnxruntime as rt
from pathlib import Path
for name in sys.argv[1:]:
 if name.startswith("--"):continue
 t=time.perf_counter()
 def stamp(label):
    global t
    now=time.perf_counter()
    print(name,label,round(now-t,4),flush=True)
    t=now
 o=rt.SessionOptions()
 o.enable_mem_reuse="--reuse" in sys.argv
 o.intra_op_num_threads=1
 o.log_severity_level=0
 o.graph_optimization_level=rt.GraphOptimizationLevel.ORT_DISABLE_ALL
 buf=Path('build/'+name+'.onnx').read_bytes()
 stamp('read')
 s=rt.InferenceSession(buf,o,providers=['CPUExecutionProvider'])
 stamp('session')
 for i in range(3):
    b=np.load(f'build/d{i}.npz')
    v={x.name:b[x.name] for x in s.get_inputs()}
    out=s.run(None,v)
    stamp(i)
    np.savez(f'build/{name}{i}.npz',*out)
 del s
