import sys,re,asyncio,time,json,os
from language import ui,LANG,tables
import portable
from itertools import groupby
from collections import deque
if not portable.PACKAGED:sys.path.insert(0,str(portable.ROOT/'tui_lib'))
# Textual pauses its update timer when idle. Shorten the wait for a dirty frame.
os.environ.setdefault('TEXTUAL_FPS','120')
from textual.app import App,ComposeResult
from textual.containers import HorizontalScroll,Grid,Horizontal,VerticalScroll,Vertical
from textual.widgets import Static,Input
from textual import work,events
from textual.geometry import Offset,Region
from fractions import Fraction
from itemtips import item_spans,compare
from textual.binding import Binding
from rich.text import Text
from rich.style import Style
from rich.cells import cell_len

CHANGE_BG={'升级':'#21513d','降级':'#65363b','附魔':'#513769','解除附魔':'#513769',
           '成长':'#634c21','卡牌+':'#204851','变化':'#33486a'}
HISTORY_LABELS={
    '成长':({'eng':'Growth','zhs':'永久成长','zht':'永久成長'}[LANG],'#ffcf72'),
    '变化':({'eng':'Transform','zhs':'变化卡牌','zht':'變化卡牌'}[LANG],'#9bc9ff'),
    '遗物计数':('遗物计数','#efbd8e'),
    '金币':('金币变化','#ffcf72'),
    '生命':('生命变化','#f3a39b'),'生命上限':('生命变化','#f3a39b'),
    '卡牌+':('获得卡牌','#92d9c7'),'卡牌−':('移除卡牌','#ff998b'),
    '融化':({'eng':'Melted','zhs':'遗物融化','zht':'遺物融化'}[LANG],'#ff998b'),
    '遗物+':('获得遗物','#efbd8e'),'遗物−':('失去遗物','#ff998b'),
    '药水+':('获得药水','#92d9c7'),'药水−':('失去药水','#ff998b'),
    '使用':('使用药水','#9bc9ff'),'丢弃':('丢弃药水','#ff998b'),
    '升级':('升级卡牌','#98dfb2'),'降级':('降级卡牌','#ff998b'),
    '附魔':('附魔卡牌','#d7a5ef'),'解除附魔':('解除附魔','#d7a5ef'),
}

def history_tip(hit,width=42):
    if not hit.startswith('第') or '\n' not in hit:return Text(ui(hit),'#ffdda8')
    from rich.cells import chop_cells
    lines=hit.splitlines()
    out=Text(ui(lines[0]),'bold #ffdda8')
    for line in lines[1:]:
        out.append('\n')
        key,_,value=line.partition('  ')
        if key in HISTORY_LABELS:
            label,color=HISTORY_LABELS[key]
        elif not value:
            label,color,value='操作','#9bc9ff',line
        else:
            label,color=key,'#9bc9ff'
        if key not in HISTORY_LABELS and cell_len(label)>8:label,value='事件选择',line
        label=ui(label);value=ui(value)
        indent=max(10,cell_len(label)+1)
        out.append(label,'bold '+color)
        out.append(' '*(indent-cell_len(label)))
        limit=max(4,width-indent)
        rows=[]
        for item in value.split('  '):
            if rows and cell_len(rows[-1])+2+cell_len(item)<=limit:
                rows[-1]+='  '+item
            else:rows.extend(chop_cells(item,limit))
        out.append_text(color_items(Text(('\n'+' '*indent).join(rows),'not bold #e2e6eb')))
    return out

class ActArrow(Static):
    def on_click(self,event):
        if event.button==1 and not self.disabled:
            event.stop()
            self.app.go('prev-act' if self.id=='prev_act' else 'next-act')

