import json,re
from pathlib import Path
from rich.text import Text
from rich.style import Style
from rich.cells import cell_len
from textual.widgets import Static

from language import WAX_PREFIX,MELTED,wax_name,tables,ui,LANG
from portable import RESOURCES as base
def read(p):return json.loads(p.read_text('utf8'))
catalog,vocab=[read(base/'host/export115'/f'{n}.json')['categories'] for n in ('catalog','vocab')]
types=dict(Attack='攻击',Skill='技能',Power='能力',Curse='诅咒',Status='状态',Ancient='先古',Rare='稀有',Uncommon='罕见',Common='普通',Basic='基础',Starter='初始',Shop='商店',Event='事件',Exhaust='消耗',Retain='保留',Innate='固有',Ethereal='虚无',Unplayable='不能打出',Sly='狡诈')
STAR_STYLE='bold #79bdff'
tips={}
native_tips={}
native_body={}
rarities={}
item_kinds={}
types.update(Token='衍生',Quest='任务',**{'None':'特殊'})
RARITY_COLORS={
    'Basic':'#aab6c7','Starter':'#aab6c7','Common':'#e8edf4','Uncommon':'#79bdff',
    'Rare':'#ffcf66','Ancient':'#ff97b3','Event':'#d7a5ff','Shop':'#65dfd2',
    'Curse':'#c08adf','Status':'#f89686','Token':'#9fcaca','Quest':'#efac7b',
}

types.update(Eternal='无法移除')
keywords={'Ethereal':'回合结束时若仍在手中，消耗这张牌。','Unplayable':'这张牌无法打出。','Eternal':'无法从牌组中移除。','Innate':'战斗开始时在起始手牌中。','Retain':'回合结束时保留在手中。','Exhaust':'打出后消耗。'}
curses=set()
from face_text import clean_face as engine_text
from game_cache import descriptions as local_descriptions
DIR=local_descriptions(LANG)
fallback=json.loads((DIR/'items.jsonl').read_text('utf-8-sig'))
orb_tips=fallback.pop('orb_tips',{})
descriptions={group:{row['id']:row for row in rows} for group,rows in fallback.items()}
for cat,label in [('card','卡牌'),('potion','药水'),('relic','遗物')]:
    loc=tables[cat+'s']
    for i,k in enumerate(vocab[cat]['entries']):
        title=loc.get(k+'.title') or loc.get(k+'.name')
        data=catalog[cat].get(str(i))
        if not title or not data:continue
        for d in data if isinstance(data,list) else [data]:
            name=title+('+' if d.get('level') else '')
            rarities[name]=d.get('rarity')
            item_kinds[name]=cat
            tags=[label]
            if cat=='card':
                cost='X' if d.get('costs_x') else d.get('energy_cost',-1)
                if cost!='X' and cost<0:cost='—'
                prices=[f'{cost} 费'] if cost!='—' else []
                stars='X' if d.get('star_x') else d.get('star_cost',-1)
                if stars=='X' or stars>=0:prices.append(f'{stars}★')
                tags=['  '.join(prices),d.get('type','')]
            # Only classification belongs here. The engine owns keyword lines and explanations.
            tags.append(d.get('rarity',''))
            row=descriptions[cat+'s'].get(k,{})
            info=row.get('upgraded' if d.get('level') else 'info') if cat=='card' else row
            view=info if cat=='card' else row.get('view')
            if info:native_body.setdefault(name,info.get('text') or '')
            if view:native_tips.setdefault(name,view.get('more',[]))
            desc=engine_text((info or {}).get('text') or '')
            if cat=='card':
                if d.get('type')=='Curse':curses.add(name)
                if not desc:desc='\n'.join(ui(keywords[t]) for t in d.get('keywords',[]) if t in keywords) or ui('本地卡表未提供额外描述。')
            if desc:tips.setdefault(name,(' · '.join(dict.fromkeys(ui(types.get(t,t)) for t in tags if t)),desc))
for key,title in tables['cards'].items():
    if key.endswith('.title') and title:
        tips.setdefault(title,(ui('卡牌'),ui('本地卡表未提供额外描述。')))
