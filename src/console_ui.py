"""Display-only formatting for the interactive console."""
import os, re, shutil, sys, unicodedata

def enable_color():
    if not sys.stdout.isatty() or 'NO_COLOR' in os.environ:
        return False
    if os.name!='nt':
        return True
    import ctypes as ct
    api=ct.windll.kernel32
    h=api.GetStdHandle(-11)
    mode=ct.c_ulong()
    return bool(api.GetConsoleMode(h,ct.byref(mode)) and api.SetConsoleMode(h,mode.value|4))

COLOR=enable_color()
def tint(s,code):
    return f'\033[{code}m{s}\033[0m' if COLOR else s

def width(s):
    return sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in s)

def pad(s,n):
    return s+' '*max(0,n-width(s))

def render(text):
    size=min(72,shutil.get_terminal_size().columns-2)
    out=[]
    def section(title):
        out.append('\n'+tint('  '+title+'  '+'─'*max(0,size-width(title)-4),'96'))
    def row(key,label,prob='',best=False):
        marker=' > ' if best else '   '
        line=marker+pad('['+key+']' if key else '',10)+pad(label,max(14,min(28,size-24)))+prob.rjust(8)
        out.append(tint(line.rstrip(),'1;92' if best else '97'))
    lines=text.rstrip().splitlines()
    i=0
    while i<len(lines):
        raw=lines[i]; i+=1
        s=raw.strip()
        m=re.fullmatch(r'(\w+) A(\d+) · (\d+)幕(\d+)层 · (\d+/\d+) HP · 金(\d+) · 搜索(.)',s)
        if m:
            hero,a,act,f,hp,gold,auto=m.groups()
            hero={'DEFECT':'机器人','SILENT':'猎人','IRONCLAD':'战士'}.get(hero,hero)
            section(f'{hero} A{a}  /  第{act}幕  第{f}层')
            out.append('  '+tint('生命 '+hp,'92')+'    '+tint('金币 '+gold,'93')+'    求解器 '+auto)
            continue
        m=re.match(r'牌组\s+(\d+)\s+(.+)',s)
        if m:
            cards=m[2].split()
            def count():
                return sum(int(c.rsplit('×',1)[1]) if re.search(r'×[0-9]+$',c) else 1 for c in cards)
            while count()<int(m[1]) and i<len(lines) and lines[i] and ' ' not in lines[i].replace('  ',''):
                cards.extend(lines[i].split());i+=1
            section('牌组 · '+m[1]+' 张')
            cell=max(13,max(map(width,cards))+2)
            cols=max(1,min(5,(size-2)//cell))
            for j in range(0,len(cards),cols):
                out.append('  '+''.join(tint(pad(c,cell),'96' if '+' in c else '37') for c in cards[j:j+cols]))
            continue
        if s.startswith('SpireNet 胜率'):
            out.append('  '+tint(s.replace('胜率','预估胜率'),'95'))
        elif s.startswith('药水 '):
            out.append('  '+tint(s,'93'))
        elif s.startswith('按顺序领取'):
            section('战利品 · 按方括号内指令领取')
        elif m:=re.match(r'(R\d+) 抓牌建议\s+(.+)',s):
            key=m[1]
            out.append(tint('  '+key+'  选牌 · 任选一张                 AI 推荐','96'))
            choices=re.findall(r'(?:(\d+)\.)?(.+?)\s+([\d.]+%)\s*',m[2])
            for j,(n,name,prob) in sorted(enumerate(choices),key=lambda x:int(x[1][0] or 999)):
                row(key+'.'+n if n else '',name if n else '跳过此组',prob,j==0)
            if not choices:out.append(raw)
        elif m:=re.match(r'(★?)\s*(R\d+|A\d+|leave)\s+(.+?)\s+([\d.]+%|不可领|—)$',s):
            star,key,name,prob=m.groups()
            if name.startswith('选牌 '):
                row(key,'打开选牌',prob,bool(star))
                for n,title in re.findall(r'(\d+)\.(.+?)(?=  \d+\.|$)',name):
                    row(key+'.'+n,title)
            else:
                row(key,name,prob if prob=='不可领' else ('优先' if star else ''),bool(star))
        elif m:=re.match(r'(★?)\s*(\d+) (.+?) ([\d.]+%|—)$',s):
            row(m[2],m[3].replace('SelectCard ','').replace('ConfirmSelection','确认选择').replace('Cancel','取消').replace('Remove $','删牌 $'),m[4],bool(m[1]))
        elif '· 已执行 · 胜利' in s or s.startswith('自动领取'):
            out.append(tint('  '+s,'1;92'))
        else:out.append(raw)
    if any(x.startswith('按顺序领取') for x in lines):
        out.append(tint('  可按顺序组合领取，leave 会放弃全部剩余奖励。','90'))
    return '\n'.join(out)
