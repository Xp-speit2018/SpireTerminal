"""Reduce benchmark JSONL. Unreached targets are censored, never zero seconds."""
import csv,json,sys
from collections import defaultdict
from statistics import median
from pathlib import Path

def summarize(rows):
    by_step=defaultdict(list)
    for row in rows:by_step[row['step']].append(row)
    for step,runs in sorted(by_step.items()):
        if len({(r['mask'],r['budget'],r['enemy']) for r in runs})!=1:
            raise ValueError('inconsistent setup for step '+str(step))
        # Compare the final validated plans at equal potion count.
        candidates=[(r['points'][-1][2],r['loss']) for r in runs if r['verified'] and r['points']]
        if not candidates:raise ValueError('no verified reference for step '+str(step))
        pots,best=min(candidates)
        common=max(r['loss'] for r in runs if r['verified'] and r['points'][-1][2]==pots)
        for mode in sorted({r['mode'] for r in runs}):
            trials=[r for r in runs if r['mode']==mode]
            out=dict(step=step,enemy=trials[0]['enemy'],mode=mode,n=len(trials),potions=pots,reference_loss=best)
            def metric(key,xs):
                xs=[x for x in xs if x is not None]
                out[key+'_hits']=len(xs)
                out[key]=round(median(xs),4) if xs else ''
            metric('root_s',[r['root'] for r in trials])
            metric('first_win_s',[r['points'][0][0] for r in trials if r['points']])
            out['common_loss']=common
            metric('common_s',[next((t for t,h,p in r['points'] if p==pots and h<=common),None)
                               for r in trials])
            for delta in (0,1,3):
                metric('tt_plus_'+str(delta)+'_s',[next((t for t,h,p in r['points']
                    if p==pots and h<=best+delta),None) for r in trials])
            metric('verified_s',[r['verified'] for r in trials])
            metric('final_loss',[r['loss'] for r in trials if r['verified'] and r['points'][-1][2]==pots])
            yield out

if __name__=='__main__':
    rows=[json.loads(line) for path in sys.argv[1:] for line in Path(path).read_text(encoding='utf8').splitlines()]
    stats=list(summarize(rows))
    writer=csv.DictWriter(sys.stdout,fieldnames=stats[0],lineterminator='\n')
    writer.writeheader()
    writer.writerows(stats)