loc=tables['cards']
from textual.screen import ModalScreen
from textual.containers import Horizontal,VerticalScroll


cards={}
for row in fallback['cards']:
    title=loc.get(row['id']+'.title')
    if title:cards[title]=row

levels=[json.loads(line) for line in (DIR/'upgrades.jsonl').read_text('utf-8-sig').splitlines()]
levels_by_title={r['title']:i for i,r in enumerate(levels)}
for row in levels:
    name=row['title']
    base_name=loc.get(row['id']+'.title',name)
    rarities[name]=rarities.get(base_name,'Event')
    item_kinds[name]='card'
    tips[name]=(tips.get(base_name,(ui('卡牌'),))[0],engine_text(row['info']['text']))

def faces(name,details,comparisons=None):
    key=name.partition('〔')[0].partition('【')[0]
    if comparisons and name in comparisons:
        return [(label,title,tips.get(title,tips.get(key,(ui('卡牌'),)))[0],desc)
                for label,title,desc in comparisons[name]]
    if key in levels_by_title:
        i=levels_by_title[key]
        return [(label,row['title'],tips[row['title']][0],engine_text(row['info']['text']))
                for label,row in zip(('当前','再升级一次'),levels[i:i+2]) if row['id']==levels[i]['id']]
    title=key.removesuffix('+')
    row=cards.get(title)
    if not row:return []
    result=[]
    for side,field in enumerate(('info','upgraded')):
        info=row.get(field)
        if not info:continue
        face=title+'+'*side
        tags,default=tips.get(face,(ui('卡牌'),''))
        desc=engine_text(info['text']) or default
        if key==face:desc=details.get(name,desc)
        label=('升级前','升级后')[side] if row.get('upgraded') else '不可升级'
        if '【' in name:
            enchant=details.get(name,'').partition('【')[2]
            if enchant and '【' not in desc:desc+='\n【'+enchant
        result.append((label,face,tags,desc))
    return result

class Compare(ModalScreen):
    BINDINGS=[('left','close','关闭'),('enter','close','关闭')]
    DEFAULT_CSS="""
    Compare {layout:vertical;align:center middle;background:#000000 65%}
    Compare Horizontal {width:94%;max-width:88;height:auto;max-height:90%}
    Compare VerticalScroll {width:1fr;height:auto;max-height:100%;background:#202630;border:round #cfac79;padding:1 2}
    Compare .upgrade {border:round #86d6b3;background:#192b2a}
    Compare #close_compare {height:1;border:none;background:#294942;color:#9de4cf}
    Compare Static {height:auto;text-align:center}
    """
    def __init__(self,items,extras=None):
        self.extras=extras or {}
        super().__init__()
        self.items=items
    def compose(self):
        with Horizontal():
            for i,(label,name,tags,desc) in enumerate(self.items):
                with VerticalScroll(classes='upgrade' if i else ''):
                    t=Text(ui(label)+'\n','#9fabbc')
                    t.append_text(item_text(name,bold=True));t.append('\n')
                    t.append_text(item_tags(name,tags,'#9dc2d8'));t.append('\n\n')
                    append_hover_tips(t.append_text(marked_body(desc,native_body.get(name,''),'#eef2f5')),self.extras.get(name,native_tips.get(name,[])))
                    yield Static(t)
        from textual.widgets import Button
        yield Button(ui('← 返回'),id='close_compare')
    def on_button_pressed(self):self.dismiss()
    def action_close(self):self.dismiss()
    def on_click(self,event):
        event.stop()
        self.dismiss()

def compare(widget,event,name):
    event.stop()
    if not name:return
    scoped=getattr(widget,'offer_view',None)
    items=faces(name,**scoped) if scoped else faces(name,getattr(widget.app,'item_details',{}),getattr(widget.app,'comparisons',{}))
    details=scoped['details'] if scoped else getattr(widget.app,'item_details',{})
    if items:widget.app.push_screen(Compare(items,details.get('_compare_hover',{}).get(name)))

