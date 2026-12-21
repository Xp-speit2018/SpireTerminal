import ctypes,time,sys
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
import numpy as np,onnxruntime as rt
o=rt.SessionOptions()
o.enable_mem_reuse=False
o.intra_op_num_threads=1
o.log_severity_level=3
o.graph_optimization_level=rt.GraphOptimizationLevel.ORT_DISABLE_ALL
if 'opt' in sys.argv:
 o.optimized_model_filepath='build/dqopt.onnx'
 o.graph_optimization_level=rt.GraphOptimizationLevel.ORT_ENABLE_EXTENDED
if 'prof' in sys.argv:o.enable_profiling=True;o.profile_file_prefix='build/dprof'
s=rt.InferenceSession('build/'+sys.argv[1]+'.onnx',o,providers=['CPUExecutionProvider'])
print([x.name for x in s.get_inputs()])
for i in range(1 if "opt" in sys.argv else 3):
 b=np.load(f'build/d{i}.npz')
 v={x.name:b[x.name] for x in s.get_inputs()}
 ts=[]
 for j in range(7):
  t=time.perf_counter();win,a,*extra=s.run(None,v);ts.append((time.perf_counter()-t)*1000)
 mask=b['act_mask'].flatten()
 if extra:
  assert np.array_equal(np.isfinite(extra[0]),np.isfinite(b['logits']))
  mask=mask & np.isfinite(extra[0]).flatten()
  assert all(np.isfinite(t).all() for t in extra[1:])
 assert a.shape==b['scores'].shape and np.isfinite(win).all() and np.isfinite(a).all()
 assert b['scores'].flatten()[mask].argmax()==a.flatten()[mask].argmax()
 print(i,round(np.median(ts[2:]),2),b['win'],win,b['scores'].shape,a.shape,b['scores'].flatten()[mask].argmax(),a.flatten()[mask].argmax(),abs(b['scores']-a).max(),flush=True)
if o.enable_profiling:print(s.end_profiling())
