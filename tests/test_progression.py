import tempfile,json,os
from pathlib import Path
import profiles as p,mobile as m

def test():
    n=p.update_slot('create',name='Progress')
    m.profile=n
    m.file=p.path(n)
    assert p.progress(n)==(set(),{'IRONCLAD':0})
    assert p.progress('0')[1]['DEFECT']==10
    target=p.folder(n)/'progress.save'
    for hero in p.HEROES:
        before=target.read_bytes()
        assert hero in p.progress(n)[1],hero
        s=dict(profile=n,hero=hero,level=0,seed='FRESH',moves=[],mode='standard',legacy_travel=-1)
        proc=m.spawn(s,True,True,record=True)
        try:
            d=m.read(proc)
            if hero=='IRONCLAD':
                s["moves"].append([0,m.sig(d)])
                d=m.read(proc,0)
                assert proc.snapshot and d.get('_room_progress')
                d=m.restore_checkpoint(proc,proc,s["moves"])
            for i in range(200):
                if d.get('type')=='result':break
                k=next((j for j,a in enumerate(d['actions']) if a['verb']=='EndTurn'),0)
                d=m.read_raw(proc,k)
            assert d.get('outcome')=='Loss',str(d)[:300]
            assert target.read_bytes()==before
            game=m.Game.__new__(m.Game)
            game.s=s
            game.d=d
            game.export_room=lambda:None
            game.persist()
            target.write_bytes(before)
            p.inspect(n)
            assert target.read_bytes()!=before
            print(hero,s['unlocks'],s['progress_after']['current_score'],flush=True)
            committed=target.read_bytes()
            game.persist()
            assert target.read_bytes()==committed
        finally:proc.terminate()

if __name__=='__main__':
    assert not os.getenv('SPIRE_TEST')
    with tempfile.TemporaryDirectory() as d:
        p.BASE=p.ROOT=Path(d)
        p.reload_slots()
        test()