wax_aliases={wax_name(n):n for n,k in item_kinds.items() if k=='relic'}
for alias,base_name in wax_aliases.items():
    rarities[alias]=rarities[base_name]
    item_kinds[alias]='relic'
    tips[alias]=tips.get(base_name,(ui('遗物'),''))
# Consume longer game names as a unit before linking items in free text.
# Explicit item spans take priority. Do not reserve event *option* labels:
# these can be valid actions such as combining two Strikes.
_titles={v for group in ('monsters','encounters','events','ancients','acts','powers','cards','potions','relics')
         for k,v in tables[group].items() if v and k.endswith(('.title','.name'))
         and (group!='events' or k.count('.')==1)}
pattern=re.compile('(?:'+'|'.join(map(re.escape,sorted(_titles.union(tips),key=len,reverse=True)))+r')(?:〔[0-9/]+〕|【[^】]+】)*')
class ItemMark(Style):
    # Kept on Rich spans only. Textual manages its own serialized style metadata.
    def __init__(self,name):
        super().__init__()
        self.item=name
    def __bool__(self):return True

def item_tags(name,tags,default='#8ed8c6'):
    key=re.split('[〔【]',name,1)[0]
    rarity=rarities.get(key) or rarities.get(re.sub(r'\+\d*$','',key))
    label=ui(types.get(rarity))
    parts=tags.split(' · ') if tags else []
    if label and label not in parts:parts.append(label)
    text=Text()
    for part in parts:
        if text:text.append(' · ',default)
        text.append(part,RARITY_COLORS.get(rarity,'#e2e6eb') if part==label else default)
    text.highlight_regex(r'(?:[0-9]+|X)★',STAR_STYLE)
    return text

def item_text(name,default='#e2e6eb',bold=False):
    key=re.split('[〔【]',name,1)[0]
    rarity=rarities.get(key) or rarities.get(re.sub(r'\+\d*$','',key))
    color=RARITY_COLORS.get(rarity,default)
    text=Text(name,('bold ' if bold else '')+color)
    plus=key.rfind('+')
    if plus>=0:text.stylize('bold #89efaa',plus,len(key))
    if len(name)>len(key):text.stylize('#a8c9de',len(key))
    if key in wax_aliases:
        if name.endswith('【'+MELTED+'】'):text.stylize('#788494 strike')
        else:text.stylize('bold #edb79b',0,len(WAX_PREFIX))
    if rarity:text.stylize(ItemMark(name))
    return text

# Chinese item links usually have no word boundary. Short names can also
# mean a power or an ordinary verb, so require a card/item cue for those.
_prose=tables
_powers={v for k,v in _prose['powers'].items() if k.endswith('.title')}
_links={n for g in ('events','relics','potions','cards') for s in _prose[g].values()
        for n in re.findall(r'\[(?:gold|red|green)\]([^\[\]]+)\[/',s)
        if n in rarities and (len(n)>=3 or rarities[n] in ('Status','Curse','Basic'))}
_links.update(('小刀','灵魂','喜悦','瓦皮'))
_links.difference_update(_powers)
del _prose
_cue=re.compile(r'(?:张|件|瓶|一对|一组|变为|变成|替换为|复制|移除|打出|加入|抽到|升级|生成|附魔|获得遗物|获得药水|变形为|变化为|转化为|变换为|失去遗物|失去药水|购买|拾取|丢弃)(?:随机|额外|升级后的)?$')
def item_spans(text):
    for span in text.spans:
        if isinstance(span.style,ItemMark):
            yield span.start,span.end,span.style.item