def reveal_map_row(side,row):
    height=side.scrollable_content_region.height
    if height and not side.scroll_y<=row<side.scroll_y+height:
        side.scroll_to(y=max(0,row-height//2),animate=False,immediate=True)

class MapView(Static,can_focus=True):
    def on_resize(self,event):
        if self.targets and self.app.allow_route:
            self.call_after_refresh(self.center_target)
    def center_target(self):
        if self.is_mounted and self.targets and self.app.allow_route:
            reveal_map_row(self.parent,self.targets[0][0])
    def points(self):
        return sorted([(y,x,history) for y,x,history in self.past]+
                      [(y,x,body) for y,x,_,body in self.dominions],key=lambda p:p[:2])
    def inspect_point(self,i):
        points=self.points()
        if not 0<=i<len(points):return
        y,x,_=points[i]
        lines=self.base_text.plain.splitlines(keepends=True)
        start=sum(map(len,lines[:y]))
        text=self.base_text.copy()
        for n,c in enumerate(lines[y]):
            if x<=cell_len(lines[y][:n])<x+4:text.stylize('bold #14272b on #d6fff3',start+n,start+n+1)
        self.update(text)
        reveal_map_row(self.parent,y)
    def select(self,key):
        self.cmd=key
        text=self.base_text.copy()
        for m in re.finditer(r'[+*][👾👹🔥🏪🎁❓👑🐳](\d+)',text.plain):
            if m[1]==key:text.stylize('bold #14272b on #d6fff3',*m.span())
        self.update(text)
        self.screen.query_one('#map_panel').border_title=ui('选择路线')+'  '+self.app.route_probs.get(key,'')
    def on_key(self,event):
        if self.app.reviewing:return
        if not self.app.allow_route or self.screen is not self.app.main_screen:return
        keys=list(self.app.route_probs)
        if not keys:return
        if event.key in ('left','up','right','down'):
            delta=-1 if event.key in ('left','up') else 1
            self.select(keys[(keys.index(self.cmd)+delta)%len(keys)])
            self.app.queue_tip()
        elif event.key=='enter':self.app.go(self.cmd)
        else:return
        event.stop()
        event.prevent_default()

    def on_mouse_move(self,event):
        x,y=event.get_content_offset(self) or (-1,-1)
        hit=next((v for row,col,v in self.past if row==y and col<=x<col+4),None)
        if self.app.allow_route:
            for row,start,end,key in self.targets:
                if row==y and start<=x<end:hit=self.app.route_probs.get(key)
        extra=next((v for row,start,end,v in self.dominions if row==y and start<=x<end),None)
        if (hit,extra)!=getattr(self,'last',None):
            self.last=(hit,extra)
            self.tooltip=history_tip(hit,min(42,self.app.size.width-6)) if hit else None
            if extra:
                tip=extra.copy()
                if self.tooltip:tip.append('\n\n').append_text(self.tooltip)
                self.tooltip=tip
            if hit or extra:self.call_after_refresh(self.refresh_tip)
    def refresh_tip(self):
        if self.is_mouse_over and self.tooltip is not None:self.screen._handle_tooltip_timer(self)
    def on_click(self,event):
        if event.chain!=1 or self.screen is not self.app.main_screen:return
        x,y=event.get_content_offset(self) or (-1,-1)
        if self.app.allow_route:
            for row,start,end,key in self.targets:
                if y==row and start<=x<end:self.app.go(key);return


def route_map(lines,history=None):
    from route_lines import connectors,center_stems,center_junctions
    normalized=[]
    for line in lines:
        if line.startswith('@当前'):continue
        if line.split()==list('0123456'):
            normalized.append('')
            continue
        if line.strip()=='当前非走图决策' or line.startswith(('👾普通','🎁宝箱')):continue
        if re.fullmatch(r'\s*(?:\d+>\d+\s*)+',line):
            normalized.extend(connectors([tuple(map(int,p.split('>'))) for p in line.split()],True))
        else:normalized.append(center_junctions(center_stems(line)))
    boss=next((l[5:].strip() for l in normalized if l.startswith('Boss ')),'')
    if boss and any('👑' in l for l in normalized):
        normalized=[l for l in normalized if not l.startswith('Boss ')]
        i=next(i for i,l in enumerate(normalized) if '👑' in l)
        normalized[i]=normalized[i].rstrip()+'  '+boss
    lines=normalized
    dom=(history or {}).get('_dominion')
    effects=[]
    marks=[]
    past=[]
    spans=[]
    for i,line in enumerate(lines):
        row=re.match(r'^(\d{2}) ',line)
        if not row:continue
        for m in re.finditer(r'[👾👹🔥🏪🎁❓👑🐳🔹]',line):
            col=cell_len(line[:m.start()])-1
            pos=f'{int(row[1])}.{(col-3)//4}'
            quests=(history or {}).get('_quests',{}).get(pos,[])
            if quests:
                from face_text import clean_face
                hint=Text()
                for q in quests:
                    if hint:hint.append('\n')
                    hint.append_text(item_text(clean_face(q.get('title')),bold=True))
                    if q.get('text'):hint.append('\n').append_text(Text(clean_face(q['text'])))
                marks.append((i,m.start(),col,hint))
            if dom and pos==dom[0] and m[0]=='👑':
                name=line[m.end()+1:].strip()
                title=Text(name+(' · Dominion' if LANG=='eng' else '的支配'),'bold #d8a6ff')
                desc=re.sub(r'\[/?\w+\]','',dom[1])
                title.append('\n').append_text(Text(desc,'#e1e6ee'))
                effects.append((i,col-5,col-1,title))
            if pos not in (history or {}):continue
            record=history[pos]
            past.append((i,col,record if isinstance(record,str) else None))
            start=m.start()-1
            if line[start]==' ':
                lines[i]=line[:start]+'('+m[0]+')'+line[m.end()+1:]
            spans.append((i,start))
            if m[0]=='🐳' and not line[m.end():].strip():
                name=record['name'] if isinstance(record,dict) else record.splitlines()[0].partition('·')[2].strip().split(' / ')[0]
                if name and name!='先古':lines[i]=lines[i].rstrip()+'  '+ui(name)
    # Preserve local coordinates for history and hit tests.
    base=(history or {}).get('_floor_base')
    if base is None:
        # Older archives stored the engine floor in the room heading.
        base=next((int(m[1])-int(k.split('.')[0]) for k,v in (history or {}).items()
                   if k[:1].isdigit() and isinstance(v,str) and (m:=re.match(r'第(\d+)层',v))),1)
    for i,line in enumerate(lines):
        if re.match(r'^\d{2} ',line):lines[i]=f'{base+int(line[:2]):02}'+line[2:]
    for i,col,end,tip in effects:
        line=lines[i]
        k=line.index('👑')-1
        lines[i]=line[:k-5]+('Dom. ' if LANG=='eng' else '支配 ')+line[k:]
    t=Text("\n".join(lines))
    for m in re.finditer(r'[+*][👾👹🔥🏪🎁❓👑🐳](\d+)',t.plain):
        t.stylize(Style(color='#151820',bgcolor='#efaa75' if m[0][0]=='*' else '#92d9c7'),*m.span())
    for i,start in spans:
        a=sum(len(l)+1 for l in lines[:i])+start
        t.stylize('bold #f4c47e on #473829',a,a+3 if lines[i][start]=='(' else a+2)
    for match in re.finditer(r'^[ ├┤┼┌┐┬└┘┴─│▕▏⠀-⣿╱╲╳]+$',t.plain,re.M):
        t.stylize('#8296ad',*match.span())
    for (i,x,_),(j,y,_) in zip(past,past[1:]):
        if j!=i+2:continue
        a=sum(len(l)+1 for l in lines[:i+1])
        if '⠤' in lines[i+1]:
            t.stylize('bold #f4c47e',a+min(x,y)+1,a+max(x,y)+3)
        else:
            k=a+(x+y)//2+1
            pad=int(x!=y)
            t.stylize('bold #f4c47e',k-pad,k+2+pad)
    t.no_wrap=True
    t.overflow="crop"
    for i,col,end,tip in effects:
        a=sum(len(l)+1 for l in lines[:i])
        t.stylize('bold #dfaaff on #3d2a50',a+col,a+col+(4 if LANG=='eng' else 2))
    for i,index,col,hint in marks:
        a=sum(len(l)+1 for l in lines[:i])+index
        t.stylize('bold underline on #76592f',a,a+1)
        effects.append((i,col,col+4,hint))
    w=MapView(t)
    w.dominions=effects
    w.base_text=t
    w.past=[p for p in past if p[2] is not None]
    w.targets=[]
    for i,line in enumerate(lines):
        for m in re.finditer(r'[+*][👾👹🔥🏪🎁❓👑🐳](\d+)',line):
            w.targets.append((i,cell_len(line[:m.start()]),cell_len(line[:m.end()]),m[1]))
    return w


from itemtips import marked_body,append_hover_tips,RARITY_COLORS,Inspect,DeckGrid,tips,item_text,color_items,tip

SPIN='⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'
def score_field(value):
    return value.rjust(7,'\u00a0')

def reward_number(key):
    return re.sub(r'^R(?=\d)', '', key)

KEY_HINTS={'reload':'sl','back':'b','execute':'e','cancel':'c','leave':'n',
           'freeze':'f','wait':'w','yes':'y'}
SHORTCUTS={alias:key for key,alias in KEY_HINTS.items()} | {'next':'leave'}

def key_hint(key,*,enabled=True):
    token=KEY_HINTS.get(key,reward_number(key))
    return Text('['+token+']','bold #92d9c7' if enabled else '#78879a')

class Choice(Inspect,can_focus=True):
    def __init__(self,key,label,star=False,nav=False,*,links=True,formatted=None):
        self.formatted=formatted
        self.links=links
        self.cmd=key
        self.label=label
        t=Text()
        if not nav:
            t.append('◆ ' if star else '  ','#efaa75')
        if key and (not nav or key in ('execute','freeze','cancel','solve','solver','wait','menu','sl')):
            t.append(key_hint(key)).append(' ')
        m=re.search(r' ([\d.]+%|—)$',label)
        value=ui(label[:m.start()] if m else label)
        style='bold #ffd3a3' if star else ''
        if formatted:
            raw='  '.join(x for x in (formatted.get('title'),formatted.get('description')) if x)
            t.append_text(marked_body(value,raw,style,inline=True))
        else:t.append(value,style)
        if m:t.append('   '+score_field(m[1]),'#efb47f' if star else '#a2b1c4')
        if links and (not nav or key.startswith('potion ')):t=color_items(t)
        super().__init__(t,classes='nav' if nav else 'pick hot' if star else 'pick')
    def on_click(self,event):
        if self.cmd and event.button==1 and event.chain==1:self.app.go(self.cmd)
    def on_key(self,event):
        if event.key in ('up','down','left','right') and self.screen is getattr(self.app,'main_screen',None):
            event.stop();event.prevent_default();self.app.move_choice(self,event.key)
        elif self.cmd and (event.key=='enter' or (event.key=='space' and self.app.draft and self.cmd in self.app.draft['names'])):
            event.stop();event.prevent_default();self.app.go(self.cmd)

def note(s,style='',*,links=True):
    text=Text(ui(s),style=style)
    return Inspect(color_items(text) if links else text)

class DeckTitle(Inspect):
    def update(self,value):
        self.source=value if isinstance(value,Text) else Text(value)
        self.last_hit=self.tooltip=None
        super().update(self.source)

class DraftSummary(Inspect):
    def on_click(self,event):
        if event.button!=1 or event.chain!=1:return
        offset=event.get_content_offset(self)
        if offset is None:return
        x,y=offset
        lines=self.source.wrap(self.app.console,max(1,self.content_size.width))
        if y>=len(lines):return
        line=lines[y]
        if self.styles.text_align=='center':x-=max(0,(self.content_size.width-line.cell_len)//2)
        index=next((span.style.meta.get('draft_index') for span in line.spans if isinstance(span.style,Style) and 'draft_index' in span.style.meta and cell_len(line.plain[:span.start])<=x<cell_len(line.plain[:span.end])),None)
        d=self.app.draft
        if not self.app.locked and d and index is not None and 0<=index<len(d['selected']):
            event.stop()
            self.last_hit=self.tooltip=None
            self.app.go(f'deselect {index+1}')

class SphereBoard(Static,can_focus=True):
    icons={'Relic':('遗','#ffcf72'),'Gold':('金','#dfb868'),'CardReward':('牌','#86bffa'),
           'Potion':('药','#92decb'),'Curse':('咒','#ff8198')}
    def __init__(self,data,cursor=None):
        self.data=data
        self.cols=data['width']
        self.squares={c['pos']:c for c in data['layout']}
        self.moves={}
        for i,(pos,area) in enumerate(data['clicks'],1):
            self.moves.setdefault(pos,[]).append((str(i),area))
        if cursor is not None and self.moves:
            y,x=divmod(cursor,self.cols)
            self.cursor=min(self.moves,key=lambda n:abs(n//self.cols-y)+abs(n%self.cols-x))
        else:self.cursor=next(iter(self.moves),None)
        self.hovered_pos=None
        self.row_width=len(str(data['height']))+1 if self.moves else 0
        super().__init__(self.draw(self.cursor))
        self.can_focus=bool(self.moves)
        self.styles.width=self.cols*3+self.row_width
        self.styles.height=data['height']+int(bool(self.moves))

    def coordinate(self,raw):
        match=re.fullmatch(r'(\d)(\d)([12])|(\d+)[ ,]+(\d+)[ ,]+([12])',raw)
        if not match:return
        row,col,size=(int(n) for n in match.groups() if n)
        if not 1<=row<=self.data['height'] or not 1<=col<=self.cols:return
        pos=(row-1)*self.cols+col-1
        if pos not in self.moves:return
        self.cursor=pos
        return self.action_at(pos,size)

    def action_at(self,pos,size):
        moves=self.moves.get(pos,[])
        if len(moves)==2 and moves[0][1]==moves[1][1]:return moves[size-1][0]
        for key,area in moves:
            if (size==1)==(area==[pos]):return key

    def on_focus(self):
        self.hovered_pos=None
        self.update(self.draw(self.cursor))
        self.status()

    def on_key(self,event):
        if not self.moves:return
        delta={'left':(-1,0),'right':(1,0),'up':(0,-1),'down':(0,1)}
        if event.key in delta:
            dx,dy=delta[event.key]
            y,x=divmod(self.cursor,self.cols)
            x+=dx;y+=dy
            if 0<=x<self.cols and 0<=y<self.data['height']:
                self.cursor=y*self.cols+x
                self.hovered_pos=None
                self.tooltip=None
                self.update(self.draw(self.cursor))
                self.status()
        elif event.key in ('enter','space'):
            self.hovered_pos=None
            self.update(self.draw(self.cursor))
            key=self.action_at(self.cursor,2 if event.key=='enter' else 1)
            if key:self.app.go(key)
        else:return
        event.stop();event.prevent_default()

    def status(self):
        if self.cursor is None:return
        y,x=divmod(self.cursor,self.cols)
        info=self.describe(self.cursor)
        for w in self.screen.query('#sphere_status'):
            w.update(Text(f'{y+1},{x+1}   '+(info or '')+('   '+ui('已揭开') if self.cursor not in self.moves else ''),'#9de4cf'))

    def draw(self,pos):
        t=Text(no_wrap=True)
        if self.moves:
            t.append(' '*self.row_width+''.join(f'{i+1:<3}' for i in range(self.cols))+'\n','#92a7ba')
        area=max((cells for _,cells in self.moves.get(pos,[])),key=len,default=[])
        for n in range(len(self.squares)):
            if n and n%self.cols==0:t.append('\n')
            if self.moves and n%self.cols==0:t.append(str(n//self.cols+1).rjust(self.row_width-1)+' ','#92a7ba')
            c=self.squares[n]
            icon,color=self.icons.get(c['item'],('· ','#637289'))
            if LANG=='eng':icon={'Relic':'R ','Gold':'G ','Potion':'P ','CardReward':'C ','Curse':'! '}.get(c['item'],icon)
            elif LANG=='zht':icon=ui(icon)
            if c['item'] in ('CardReward','Potion'):
                color=RARITY_COLORS.get(c.get('rarity'),color)
            bg='#202a35' if c['group']%2 else '#293643'
            if not c['hidden']:
                if not c['item']:icon='  '
                color='#66788b';bg='#151a21'
            if n in area and c['hidden']:bg='#405967'
            if n==pos:bg='#55716f'
            if self.moves and pos is not None and n==self.cursor and pos!=self.cursor:color='underline '+color
            t.append(icon+' ',color+' on '+bg)
        return t

    def position(self,event):
        xy=event.get_content_offset(self)
        if xy is not None:
            x,y=xy[0]-self.row_width,xy[1]-int(bool(self.moves))
            if 0<=x<self.cols*3 and 0<=y<self.data['height']:return y*self.cols+x//3

    def on_mouse_move(self,event):
        pos=self.position(event)
        if pos==self.hovered_pos:return
        self.hovered_pos=pos
        self.update(self.draw(pos if pos is not None else self.cursor))
        self.tooltip=self.describe(pos) or None

    def describe(self,pos):
        c=self.squares.get(pos,{})
        desc=[]
        if c.get('item'):
            group=[x for x in self.squares.values() if x['group']==c['group']]
            rarity={'Rare':'稀有','Uncommon':'罕见','Common':'普通'}.get(c['rarity'],'')
            kind={'Relic':'遗物','Potion':'药水','CardReward':'选牌','Gold':'金币','Curse':'诅咒'}[c['item']]
            desc.append(ui(rarity)+(' ' if rarity and LANG=='eng' else '')+ui(kind)+f"  {sum(not x['hidden'] for x in group)}/{len(group)}")
        return '  '.join(desc)

    def on_leave(self):
        self.hovered_pos=None
        self.update(self.draw(self.cursor))

    def on_click(self,event):
        pos=self.position(event)
        if pos in self.moves and event.button in (1,3) and event.chain==1:
            self.cursor=pos
            key=self.action_at(pos,2 if event.button==1 else 1)
            if key:self.app.go(key)

class ShopTile(Choice):
    def __init__(self,slot,rating,number):
        self.number=str(number)
        super().__init__('','')
        self.fill(slot,rating)

    def fill(self,slot,rating):
        self.slot=slot
        self.cmd=self.number if slot.get('cmd') else ''
        self.can_focus=bool(self.cmd)
        self.set_class(not self.cmd,'locked')
        self.name_text=ui(slot['name']) if slot['group'] in ('remove','leave') else slot['name']
        self.tooltip=tip(self.name_text) if self.name_text in tips else None
        view=slot.get('view')
        if view and self.name_text:
            from face_text import clean_face
            body=clean_face(view.get('body'))
            self.tooltip=tip(self.name_text,{self.name_text:body} if body else None,extra=view.get('more'))
        self.rating=None
        self.set_score(*rating)

    def set_score(self,prob,star):
        if getattr(self,"rating",None)==(prob,star):return
        self.rating=(prob,star)
        self.set_class(star,'hot')
        self.paint_slot()

    def on_resize(self,event):
        self.paint_slot()

    def paint_slot(self):
        x=self.slot
        w=self.content_size.width or 16
        t=item_text(self.name_text,bold=True) if self.name_text else Text(ui('已售出'),'#798699')
        t.truncate(w,overflow='ellipsis')
        if self.name_text:
            t.append('\n')
            if x['group']=='leave':t.append('→','#92d9c7')
            else:
                if x.get('sale') and w>=9:t.append(ui('特价 '),'bold #ff9787')
                t.append("$"+str(x['price']),'#ffce78' if x['affordable'] else '#ed8e88')
            t.append('\n')
            prob,star=self.rating
            if self.cmd:
                t.append(key_hint(self.cmd))
                if prob:t.append(prob.rjust(max(len(prob),min(7,w-len(self.cmd)-2)),'\u00a0'),'bold #efaf79' if star else '#a7b9cb')
            else:
                t.append(key_hint(self.number,enabled=False)).append(' '+ui('金币不足' if not x['affordable'] else '不可购买'),'#8b99ad')
        else:t.append('\n\n').append(key_hint(self.number,enabled=False))
        if self.source!=t:
            self.source=t
            self.update(t)

    def on_mouse_move(self,event):
        event.prevent_default()


class ShopBoard(Vertical):
    def __init__(self,shop,rows):
        ratings={r.cmd:(r.label.split()[-1],r.has_class('hot')) for r in rows
                 if isinstance(r,Choice) and re.search(r' (?:[\d.]+%|—)$',r.label)}
        self.tiles=[]
        groups={}
        shelves=[
            [('角色牌',('card',))],
            [('无色牌',('neutral',)),('遗物',('relic',))],
            [('药水',('potion',)),('服务',('remove','leave'))],
        ]
        for x in [*shop['slots'],dict(group='leave',name='离开',cmd=shop['leave'])]:
            groups.setdefault(x['group'],[]).append(x)
        lines=[]
        for parts in shelves:
            labels=[]
            cells=[]
            for title,kinds in parts:
                items=[x for k in kinds for x in groups.get(k,[])]
                if not items:continue
                label=Static(Text(ui(title),'#adbbce'),classes='zone_'+kinds[0])
                label.styles.column_span=len(items)
                labels.append(label)
                for x in items:
                    tile=ShopTile(x,ratings.get(x.get('cmd'),('',False)),len(self.tiles)+1)
                    cells.append(tile)
                    self.tiles.append(tile)
            if cells:
                shelf=Grid(*labels,*cells,classes='shelf')
                shelf.styles.grid_size_columns=len(cells)
                lines.append(shelf)
        self.layout_key=tuple(t.slot['group'] for t in self.tiles)
        super().__init__(*lines)

    def resolve(self,number):
        return next((t.slot.get('cmd') for t in self.tiles if t.number==number),None)

    def sync(self,other):
        for a,b in zip(self.tiles,other.tiles):
            if a.slot!=b.slot:a.fill(b.slot,b.rating)
            elif a.rating!=b.rating:a.set_score(*b.rating)


class BadgeGrid(Grid):
    DEFAULT_CSS="""
    BadgeGrid {height:auto;grid-rows:1;grid-size:1;align:center middle}
    BadgeGrid Static {height:1;width:1fr}
    BadgeGrid Static:hover {background:#354151}
    """
    def on_resize(self,event):
        n=len(self.children)
        cols=min(n,max(1,event.size.width//18))
        if not cols:return
        self.styles.grid_size_columns=cols
        self.styles.height=(n+cols-1)//cols

class CampChoice(Choice):
    def __init__(self,option,prob,star):
        self.option=option
        super().__init__(option['cmd'],option['title'],star)
        self.can_focus=bool(self.cmd)
        self.add_class('camp_tile')
        self.set_class(not self.cmd,'locked')
        self.tooltip=color_items(Text(ui(option['description']),'#ebedf4')) if option['description'] else None
        self.set_score(prob,star)
    def set_score(self,prob,star):
        self.set_class(star,'hot')
        t=Text(ui(self.option['title'])+'\n','bold #ffce92' if star else 'bold #e3e8ef' if self.cmd else '#707c8c',justify='center')
        if self.cmd:
            t.append(key_hint(self.cmd)).append(' ')
            t.append(score_field(prob),'bold #efaf79' if star else '#a7b9cb')
        else:t.append(ui('不可用'),'#707c8c')
        self.source=t
        self.update(t)
    def on_mouse_move(self,event):pass

def camp_rows(rows,options):
    choices={w.cmd:w for w in rows if isinstance(w,Choice)}
    tiles=[]
    for opt in options:
        w=choices.get(opt['cmd'])
        prob=w.label.rsplit(' ',1)[-1] if w else '—'
        tiles.append(CampChoice(opt,prob,bool(w and w.has_class('hot'))))
    keys={opt['cmd'] for opt in options if opt['cmd']}
    other=[w for w in rows if not isinstance(w,Choice) or w.cmd not in keys]
    return [Horizontal(*tiles,classes='camp')]+other

class Offer(Choice):
    def __init__(self,cmd,name,prob,star,display_cmd=None):
        super().__init__(cmd,name,star)
        self.name_text=name
        self.display_cmd=display_cmd or reward_number(cmd)
        self.add_class('offer')
        text=item_text(ui(name) if name in ALT_IDS else name,'#ffcf89' if star else '#f6e7ce',True)+Text('\n')
        text.append(key_hint(self.display_cmd))
        text.append(score_field(prob),'bold #efaf79' if star else '#a7b9cb')
        self.source=text
        self.tooltip=tip(name) if name in tips else Text(ui(name))
    def on_mount(self):
        self.offer_view=getattr(self.app,'offer_views',{}).get(self.cmd,{})
        if self.offer_view:self.tooltip=tip(self.name_text,self.offer_view['details'])
    def render(self):return self.source
    def on_mouse_move(self,event):pass

ALT_IDS={'跳过':'SKIP','献祭':'SACRIFICE','重抽':'REROLL'}
def offer_tiles(key,items,preferred=None,display_ids=None):
    prefix=key+'.' if key else ''
    cards=[];alts=[]
    for item in items:
        label,_,prob=item.rpartition(' ')
        n,sep,name=label.partition('.')
        if sep and n.isdigit():cards.append((int(n),name,prob))
        else:alts.append((label,prob))
    if not cards and not alts:return []
    best=max((x for x in items if x.endswith('%')),key=lambda x:float(x.split()[-1].rstrip('%')),default='')
    tiles=[]
    for n,name,prob in sorted(cards):
        hot=preferred==str(n) if preferred is not None else best.startswith(str(n)+'.')
        tiles.append(Offer(prefix+str(n),name,prob,hot))
    for slot,(label,prob) in enumerate(alts,max((n for n,_,_ in cards),default=0)+1):
        hot=preferred==str(slot) if preferred is not None else best==label+' '+prob
        cmd=prefix+ALT_IDS.get(label,label.upper()) if key else str(slot)
        tile=Offer(cmd,label,prob,hot,(display_ids or {}).get(cmd,reward_number(prefix+str(slot))))
        if key:
            tile.tooltip=Text(ui(label+' 仅针对 ')+reward_number(key))
        tiles.append(tile)
    return tiles

def offers(key,items,preferred=None):
    tiles=offer_tiles(key,items,preferred)
    if not key:return [Horizontal(*tiles,classes='offers')]
    if not tiles:return [Choice(key,'选择一张牌')]
    return [note('选择一张牌   '+reward_number(key),'bold #efbf7e'),Horizontal(*tiles,classes='offers')]

def combat_tip(groups):
    from face_text import clean_face
    out=Text()
    for owner,powers in groups:
        block=Text()
        for power in powers:
            ref=next((v for v in power['more'] if v.get('id')==power['id']),None)
            if not ref or not ref.get('text'):continue
            block.append('\n'+clean_face(ref['title'])+' '+str(power['amount'])+'  ','bold #9de4cf')
            block.append(clean_face(ref['text']),'#e2e6eb')
        if block:
            if out:out.append('\n\n')
            out.append(owner,'bold #ffca84').append_text(block)
    return out or None

def solver_times(timing):
    if not timing:return Text()
    def duration(ms):
        if ms is None:return '—'
        return f'{ms} ms' if ms<1000 else f'{ms/1000:.2f} s'
    fields=[('搜索',timing['search_ms'],'#93a4b7'),
            ('冻结等待',timing['freeze_ms'],'#efbf7e')]
    line=Text('\n')
    for i,(label,value,tint) in enumerate(fields):
        if i:line.append('   ')
        line.append(ui(label)+' '+duration(value),tint)
    return line

def live_heading(frame):
    timing=frame.get('timing') or {}
    phase=timing.get('phase')
    label={'preparing':'准备战斗','ready':'搜索完成','frozen':'已冻结'}.get(phase,'搜索中')
    title=Text('◆  '+ui(frame['enemy']),'bold #efba74')
    title.append('   ·   '+ui(label),'#efbf7e')
    return title+solver_times(timing)

def solver_panel(line,can_take,live=False,heading=None,health=None):
    enemy,_,report=line.partition(' · ')
    pending=report.startswith('搜索中')
    result=re.fullmatch(r'(?:搜索中当前最佳|CombatSolver 当前最佳) · (.*?) · 第(\d+)回合 · HP (\d+)→(-?\d+) · (.*?) · 未执行',report)
    rows=[Inspect(heading or Text('◆  '+ui(enemy),'bold #efba74'),classes='solver_title')]
    actions=[]
    if result:
        outcome,turn,start,end,used=result.groups()
        won=outcome=='预计胜利'
        title=Text(ui(outcome.replace('暂未胜利，敌剩余 HP ','尚未击败 · 敌方剩余生命 ')),
                   'bold #92dfba' if won else 'bold #ffb584')
        title.append(('   ·   Turn '+turn if LANG=='eng' else '   ·   第 '+turn+' 回合'),'#bbc9db')
        if pending and not heading:title.append(ui('   ·   仍在搜索'),'#efbf7e')
        health=health or {}
        if health.get('post'):
            title.append('   '+(health.get('source') or ui('战后遗物'))+f" +{health['post']}",'#91dfb8')
        rows.append(Inspect(title))
        loss,gain=health.get('loss'),health.get('heal')
        potion='未使用' if used in ('未用药','用药0瓶') else used.removeprefix('使用').replace('用药','使用 ')
        if LANG=='eng' and (count:=re.fullmatch(r'用药(\d+)瓶',used)) and count[1]!='0':potion=count[1]+' used'
        def metric(label,value,color):
            t=Text(ui(label)+'\n','#a6b5c9')
            t.append(ui(value),'bold '+color)
            return Inspect(color_items(t))
        values=[metric('生命',f'{start} → {end}','#ecf0f6'),
                               metric('损血',f'−{loss}' if loss else '0' if loss==0 else '—','#ff9588' if loss else '#a6b5c9'),
                               metric('回血',f'+{gain}' if gain else '0' if gain==0 else '—','#91dfb8' if gain else '#a6b5c9'),
                               metric('药水',potion,'#efbf7e' if potion!='未使用' else '#92d9c7')]
        metrics=Horizontal(*values,classes='solver_metrics')
        metrics.values=values
        rows.append(metrics)
        if won and can_take:actions.append(('freeze','冻结方案') if live else ('execute','采用并执行'))
    else:
        message=('等待首个方案' if heading else '仍在搜索，尚无可用方案')
        rows.append(note(message if pending else report.removeprefix('CombatSolver '),'#efbf7e'))
        if not pending:actions.extend([('solve','重新求解'),('solver','调整策略')])
    if live and pending:
        if not result:
            values=[Inspect(Text(ui(label)+'\n—','#a6b5c9')) for label in ('生命','损血','回血','药水')]
            metrics=Horizontal(*values,classes='solver_metrics')
            metrics.values=values
            rows.append(metrics)
        if not actions:actions.append(('', '冻结方案'))
    if pending and not live:actions.append(('wait','继续等待'))
    # Keep button positions stable when the search completes.
    if result or pending:
        actions.append(('solve','重新求解') if result and not pending else ('',''))
        actions.append(('cancel','取消方案'))
    buttons=[]
    for cmd,label in actions:
        btn=Choice(cmd,label,nav=True)
        btn.add_class('primary' if cmd in ('execute','solve','freeze') else 'secondary')
        if not cmd:btn.disabled=True
        if not label:btn.styles.visibility='hidden'
        buttons.append(btn)
    bar=Horizontal(*buttons,classes='solver_actions')
    bar.buttons=buttons
    rows.append(bar)
    return rows

def battle_summary(b):
    line=Text(b['enemy']+'   ','bold #efba74')
    line.append(ui('胜利')+'   ','bold #92d9c7')
    line.append(b['start']+' → '+b['end'],'#ecf0f6')
    for key,label,sign,color in [('loss','损血','−','#ff9588'),('heal','回血','+','#91dfb8')]:
        if b[key] is not None:
            line.append('   '+ui(label)+' '+(sign if b[key] else '')+str(b[key]),color if b[key] else '#a6b5c9')
    if b['gold']:line.append('   '+ui('金币')+f" {b['gold']:+d}",'#ffcf72')
    if b.get('healing'):
        from terminal import tr
        line.append('\n'+ui('回血来源')+'  ','bold #91dfb8')
        for i,(key,amount) in enumerate(b['healing']):
            if i:line.append('   ')
            name=tr(key) if key else None
            line.append_text(item_text(name if name and name!=key else ui('未归因')))
            line.append(f' +{amount}','bold #91dfb8')
    for op,group in groupby(b['items'],key=lambda item:item[0]):
        label,color=HISTORY_LABELS.get(op,(op,'#a6b5c9'))
        line.append('\n'+ui(label)+'  ','bold '+color)
        line.append_text(color_items(Text('  '.join(name for _,name in group),'#ecf0f6')))
    return Inspect(line,classes="battle_summary")

def render(raw,auto_search=None,health=None,battle_info=None):
    branches={}
    rows=[]; info=[]; chart=[]; stats=''; ai=''; deck=False; battle=False
    in_map=False
    # Older servers can send the pending report and settlement together.
    lines=raw.splitlines()
    settled=next((i for i,line in enumerate(lines) if ' · 已执行 · 胜利 · ' in line),0)
    for line in lines[settled:]:
        s=line.strip()
        if not s:continue
        if battle_info and ' · 已执行 · 胜利 · ' in s:continue
        if s.startswith(('Boss ','@当前')):
            in_map=True
            chart.append(line);continue
        if in_map:
            if s.startswith(('👾普通','🎁宝箱')):continue
            if (s.startswith('@当前') or
                re.match(r'^\d{2} ',line) or
                re.fullmatch(r'   [ 0-9>·│╱╲╳▕▏┌┐└┘┬┴├┤┼─⠀-⣿]+',line)):
                chart.append(line)
                if line.startswith('00 '):in_map=False
                continue
            in_map=False
        if re.match(r'^[A-Z]+ A\d+ ·',s):stats=s;continue
        if s.startswith('SpireNet 胜率 '):ai=s;deck=False;continue
        s=s.replace('SpireNet ','').replace('已处理 R','已处理 ')
        if s.startswith('T ') and '能量' in s:battle=True;continue
        if battle:
            enemy=re.match(r'^\d+ (.+) \d+ 盾 ',s)
            if enemy:rows.append(note(enemy[1],'bold',links=False))
            continue
        if s.startswith('按顺序领取'):rows.append(note('◆  战利品','bold #efba74'));continue
        if s.startswith('SL 预演'):rows.append(note('预演   ·   分支胜率估计','#a8b8c8'));continue
        branch=re.match(r'(P\d+(?:/P\d+)*) (\S+) (.*?)\s*｜\s*(.*)',s)
        if branch:
            code,prob,path,outcome=branch.groups()
            title,_,steps=path.partition('→')
            if title not in branches:
                branches[title]=[]
                rows.append(branches[title])
                branches[title].append(note('▸ '+title,'bold #f4c280'))
            branches[title].append(Choice(code.split('/')[0],(steps+'  →  ' if steps else '')+outcome+' '+prob))
            continue
        if s.startswith('牌组 '):deck=True
        if s.startswith('药水 '):info.append(s);deck=False;continue
        if re.match(r'^(P\d+|还有|★|R\d+|分支)',s):deck=False
        if deck:info.append(s);continue
        if s in ('可直接采用','尚无可采用胜线'):continue
        if ' · CombatSolver ' in s or ' · 搜索中' in s:
            rows.extend(solver_panel(s,'尚无可采用胜线' not in lines,health=health))
            continue
        m=re.match(r'(R\d+) 抓牌建议\s+(.*)',s)
        if m:
            rows.extend(offers(m[1],re.split(r'\s{2,}',m[2])))
            continue
        m=re.match(r'([★*+] )?((?:P\d+/)*P\d+|[ARL]?\d+|leave) (.+)',s)
        if m and (m[1] or line.startswith(' ') or not m[2].isdigit()):
            card=re.fullmatch(r'(?:抓|包内操作) (.+) ([\d.]+%|—)',m[3])
            if card and m[2].isdigit():
                if not rows or not isinstance(rows[-1],dict):rows.append({'items':[],'preferred':''})
                prefix=m[2]+'.' if m[3].startswith('抓 ') else ''
                rows[-1]['items'].append(prefix+card[1]+' '+card[2])
                if m[1]:rows[-1]['preferred']=m[2]
            elif '不可领' in s:rows.append(note(re.sub(r'^(★ )?R(?=\d)',r'\1',s),'dim'))
            else:rows.append(Choice(m[2].split('/')[0],m[3],m[1] in ('★ ','* ')))
        elif '待展开' in s:rows.append(Choice('more',s))
        elif s!='当前非走图决策':rows.append(note(s,'#a7d9cd',links='· 已执行 ·' not in s))
    if auto_search is None:auto_search='搜索开' in stats
    if battle and not auto_search:rows.append(Choice('solve','搜索战斗方案'))
    rows=[offers('',**r) if isinstance(r,dict) else r for r in rows]
    return [w for row in rows for w in (row if isinstance(row,list) else [row])],info,chart,stats,ai

from textual.screen import ModalScreen,Screen

class PotionMenu(ModalScreen):
    BINDINGS=[('left','dismiss','返回')]
    DEFAULT_CSS="""
    PotionMenu {align:center middle;background:#000000 55%}
    PotionMenu VerticalScroll {width:52;max-width:95%;height:auto;max-height:90%;padding:1 2;background:#202630;border:round #92d9c7}
    """
    def __init__(self,name,actions):
        super().__init__()
        self.name_text=name
        self.actions=actions
    def compose(self):
        with VerticalScroll():
            yield Inspect(tip(self.name_text,getattr(self.app,'item_details',{})))
            yield note('当前选择概率' if self.actions else '当前没有可用操作','#95c7c0')
            for j,act in enumerate(self.actions):
                label='丢弃' if act['discard'] else '使用'
                if act['target']:label+=' → '+act['target']
                btn=Choice(str(j+1),label+' '+act['prob'],act['best'])
                btn.cmd='slot_action '+str(j)
                yield btn
            yield Choice('solver potions','药水策略',nav=True)
            yield Choice('back','← 返回',nav=True)
    def on_key(self,event):
        if event.key in ('up','down'):
            event.stop();event.prevent_default()
            buttons=list(self.query(Choice))
            if self.focused in buttons:buttons[(buttons.index(self.focused)+(1 if event.key=='down' else -1))%len(buttons)].focus()
            return
        if event.key not in tuple('123456789'):return
        cmd='slot_action '+str(int(event.key)-1)
        event.stop()
        event.prevent_default()
        if any(w.cmd==cmd and not w.disabled for w in self.query(Choice)):
            self.app.go(cmd)
    def action_dismiss(self):self.dismiss()

class Slot(Choice):
    def __init__(self,i,name,actions,mode="Smart",details=None):
        best=next((a for a in actions if a['best']),None)
        badge=(' ◆'+('弃' if best['discard'] else '用') if best else '')+(' · '+so.MODES[mode] if name and mode!='Smart' else '')
        super().__init__(f'potion {i+1}',f'{name or "空槽"}{badge}',nav=True)
        self.add_class('slot')
        if best:self.add_class('suggested')
        self.disabled=not name
        if name:
            detail='\n策略 · '+so.MODES[mode]
            for a in actions:detail+='\n'+('丢弃' if a['discard'] else '使用')+'  '+a['prob']
            self.tooltip=tip(name,details)+Text(ui(detail))
    def on_mouse_move(self,event):pass

def relic_control(hit):
    from language import WAX_PREFIX
    for key,(name,_) in so.RELICS.items():
        if hit.removeprefix(WAX_PREFIX).partition('〔')[0]==ui(name):return 'solver relic '+key

class RelicGrid(DeckGrid):
    def set_cards(self,cards,views=None):
        views=views or [{} for _ in cards]
        if self.cells==cards and self.views==views:return
        self.views=views
        self.cells=list(cards)
        self.layout_cards(self.content_size.width)

    def __init__(self,**kw):
        super().__init__(**kw)
        self.views=[]
        self.update(Text('—','#8794a5'))
    def cell_label(self,index,name):
        label=item_text(name)
        state=self.views[index].get('state')
        if state=='Active':label.stylize('bold on #51432b')
        elif state in ('Disabled','used'):label.stylize('#788494')
        return label
    def on_mouse_move(self,event):
        event.prevent_default()  # Keep relic state and extra descriptions from being replaced by DeckGrid.
        index=self.index_at(event)
        if index is None:self.tooltip=None;return
        self.tooltip=self.relic_tip(index)
    def relic_tip(self,index):
        name=self.cells[index]
        view=self.views[index]
        state=view.get('state')
        details={name:view['body']} if view.get('body') else getattr(self.app,'item_details',{})
        t=tip(name,details,extra=view.get('extra'))
        if state in ('Active','Disabled'):
            labels={'eng':('Active','Disabled'),'zht':('已啟動','已失效'),'zhs':('已激活','已失效')}
            t.append('\n'+labels[LANG][state=='Disabled'],'bold #ffcf72' if state=='Active' else '#a0a9b6')
        if state=='used':
            warning=re.sub(r'\[/?red\]','',tables['gameplay_ui']['RELIC_USED_UP'].split('{description}')[0]).strip()
            offset=t.plain.find(warning)
            if offset>=0:t.stylize('bold #ff998b',offset,offset+len(warning))
            else:t.append('\n'+warning,'bold #ff998b')
        return t
    def on_click(self,event):
        if event.button!=1 or event.chain!=1:return
        hit=self.card_at(event)
        if not hit:return
        cmd=relic_control(hit)
        if cmd:self.app.go(cmd)

class DeckTarget(Choice):
    def __init__(self,cmd,name,count,details,prob,star):
        super().__init__(cmd,name)
        self.name_text=name
        self.count=count
        self.can_focus=bool(cmd)
        self.set_class(not cmd,'muted')
        self.tooltip=tip(name,details)
        self.set_score(prob,star)

    def set_score(self,prob,star):
        self.set_class(star,'hot')
        self.prob=prob
        self.source=Text(f'{self.count}x {self.name_text}','#485262')
        if self.cmd:
            self.source=key_hint(self.cmd).append(' ' if len(self.cmd)>1 else '  ')+item_text(self.name_text,bold=star)
            if prob:self.source.append(score_field(prob),'#efaf79' if star else '#a7b9cb')
        self.update(self.source)

    def render(self):
        width=max(1,self.content_size.width-1)
        if not self.cmd:return self.source
        label=key_hint(self.cmd).append(' ' if len(self.cmd)>1 else '  ')+item_text(self.name_text,bold=self.has_class('hot'))
        suffix=self.source[-7:] if self.prob else Text()
        if label.cell_len+suffix.cell_len>width and self.prob:
            suffix=Text(' '+self.prob.replace('.0%','%'),'#efaf79' if self.has_class('hot') else '#a7b9cb')
        if self.count>1 and label.cell_len+suffix.cell_len+2<=width:label.append(f'×{self.count}','#9aa9be')
        label.truncate(max(1,width-suffix.cell_len),overflow='ellipsis',pad=True)
        return label+suffix

    def on_mouse_move(self,event):event.prevent_default()

class DeckChoices(Grid):
    def on_resize(self,event):
        self.parent.align_items()

class Inventory(VerticalScroll):
    def on_resize(self,event):self.align_items()
    def align_items(self):
        if not self.is_mounted:return
        belt=self.query_one('#potions')
        grids=list(self.query(DeckGrid))
        width=max(1,belt.content_size.width)
        minimum=max([18]+[cell_len(name)+max(6,len(str(g.counts[name]))+4) for g in grids for name in g.cells])
        cols=max(1,width//minimum)
        pitch=width//cols
        targets=self.query_one(DeckChoices)
        if targets.children:
            targets.styles.grid_size_columns=cols
            targets.styles.grid_columns=str(pitch)
            targets.styles.height=(len(targets.children)+cols-1)//cols
        belt.styles.grid_size_columns=cols
        belt.styles.grid_columns=str(pitch)
        belt.styles.height=max(1,(len(belt.children)+cols-1)//cols)
        for g in grids:
            g.column_size=minimum
            g.layout_cards(width)

from textual.widgets import OptionList
from textual.widgets.option_list import Option

class MainMenu(ModalScreen):
    BINDINGS=[('left','close_menu','返回')]
    DEFAULT_CSS="""
    MainMenu {align:right top;background:#000000 35%}
    MainMenu #quick_menu {width:30;max-width:100%;height:auto;margin-top:1;background:#19212c;border:round #526476;padding:0 1}
    MainMenu #quick_menu OptionList, MainMenu #quick_menu OptionList:focus {height:auto;padding:0;border:none;background:#19212c}
    MainMenu OptionList > .option-list--option {padding:0 1}
    MainMenu OptionList > .option-list--option-highlighted {background:#294942;color:#dbfff4;text-style:bold}
    MainMenu OptionList > .option-list--option-hover {background:#354454}
    """
    def compose(self):
        with Vertical(id='quick_menu'):
            items=[]
            for key,label,hint in [('close','返回结算' if self.app.finished else '继续游戏','←'),
                                   ('settings','设置','Enter'),('abandon','放弃当前游戏','Enter'),('title','返回主菜单','Enter'),('quit','退出终端','Ctrl+Q')]:
                if key=='abandon' and self.app.finished:continue
                line=Text(ui(label))
                line.append(' '*max(1,24-cell_len(ui(label))-len(hint))+hint,'#97aabe')
                items.append(Option(line,id=key,disabled=self.app.locked and key in ('settings','title','abandon')))
            yield OptionList(*items)
    def on_mount(self):self.query_one(OptionList).focus()
    def action_close_menu(self):self.dismiss()
    def on_click(self,event):
        if not self.query_one('#quick_menu').region.contains(event.screen_x,event.screen_y):
            event.stop()
            self.dismiss()
    def on_option_list_option_selected(self,event):
        event.stop()
        key=event.option.id
        self.dismiss()
        if key!='close':self.app.call_after_refresh(self.app.go,key)

from solver_panel import SolverSettings
from start_menu import StartMenu
import profiles
import solver_options as so

COMMAND_HINT=ui('› 方向键选择    Enter 确认    输入编号或 / 指令')
ROUTE_HINT=ui('› 方向键选路 · Enter 前进    / 指令')

class CommandList(OptionList,can_focus=False):
    matches=()
    def on_click(self,event):
        if event.button!=1 or event.chain!=1:event.prevent_default()

class CommandInput(Input):
    def action_delete_left(self):
        super().action_delete_left()
        if not self.value:self.app.close_commands()
    def on_focus(self):
        self.border_title=None
        self.placeholder=ui('› 输入指令    Esc 返回导航')
        for board in self.screen.query('#left SphereBoard'):board.update(board.draw(None))
        if self.app.allow_route:
            for w in self.screen.query('#side MapView'):w.update(w.base_text)
    def on_blur(self):
        self.placeholder=ROUTE_HINT if self.app.allow_route else COMMAND_HINT
        self.app.call_after_refresh(self.app.zone_hint)

    def on_key(self,event):
        menu=self.screen.query_one(CommandList)
        if not menu.display:return
        if event.key in ('up','down'):
            menu.navigated=True
            if event.key=='up':menu.action_cursor_up()
            else:menu.action_cursor_down()
        elif event.key=='tab':
            if menu.matches and menu.highlighted is not None:
                self.value=('/' if self.value.startswith('/') else '')+menu.matches[menu.highlighted][0]
                self.cursor_position=len(self.value)
        else:return
        event.stop()
        event.prevent_default()

class StatusLine(Static):
    def update(self,content=''):
        if not content and not self.display:return
        self.display=bool(content)
        return super().update(content)


def keyboard_detail(w):
    if isinstance(w,MapView):
        if w.app.reviewing or not w.app.allow_route:return
        hit=w.app.route_probs.get(getattr(w,'cmd',None))
        body=history_tip(hit,min(42,w.app.size.width-6)) if hit else None
        for row,a,b,k in w.targets:
            if k==getattr(w,'cmd',None):
                for y,x,end,extra in w.dominions:
                    if y==row:
                        return extra.copy().append('\n\n').append_text(body) if body else extra
        return body
    if type(w) in (Choice,Inspect,DraftSummary,DeckTitle):
        names=dict.fromkeys(n for _,_,n in item_spans(w.source))
        if names:
            forecast=getattr(w,'forecast',None)
            parts=[forecast] if forecast else []
            parts.extend(tip(n,getattr(w.app,'item_details',{})) for n in names)
            return Text('\n\n').join(parts)
    return w.tooltip

def tip_anchor(w,index=None,mouse=None):
    r=w.content_region
    if isinstance(w,DeckGrid):
        if mouse is not None:
            x,y=mouse-r.offset
            index=y*w.cols+x//w.pitch
        if index is not None:
            return Region(r.x+index%w.cols*w.pitch,r.y+index//w.cols,w.pitch,1)
    if isinstance(w,SphereBoard):
        start=r.offset+Offset(w.row_width,int(bool(w.moves)))
        if mouse is not None:
            x,y=mouse-start
            index=y*w.cols+x//3
        if index is not None:return Region(start.x+index%w.cols*3,start.y+index//w.cols,3,1)
    if isinstance(w,MapView):
        if mouse is not None:
            x,y=mouse-r.offset
            for row,a,b,_ in [*w.dominions,*w.targets]:
                if y==row and a<=x<b:return Region(r.x+a,r.y+y,b-a,1)
            for row,a,_ in w.past:
                if row==y and a<=x<a+4:return Region(r.x+a,r.y+y,4,1)
        elif index is not None:
            row,a,_=w.points()[index]
            return Region(r.x+a,r.y+row,4,1)
        else:
            for row,a,b,key in w.targets:
                if key==getattr(w,'cmd',None):return Region(r.x+a,r.y+row,b-a,1)
    return w.region

def place_tip(popup,anchor):
    size=popup.screen.size
    popup.styles.max_height=None
    popup.styles.max_width=min(48,size.width)
    def measure():
        box=popup._get_box_model(size,size,Fraction(1),Fraction(1))
        return int(box.width),int(box.height)
    width,height=measure()
    above,below=anchor.y,size.height-anchor.bottom
    # Prefer the same column, then either side for tall descriptions.
    if height>max(above,below) and width>max(anchor.x,size.width-anchor.right):
        popup.styles.max_width=size.width
        width,height=measure()
    x=int(anchor.center[0])-width//2
    if height<=below:y=anchor.bottom
    elif height<=above:y=anchor.y-height
    elif width<=max(anchor.x,size.width-anchor.right):
        x=anchor.x-width if anchor.x>=width else anchor.right
        y=int(anchor.center[1])-height//2
    else:
        height=max(1,above,below)
        popup.styles.max_height=height
        y=0 if above>=below else anchor.bottom
    popup.absolute_offset=Offset(max(0,min(x,size.width-width)),max(0,min(y,size.height-height)))

class GameScreen(Screen):
    def _handle_mouse_move(self,event):
        previous=self._tooltip_widget
        popup=next(iter(self.query('Tooltip')),None)
        shown=popup is not None and popup.display
        super()._handle_mouse_move(event)
        if shown and previous is not None and previous is self._tooltip_widget and previous is self.app.mouse_over:
            self.call_after_refresh(self._handle_tooltip_timer,previous)

    def _handle_tooltip_timer(self,widget):
        if self.app.keyboard_active or not widget.is_mounted or self.app.mouse_over is not widget:return
        super()._handle_tooltip_timer(widget)
        popup=next(iter(self.query('Tooltip')),None)
        if popup is not None and popup.display:
            place_tip(popup,tip_anchor(widget,mouse=self.app.mouse_position))

class Tower(App):
    keyboard_active=False
    def get_default_screen(self):return GameScreen(id='_default')

    ESCAPE_TO_MINIMIZE=False
    TOOLTIP_DELAY=.22
    CSS="""
    Screen {background:#14171c;color:#e2e6eb;layers:base commands}
    #commands {display:none;dock:bottom;layer:commands;margin:0 1 3 1;width:64;max-width:96%;height:auto;max-height:45%;background:#19212c;border:round #526476;padding:0}
    #commands > .option-list--option {padding:0 1}
    #commands > .option-list--option-highlighted {background:#294942;color:#dbfff4;text-style:bold}
    #commands > .option-list--option-hover {background:#354454}
    .nav {width:auto;padding:0 1;margin-right:1}
    #topline {height:auto;background:#242b34}
    #stats {width:1fr}
    #topline.compact {layout:vertical}
    #topline.compact #stats {width:100%}
    #controls {width:auto;height:1}
    #ack {width:2;height:1;color:#efba74;text-style:bold}
    #topline.compact #controls {width:100%;scrollbar-size-horizontal:0}

    #stats {height:auto;padding:0 2;background:#242b34}
    #potions {height:1;grid-rows:1}
    #potions Static {width:100%;height:1;text-wrap:nowrap;text-overflow:ellipsis}
    #potions .slot {color:#9de4cf;padding:0;margin:0 1 0 0}
    #potions .suggested {color:#ffce91;background:#543824}
    #potions .slot:disabled {color:#8794a5}
    .camp {height:auto;width:100%;align-horizontal:center;margin-top:1}
    .camp .camp_tile {width:1fr;max-width:21;height:auto;margin:0 1;padding:0;text-align:center}
    .camp .locked {background:#191e26;border-left:thick #303743}
    .offers {height:auto;width:100%}
    .offers .offer {width:1fr;height:auto;margin:0 1 0 0;border-left:thick #566479;padding:0 1}
    .narrow .offers {layout:vertical}
    .narrow .offers .offer {width:100%}
    .offers .hot {border-left:thick #efaa75}
    .offers .offer:hover,.offers .offer:focus {border-left:thick #93dbc8}

    Tooltip {margin:0;offset:0 0;constrain:inside inside;max-width:48;background:#292c35;border:round #c89d69;padding:0 1}
    #body {height:1fr}
    #main {width:1fr}
    #decision {height:1fr;min-height:5;layers:base progress}
    #progress {dock:top;layer:progress;visibility:hidden;height:auto;max-height:4;background:#202731;color:#9de4cf;text-align:center}
    #left {height:1fr;padding:0 2;align:center middle}
    #left Static {text-align:center}
    #left .solver_title {height:auto}
    #left .sphere_wrap {height:auto;align:center middle}
    #left SphereBoard {text-align:left}
    #sphere_status {text-align:center;height:1}
    .solver_metrics,.solver_actions {width:100%;height:auto;margin-top:1;align-horizontal:center}
    .solver_metrics Inspect {width:1fr;max-width:19;height:auto;background:#202731;margin:0 1}
    .solver_actions Choice.nav {width:1fr;max-width:19;height:auto;background:#252d38;margin:0 1;padding:0}
    .solver_actions Choice.primary {background:#204139}
    .solver_actions Choice.nav:hover,.solver_actions Choice.nav:focus {background:#385365}
    ShopBoard {height:auto;width:100%;max-width:94}
    ShopBoard .shelf {height:4;margin-top:1;grid-rows:1 3;grid-gutter:0 1}
    ShopBoard .shelf .zone_card {background:#252e39}
    ShopBoard .shelf .zone_neutral {background:#292d35}
    ShopBoard .shelf .zone_relic {background:#332f2b}
    ShopBoard .shelf .zone_potion {background:#203432}
    ShopBoard .shelf .zone_remove {background:#2d2a36}
    ShopBoard .shelf ShopTile.pick {width:100%;height:3;margin:0;padding:0;border:none}
    ShopBoard ShopTile.locked {background:#1a1f27}
    ShopBoard ShopTile.hot {background:#49352b}
    ShopBoard ShopTile:hover,ShopBoard ShopTile:focus {background:#374759;border:none}
    #left > .pick {max-width:72}
    #left > .event_body {width:100%;max-width:72;height:auto;margin-top:1}
    #left > .placeholder {color:#748598;text-style:bold}
    #map_panel {width:38;background:#1c2028;border:round #343b46}
    #act_bar {height:1;background:#252e39;align:center middle}
    #act_bar Static {text-align:center;color:#efbd8e;text-style:bold;width:18}
    #act_bar ActArrow {width:6;color:#9de4cf}
    #act_bar ActArrow:hover {background:#405462}
    #act_bar ActArrow:disabled {color:#596571;background:#252e39}
    #map_panel.routing {border:round #95e6cc;background:#1c2b31}

    .section_title {height:1;background:#272e39;color:#efbd8e;padding:0 2;text-style:bold}
    #deck_area {height:auto;max-height:57%;background:#191e26;scrollbar-size-vertical:1}
    #deck_area .items {width:100%;padding:0 2;margin:0}
    #deck_area .slot {margin:0;padding:0}
    .reading-focus {background:#24504f !important}
    #deck_area .slot:focus, #deck_area .slot:hover {background:#374759}
    #grid {width:100%;height:auto}
    #targets {display:none;padding:0 2;grid-rows:1;grid-gutter:0}
    #targets DeckTarget {height:1;width:100%;margin:0;padding:0;border:none;text-align:left}
    #targets DeckTarget.hot {background:#49352b}
    #targets DeckTarget:hover,#targets DeckTarget:focus {background:#374759}
    #left Choice.draft-mark, #targets DeckTarget.draft-mark {background:#225047;text-style:bold}
    #targets DeckTarget.muted,#targets DeckTarget.muted:hover {background:#191e26}
    #deck_area.choosing #deck_title {background:#254039;color:#a5ecd6}
    #deck_area.choosing #grid {display:none}
    #deck_area.choosing #targets {display:block}
    #side {width:100%;height:1fr;padding:0 1}
    Static {height:auto}
    #left .draft-confirm:enabled {background:#236050;color:#effff7;text-style:bold;border-left:thick #93dbc8}
    #left .draft-confirm:enabled:hover {background:#307865}
    .pick {height:auto;padding:0 1;background:#212630;margin-top:1;border-left:thick #353e4c}
    .hot {background:#322b29;border-left:thick #ec9d66}
    Choice:hover,Choice:focus {background:#374759;border-left:thick #93dbc8}
    .nav:hover,.nav:focus {background:#45556b;border:none}
    #msg {height:auto;max-height:3;padding:0 1;text-align:center;color:#ecaf84}
    ToastRack {dock:top;align:right top}
    Input {border:tall #424b59;background:#202630;margin:0 1}
    #cmd {border-title-align:center}
    #deck_area .section_title.zone-active, #act_bar.zone-active, #act_bar.zone-active Static:enabled {background:#24504f;color:#abffdf}
    Input:focus {border:tall #91d5c4}
    #left Choice:focus, #targets DeckTarget:focus, PotionMenu Choice:focus {background:#24504f !important;text-style:bold}
    #left Choice.hot:focus, #targets DeckTarget.hot:focus {background:#29504a !important}

    """
    BINDINGS=[('ctrl+l','redraw','重绘'),Binding('escape','exit_command','导航',priority=True),('ctrl+q','quit','退出')]
    def __init__(self,request,history=None,landing=False):
        self.change_queue=deque();self.change_timer=None
        self.archives={};self.act=self.shown_act=0
        self.landing=landing;self.profile_id=profiles.last() if landing else profiles.key()
        self.route_probs={}
        self.slot_actions=[];self.belt_key=None
        self.scoring=False;self.tick=0;self.net_enabled=True;self.report_seconds=10
        self.solver_values={};self.solver_stamp='-';self.slot_ids=[];self.held=''
        self.history=history;self.past={};self.history_dirty=False;self.reading=False
        super().__init__();self.request=request;self.locked=False;self.step=None;self.confirm='';self.win='—';self.stats='';self.gear='';self.cards='';self.pots='';self.chart=[];self.gen=0;self.allow_route=False
    def compose(self)->ComposeResult:
        with Horizontal(id='topline'):
            yield Inspect(Text(ui('连接无头引擎…')),id='stats')
            with HorizontalScroll(id='controls'):
                yield Static('',id='ack')
                sl=Choice('sl','↶',nav=True)
                sl.id='sl'
                sl.disabled=True
                sl.tooltip=Text(ui('恢复最近的自动保存点'))
                yield sl
                yield Choice('menu','菜单',nav=True)
        with Horizontal(id='body'):
            with Vertical(id='main'):
                with Vertical(id='decision'):
                    yield VerticalScroll(id='left')
                    yield Static('',id='progress',markup=False)
                    yield StatusLine('',id='msg',markup=False)
                with Inventory(id='deck_area'):
                    yield Static(ui('药水'),id='pot_title',classes='section_title')
                    yield Grid(id='potions',classes='items')
                    yield DeckTitle(ui('牌组'),id='deck_title',classes='section_title')
                    yield DeckGrid(id='grid',classes='items')
                    yield DeckChoices(id='targets')
                    yield Static(ui('遗物'),id='gear_title',classes='section_title')
                    yield RelicGrid(id='relics',classes='items')
            with Vertical(id='map_panel'):
                with Horizontal(id='act_bar'):
                    yield ActArrow('<',id='prev_act',disabled=True)
                    yield Static(ui('地图'),id='act_name')
                    yield ActArrow('>',id='next_act',disabled=True)
                with VerticalScroll(id='side'):
                    yield note('正在载入地图…')
        yield CommandInput(select_on_focus=False,placeholder=COMMAND_HINT,id='cmd')
        yield CommandList(id='commands')
    @property
    def reviewing(self):
        return self.shown_act!=self.act
    def act_bar(self):
        screen=self.main_screen
        screen.query_one('#prev_act').disabled=self.shown_act-1 not in self.archives
        screen.query_one('#next_act').disabled=self.shown_act==self.act
        n=self.shown_act
        numeral='一二三'[n] if 0<=n<3 else str(n+1)
        names=getattr(self,'act_names',[])
        name=names[n] if n<len(names) else ''
        label=screen.query_one('#act_name')
        title=(f'Act {n+1}' if LANG=='eng' else f'第{numeral}幕')+(' · '+name if name else '')
        if label.renderable!=title:label.update(title)
    def browse_act(self,delta):
        target=self.shown_act+delta
        if target!=self.act and target not in self.archives:return
        screen=self.main_screen
        w=next(iter(screen.query('#side MapView')),None)
        if w is None:return
        if not self.reviewing:self.live_scroll=w.parent.scroll_y
        self.shown_act=target
        past,lines=self.archives[target] if self.reviewing else (self.past,self.chart)
        fresh=route_map(lines,past)
        w.dominions=fresh.dominions
        w.base_text,w.past,w.targets=fresh.base_text,fresh.past,fresh.targets
        w.tooltip=w.last=None
        w.update(w.base_text)
        self.act_bar()
        panel=screen.query_one('#map_panel')
        panel.border_title=ui('历史路线') if self.reviewing else ''
        if not self.reviewing and self.allow_route and self.route_probs:
            w.select(getattr(w,'cmd',next(iter(self.route_probs))))
            w.focus(scroll_visible=False)
        w.parent.scroll_to(y=0 if self.reviewing else self.live_scroll,animate=False,immediate=True)
    def on_mount(self):
        self.main_screen=self.screen
        self.stop_progress()
        self.set_interval(.15,self.pulse)
        self.go('title' if self.landing else 'status')
    def enter_profile(self,n,key):
        self.profile_id=n
        if hasattr(self.history,'select'):self.history.select(n)
        self.act_names=[];self.archives={};self.act=self.shown_act=0;self.act_bar()
        self.chart=[];self.past={};self.confirm='';self.belt_key=None
        self.main_screen.query_one('#side').remove_children()
        self.main_screen.query_one('#left').remove_children()
        self.main_screen.query_one('#stats').update(ui('正在载入 ')+profiles.LABELS[n]+'…')
        self.main_screen.query_one('#stats').source=Text('')
        self.main_screen.query_one('#cmd').value=''
        self.go(key)
    def pulse(self):
        if self.scoring and self.main_screen.query('#stats'):
            self.tick=(self.tick+1)%len(SPIN)
            if self.win=='…':self.update_header()
        if self.phase:
            elapsed=time.monotonic()-self.since
            if elapsed<.2:return
            spin='◐◓◑◒'[int(elapsed*6)%4]
            title,_,detail=self.phase.partition('\n')
            text=Text(f'{spin}  {title}   {elapsed:.1f} {ui("秒")}','bold #9de4cf')
            if detail:text.append('\n'+detail,'#edc78c')
            progress=self.main_screen.query_one('#progress')
            progress.update(text)
            progress.visible=True
    def stop_progress(self):
        self.phase=''
        progress=self.main_screen.query_one('#progress')
        if progress.visible:progress.visible=False
    def loading(self,label):
        self.since=time.monotonic();self.phase=ui(label);self.pulse()
    def patch_choice(self,w,new):
        if getattr(w,'forecast',None) or getattr(new,'forecast',None):
            w.forecast=getattr(new,'forecast',None);w.tooltip=w.forecast;w.last_hit=None
        w.cmd=new.cmd
        w.links=getattr(new,"links",True)
        w.label=new.label
        if isinstance(w,Offer):
            w.name_text=new.name_text
            if not getattr(w,'offer_view',None):w.tooltip=new.tooltip
        if w.source!=new.source:
            w.source=new.source
            w.last_hit=None
            if not isinstance(w,(Offer,Slot)):w.tooltip=getattr(w,'forecast',None)
            w.update(new.source)
        w.set_class(new.has_class('hot'),'hot')
    def slot_mode(self,i):
        if i>=len(self.slot_ids):return 'Smart'
        return self.solver_values.get(so.potion(i,self.slot_ids[i]),'Smart')
    def apply_scores(self,data):
        scores=data['scores']
        leaves=data.get('leaves',{})
        if self.win!=data['win']:
            self.win=data['win']
            self.update_header()
        for w in self.main_screen.query('#left Choice, #targets DeckTarget'):
            action=w.slot.get('cmd') if isinstance(w,ShopTile) else w.cmd
            if action in leaves:prob,star=leaves[action],False
            elif action in scores:prob,star=scores[action]
            else:continue
            if isinstance(w,(ShopTile,DeckTarget,CampChoice)):
                w.set_score(prob,star)
                continue
            if isinstance(w,Offer):
                new=Offer(w.cmd,w.name_text,prob,star,w.display_cmd)
            else:
                label=re.sub(r' (?:—|[\d.]+%)$','',w.label)
                if w.label==label:continue
                new=Choice(w.cmd,label+' '+prob,star,links=w.links,formatted=w.formatted)
                new.forecast=getattr(w,'forecast',None)
            self.patch_choice(w,new)
        for act in self.slot_actions:
            k=' '.join(act['command'].split()[:2])
            if k in scores:act['prob'],act['best']=scores[k]
        for i,w in enumerate(self.main_screen.query(Slot)):
            actions=[a for a in self.slot_actions if a['slot']==i]
            if actions:
                new=Slot(i,self.pots[i],actions,self.slot_mode(i),getattr(self,'item_details',{}))
                self.patch_choice(w,new)
                w.tooltip=new.tooltip
                w.set_class(new.has_class('suggested'),'suggested')
        if isinstance(self.screen,PotionMenu):
            for w in self.screen.query(Choice):
                if w.cmd.startswith('slot_action '):
                    j=int(w.cmd.split()[1]);act=self.screen.actions[j]
                    new=Choice(str(j+1),w.label.rsplit(' ',1)[0]+' '+act['prob'],act['best'])
                    new.cmd=w.cmd
                    self.patch_choice(w,new)
        if self.allow_route and self.route_probs:
            for k,label in self.route_probs.items():
                if k in scores:self.route_probs[k]=label.rsplit(' ',1)[0]+' '+score_field(scores[k][0])
            best=max(self.route_probs,key=lambda k:float(scores.get(k,['0%'])[0].rstrip('%')))
            self.chart=[re.sub(r'([+*])([👾👹🔥🏪🎁❓👑🐳])(\d+)',lambda m:('*' if m[3]==best else '+')+m[2]+m[3],line) for line in self.chart]
            if self.reviewing:return
            for w in self.main_screen.query('#side MapView'):
                w.base_text=route_map(self.chart,self.past).base_text
                if self.zone=='map':w.inspect_point(self.read_pos)
                elif self.zone or isinstance(self.focused,CommandInput):w.update(w.base_text)
                else:w.select(getattr(w,'cmd',next(iter(self.route_probs))))
    @work(group='scores',exclusive=True)
    async def scores(self,gen,ticket):
        try:
            last=None
            while self.gen==gen:
                await asyncio.sleep(.04)
                if self.gen!=gen:return
                data=json.loads(await asyncio.to_thread(self.request,['scores',ticket]))
                if self.gen!=gen:return
                if data is None:continue
                if data.get('expired'):
                    self.main_screen.query_one('#msg').update(ui('局面已更新'))
                    return
                if 'error' in data:raise ValueError(data['error'])
                if data!=last:self.apply_scores(data)
                last=data
                if not data.get('waiting'):return
        except Exception as e:
            if gen==self.gen:
                self.win='—';self.update_header()
                self.main_screen.query_one('#msg').update(ui('推荐暂不可用 · ')+ui(str(e)))
        finally:
            if gen==self.gen and self.main_screen.query('#stats'):
                self.scoring=False
                if self.win=='…':self.win='—';self.update_header()
    @work(group='advice',exclusive=True)
    async def advice(self,gen,ticket):
        shown=set()
        try:
            while gen==self.gen:
                await asyncio.sleep(.035)
                if gen!=self.gen:return
                update=json.loads(await asyncio.to_thread(self.request,['advice',ticket]))
                if gen!=self.gen:return
                if update.get('expired'):
                    self.stop_progress()
                    return
                if update.get('error'):
                    self.stop_progress()
                    self.notify(ui('抓牌推荐失败')+' '+update['error'],severity='error')
                    return
                picks=update['picks']
                if not update['done'] and not picks.keys()-shown:continue
                panel=self.main_screen.query_one('#left')
                tiles=[w for w in panel.query(Offer) if re.fullmatch(r'R\d+\.\w+',w.cmd)]
                packs={w.cmd.partition('.')[0] for w in tiles}
                for key in packs:
                    if key in shown or key not in picks:continue
                    shown.add(key)
                    ids={w.cmd:w.display_cmd for w in tiles}
                    updated={w.cmd:w for w in offer_tiles(key,picks[key],display_ids=ids)}
                    for w in tiles:
                        if w.cmd in updated:
                            new=updated[w.cmd]
                            self.patch_choice(w,new)
                if not update['done']:continue
                if gen==self.gen:
                    self.stop_progress()
                    self.main_screen.query_one('#msg').update('' if picks else ui('抓牌推荐暂不可用'))
                return
        except Exception:
            if gen==self.gen:
                self.stop_progress()
                self.main_screen.query_one('#msg').update(ui('推荐暂不可用，可直接选择奖励'))

    def on_resize(self,event):
        if not hasattr(self,'main_screen'):return
        self.fit_map(event.size.width)
        self.main_screen.query_one('#left').set_class(event.size.width-(38 if event.size.width>=68 else 0)<62,'narrow')
        if getattr(self,'resize_timer',None):self.resize_timer.stop()
        self.resize_timer=self.set_timer(.15,self.action_redraw)
    def fit_map(self,width):
        self.main_screen.query_one('#topline').set_class(width<70,'compact')
        panel=self.main_screen.query_one('#map_panel')
        active=panel.has_class('routing')
        panel.display=active or width>=68
        self.main_screen.query_one('#main').display=not active or width>=68
        panel.styles.width='1fr' if active and width<68 else 38
    def action_redraw(self):
        if self.screen_stack:self.screen.refresh(repaint=True,layout=True)
    live_token=None
    live_search=False
    freeze_started=None
    freeze_wait_ms=None
    def live_rows(self,frame):
        self.live_token=frame['token']
        b=frame['best']
        line=frame['enemy']+' · 搜索中'
        if b:
            outcome='预计胜利' if b['won'] else '暂未胜利，敌剩余 HP '+str(b['enemy'])
            line+=f"当前最佳 · {outcome} · 第{b['turn']}回合 · HP {frame['hp']}→{b['hp']} · 用药{b['potions']}瓶 · 未执行"
        rows=solver_panel(line,bool(self.live_token),live=True,heading=live_heading(frame),health=b)
        rows[0].tooltip=getattr(self,'combat_tooltip',None)
        return rows

    def patch_solver(self,rows):
        old=list(self.main_screen.query_one('#left').children)
        if len(old)!=4 or len(rows)!=4 or not old[0].has_class('solver_title') or not rows[0].has_class('solver_title'):return False
        if not old[2].has_class('solver_metrics') or not rows[2].has_class('solver_metrics'):return False
        if not old[3].has_class('solver_actions') or not rows[3].has_class('solver_actions'):return False
        if len(old[3].buttons)!=len(rows[3].buttons):return False
        old[0].tooltip=rows[0].tooltip
        for a,b in zip([*old[:2],*old[2].values],[*rows[:2],*rows[2].values]):
            if a.source!=b.source:
                a.source=b.source
                a.update(b.source)
        focused=self.focused
        for a,b in zip(old[3].buttons,rows[3].buttons):
            a.disabled=b.disabled
            if a.styles.visibility!=b.styles.visibility:a.styles.visibility=b.styles.visibility
            if a.classes!=b.classes:a.set_classes(b.classes)
            self.patch_choice(a,b)
        if focused in old[3].buttons and (focused.disabled or not focused.cmd or not focused.visible):
            self.navigate()
        return True

    @work(group='live_solver',exclusive=True)
    async def follow_solver(self,gen,frame):
        while gen==self.gen:
            await asyncio.sleep(.12)
            if gen!=self.gen:return
            try:
                data=json.loads(await asyncio.to_thread(self.request,['live-frame',frame['id']]))
            except (OSError,ValueError,TimeoutError):
                if gen==self.gen:self.go('status')
                return
            if gen!=self.gen:return
            if data.get('expired') or data.get('done'):
                self.go('status')
                return
            if data==frame:continue
            if all(data.get(k)==frame.get(k) for k in ('id','enemy','hp','best','token')):
                title=self.main_screen.query_one('#left .solver_title')
                title.source=live_heading(data)
                title.update(title.source)
            else:
                rows=self.live_rows(data)
                if not self.patch_solver(rows):await self.show_rows(rows)
                if self.main_screen.query_one(CommandList).display:
                    self.show_commands(self.main_screen.query_one('#cmd').value)
            frame=data

    def action_route(self,n):self.go(str(n))
    finished=False
    zone=None
    def zones(self):
        screen=self.main_screen
        groups={'options':self.nav_items()}
        groups['potions']=[w for w in screen.query('#potions Slot') if not w.disabled]
        if screen.query_one('#deck_area').has_class('choosing'):
            groups['grid']=list(screen.query('#targets DeckTarget'))
        else:
            grid=screen.query_one('#grid')
            groups['grid']=[grid] if grid.cells else []
        relics=screen.query_one('#relics')
        groups['relics']=[relics] if relics.cells else []
        groups['map']=[w for w in screen.query('#side MapView') if w.points() or self.archives]
        # Read-only information stays on screen, outside the actionable choices.
        groups['info']=[w for w in screen.query('#left Inspect, #left BadgeGrid Static, #left SphereBoard, #stats, #deck_title')
                        if w not in groups['options'] and (not isinstance(w,Choice) or not w.cmd)
                        and (isinstance(w,SphereBoard) or w.tooltip or
                             (isinstance(w,Inspect) and any(item_spans(w.source))))]
        return {k:v for k,v in groups.items() if v or k=='options'}

    def zone_hint(self,groups=None):
        screen=self.main_screen
        if self.screen is not screen:return
        field=screen.query_one('#cmd')
        if field.has_focus:return
        order=list(groups or self.zones())
        current=self.zone if self.zone in order else 'options'
        hint=ROUTE_HINT if self.allow_route else COMMAND_HINT
        if current!='options':
            hint=ui('› 方向键查看    / 指令')
            if current=='map' and self.archives:hint=ui('› 方向键查看    PgUp/PgDn 切换幕    / 指令')
        if field.placeholder!=hint:field.placeholder=hint
        names={'options':ui('选择路线' if self.allow_route else '选项'),'potions':ui('药水'),
               'grid':ui('牌组'),'relics':ui('遗物'),'map':ui('地图'),'info':ui('说明')}
        for key,selector in [('potions','#pot_title'),('grid','#deck_title'),('relics','#gear_title'),('map','#act_bar')]:
            header=screen.query_one(selector)
            if header.has_class('zone-active')!=(key==current):header.set_class(key==current,'zone-active')
        if len(order)==1:
            if field.border_title:field.border_title=None
            return
        i=order.index(current)
        prev,nxt=names[order[i-1]],names[order[(i+1)%len(order)]]
        bar=Text(prev+'  ←  ','#abbdd1')
        bar.append(' ◆ '+names[current]+' ','bold #abffdf on #24504f')
        bar.append('  →  '+nxt,'#abbdd1')
        keys='Tab / Shift+↔   '
        if bar.cell_len+cell_len(keys)+8<=self.size.width:bar=Text(keys,'#92a7ba')+bar
        if getattr(field,'zone_bar',None)!=bar or not field.border_title:
            field.zone_bar=bar
            field.border_title=bar

    def clear_zone(self):
        w=getattr(self,'reading_widget',None)
        self.zone=self.reading_widget=None
        self.call_after_refresh(self.zone_hint)
        if w is None or not w.is_mounted:return
        w.remove_class('reading-focus')
        if isinstance(w,DeckGrid):
            w.read_index=None
            w.layout_cards(w.content_size.width)
        elif isinstance(w,MapView):
            w.update(w.base_text)
            if self.reviewing and self.allow_route:self.browse_act(self.act-self.shown_act)
            if self.allow_route:w.center_target()
        elif isinstance(w,SphereBoard):w.update(w.draw(None))

    def switch_zone(self,delta):
        groups=self.zones()
        order=list(groups)
        current=self.zone or 'options'
        if current=='options' and self.focused in groups['options']:
            self.nav_item=self.focused
            if isinstance(self.focused,MapView):self.focused.update(self.focused.base_text)
            if isinstance(self.focused,SphereBoard):self.focused.update(self.focused.draw(None))
        zone=order[((order.index(current) if current in groups else 0)+delta)%len(order)]
        self.clear_zone()
        if zone=='options':
            self.navigate(restore=True)
            return
        self.zone=zone
        self.read_at(groups[zone][0],0)
        self.zone_hint(groups)

    def read_at(self,w,i):
        old=getattr(self,'reading_widget',None)
        if old is not None and old is not w:
            old.remove_class('reading-focus')
            if isinstance(old,SphereBoard):old.update(old.draw(None))
        self.reading_widget=w
        self.read_pos=i
        self.main_screen.set_focus(w if w.can_focus and not w.disabled else None,scroll_visible=False)
        if isinstance(w,DeckGrid):
            w.read_index=i
            w.layout_cards(w.content_size.width)
            parent=w.parent
            reveal_map_row(parent,w.content_region.y-parent.scrollable_content_region.y+int(parent.scroll_y)+i//w.cols)
        elif isinstance(w,MapView):
            w.inspect_point(i)
        else:
            if isinstance(w,SphereBoard):w.update(w.draw(i))
            else:w.add_class('reading-focus')
            w.scroll_visible(animate=False)
        self.queue_tip()

    def read_key(self,event):
        w=self.reading_widget
        key=event.key
        if not w.is_mounted:
            self.clear_zone();self.navigate(restore=True);return
        i=self.read_pos
        if key=='enter':
            if isinstance(w,Slot):self.go(w.cmd)
            elif isinstance(w,DeckGrid) and i<len(w.cells):
                if isinstance(w,RelicGrid):
                    cmd=relic_control(w.cells[i])
                    if cmd:self.go(cmd)
                else:compare(w,event,w.cells[i])
            elif isinstance(w,DeckTarget) and w.cmd:self.go(w.cmd)
            return
        if isinstance(w,MapView):
            if key in ('pageup','pagedown'):
                self.browse_act(-1 if key=='pageup' else 1)
                self.read_at(w,0)
                return
            count=len(w.points())
            if count:self.read_at(w,(i+(-1 if key in ('up','left') else 1))%count)
            return
        if isinstance(w,DeckGrid):count,cols=len(w.cells),w.cols
        elif isinstance(w,SphereBoard) and (key in ('left','right') or 0<=i+(-w.cols if key=='up' else w.cols)<len(w.squares)):
            count,cols=len(w.squares),w.cols
        else:
            group=self.zones().get(self.zone,[])
            if w not in group:return
            if self.zone=='info':
                self.read_at(group[(group.index(w)+(-1 if key in ('up','left') else 1))%len(group)],0)
                return
            x,y=w.region.center
            sign=-1 if key in ('up','left') else 1
            vertical=key in ('up','down')
            choices=[]
            for n,t in enumerate(group):
                dx,dy=t.region.center[0]-x,t.region.center[1]-y
                along,across=(dy,dx) if vertical else (dx,dy)
                if sign*along>0 and (vertical or not across):choices.append((abs(along),abs(across),n))
            if choices:self.read_at(group[min(choices)[2]],0)
            return
        j=i+{'up':-cols,'down':cols,'left':-1,'right':1}[key]
        if 0<=j<count:self.read_at(w,j)

    def hide_key_tip(self):
        self.tip_version=getattr(self,'tip_version',0)+1
        if getattr(self,'key_popup',None) is not None:
            self.key_popup.display=False
            self.key_popup=None

    def queue_tip(self):
        self.hide_key_tip()
        if not getattr(self,'keyboard_active',False) or self.screen is not getattr(self,'main_screen',None):return
        version=self.tip_version
        def show():
            if version!=self.tip_version or not self.screen_stack or self.screen is not self.main_screen:return
            w=self.reading_widget if self.zone else self.focused
            if not w or not w.is_mounted:return
            i=getattr(self,'read_pos',0)
            if self.zone and isinstance(w,DeckGrid):
                if i>=len(w.cells):return
                body=w.relic_tip(i) if isinstance(w,RelicGrid) else tip(w.cells[i],getattr(self,'item_details',{}))
            elif self.zone and isinstance(w,MapView):
                points=w.points()
                if i>=len(points):return
                row,col,body=points[i]
                if isinstance(body,str):body=history_tip(body,min(42,self.size.width-6))
            elif self.zone and isinstance(w,SphereBoard):body=w.describe(i)
            elif self.zone or isinstance(w,(Choice,MapView)):body=keyboard_detail(w)
            else:return
            if not body:return
            screen=self.main_screen
            popup=next(iter(screen.query('Tooltip')),None)
            if popup is None:return
            screen._clear_tooltip()
            if screen._tooltip_timer:screen._tooltip_timer.stop()
            screen._tooltip_widget=None
            popup.update(body)
            popup.display=True
            place_tip(popup,tip_anchor(w,i if self.zone else None))
            self.key_popup=popup
        self.set_timer(self.TOOLTIP_DELAY,show)

    async def on_event(self,event):
        if isinstance(event,events.InputEvent) and not event.is_forwarded:
            if isinstance(event,(events.MouseMove,events.MouseDown)):
                self.keyboard_active=False
                if self.zone and isinstance(event,events.MouseDown) and self.screen is self.main_screen:
                    self.clear_zone()
                self.hide_key_tip()
            elif isinstance(event,events.Key):
                self.keyboard_active=True
                if self.screen is getattr(self,'main_screen',None) and not isinstance(self.focused,Input):
                    key=event.key
                    if key in ('tab','shift+tab','shift+up','shift+down','shift+left','shift+right'):
                        self.switch_zone(-1 if key in ('shift+tab','shift+up','shift+left') else 1)
                        return
                    if self.zone:
                        if key in ('up','down','left','right','enter','space') or (self.zone=='map' and key in ('pageup','pagedown')):
                            if key!='space':self.read_key(event)
                            return
                        if event.is_printable:self.clear_zone()
                if event.key not in ('up','down','left','right','escape'):self.hide_key_tip()
        await super().on_event(event)

    def on_descendant_focus(self,event):
        if self.screen_stack and self.screen is getattr(self,'main_screen',None):self.queue_tip()

    def action_exit_command(self):
        if self.screen is getattr(self,'main_screen',None) and (
                isinstance(self.focused,CommandInput) or self.screen.query_one(CommandList).display):
            self.close_commands()

    def nav_items(self):
        screen=self.main_screen
        if self.allow_route and not self.reviewing:
            for w in screen.query('#side MapView'):
                if self.route_probs:return [w]
        for board in screen.query('#left SphereBoard'):
            if board.moves:return [board]
        def legal(w):
            return w.cmd and w.can_focus and not w.disabled and w.visible and w.display
        items=[w for w in screen.query('#left Choice') if legal(w)]
        if screen.query_one('#deck_area').has_class('choosing'):
            items=[w for w in screen.query('#targets DeckTarget') if legal(w)]+items
        return items

    def navigate(self,restore=False):
        if self.screen is not self.main_screen:return
        if self.zone and restore and self.reading_widget.is_mounted:return
        if self.zone:self.clear_zone()
        items=self.nav_items()
        previous=getattr(self,'nav_item',None)
        target=previous if restore and previous in items else next(iter(items),None)
        self.nav_item=target
        self.zone_hint()
        self.screen.set_focus(target,scroll_visible=not isinstance(target,MapView))
        self.queue_tip()
        if isinstance(target,MapView):
            key=getattr(target,'cmd',None)
            target.select(key if key in self.route_probs else next(iter(self.route_probs)))
            target.center_target()

    def move_choice(self,w,key):
        items=self.nav_items()
        if w not in items:return self.navigate()
        x,y=w.region.center
        vertical=key in ('up','down')
        sign=-1 if key in ('left','up') else 1
        candidates=[]
        for i,t in enumerate(items):
            dx,dy=t.region.center[0]-x,t.region.center[1]-y
            along,across=(dy,dx) if vertical else (dx,dy)
            if sign*along<=0:continue
            if not vertical and not (t.region.y<=y<t.region.bottom):continue
            candidates.append((abs(along),abs(across),i,t))
        if not candidates:self.queue_tip()
        if candidates:
            self.nav_item=min(candidates)[-1]
            self.nav_item.focus()

    def on_key(self,event):
        if self.screen is not getattr(self,'main_screen',None) or isinstance(self.focused,Input):return
        if event.key in ('left','right','up','down'):
            self.move_choice(self.focused,event.key)
        elif event.is_printable and event.character and not event.character.isspace():
            if self.focused in self.nav_items():self.nav_item=self.focused
            field=self.screen.query_one(CommandInput)
            field.focus()
            field.insert_text_at_cursor(event.character)
        else:return
        event.stop();event.prevent_default()

    def settlement(self,r):
        outcome=r['outcome']
        loc=tables
        game=loc['game_over_screen']
        title={'Win':game['BANNER.falseWin'],'Loss':game['BANNER.lose0'],'Lose':game['BANNER.lose0'],'Aborted':'对局中止'}.get(outcome,'对局结束')
        hero=profiles.HEROES.get(r['hero'],r['hero'])
        score=r.get('score')
        mode='恐惧模式' if score and score.get('dread') else f"进阶 {r['level']}"
        rows=[note('◆   '+title+'   ◆','bold #ffcb81' if outcome=='Win' else 'bold #ff998e'),
              note(f"{hero}   ·   {mode}",'#c3cfe0')]
        unlocked=[e['title'] for e in profiles.EPOCHS if e['id'] in r.get('unlocks',[])]
        unlocked.extend(f'{profiles.HEROES[h]} A{a}' for h,a in r.get('ascensions',{}).items())
        if unlocked:rows.append(note('时间线  ·  '+'  /  '.join(unlocked),'bold #92e4c6',links=False))
        if score:
            if outcome=='Win':
                quote=game['VICTORY_DAMAGE_LOCAL'].splitlines()[0]
                quote=re.sub(r'\[/?green\]','',quote).replace('{PlayerDamage:n()}',f"{score['total']:,}")
                rows.append(note(quote,'#92d9c7'))
            rows.append(note(' '))
            def line(label,value,points,color='#d3dce7'):
                text=Text(f'{ui(label)}  {str(value):>5}     ',color)
                text.append(f'{points:>7}','bold '+color)
                rows.append(Inspect(text))
            for key,label,points in [('floor','攀爬楼层','floorPoints'),('gold','获得金币','goldPoints'),('elites','击杀精英','elitePoints'),('bosses','击杀首领','bossPoints')]:
                if score[key] or key in ('floor','gold'):
                    line(label,score[key],f"+{score[points]}")
            if score['dread']:line('恐惧模式','','×3','#d7a5ef')
            elif r['level']:line('进阶加成',f"A{r['level']}",f"×{1+r['level']/10:g}",'#92d9c7')
            line('最终得分','',f"{score['total']:,}",'#ffcb81')
            badges=score.get('badges')
            rows.extend([note(' '),note('本局成就' if badges else '本局未获得徽章' if badges==[] else '未能读取徽章','bold #efbd8e')])
            medals=[]
            for badge in badges or []:
                prefix=badge['id']+'.'
                tier=badge['tier'].lower()
                def field(key):
                    return loc['badges'].get(prefix+tier+key.title()) or loc['badges'].get(prefix+key,'')
                color={'gold':'#ffcb81','silver':'#c6d9ef','bronze':'#eca277'}.get(tier,'#92d9c7')
                desc=re.sub(r'\[/?[a-z]+\]','',field('description'))
                icon={'gold':'🥇','silver':'🥈','bronze':'🥉'}.get(tier,'🏅')
                medal=Static(Text(icon+' '+field('title'),'bold '+color))
                medal.tooltip=Text(desc,'#ffdda8')
                medals.append(medal)
            if medals:rows.append(BadgeGrid(*medals))
        else:
            rows.append(note('未取得结算分数','#a2b1c4'))
        rows.append(note(' '))
        for i in sorted({a for a,k,_ in r['fights'] if k=='Boss'}):
            bosses='  →  '.join(n for a,k,n in r['fights'] if a==i and k=='Boss')
            act=self.act_names[i] if i<len(self.act_names) else ''
            act=act or ui(f'第{i+1}幕')
            rows.append(Inspect(Text(f'{act}   ·   {bosses}','#9caec4')))
        if r.get('seed'):rows.append(note('种子   '+str(r['seed']),'#9caec4'))
        rows.append(Choice('title','返回主菜单',True,nav=True))
        return rows

    return_room=can_leave=False
    def command_items(self,query=''):
        # Slash commands are shortcuts to controls, never decision numbers.
        screen=self.main_screen
        yield 'menu',ui('菜单')
        if not self.locked:
            yield 'settings',ui('设置')
            if self.can_leave and not self.confirm:yield 'leave',ui('离开')
            for w in screen.query('#left Choice'):
                if w.disabled or not w.cmd or w.has_class('locked'):continue
                if w.cmd in ('solver','title') or not re.fullmatch('[a-z]+',w.cmd):continue
                yield w.cmd,ui(re.sub(r' (?:[\d.]+%|—)$','',w.label))
            if self.draft:
                for n,k in enumerate(self.draft['selected'],1):
                    yield f'deselect {n}',self.draft['names'][k]
            if screen.query('#side MapView'):
                if self.shown_act-1 in self.archives:yield 'prev-act',{'eng':'Previous act','zhs':'上一幕','zht':'上一幕'}[LANG]
                if self.reviewing:yield 'next-act',{'eng':'Next act','zhs':'下一幕','zht':'下一幕'}[LANG]
            if not self.finished:
                for w in screen.query('#potions Slot'):
                    if not w.disabled:yield w.cmd,ui('药水')+'  '+w.label
                if not screen.query_one('#sl').disabled:yield 'reload',ui('恢复最近的自动保存点')
                yield 'solver',ui('战斗求解器')
                for name in screen.query_one('#relics').cells:
                    cmd=relic_control(name)
                    if cmd:
                        if not query.startswith('solver r'):
                            yield 'solver relic',{'zhs':'遗物策略','zht':'遺物策略','eng':'Relic strategies'}[LANG]+'  …'
                            break
                        suffix={'zhs':'计数策略','zht':'計數策略','eng':' counter strategy'}[LANG]
                        if cmd=='solver relic MeatOnTheBone':
                            suffix={'zhs':'回血策略','zht':'回血策略','eng':' healing strategy'}[LANG]
                        yield cmd,name.partition('〔')[0]+suffix
            yield 'main-menu',ui('返回主菜单')
    def show_commands(self,value,force=False):
        menu=self.main_screen.query_one(CommandList)
        if not value.startswith('/') and not (force or menu.display and value and not menu.filter_value.startswith('/')):
            if menu.display:menu.display=False
            return
        q=value.removeprefix('/').strip().casefold()
        q=SHORTCUTS.get(q,q)
        entries=dict(self.command_items(q))
        matches=[(k,v) for k,v in entries.items() if not q[:1].isdigit() and (q in k.casefold() or q in v.casefold())]
        if q=='solve' and q not in entries:matches=[]  # Do not redirect an unavailable /solve to /solver.
        matches.sort(key=lambda x:(x[0].casefold()!=q,not x[0].casefold().startswith(q)))
        selected=None
        if menu.display and getattr(menu,'filter_value',None)==value:
            if matches==menu.matches:return
            if menu.matches and menu.highlighted is not None:selected=menu.matches[menu.highlighted][0]
        if not menu.display or getattr(menu,"filter_value",None)!=value:menu.navigated=False
        menu.filter_value=value
        menu.matches=matches
        opts=[]
        width=max([12]+[len(k) for k in entries])
        for key,label in matches:
            row=Text(f'/{key:<{width}} ','bold #92d9c7',no_wrap=True,overflow='ellipsis')
            row.append(' '.join(label.split()))
            if key in KEY_HINTS:row.append('  ').append(key_hint(key))
            opts.append(Option(row,id=key))
        menu.clear_options().add_options(opts or [Option(ui('无匹配指令'),disabled=True)])
        menu.border_title=ui('指令  ↑↓ 选择  Tab 补全  Enter 执行  Esc 返回')
        menu.display=True
        menu.highlighted=next((i for i,(key,_) in enumerate(matches) if key==selected),0 if matches else None)
        if not menu.highlighted:menu.scroll_home(animate=False)

    def close_commands(self):
        screen=self.main_screen
        screen.query_one(CommandList).display=False
        screen.query_one('#cmd').value=''
        self.navigate(restore=True)

    def on_input_changed(self,event):
        if event.input.id=='cmd' and event.value==event.input.value:
            self.show_commands(event.value)

    def on_option_list_option_selected(self,event):
        if event.option_list.id=='commands' and event.option_list.display:
            event.stop()
            self.submit_command(event.option.id)

    def submit_command(self,key):
        if self.screen is not self.main_screen:return
        if key not in dict(self.command_items(key if key.startswith('solver relic ') else '')):
            self.show_commands(self.main_screen.query_one('#cmd').value)
            return
        if key=='solver relic':
            field=self.main_screen.query_one('#cmd')
            field.value=('/' if field.value.startswith('/') else '')+'solver relic '
            field.cursor_position=len(field.value)
            self.show_commands(field.value,force=True)
            return
        self.close_commands()
        self.go({'reload':'sl','main-menu':'title'}.get(key,key))

    def on_input_submitted(self,event):
        if event.input.id!='cmd':return
        raw=event.value.strip()
        slash=raw.startswith('/')
        q=raw.removeprefix('/').strip().casefold()
        if slash or (q and q[0].isascii() and q[0].isalpha() and q!='q'):
            menu=self.main_screen.query_one(CommandList)
            if menu.display and menu.filter_value==event.value and menu.navigated and menu.highlighted is not None:
                self.submit_command(menu.matches[menu.highlighted][0])
                return
            entries=dict(self.command_items(q))
            target=SHORTCUTS.get(q,q)
            exact=next((k for k in entries if k.casefold()==target),None)
            prefixes=[k for k in entries if k.casefold().startswith(q)] if q and q not in SHORTCUTS and q!='solve' else []
            if q.startswith('solver r') and 'solver relic'.startswith(q) and prefixes:
                self.submit_command('solver relic')
                return
            if exact or len(prefixes)==1:
                self.submit_command(exact or prefixes[0])
                return
            if slash or prefixes or q in SHORTCUTS:
                self.show_commands(event.input.value,force=True)
                return
        if not self.locked or raw=='q':
            for board in self.main_screen.query('#left SphereBoard'):
                if board.moves and raw and raw[0].isdigit():
                    move=board.coordinate(raw)
                    if move is None:
                        self.notify(ui('无效的坐标或范围'),severity='warning')
                        return
                    raw=move
                    break
            self.close_commands()
            if raw:self.go(raw)
    def go(self,key):
        if isinstance(self.screen,StartMenu):return
        if self.screen is self.main_screen and self.zone and not key.startswith(('potion ','solver relic ')):
            self.clear_zone()
            self.navigate(restore=True)
        if self.screen is self.main_screen and (isinstance(self.focused,CommandInput) or self.main_screen.query_one('#cmd').value or self.main_screen.query_one(CommandList).display):
            self.close_commands()
        if key.startswith('deselect '):
            n=key.partition(' ')[2]
            if self.draft and not self.locked and n.isdecimal() and 1<=int(n)<=len(self.draft['selected']):
                self.draft['selected'].pop(int(n)-1)
                self.update_draft()
            return
        if key in ('prev-act','next-act'):
            self.browse_act(-1 if key=='prev-act' else 1)
            return
        if key in ('settings','auto'):
            if self.finished:self.push_screen(SolverSettings('settings',profile=self.profile_id))
            elif not self.locked:self.push_screen(SolverSettings('settings'))
            else:self.notify(ui('请等当前操作完成'))
            return
        if key=='abandon':
            if not self.locked and not self.finished:
                self.push_screen(StartMenu(self.profile_id,abandon_run=True))
            return
        if key in ('title','start'):
            if self.locked:return
            self.gen+=1;self.scoring=False
            self.push_screen(StartMenu(self.profile_id))
            return
        if key.startswith('solver relic '):key='solver '+key.removeprefix('solver relic ')
        if key in ('solver','solver potions','solver relics') or key in ['solver '+r for r in so.RELICS]:
            if isinstance(self.screen,PotionMenu):
                self.screen.dismiss()
                self.call_after_refresh(self.go,key)
            elif not self.locked:self.push_screen(SolverSettings(key.partition(' ')[2] or 'main'))
            return
        if key=='menu':
            self.push_screen(MainMenu());return
        if key.startswith('slot_action ') and isinstance(self.screen,PotionMenu):
            menu=self.screen
            a=menu.actions[int(key.split()[1])]
            menu.dismiss()
            self.call_after_refresh(self.go,a['command'])
            return
        if key.startswith('potion ') and self.finished:return
        if key.startswith('potion ') and not self.locked and self.screen is self.main_screen:
            number=key.partition(' ')[2]
            i=int(number)-1 if number.isdecimal() else -1
            if isinstance(self.pots,list) and 0<=i<len(self.pots) and self.pots[i]:
                self.push_screen(PotionMenu(self.pots[i],[a for a in self.slot_actions if a['slot']==i]))
            return
        if key=='back' and self.screen is not self.main_screen:
            self.screen.dismiss();return
        if key in ('quit','q'):self.exit();return
        if key.strip().lower().split()[:1] in (['m'],['map'],['d'],['deck']):return
        if self.locked:return
        if self.screen is self.main_screen and re.fullmatch(r'[Rr]?\d+(?:\.\w+)?',key):
            tiles=list(self.main_screen.query('#left Offer'))
            token=key.upper()
            if token[0].isdigit() and (any(w.cmd.startswith('R') for w in tiles) or
                    any(w.cmd=='R'+token for w in self.main_screen.query('#left Choice'))):
                token='R'+token
                key=token
            if tiles:
                match=next((w for w in tiles if token==w.cmd or reward_number(token)==w.display_cmd),None)
                if match is None and re.fullmatch(r'R\d+',token):
                    pack=[w for w in tiles if w.cmd.startswith(token+'.')]
                    if pack:
                        match=next((w for w in pack if w.cmd==token+'.SKIP'),None)
                        if match is None:return
                if match:key=match.cmd
                elif '.' in token:return
        if self.draft and self.screen is self.main_screen:
            d=self.draft
            if key in d['names']:
                self.draft_action(key)
                return
            if key=='ok':
                if not d['selected'] or len(d['selected'])+len(d['picked'])<d['min']:return
                key='deck-confirm '+d['stamp']+' '+' '.join(d['selected'])
            elif d['selected'] and (key.isdecimal() or key=='best'):
                self.notify(ui('请先确认选择或撤销已选卡牌'));return
            elif key=='best':return
        if self.live_search and key in ('execute','e','freeze'):
            if not self.live_token:return
            key='freeze '+self.live_token
        if key.startswith('freeze '):
            self.freeze_started=time.monotonic()
            self.freeze_wait_ms=None
        elif key!='status':
            self.freeze_started=self.freeze_wait_ms=None
        self.live_search=False
        self.live_token=None
        if key.isdecimal() and self.screen is self.main_screen:
            for board in self.main_screen.query('#left ShopBoard'):
                key=board.resolve(key)
                if not key:return
        if self.reviewing:
            if self.allow_route and (key.isdecimal() or key=='best'):return
            self.browse_act(self.act-self.shown_act)
        self.route_loading=(self.allow_route and (key.isdecimal() or key=='best')) or key in ('solve','wait','w','hint','on')
        self.stop_progress()
        self.scoring=False
        self.allow_route=False
        self.main_screen.query_one('#cmd').placeholder=COMMAND_HINT
        self.main_screen.query_one('#msg').update('')
        self.route_probs={}
        self.gen+=1
        self.locked=True
        if key!='status':self.main_screen.query_one('#ack').update('◐')
        self.fetch(key)
    @work
    async def fetch(self,key):
        msg=self.main_screen.query_one('#msg')
        try:
            key={'e':'execute','w':'wait','q':'quit'}.get(key,key)
            if key=='quit':self.exit();return
            if key=='yes' and self.confirm:key=self.confirm
            elif key.split()[0]=='new':
                self.confirm=key
                await self.show_rows([note('请确认  /  '+key,'bold #efaa75'),Choice('yes','确认操作'),Choice('status','返回')]);return
            self.confirm=''
            self.loading({'launch':'准备角色和地图…','resume':'正在读取对局与解锁进度…','solver-save':'正在保存设置','sl':'正在恢复自动保存点','belt':'更新药水栏','execute':'采用方案 · 结算战斗与奖励','solve':'正在启动求解器','wait':'正在更新方案','freeze':'正在冻结所选方案','status':'读取局面与推荐','paths':'预演事件分支','more':'展开更多分支','on':'开启求解器','new':'准备新局'}.get(key.split()[0],'进入房间' if self.route_loading else '提交选择 · 等待引擎结果'))
            args=key.split()
            if key in ('sl','back','leave') and self.step:args.append(self.step)
            alt=re.fullmatch(r'[Rr](\d+)\.([A-Za-z_]+)',key)
            if alt:args=['packalt',alt[1],alt[2].upper(),str(self.step)]
            if key.isdecimal() and self.step:args.append(self.step)
            if re.fullmatch(r'[Rr]\d+(\.\d+)?',key) and self.step:args=['take','@'+self.step,key]
            if self.route_loading and hasattr(self.request,'stream'):
                generation=self.gen
                loop=asyncio.get_running_loop()
                def update_progress(label):
                    if generation!=self.gen or not self.route_loading:return
                    self.phase=ui(label)
                    self.pulse()
                raw=await asyncio.to_thread(self.request.stream,args,lambda label:loop.call_soon_threadsafe(update_progress,label))
            else:raw=await asyncio.to_thread(self.request,args)
            self.route_loading=False
            if args[0] in ('launch','resume') and 'Traceback' in raw:
                self.notify(ui(raw.partition('\n@view ')[0].strip().splitlines()[-1][:150]),severity='error')
                self.stop_progress()
                self.push_screen(StartMenu(self.profile_id))
                return
            if args[0]=='solver-save':
                if '设置未保存' in raw or 'Traceback' in raw:
                    self.notify(ui(raw.partition('\n@view ')[0].strip()[-120:]),severity='error')
                    raw=await asyncio.to_thread(self.request,['status'])
                else:self.notify(ui('设置已保存'))
            if key in ('off','cancel') and '已取消' in raw:
                raw=raw.partition('\n@view ')[0]+'\n'+await asyncio.to_thread(self.request,['status'])
            if args[0]=='auto':raw=await asyncio.to_thread(self.request,['status'])
            with self.batch_update():
                self.stop_progress()
                await self.present(key,args,raw,msg)
        except Exception as exc:self.stop_progress();msg.update(ui(str(exc)))
        finally:
            self.locked=False;self.route_loading=False
            ack=self.main_screen.query_one('#ack')
            if ack.renderable:ack.update('')
            field=self.main_screen.query_one('#cmd')
            if field.value.startswith('/'):
                self.show_commands(field.value)
                if self.screen is self.main_screen:field.focus()

    async def present(self,key,args,raw,msg):
        raw,_,metadata=raw.partition('\n@view ')
        view=json.loads(metadata) if metadata else {}
        self.return_room=view.get('return_room',False)
        self.can_leave=view.get('can_leave',False)
        if 'act_index' in view:
            self.act_names=view.get('act_names') or []
            self.act=self.shown_act=view['act_index']
            self.archives={int(k):v for k,v in view['archives'].items()}
            self.act_bar()
        changed='past' in view and self.past!=view['past']
        if 'past' in view:self.past=view['past']
        if 'past' not in view and view and args[0] in ('resume','launch') and 'step' in view and not self.history:self.sync_side(self.gen,True)
        if 'past' not in view and self.history and 'step' in view:
            self.history_dirty=True
            if not self.reading:self.reading=True;self.refresh_history()
        pending_advice='抓牌推荐计算中' in raw
        raw=raw.replace('抓牌推荐计算中','')
        rows,info,chart,stats,ai=render(raw,view.get('search'),view.get('health'),view.get('battle'))
        result=view.get('result')
        self.finished=bool(result)
        self.main_screen.query_one('#cmd').placeholder=COMMAND_HINT
        if result:
            self.allow_route=False
            rows=self.settlement(result)
            stats=f"{result['hero']} A{result['level']}"
            if result.get('hp') is not None:
                stats+=f" · 结算 · {result['hp']}/{result['max_hp']} HP · 金{result['gold']} · 结束"
        if stats:
            if view.get('chain'):stats=re.sub(r' A10(?= · |$)',' '+view['chain'],stats,count=1)
            self.stats=stats;self.step=ai.partition('#')[2]
            self.win=ai.partition('胜率 ')[2].split(' ·')[0] or '—'
        elif '未执行' in raw and ('搜索中' in raw or 'CombatSolver' in raw):
            self.step=None;self.win='—'
        if stats:
            self.pots=next((v[3:] for v in info if v.startswith('药水 ')),'—')
        if 'can_restart' in view:
            sl=self.main_screen.query_one('#sl')
            sl.disabled=not view['can_restart']
            sl.tooltip=Text(ui('恢复最近的自动保存点') if view['can_restart'] else ui('没有可回退的自动保存点'))
        if 'solver' in view:
            if self.solver_values!=view['solver']:self.belt_key=None
            self.solver_values=view['solver']
            self.solver_stamp=view['stamp']
            self.slot_ids=view['slot_ids']
            self.held=view['held']
        if 'step' in view:self.step=str(view['step'])
        if stats or 'search' in view:
            enabled=view.get('search',getattr(self,'search_enabled',False) if result else '搜索开' in stats)
            self.search_enabled=enabled
            self.net_enabled=view.get('net',self.net_enabled)
            self.report_seconds=view.get('interval',self.report_seconds)
        if 'slots' in view:
            self.pots=view['slots']
            self.slot_actions=view.get('belt',[])
            belt=self.main_screen.query_one('#potions')
            if not self.belt_key or self.belt_key[0]!=self.pots:self.main_screen.query_one('#pot_title').update(ui(f'药水（{sum(bool(n) for n in self.pots)}/{len(self.pots)}）'))
            belt_key=(self.pots,self.slot_actions,[(view.get('details') or {}).get(n) for n in self.pots])
            if self.belt_key==belt_key:pass
            elif self.belt_key and self.pots==self.belt_key[0]:
                self.belt_key=belt_key
                for i,w in enumerate(belt.query(Slot)):
                    new=Slot(i,self.pots[i],[a for a in self.slot_actions if a['slot']==i],self.slot_mode(i),view.get('details'))
                    self.patch_choice(w,new);w.tooltip=new.tooltip
                    w.set_class(new.has_class('suggested'),'suggested')
            else:
                self.belt_key=belt_key
                await belt.remove_children()
                await belt.mount(*[Slot(i,n,[a for a in self.slot_actions if a['slot']==i],self.slot_mode(i),view.get('details')) for i,n in enumerate(self.pots)] or [note("无栏位")])
                self.call_after_refresh(belt.parent.align_items)
        info=[v for v in info if not v.startswith('药水 ')]
        if 'cards' in view:
            self.item_details=view.get('details',{})
            self.offer_views=view.get('offers',{})
            self.comparisons=view.get('comparisons',{})
            for widget in (self.main_screen.query_one('#relics'),self.main_screen.query_one('#grid')):
                widget.tooltip=None;widget.last_hit=None
            self.gear_views=view.get('gear_views')
            self.cards,self.gear=view['cards'],view['gear']
            self.fill_grid(self.cards.split('  ') if self.cards!='—' else [])
        elif info:self.compact_grid(info)
        if view.get('ticket') and self.win=='—':self.win='…'
        self.update_header()
        scene={'Rest':'休息处','Shop':'商店','Treasure':'宝箱','Map':'选择路线','CardSelect':'选择卡牌','CardReward':'选择一张牌','Bundle':'选择牌组','Combat':'战斗'}.get(view.get('kind'),'')
        self.combat_tooltip=combat_tip(view.get('power_groups',[]))
        if view.get('live'):
            self.live_search=True
            rows=self.live_rows(view['live'])
            if '冻结失败' in raw or '重新冻结' in raw:self.notify(ui(raw.splitlines()[0]),severity='warning')
        elif view.get('plan_state'):
            for row in rows:
                if row.has_class('solver_title'):
                    row.source.append('   '+ui(view['plan_state']),'#92d9c7')
                    timing=view.get('timing')
                    if timing and timing['freeze_ms'] is not None and self.freeze_wait_ms is not None:
                        timing['freeze_ms']=self.freeze_wait_ms
                    row.source.append(solver_times(timing))
                    row.update(row.source)
        if scene=='休息处' and view.get('camp'):
            rows=camp_rows(rows,view['camp'])
        if scene and not any(r.has_class('solver_title') for r in rows):rows.insert(0,note('◆  '+scene,'bold #efba74',links=False))
        if self.combat_tooltip and rows:rows[0].tooltip=self.combat_tooltip
        if self.draft or view.get('deck_pick') or self.main_screen.query_one('#deck_area').has_class('choosing'):
            rows=await self.deck_selection(view.get('deck_pick'),rows)
        self.deck_feedback(view.get('changes',[]),result or args[0] in ('launch','resume','sl','new'))
        if scene=='商店' and view.get('shop') and view['shop']['leave']!='0':
            rows=[rows[0],ShopBoard(view['shop'],rows)]
        if view.get('event'):
            event=view['event']
            at=next((i for i,w in enumerate(rows) if isinstance(w,Choice)),len(rows))
            heading=[Inspect(Text('◆  '+event['title'],'bold #efba74'))]
            if event['body']:
                body=note(event['body'],'#c5d0df',links=False)
                body.add_class('event_body')
                heading.append(body)
            rows[at:at]=heading

        if view.get('sphere'):
            board=view['sphere']
            active=bool(board['clicks'])
            title=f"◆  水晶球   剩余 {board['left']} 次" if active else '◆  水晶球  ·  预览'
            head=note(title,'bold #efba74')
            if not active and view.get('event'):head.tooltip=view['event']['body']
            cursor=next((w.cursor for w in self.main_screen.query('#left SphereBoard')),None)
            grid=SphereBoard(board,cursor)
            rows=[head,Horizontal(grid,classes='sphere_wrap')]
            if active:
                rows.extend([Static(' ',id='sphere_status'),note(ui('方向键移动    Enter 范围    空格单格    行列大小')+'  231 / 232','#92d9c7',links=False),
                    note('左键 范围   ·   右键 单格   ·   揭开整组领取','#8296ad',links=False)])
            else:rows.extend(w for w in render(raw)[0] if isinstance(w,Choice))
        event_tips=(view.get('event') or {}).get('tips',{})
        for index,row in enumerate(rows):
            if isinstance(row,Choice) and row.cmd in event_tips:
                rows[index]=row=Choice(row.cmd,row.label,row.has_class('hot'),links=False,formatted=event_tips[row.cmd])
            if isinstance(row,Choice) and row.cmd in view.get('forecasts',{}):
                row.forecast=Text(ui('预测结果'),'bold #92d9c7')
                for label in view['forecasts'][row.cmd]:
                    row.forecast.append('\n');row.forecast.append_text(color_items(Text(ui(label),'bold #ffcb88')))
                    desc=tips.get(label,('', ''))[1]
                    if desc:row.forecast.append_text(Text('  '+desc,'#ebedf4'))
                row.tooltip=row.forecast
            if isinstance(row,Choice) and event_tips.get(row.cmd,{}).get('more'):
                row.forecast=append_hover_tips(getattr(row,'forecast',None) or Text(),event_tips[row.cmd]['more'])
                row.tooltip=row.forecast
        if chart:
            self.allow_route=any(re.match(r'^[+*] \d+ ',l) for l in raw.splitlines())
            await self.set_map(chart,changed)
        elif view.get("chart"):
            await self.set_map(view["chart"],changed)
        if not view.get('deck_pick') and not any(isinstance(r,(Choice,Horizontal,ShopBoard,SphereBoard)) for r in rows):
            if view.get('kind')=='Combat' and view.get('search','搜索开' in stats):
                if key not in ('cancel','solve','wait','hint') and '能量' in raw and 'Traceback' not in raw:
                    self.stop_progress()
                    msg.update('')
                    self.call_after_refresh(self.go,'solve')
                    return
                rows.append(Choice('solve','重新求解'))
            else:
                rows.append(Choice('status','返回当前决策'))
        if not result and ('CombatSolver 未找到胜线' in raw or 'CombatSolver 未确认胜线' in raw):
            rows.append(Choice('abandon','放弃当前游戏',nav=True))
        if view.get('battle'):
            rows.insert(0,battle_summary(view['battle']))
        await self.show_rows(rows)
        # Include RPC, polling and mounting the confirmed plan in the observed wait.
        if self.freeze_started is not None and not view.get('live'):
            timing=view.get('timing')
            if timing and timing['freeze_ms'] is not None:
                self.freeze_wait_ms=round(1000*(time.monotonic()-self.freeze_started))
                timing['freeze_ms']=self.freeze_wait_ms
                for row in self.main_screen.query('#left .solver_title'):
                    row.source=row.source.split('\n')[0]+solver_times(timing)
                    row.update(row.source)
            self.freeze_started=None
        if view.get('live'):self.follow_solver(self.gen,view['live'])
        if view.get('ticket'):
            self.scoring=True
            self.pulse()
            self.scores(self.gen,view['ticket'])
        if 'cards' not in view and (stats or (not self.chart and key=='status')):
            self.sync_side(self.gen,not chart)
        if self.allow_route:self.main_screen.query_one('#cmd').placeholder=ROUTE_HINT
        msg.update('')
        self.stop_progress()
        if pending_advice:
            self.loading('正在计算抓牌推荐 · 可先领取奖励')
            self.advice(self.gen,view['advice_id'])

    def compact_grid(self,lines):
        tokens=' '.join(lines).split()
        if len(tokens)<2 or tokens[0]!='牌组' or not tokens[1].isdigit():return
        cards=[]
        for token in tokens[2:]:
            name,_,count=token.partition('×')
            cards.extend([name]*(int(count) if count.isdigit() else 1))
            if len(cards)>=int(tokens[1]):break
        if len(cards)==int(tokens[1]):
            self.cards='  '.join(cards)
            self.fill_grid(cards)
    draft=None
    def update_draft(self):
        d=self.draft
        selected=d['selected']
        count=len(selected)+len(d['picked'])
        panel=self.main_screen.query_one('#left')
        summary=panel.query_one('.draft-summary')
        text=Text(ui("已选 ")+f"{count}/{d['max']}   ",'bold #9de4cf')
        for i,name in enumerate(d['picked']+[d['names'][k] for k in selected]):
            if i:text.append('  ·  ','#8296ad')
            start=len(text)
            text.append_text(item_text(name,bold=True))
            if i>=len(d['picked']):
                text.stylize(Style(meta={'draft_index':i-len(d['picked'])},underline=True),start,len(text))
        summary.source=text
        visible=text.copy()
        visible.spans=[span._replace(style="underline") if isinstance(span.style,Style) and "draft_index" in span.style.meta else span for span in text.spans]
        summary.update(visible)
        confirm=panel.query_one('.draft-confirm')
        confirm.disabled=not selected or count<d['min']
        if not confirm.disabled and count==d['max']:
            self.nav_item=confirm
            confirm.focus()
        for w in self.main_screen.query('#left Choice, #targets DeckTarget'):
            w.set_class(w.cmd in selected,'draft-mark')
        self.gen+=1
        self.scoring=self.net_enabled and count<d['max']
        for w in self.main_screen.query('#left Choice, #targets DeckTarget'):
            if w.cmd not in d['verbs'] and w.cmd!='ok':continue
            available=w.cmd not in d['limits'] or selected.count(w.cmd)<d['limits'][w.cmd]
            if w.cmd=='ok':available=not w.disabled
            prob='—' if self.scoring and available else ''
            if isinstance(w,DeckTarget):w.set_score(prob,False)
            else:
                label=re.sub(r' (?:—|[\d.]+%)$','',w.label).rstrip()
                self.patch_choice(w,Choice(w.cmd,label+(' '+prob if prob else '')))
        if self.net_enabled:
            self.win='…' if self.scoring else '—'
            self.update_header()
        if self.scoring:self.rescore_draft(self.gen,d,tuple(selected))

    @work(group='scores',exclusive=True)
    async def rescore_draft(self,gen,d,selected):
        def current():
            return self.gen==gen and self.draft is d and tuple(d['selected'])==selected
        try:
            data=json.loads(await asyncio.to_thread(self.request,['draft-score',d['stamp'],*selected]))
            while current() and data.get('id'):
                await asyncio.sleep(.04)
                if not current():return
                result=json.loads(await asyncio.to_thread(self.request,['draft-poll',d['stamp'],data['id']]))
                if result is not None:data=result
            if not current() or data.get('expired'):return
            if 'error' in data:raise ValueError(data['error'])
            self.apply_scores(data)
        except Exception as exc:
            if current():self.notify(ui('推荐暂不可用')+' '+str(exc)[:160],severity='warning')
        finally:
            if current():
                self.scoring=False
                if self.win=='…':self.win='—';self.update_header()
                for w in self.main_screen.query('#left Choice, #targets DeckTarget'):
                    if w.source.plain.endswith(score_field('—')):w.update(w.source)

    def draft_action(self,key):
        d=self.draft
        selected=d['selected']
        if key in d['names']:
            if len(selected)+len(d['picked'])>=d['max'] or selected.count(key)>=d['limits'][key]:
                if key not in selected:return
                selected.remove(key)
            else:selected.append(key)
        self.update_draft()

    async def deck_selection(self,pick,rows):
        self.draft=None
        area=self.main_screen.query_one('#deck_area')
        grid=area.query_one(DeckChoices)
        title=area.query_one('#deck_title')
        await grid.remove_children()
        area.set_class(bool(pick and any(0<=o['index']<len(self.cards.split('  ')) for o in pick['options'])),'choosing')
        cards=self.cards.split('  ') if self.cards!='—' else []
        title.update(ui(f'牌组（{len(cards)}）'))
        if not pick:return rows
        action={'DeckUpgrade':'升级','DeckRemoval':'删除','DeckTransform':'变化','DeckEnchant':'附魔'}.get(pick['kind'],'')
        prompt=(pick.get('prompt') or '').upper()
        for token,verb in [('DUPLICAT','复制'),('COPY','复制'),('FUS','融合'),('MERGE','融合'),('COMBINE','融合'),('AMALGAM','融合'),('REMOVE','删除'),('TRANSFORM','变化'),('ENCHANT','附魔'),('UPGRADE','升级')]:
            if token in prompt:
                action=verb
                break
        count=str(pick['max']) if pick['min']==pick['max'] else f"{pick['min']}–{pick['max']}"
        result=[]
        if area.has_class('choosing'):
            hint=note('在下方牌组中选牌  ↓')
            hint.add_class('placeholder')
            result.append(hint)
            quantity={'1':'一','2':'两','3':'三'}.get(count,count)
            prompt=ui('选择')+' '+count if LANG=='eng' else ui('选择')+ui(quantity)+ui('张卡牌')
            if action:prompt+=('  ·  ' if LANG=='eng' else ui('进行'))+ui(action)
            title.update(ui(f'牌组（{len(cards)}）')+'  ·  '+prompt)
        elif pick['options']:result.append(note('◆  '+ui('选择卡牌'),'bold #efba74'))
        elif action:result.append(note('确认'+action,'bold #efba74'))
        if pick['max']>1 and pick['options']:
            self.draft=dict(pick,selected=[],names={},limits={},stamp=self.solver_stamp)
            for opt in pick['options']:
                self.draft['names'][opt['cmd']]=cards[opt['index']] if 0<=opt['index']<len(cards) else opt['name']
                self.draft['limits'][opt['cmd']]=opt['count']
            result.append(DraftSummary(Text(ui('已选 ')+str(len(pick['picked']))+'/'+str(pick['max'])+'   '+'  ·  '.join(pick['picked']),'bold #9de4cf'),classes='draft-summary'))
            button=Choice('ok',ui('确认'+(action or '选择'))+'  [Enter]')
            button.add_class('draft-confirm')
            button.disabled=True
            result.append(button)
        elif pick['picked']:result.append(note('已选  '+'  '.join(pick['picked']),'#a9dfcf'))
        ratings={}
        for row in rows:
            if not isinstance(row,Choice):continue
            verb=pick['verbs'].get(row.cmd)
            tail=row.label.split()[-1]
            prob=tail if tail.endswith(('%','—')) else ''
            if verb=='SelectCard':
                ratings[row.cmd]=(prob,row.has_class('hot'))
                continue
            if self.draft and verb=='ConfirmSelection':continue
            label={'ConfirmSelection':'确认选择','Skip':'跳过','Cancel':'取消'}.get(verb)
            result.append(Choice(row.cmd,label+(' '+prob if prob else ''),row.has_class('hot')) if label else row)
        if pick['options']:
            by_name={}
            for opt in pick['options']:
                name=cards[opt['index']] if 0<=opt['index']<len(cards) else opt['name']
                if opt['index']<0:
                    prob,star=ratings.get(opt['cmd'],('',False))
                    result.append(Choice(opt['cmd'],name+(' '+prob if prob else ''),star))
                    continue
                by_name.setdefault(name,[]).append(opt)
            tiles=[]
            deck=area.query_one('#grid')
            for name in deck.cells:
                opts=by_name.pop(name,[])
                cmd=opts[0]['cmd'] if len(opts)==1 else ''
                if len(opts)>1:by_name[name]=opts
                tiles.append(DeckTarget(cmd,name,deck.counts[name],self.item_details,*ratings.get(cmd,('',False))))
            for name,opts in by_name.items():
                for opt in opts:
                    cmd=opt['cmd']
                    prob,star=ratings.get(cmd,('',False))
                    result.append(Choice(cmd,name+' '+prob,star))
            if tiles and area.has_class('choosing'):
                await grid.mount(*tiles)
                area.align_items()
                self.call_after_refresh(title.scroll_visible,animate=False)
        if not result:result.append(note(''))
        return result

    def deck_feedback(self,changes,reset=False):
        area=self.main_screen.query_one('#deck_area')
        choosing=area.has_class('choosing')
        if reset or choosing:
            if self.change_timer:
                self.change_timer.stop()
                self.change_timer=None
            if reset:self.change_queue.clear()
            self.paint_change(None)
            if reset:return
        for (op,source),group in groupby(changes,key=lambda event:event[:2]):
            self.change_queue.append((op,source,list(group)))
        if choosing or not self.change_queue:return
        self.paint_change(self.change_queue[0])
        if not self.change_timer:self.change_timer=self.set_timer(3,self.advance_change)

    def advance_change(self):
        self.change_timer=None
        if self.change_queue:self.change_queue.popleft()
        self.paint_change(self.change_queue[0] if self.change_queue else None)
        if self.change_queue:self.change_timer=self.set_timer(3,self.advance_change)

    def paint_change(self,batch):
        area=self.main_screen.query_one('#deck_area')
        grid=area.query_one('#grid')
        header=Text(ui(f'牌组（{len(getattr(self,"last_cards",[]))}）'),no_wrap=True,overflow='ellipsis')
        highlights={}
        if batch:
            op,source,events=batch
            label,color=HISTORY_LABELS[op]
            header.append('  ·  ','#8494a9')
            if source:
                header.append_text(item_text(source))
                header.append(' → ','#8494a9')
            header.append(ui(label)+'  ',color)
            for i,(_,_,name,old) in enumerate(events):
                if i:header.append('  ')
                if old:
                    header.append_text(item_text(old))
                    header.append(' → ')
                header.append_text(item_text(name))
                if op in CHANGE_BG and name in grid.counts:highlights[name]=CHANGE_BG[op]
        if highlights!=grid.highlights:
            grid.highlights=highlights
            grid.layout_cards(grid.content_size.width)
        if not area.has_class('choosing'):area.query_one('#deck_title').update(header)

    def fill_grid(self,cards):
        grid=self.main_screen.query_one('#grid')
        if getattr(self,'last_cards',None)==cards:return
        self.last_cards=cards
        grid.set_cards(cards)
        self.call_after_refresh(grid.parent.align_items)
        self.call_after_refresh(self.zone_hint)
        self.main_screen.query_one('#deck_title').update(ui(f'牌组（{len(cards)}）'))
    def update_header(self):
            top=Text()
            parts=self.stats.split(' · ')
            if len(parts)==5:
                hero,floor,hp,gold,search=parts
                top.append(profiles.HEROES.get(hero.split()[0],hero.split()[0])+hero[len(hero.split()[0]):]+'   ','bold #9bc9ff')
                top.append('♥ '+hp+'   ','bold #ff8985')
                top.append(gold.replace('金',ui('金币')+' ')+'   ','bold #ffcf72')

            else:top.append(self.stats+'   ')
            if self.net_enabled and not self.finished and len(parts)==5:
                score=score_field(SPIN[self.tick] if self.win=='…' else self.win)
                top.append(ui('胜率')+score,'bold #9de4cf')
            gear_key=(self.gear,getattr(self,'gear_views',None))
            if getattr(self,'last_gear',None)!=gear_key:
                self.last_gear=gear_key
                names=self.gear.split('  ') if self.gear and self.gear!='—' else []
                relics=self.main_screen.query_one('#relics')
                relics.set_cards(names,gear_key[1])
                self.main_screen.query_one('#gear_title').update(ui(f'遗物（{len(names)}）'))
                self.call_after_refresh(relics.parent.align_items)
                self.call_after_refresh(self.zone_hint)
            w=self.main_screen.query_one('#stats')
            if w.source!=top:
                w.source=top;w.update(top);w.tooltip=None;w.last_hit=None
    @work
    async def refresh_history(self):
        try:
            while self.history_dirty:
                self.history_dirty=False
                epoch=self.gen
                past,base=await asyncio.to_thread(self.history)
                if self.history_dirty or epoch!=self.gen:continue
                changed=past!=self.past
                self.past=past
                if base and (changed or not self.chart):
                    lines=self.chart if self.allow_route and self.chart else base
                    await self.set_map(lines,True)
        except Exception as exc:self.main_screen.query_one('#msg').update(ui('历史暂不可用 ')+ui(str(exc)))
        finally:self.reading=False
    async def set_map(self,chart,force=False):
        if chart==self.chart and not force:return
        self.chart=chart
        side=self.main_screen.query_one('#side')
        old=next(iter(side.query(MapView)),None)
        restore=old is not None and self.focused is old
        fresh=route_map(chart,self.past)
        if old is not None:
            old.dominions=fresh.dominions
            old.base_text=fresh.base_text
            old.past,old.targets=fresh.past,fresh.targets
            old.tooltip=None;old.last=None
            old.update(fresh.base_text)
        else:
            with self.batch_update():
                await side.remove_children()
                await side.mount(fresh)
        if self.allow_route and self.route_probs:
            widget=side.query_one(MapView)
            widget.select(getattr(old,'cmd',next(iter(self.route_probs))))
            if restore:widget.focus(scroll_visible=False)
        if self.zone=='map':
            self.read_at(fresh if old is None else old,0)
            return
        where=next((i for i,l in enumerate(fresh.base_text.plain.splitlines()) if '@' in l and '当前' not in l),len(chart))
        if self.allow_route and fresh.targets:where=fresh.targets[0][0]
        def center_route():
            reveal_map_row(side,where)
        self.call_after_refresh(center_route)
        self.call_after_refresh(self.zone_hint)
    @work(group='sidebar',exclusive=True)
    async def sync_side(self,gen,need_map):
        try:
            inv=(await asyncio.to_thread(self.request,['deck'])).partition('\n@view ')[0].strip()
            if gen!=self.gen:return
            parts=re.split(r'(?<! ) (?! )',inv,maxsplit=1)
            if len(parts)==2 and '\n' not in inv and '搜索待确认' not in inv:
                self.gear_views=None
                self.cards,self.gear=parts
                self.fill_grid(self.cards.split("  ") if self.cards!="—" else [])
                self.update_header()
            elif not self.cards:
                compact=await asyncio.to_thread(self.request,['d'])
                if gen!=self.gen:return
                self.compact_grid(compact.splitlines())
            if need_map and not self.history:
                raw=await asyncio.to_thread(self.request,['map'])
                if gen!=self.gen:return
                chart=render(raw)[2]
                if chart:await self.set_map(chart)
        except Exception as exc:
            self.main_screen.query_one('#msg').update(ui('地图刷新失败 ')+ui(str(exc)))
    async def show_rows(self,rows):
        side=self.main_screen.query_one('#map_panel')
        controls=[]
        if self.allow_route:
            for w in rows:
                if isinstance(w,Choice) and w.cmd.isdecimal():
                    controls.append(w)
        self.route_probs={w.cmd:ui(w.label.rsplit(' ',2)[-2])+' '+score_field(w.label.split()[-1]) for w in controls}
        if bool(controls)!=side.has_class('routing'):
            side.set_class(bool(controls),'routing')
            self.fit_map(self.size.width)
        title=ui('选择路线') if controls else ''
        if (side.border_title or '')!=title:side.border_title=title
        if controls:
            placeholder=note('选择下一站  →')
            placeholder.add_class('placeholder')
            rows=[w for w in rows if w.has_class("battle_summary")]+[placeholder]
            if self.return_room:rows.append(Choice('back',ui('返回')))
        panel=self.main_screen.query_one('#left')
        old=list(panel.children)
        if self.patch_solver(rows):
            if not isinstance(self.focused,CommandInput):self.navigate(restore=True)
            return
        if (len(old)==len(rows)==2 and isinstance(old[1],ShopBoard)
                and isinstance(rows[1],ShopBoard) and old[1].layout_key==rows[1].layout_key):
            old[1].sync(rows[1])
            self.navigate(restore=True)
            return
        def reusable(a,b):
            return type(a) is type(b) and a.classes-{'hot'}==b.classes-{'hot'} and isinstance(a,Inspect)
        if len(old)==len(rows) and all(reusable(a,b) for a,b in zip(old,rows)):
            for a,b in zip(old,rows):
                if isinstance(a,Choice):
                    a.disabled=b.disabled
                    self.patch_choice(a,b)
                elif a.source!=b.source:
                    a.source=b.source;a.tooltip=None;a.last_hit=None;a.update(b.source)
        else:
            with self.batch_update():
                await panel.remove_children()
                await panel.mount(*rows)
        panel.scroll_home(animate=False)
        if self.screen is self.main_screen:
            if self.zone and self.reading_widget.is_mounted and self.reading_widget in self.zones().get(self.zone,[]):
                self.queue_tip()
                return
            if self.zone:self.clear_zone()
            if controls:
                widget=side.query_one(MapView)
                widget.select(controls[0].cmd)
                self.nav_item=widget
                self.zone_hint()
                if not self.main_screen.query_one('#cmd').value:widget.focus(scroll_visible=False)
                self.call_after_refresh(widget.center_target)
            elif not self.main_screen.query_one('#cmd').value:
                self.navigate()
                for board in panel.query(SphereBoard):board.status()
