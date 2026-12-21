"""Isolated CPU recommendation worker, using the terminal's embedded interpreter."""
import base64,json,sys,math,traceback
from pathlib import Path

def run(folder,initial):
    sys.path.insert(0,str(folder))
    from encoder import Encoder,parse_frame,Vocab
    from cpu_model import Model
    from spire_cpu.schema import Table,G,SeatCol
    manifest=json.loads((folder/'manifest.json').read_bytes())
    models=manifest['models']
    initial=initial if initial in models else next(iter(models))
    chars=Vocab.load(folder/'spire_cpu'/initial/'vocab.json').categories['character'].entries
    encoders={}
    from collections import OrderedDict
    cache=OrderedDict()
    def load(hero):
        if hero not in cache:
            if hero not in models:raise ValueError('Unavailable character')
            if len(cache)>=2:cache.popitem(last=False)
            cache[hero]=Model(folder/models[hero])
        cache.move_to_end(hero)
        return cache[hero]
    for line in sys.stdin:
        try:
            req=json.loads(line)
            if 'preload' in req:
                load(req['preload'])
                result={}
            elif 'reset' in req:
                encoders.pop(req['reset'],None)
                result={}
            else:
                raw=base64.b64decode(req['frame_bytes'],validate=True)
                f=parse_frame(raw)
                seats=f.tables[int(Table.SEATS)]
                seat=min(max(0,int(f.gvals[int(G.ACTING_SEAT)])),len(seats)-1)
                hero=chars[int(seats[seat,int(SeatCol.CHARACTER_ID)])].upper()
                model=load(hero)
                game=req['game']
                if game not in encoders or encoders[game][0]!=hero:
                    encoders[game]=(hero,Encoder(hero))
                enc=encoders[game][1]
                if hasattr(enc,'recommend'):
                    result=dict(enc.recommend(model,f,raw,req.get('prev_action',-1),
                                peek=req.get('peek',False),prev_step_id=req.get('prev_step_id')),
                                frame_character=hero)
                else:
                    # Compatibility with the first standalone plugin.
                    batch=enc.encode(raw,req.get('prev_action',-1),peek=req.get('peek',False))
                    out=model.predict(batch)
                    probs=out['probabilities'][0,:f.n_actions]
                    actions=[dict(row=i,prob=float(p)) for i,p in enumerate(probs) if math.isfinite(out['logits'][0,i]) and batch['act_mask'][0,i]]
                    actions.sort(key=lambda x:-x['prob'])
                    if not actions:raise ValueError('No legal action')
                    result=dict(actions=actions,pwin=1/(1+math.exp(-float(out['win'].item()))),frame_character=hero)
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            result={'error':str(exc)}
        print(json.dumps(result,allow_nan=False),flush=True)

if __name__=='__main__':run(Path(sys.argv[1]),sys.argv[2])
