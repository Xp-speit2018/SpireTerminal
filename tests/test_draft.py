"""Run with the packaged interpreter. No game or live profile is modified."""
from types import SimpleNamespace
from mobile import pick_targets,pick_row,commit_pick,sig
from tower_ui import Tower
def decision(indices,counts,picked):
    return dict(actions=[dict(verb='SelectCard',source_index=i,source='STRIKE') for i in indices],
                deck_pick=dict(counts=counts,picked=picked,min=2,max=2))
root=decision([1,4,7],[1,2,1],[])
after=decision([4,7],[2,1],['STRIKE'])
assert pick_row(after,pick_targets(root,['3'])[0])==1
assert pick_targets(root,['2','2'])==[(4,'STRIKE')]*2
try:pick_targets(root,['1','1'])
except ValueError:pass
else:raise AssertionError('exhausted card')
steps=[]
def move(i):
    steps.append(i)
    g.d=after if len(steps)==1 else {}
g=SimpleNamespace(d=root,move=move)
assert commit_pick(g,sig(root),['1','3']) and steps==[0,1]
class Panel:
    disabled=False
    focused=False
    def focus(self):self.focused=True
    def query_one(self,*args):return self
    def query(self,*args):return []
    def update(self,*args):pass
panel=Panel()
seen=[]
app=SimpleNamespace(main_screen=panel,gen=0,net_enabled=False,
    draft=dict(names={'1':'打击'},selected=[],picked=[],limits={'1':2},min=2,max=2,verbs={}),
    update_header=lambda:None,rescore_draft=lambda gen,d,keys:seen.append(keys))
app.update_draft=lambda:Tower.update_draft(app)
Tower.draft_action(app,'1')
assert not seen and panel.disabled
app.net_enabled=True
Tower.draft_action(app,'1')
assert not seen and not panel.disabled and panel.focused
Tower.draft_action(app,'1')
assert seen==[('1',)] and panel.disabled
app.draft['selected'].clear()
app.update_draft()
assert seen[-1]==()
print('draft OK')