def color_items(text):
    marked=list(item_spans(text))
    s=text.plain
    out=Text()
    cursor=0
    for match in pattern.finditer(s):
        start,end=match.span()
        if any(a<end and b>start for a,b,_ in marked):continue
        name=match[0]
        key=re.split('[〔【]',name,1)[0]
        if key not in rarities:continue
        left=s[start-1:start] if start else ''
        right=s[end:end+1]
        before=left and left.isalnum()
        after=right and right.isalnum()
        if LANG=='eng' and (before or after):continue
        if before or after:
            if key in _powers and s[:start].endswith(('点','层')):continue
            follows_item=cursor>0 and s[cursor:start] in ('和','或','以及','与','及','、')
            pickup=item_kinds.get(key) in ('relic','potion') and s[:start].endswith(('获得','失去','得到','拿到','获得了','失去了','拥有'))
            # Event text arrives after substitution, without the original item tags.
            prefix,suffix=s[:start],s[end:]
            exchange=(prefix.endswith(('用','拿','将','把','以')) and suffix.startswith(('换','交换','兑换','变化为','变为','变成','替换为','转化为')))
            follows_item |= cursor>0 and s[cursor:start] in ('换','换成','换取','交换','交换为','兑换','兑换为','换来','替换为')
            transfer=prefix.endswith(('给他','交出','交给他','献出','献祭','送出','交付','换取','换成','换来','兑换为'))
            if item_kinds.get(key) in ('relic','potion'):
                transfer |= prefix.endswith(('接受这颗','展出的','然后把','喝下','喝下了','饮用','使用','闷了','消耗掉','换','换得','卖掉','那颗'))
            if rarities[key] in ('Curse','Status'):
                transfer |= prefix.endswith(('获得','移除','失去','塞入'))
            linked=key in _links or follows_item or pickup or exchange or transfer
            if not (linked or _cue.search(s[:start]) or s[end:].startswith(('将从你的牌组','将被移除','加入','放入','这张牌','这件遗物','这瓶药水','添加到'))):continue
        out.append_text(text[cursor:start])
        if before and not out.plain.endswith(' '):out.append(' ')
        label=item_text(name)
        part=text[start:end]
        part.stylize(label.style)
        if before or after:part.stylize("bold")
        for span in label.spans:part.stylize(span.style,span.start,span.end)
        out.append_text(part)
        if after:out.append(' ')
        cursor=end
    if not cursor:return text
    out.append_text(text[cursor:])
    return out

def tip(name,details=None,*,extra=None):
    key=name.partition('〔')[0].partition('【')[0]
    tags,desc=tips.get(key,(ui('卡牌'),''))
    desc=(details or {}).get(name,desc)
    t=item_text(name,bold=True)+Text('\n')
    t.append_text(item_tags(key,tags));t.append('\n')
    if key in wax_aliases and name.endswith('【'+MELTED+'】'):
        warning=tables['gameplay_ui']['RELIC_IS_MELTED'].split('{description}')[0]
        warning=re.sub(r'\[/?red\]','',warning).strip()
        t.append(warning+'\n','bold #ff998b')
        desc=desc.removeprefix(warning).lstrip()
    raw=(details or {}).get('_raw',{}).get(name,native_body.get(key,''))
    t.append_text(marked_body(desc,raw,'#ebedf4'))
    if extra is None:
        extra=(details or {}).get('_hover',{}).get(name,native_tips.get(key,[]))
    return append_hover_tips(t,extra)

def marked_body(desc,raw,style='',*,inline=False):
    out=_marked_body(desc,raw,style,inline=inline)
    out.highlight_regex('★+',STAR_STYLE)
    return out

def _marked_body(desc,raw,style,*,inline):
    # Reuse the game's formatting only when the rendered text aligns.
    out=Text(desc,style)
    if not raw or '[gold]' not in raw:return out
    marked=engine_text(raw.replace('[gold]','\ue000').replace('[/gold]','\ue001'))
    if inline:marked='  '.join(' '.join(part.split()) for part in marked.split('  '))
    plain=marked.replace('\ue000','').replace('\ue001','')
    if not plain or not desc.startswith(plain):return out
    offset=start=0
    for c in marked:
        if c=='\ue000':start=offset
        elif c=='\ue001':out.stylize('bold #ffcf80',start,offset)
        else:offset+=1
    return out

def append_hover_tips(t,extra):
    # HoverTips belong to the entire face. Never infer IDs from prose.
    for entry in extra:
        # Card references carry a short summary. Use a fresh orb's engine
        # description for out-of-combat previews, keyed by its model ID.
        entry=orb_tips.get(entry.get('id'),entry)
        title=engine_text(entry.get('title'))
        body=engine_text(entry.get('text'))
        if not title or not body or body in t.plain:continue
        if t.plain:t.append('\n\n')
        if entry.get('kind')=='card':
            t.append_text(item_text(title,bold=True))
            t.append('\n')
        else:
            t.append(title+'  ','bold #9de4cf')
        t.append_text(marked_body(body,entry['text'],'#e2e6eb'))
    return t

