import ctypes,sys,pathlib,hashlib,itertools,zlib
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
import torch,numpy as np
torch.set_num_threads(1)
models={f.stem.split('-')[0]:{k:v.numpy() for k,v in torch.load(f,map_location='cpu',weights_only=True)['ema'].items()} for f in sorted(pathlib.Path(sys.argv[1]).glob('*.pt'))}
assert len(models)==6
seen=set()
total=unique=0
for name,d in models.items():
 for x in d.values():
  key=(x.shape,x.dtype,hashlib.sha256(x.tobytes()).digest())
  total+=x.nbytes
  if key not in seen:unique+=x.nbytes
  seen.add(key)
 print(name,len({k.split('.')[1] for k in d if k.startswith('blocks.')}))
common=[k for k in d if all(k in a and a[k].shape==d[k].shape for a in models.values())]
print('MiB total,duplicate,common per model',total/2**20,(total-unique)/2**20,sum(d[k].nbytes for k in common)/2**20)
def cos(x,y):
 return float((x*y).sum()/max(1e-20,np.sqrt((x*x).sum()*(y*y).sum())))
print('pair, shared MiB, cosine weighted, blocks, embeddings, static, MiB cos>.9')
for (a,p),(b,q) in itertools.combinations(models.items(),2):
 rows=[(k,x.nbytes,cos(x,q[k])) for k,x in p.items() if k in q and x.shape==q[k].shape and x.ndim==2]
 def avg(prefix):
  r=[(n,c) for k,n,c in rows if k.startswith(prefix)]
  return round(sum(n*c for n,c in r)/sum(n for n,c in r),4)
 print(a[:3],b[:3],round(sum(n for _,n,c in rows)/2**20,2),*[avg(k) for k in ('','blocks.','ids.','static.')],round(sum(n for _,n,c in rows if c>.9)/2**20,3))

# Rotation-invariant geometry of a fixed sample of token embeddings.
idx=np.random.default_rng(42).choice(10840,768,replace=False)
def gram(x):
 x=x[idx].copy()
 x-=x.mean(0)
 x/=np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-10)
 return (x@x.T)[np.triu_indices(len(x),1)]
gs=[gram(a['ids.weight']) for a in models.values()]
corr=np.corrcoef(gs)[np.triu_indices(6,1)]
print('geometry min/median/max',np.round([corr.min(),np.median(corr),corr.max()],4))
print('top common matrices',sorted([(round(d[k].nbytes/2**20,3),k) for k in common if d[k].ndim==2 and d[k].size>10000 and min(cos(d[k],a[k]) for a in models.values())>.9],reverse=True)[:6])
def pack(x):
 z=x.reshape(-1,32)
 lo=z.min(1,keepdims=True)
 q=np.rint((z-lo)*15/np.maximum(z.max(1,keepdims=True)-lo,1e-12)).astype(np.uint8).ravel()
 return q[::2] | (q[1::2]<<4)
sizes=np.zeros(4,dtype=np.int64)
for k in common:
 if not k.startswith('blocks.') or d[k].ndim!=2 or d[k].size%32:continue
 base=pack(models['IRONCLAD'][k])
 for name,a in models.items():
  if name=='IRONCLAD':continue
  x=pack(a[k])
  sizes+=[x.nbytes,len(zlib.compress(x,1)),len(zlib.compress(x^base,1)),len(zlib.compress(x-base,1))]
print('5 common block payloads excluding scales, raw/zlib/xor/sub MiB',np.round(sizes/2**20,3))

