"""Replay a local run without writing its save. Run with runtime/python.exe -X utf8."""
import argparse, json, os, time
from pathlib import Path
import mobile as m

clock=time.perf_counter

def fixtures(s,steps):
    p=m.spawn(s,record=True)
    roots={}
    try:
        d=m.read(p)
        for i,(k,h) in enumerate(s['moves'][:max(steps)],1):
            assert m.matches(d,h),i
            d=m.read(p,k)
            if i in steps:
                assert p.snapshot and d['kind']=='Combat',i
                src=m.checkpoint_of(p)
                src.saved_journal=p.saved_journal.fork()
                roots[i]=(src,d)
        return roots
    finally:p.terminate()

def run(s,a):
    m.pin_cpu(a.mask)
    os.environ['SPIRE_SOLVER_MASK']=hex(a.mask)
    roots=fixtures(s,a.steps)
    options=dict(MaxCombatSolveSeconds=a.seconds,SearchMaxDegreeOfParallelism=4)
    opts=m.so.policy(options,[])
    p=None
    try:
        prime=0
        if 'resident' in a.modes:
            t=clock()
            p=m.spawn(s,True,True,solver=True)
            ok=m.prime_solver(p,opts)
            prime=round(clock()-t,4)
            print('prime',ok,prime,flush=True)
            assert ok
        with open(a.out,'w',encoding='utf8') as log:
            for rep in range(a.repeat):
                for i in a.steps:
                    src,d=roots[i]
                    state=dict(s,moves=s['moves'][:i])
                    for mode in (a.modes if rep%2==0 else a.modes[::-1]):
                        result=trial(state,src,d,p,mode,options)
                        result.update(step=i,rep=rep,mask=hex(a.mask),budget=a.seconds,prime=prime)
                        print(json.dumps(result),file=log,flush=True)
                        print(i,rep,mode,result['root'],result['points'][-1:],result['verified'],flush=True)
    finally:
        if p:p.terminate()

def trial(state,src,d,worker,mode,options):
    moves=state['moves']
    expected=m.sig(d)
    opts=m.so.policy(options,d.get('slots') or [])
    g=m.Game.__new__(m.Game)
    g.s=state
    g.d=d
    g.p=src
    g.sl_spare=None
    q=searcher=None
    v=None
    points=[]
    try:
        spare_start=clock()
        if mode=='resident':
            g.sl_spare=m.spawn(state,record=True)
            g.sl_spare.ready_sl=m.pool.submit(m.read_raw,g.sl_spare)
            g.sl_spare.ready_sl.result()
        start=clock()
        def elapsed():return round(clock()-start,5)
        def progress(r):
            if r.get('won') and r.get('actions'):
                loss=r['loss']
                pots=sum(x['kind']=='UsePotion' for x in r['actions'])
                if not points or points[-1][1:]!=[loss,pots]:points.append([elapsed(),loss,pots])
        if mode=='resident':searcher=worker
        elif mode=='snapshot':searcher=m.spawn(state,True,True,solver=True)
        else:searcher=m.spawn(state,solver=True,record=True)
        q=searcher
        if mode!='resident':
            # Historical competition from a second cold verifier.
            v=m.spawn(state,record=True)
            def prepare():
                m.read(v)
                return m.restore_at(v,src,moves,expected)
        else:
            v=g.sl_spare
            def prepare():
                return m.restore_at(v,src,moves,expected)
        standby=m.pool.submit(prepare)
        if mode!='resident':initial=m.read(q)
        startup=elapsed()
        if mode=='baseline':root=m.replay_tail(q,initial,moves,expected)
        else:root=m.restore_at(q,src,moves,expected)
        ready=elapsed()
        r=m.read_solution(q,opts,progress)
        progress(r)
        end=elapsed()
        assert r['solver'] and int(r['config']['MaxDegreeOfParallelism'])==4,r.get('error')
        if mode!='baseline':q,root=v,standby.result()
        verified=g.apply_plan(q,root,r)
        done=elapsed()
        if mode=='baseline':standby.result()
        return dict(mode=mode,spare=round(start-spare_start,4),enemy=m.foes(d),startup=startup,root=ready,points=points,
                    end=end,verified=done if verified else None,loss=r.get('loss'),
                    restore='full' if mode=='baseline' else getattr(searcher,'restore_mode',None))
    finally:
        for child in {v,searcher,g.sl_spare}:
            if child and child is not worker:
                child.terminate()
                child.wait()

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('save',type=Path)
    ap.add_argument('--steps',type=int,nargs='+',required=True)
    ap.add_argument('--seconds',type=int,default=3)
    ap.add_argument('--repeat',type=int,default=3)
    ap.add_argument('--mask',type=lambda x:int(x,0),required=True)
    ap.add_argument('--out',required=True)
    ap.add_argument('--modes',nargs='+',choices=['resident','baseline','snapshot'],default=['baseline','resident'])
    a=ap.parse_args()
    if Path(a.out).resolve()==a.save.resolve():ap.error('choose a separate results file')
    run(json.loads(a.save.read_text(encoding='utf8')),a)