class Inspect(Static):
    def __init__(self,text,**kw):
        super().__init__(text,**kw)
        self.source=text if isinstance(text,Text) else Text(text)
        self.last_hit=None
    def on_click(self,event):
        if event.button!=3:return
        self.last_hit=None
        self.on_mouse_move(event)
        compare(self,event,getattr(self,'name_text',None) or self.last_hit)
    def on_mouse_move(self,event):
        offset=event.get_content_offset(self)
        if offset is None:return
        x,y=offset
        lines=self.source.wrap(self.app.console,max(1,self.content_size.width))
        if y>=len(lines):return
        s=lines[y].plain
        if self.styles.text_align=='center':x-=max(0,(self.content_size.width-cell_len(s))//2)
        # Rich clips spans when wrapping, preserving the full item on both lines.
        hit=next((name for a,b,name in item_spans(lines[y])
                  if cell_len(s[:a])<=x<cell_len(s[:b])),None)
        if not hit and self.has_class('pick') and not re.search(r'[。；，]',self.source.plain):
            names=[name for _,_,name in item_spans(self.source)]
            if len(names)==1 and not getattr(self,'forecast',None):hit=names[0]
        if hit!=self.last_hit:
            self.last_hit=hit
            detail=tip(hit,getattr(self.app,'item_details',{})) if hit else None
            forecast=getattr(self,'forecast',None)
            if forecast:
                self.tooltip=forecast+Text('\n\n')+detail if detail else forecast
            else:self.tooltip=detail


from collections import Counter

class DeckGrid(Static):
    def __init__(self,**kw):
        super().__init__(Text(ui('正在读取牌组…')),**kw)
        self.highlights={}
        self.counts=Counter()
        self.cells=[]
        self.cols=1
        self.pitch=18
    def set_cards(self,cards):
        counts=Counter(cards)
        if counts==self.counts:return
        self.counts=counts
        self.cells=list(counts)
        self.layout_cards(self.content_size.width)
    def on_resize(self,event):
        if self.cells:self.layout_cards(self.content_size.width)
    def layout_cards(self,width):
        self.tooltip=None
        width=max(1,width)
        digits=max(1,len(str(max(self.counts.values(),default=1))))
        size=getattr(self,'column_size',0) or max([12]+[cell_len(n) for n in self.cells])+digits+4
        self.cols=max(1,width//size)
        self.pitch=width//self.cols
        text=Text(no_wrap=True,overflow='crop')
        for i,name in enumerate(self.cells):
            if i and not i%self.cols:text.append('\n')
            relic=self.id=='relics'
            label=self.cell_label(i,name)
            label.truncate(max(1,self.pitch-(2 if relic else digits+4)),overflow='ellipsis',pad=True)
            if not relic:text.append(str(self.counts[name]).rjust(digits)+'x ','#eeb580' if self.counts[name]>1 else '#8796a9')
            if i==getattr(self,'read_index',None):label.stylize('bold #14272b on #d6fff3')
            text.append_text(label)
            if (i+1)%self.cols:text.append('  ')
        self.update(text)
    def on_click(self,event):
        if event.button==3:compare(self,event,self.card_at(event))
    def cell_label(self,index,name):
        label=item_text(name)
        if name in self.highlights:label.stylize('bold on '+self.highlights[name])
        return label
    def card_at(self,event):
        i=self.index_at(event)
        return self.cells[i] if i is not None else None
    def index_at(self,event):
        x,y=event.get_content_offset(self) or (-1,-1)
        col=x//self.pitch
        i=y*self.cols+col
        if x<0 or y<0 or col>=self.cols or i>=len(self.cells):
            return None
        return i
    def on_mouse_move(self,event):
        name=self.card_at(event)
        if not name:
            self.tooltip=None;return
        self.tooltip=tip(name,getattr(self.app,'item_details',{}))
