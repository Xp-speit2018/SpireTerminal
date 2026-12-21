import json,io,re
from itertools import groupby
import sys
m=sys.modules["__main__"] if hasattr(sys.modules["__main__"],"room_dir") else __import__("mobile")

def health(d):
    return f"{d['hp']}/{d['max_hp']}"

def room_lines(r):
    a,before=r['start'],r['before']
    lines=[f"第{a['floor']}层  ·  "+' / '.join(r['names'])]
    gold=before['gold']
    current=health(before)
    for kind,group in groupby(r['events'],key=lambda event:event[0]):
        labels=[name for _,name in group]
        if kind in ('生命','生命补差'):
            # Combine consecutive damage ticks, never crossing a resource or max-HP change.
            for _,states in groupby(labels,key=lambda hp:hp.split('/')[1]):
                end=list(states)[-1]
                if current!=end:
                    label='生命' if kind=='生命' else '生命补差（时序未知）'
                    lines.append(f'{label}  {current} → {end}')
                    current=end
        elif kind in ('金币','金币补差'):
            for value in labels:
                end=int(value)
                if end!=gold:lines.append(('金币' if kind=='金币' else '金币补差（时序未知）')+f'  {gold} → {end}（{end-gold:+d}）')
                gold=end
        elif kind:
            if kind in ('升级','降级','附魔','解除附魔','卡牌+','卡牌−','成长'):
                for source,items in groupby(labels,key=lambda label:label.rpartition(' → ')[0]):
                    prefix=source+' → ' if source else ''
                    lines.append(kind+'  '+prefix+'  '.join(item.removeprefix(prefix) for item in items))
            else:lines.append(kind+'  '+'  '.join(labels))
        else:lines.extend(labels)
    return lines

def card_events(d,previous):
    refs={x['row']:x for x in d.get('card_changes') or []}
    if not refs:return {}
    labels=m.deck_labels(d)
    timeline=d['timeline']
    out={}
    for row,ref in refs.items():
        kind,key=timeline[row]
        i=ref['index']
        name=labels[i] if 0<=i<len(labels) else m.tr(key)
        out[row]=(kind,m.tr(ref.get('source')),name,'')
    # Only pair removals with gains explicitly recorded as transformations.
    old=(previous or {}).get('transforms') or []
    pairs=d.get('transforms') or []
    if previous and previous.get('floor')==d.get('floor') and pairs[:len(old)]==old:
        pairs=pairs[len(old):]
    for original,final in pairs:
        def find(kind,key):
            return next((i for i in out if out[i][0]==kind and timeline[i][1].split('【')[0].rstrip('+')==key),None)
        a,b=find('卡牌−',original),find('卡牌+',final)
        if a is not None and b is not None:
            out[b]=('变化',out[b][1] or out[a][1],out[b][2],out[a][2])
            out[a]=('', '', '', '')
    return out

def battle_result(start,end,events,healing=()):
    # Only committed engine decisions. Never include later reward pickups.
    old=start.get('history') or {}
    new=end.get('history') or {}
    def delta(key):
        if new.get(key) is None:return None
        value=new[key]-(old.get(key) or 0)
        return value if value>=0 else None
    items=[(op,name) for op,name in events if op and op not in
           ('生命','生命补差','金币','金币补差')]
    def counters(d):
        return {(key,wax):value for key,wax,value in zip(
            d.get('relics') or [],d.get('wax') or [None]*len(d.get('relics') or []),d.get('relic_state') or [])
            if value is not None and wax!='melted'}
    prior=counters(start)
    for key,value in counters(end).items():
        if key not in prior or value==prior[key]:continue
        name=m.tr(key[0])
        if key[1]=='wax':name=m.language.wax_name(name)
        items.append(('遗物计数',f'{name} {prior[key]} → {value}'))
    total=delta('hp_healed')
    sources={}
    for hit in healing:
        key=hit['source']
        sources[key]=sources.get(key,0)+hit['amount']
    # The history total is authoritative even if a continuation lost its caller.
    known=sum(sources.values())
    if total is None or known>total:sources.clear()
    elif total>known and sources:sources[None]=total-known
    return dict(healing=list(sources.items()),enemy=m.foes(start),start=health(start),end=health(end),
                loss=delta('damage_taken'),heal=total,
                gold=end['gold']-start['gold'],items=items)

