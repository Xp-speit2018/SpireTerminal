from precision import candidate,np,Path
import torch,infer,json,base64
torch.set_num_threads(1)
mod=Path(infer.__file__).parent.parent
engine=infer.AdvisorEngine(next((mod/'models').glob('DEFECT-*.pt')),device='cpu',vocab_dir=mod/'vocab')
net=engine.model.net
box=[]
net.register_forward_hook(lambda module,args,out:box.append((args[0],out)))
models=[candidate(bits,32)[0] for bits in [8,4,2]]
def prob(logits):
    x=np.exp(logits-logits.max())
    return x/x.sum()
with open('build/results.jsonl','w') as log:
 for line in open('build/history.jsonl'):
    seed,i,kind,frame=json.loads(line)
    box.clear()
    r=engine.infer(req_id=i+1,game=seed,frame_bytes=base64.b64decode(frame),peek=True)
    if len(box)!=1:print('skipped',seed,i,len(box),r.get('error'),flush=True);continue
    batch,ref=box[0]
    b={k:v.numpy() for k,v in batch.items() if torch.is_tensor(v)}
    logits=ref['logits'].detach().numpy()
    legal=np.isfinite(logits)&b['act_mask']
    if legal.sum()<2:continue
    def stats(x):
        a=x['logits']
        assert np.array_equal(np.isfinite(a)&b['act_mask'],legal)
        p=prob(a[legal])
        return [int(p.argmax()),float(p.max()),float(abs(p-prob(logits[legal])).sum()/2)]
    try:rows=[stats({'logits':logits})]+[stats(m.predict(b)) for m in models]
    except Exception as ex:print('error',seed,i,str(ex)[:150],flush=True);continue
    print(json.dumps([seed,i,kind,rows]),file=log,flush=True)