class Journal:
    def __init__(self):
        self.p=None
        self.notices=[]
        self.moves=[]
        self.saved=None
        self.fights=();self.act=-1;self.rooms={};self.archives={}
    def close(self):
        if self.p is not None:
            self.p.terminate()
            self.p.wait()
            self.p=None
    def sync(self):
        state=json.loads(m.file.read_bytes())
        p,d,_=m.restore_episode(state)
        try:return p.journal.render()
        finally:p.terminate()
    def dump(self):
        # Keep display data, never process handles, frames or historical decks.
        rooms={}
        for key,r in self.rooms.items():
            row=rooms[key]=dict(r)
            for which in ('start','before','end'):
                row[which]={k:r[which].get(k) for k in ('floor','hp','max_hp','gold')}
            if r is getattr(self,'entry',None):
                row['end'].update({k:self.d.get(k) for k in ('map','boss','boss2','dominion','end','second','quests')})
        start=getattr(self,'battle_start',None)
        return dict(rooms=rooms,act=self.act,archives=self.archives,fights=self.fights,
                    healing=getattr(self,'healing',()) if start else (),
                    battle=getattr(self,'battle',None),battle_offset=getattr(self,'battle_offset',0),
                    battle_start={k:start.get(k) for k in ('hp','max_hp','gold','history','relics','wax','relic_state','enemies','monster_titles')} if start else None,
                    notices=self.notices,active=next((k for k,v in self.rooms.items() if v is getattr(self,'entry',None)),None))
    @classmethod
    def load(cls,data,entry):
        j=cls()
        j.d=entry
        j.healing=tuple(data.get('healing',()))
        j.battle=data.get('battle')
        j.battle_start=data.get('battle_start')
        j.battle_offset=data.get('battle_offset',0)
        j.rooms=data['rooms']
        j.act=data['act']
        j.fights=tuple(map(tuple,data['fights']))
        j.archives={int(k):tuple(v) for k,v in data['archives'].items()}
        j.notices=list(map(tuple,data['notices']))
        if data['active'] is not None:j.entry=j.rooms[data['active']]
        if not j.battle_start and m.combat(entry):
            j.battle_start=entry
            j.battle_offset=len(j.entry['events']) if hasattr(j,'entry') else 0
        return j
    def action(self,d,k):
        if not hasattr(self,'entry'):return
        opts=dict(m.ep.options(d))
        if k in opts:
            detail=m.ep.describe(opts[k])
            if detail:self.entry['events'].append(('',detail))
        if d.get('kind')=='Rest':
            a=d['actions'][k]
            if a['verb']=='ChooseOption' and a['source']!='SmithRestSiteOption':
                options=m.camp_options(d)
                if options:self.entry['events'].append(('',options[a['source_index']]['title']))
    def fork(self):
        from copy import copy
        other=copy(self)
        other.notices=self.notices.copy()
        other.rooms=self.rooms.copy()
        other.archives=self.archives.copy()
        if hasattr(self,'entry'):
            for key,r in self.rooms.items():
                if r is self.entry:
                    other.entry=other.rooms[key]=dict(r,names=list(r['names']),events=list(r['events']))
                    break
        return other
    def observe(self,d,k,step=0):
        previous=getattr(self,'d',None)
        if k is not None and previous:self.action(previous,k)
        self.d=d
        self.record(previous,step)
        if m.combat(d):
            if not getattr(self,'battle_start',None):
                self.healing=()
                self.battle_start=d
                self.battle_offset=len(self.entry['events']) if hasattr(self,'entry') else 0
            elif d.get("healing"):self.healing+=tuple(d["healing"])
            self.battle=None
        elif previous and m.combat(previous) and hasattr(self,'entry') and previous.get('floor')==d.get('floor'):
            start=getattr(self,'battle_start',None) or previous
            self.battle=battle_result(start,d,self.entry['events'][getattr(self,'battle_offset',0):],
                                      getattr(self,'healing',())+tuple(d.get('healing') or ()))
            self.battle_start=None
        elif d.get('kind') not in ('Reward','CardReward') or not previous or previous.get('floor')!=d.get('floor'):
            self.battle=self.battle_start=None
    def render(self,finished=False):
        out={}
        if self.rooms:
            pos,r=next(iter(self.rooms.items()))
            out['_floor_base']=r['start']['floor']-int(pos.split('.')[0])
        else:out['_floor_base']=self.d.get('floor',0)+1
        current=(self.d.get('current') or '').partition(' ')[0]
        for pos,r in self.rooms.items():
            if not finished and pos==current and self.d.get('kind')!='Map':
                # Keep the trail and ancient label without publishing a partial history.
                out[pos]={'name':next(iter(r['names']),'')}
                continue
            lines=room_lines(r)
            out[pos]='\n'.join(lines)
        # Emit a neutral map even when the primary solver is busy.
        from chart115 import chart
        buf=io.StringIO()
        state=self.d if not finished else dict(list(self.rooms.values())[-1]['end'],current='',actions=[])
        if state.get('quests'):
            out['_quests']={q['pos']:q['items'] for q in state['quests']}
        dom=state.get('dominion')
        if dom and dom.get('desc') and dom.get('boss'):
            point=state.get('second' if dom['boss']==state.get('boss2') else 'end')
            if point:out['_dominion']=(point.split()[0],dom['desc'])
        chart(state,output=buf,numbers=m.ui_numbers(state))
        lines=buf.getvalue().splitlines()
        return out,lines[1:] if finished else lines
    def record(self,previous=None,step=0):
        d=self.d
        if self.act!=d['act_index']:
            if self.rooms and self.act>=0:
                self.archives[self.act]=self.render(finished=True)
            self.rooms={}
            self.act=d['act_index']
        pos,_,kind=(d.get('current') or '').partition(' ')
        changes=card_events(d,previous)
        self.notices.extend((step,*event) for event in changes.values() if event[0])
        if not pos:return
        rooms=(d.get('history') or {}).get('rooms') or []
        if rooms and rooms[0].get('type'):kind=rooms[0]['type']
        if pos not in self.rooms:
            before=previous if previous and previous.get('kind')=='Map' and previous.get('floor')==d['floor']-1 else d
            self.rooms[pos]=dict(start=d,before=before,names=[],events=[])
        self.entry=r=self.rooms[pos]
        last=r.get('end',r['before'])
        prior=health(last)
        gold=last['gold']
        r['end']=d
        for row,(operation,name) in enumerate(d.get('timeline',[])):
            if row in changes:
                op,source,target,original=changes[row]
                if not op:continue
                label=(original+' → ' if original else '')+target
                if source:label=source+' → '+label
                r['events'].append((op,label))
                continue
            if operation=='金币':
                if gold==int(name):continue
                gold=int(name)
            if operation=='生命':
                if prior==name:continue
                prior=name
            label=m.tr(name)
            if operation in ('蜡制+','蜡制−','融化'):
                label=m.language.wax_name(label)
                operation=operation.replace('蜡制','遗物')
            r['events'].append((operation,label))
        if gold!=d['gold']:r['events'].append(('金币补差',str(d['gold'])))
        if prior!=health(d):r['events'].append(('生命补差',health(d)))
        ev=(d.get('evdata') or {}).get('id')
        name=m.ep.texts.get(str(ev)+'.title','涅奥' if ev=='NEOW' else ev)
        if d.get('enemies') and not r.get('seen'):
            name=m.foes(d);r['seen']=True
            fight=name
            if kind=='Boss':
                second=(d.get('second') or '').split(' ')[0]
                boss=d.get('boss2' if pos==second else 'boss')
                if boss:fight=m.boss_name(d,boss)
            self.fights+=((self.act,kind,fight),)
        if not name and not r['names']:
            name={'Ancient':'先古','Treasure':'宝箱','RestSite':'火堆','Shop':'商店','Event':'事件','Unknown':'未知','Monster':'普通战','Elite':'精英','Boss':'首领'}.get(kind,kind)
            if d.get('kind')=='Shop':name='商店'
        if name and name not in r['names']:r['names'].append(name)

if __name__=='__main__':
    import sys
    j=Journal()
    try:
        for _ in sys.stdin:
            try:print(json.dumps(j.sync()),flush=True)
            except Exception as exc:print(json.dumps(str(exc)),flush=True)
    finally:j.close()
