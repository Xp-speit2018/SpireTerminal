from panel_actions import PanelAction
"""Terminal title screen and full-layout timeline."""
import asyncio,re
from rich.text import Text
from rich.cells import cell_len
from textual.screen import ModalScreen
from textual.containers import VerticalScroll,Horizontal,HorizontalScroll
from textual.widgets import Static,OptionList,Button,Input
from textual.widgets.option_list import Option
import profiles as pr
from language import ui,LANG
from itemtips import color_items

ERAS=[('Prehistoria','史前','???',3),('Seeds','种子','0',4),('Blight','感染','1201',3),
      ('Flourish','兴盛','1800',4),('Invitation','门扉','2733',8),('Peace','终结','3000',1)]
SHORT=dict(zip(pr.HEROES,'战猎储灵机愚'))
SHORT.update(COLORLESS='白',RELIC='遗',POTION='药',EVENT='事')
SPECIAL=dict(ACT2_B='境2',ACT3_B='境3',CUSTOM_AND_SEEDS='种子',DAILY_RUN='每日',DARV='达弗',
             NEOW='涅奥',OROBAS='欧洛',UNDERDOCKS='暗港',DREAD='恐惧',BLITZ='极速')
def short(row):
    code=row['id'].removesuffix('_EPOCH')
    if LANG=='eng':
        if code in SPECIAL:return {'ACT2_B':'A2B','ACT3_B':'A3B','CUSTOM_AND_SEEDS':'Seed','DAILY_RUN':'Day'}.get(code,code[:4])
        return code[:2]+code[-1]
    if code in SPECIAL:return ui(SPECIAL[code])
    return ui(SHORT[code[:-1]])+code[-1]

class Timeline(Static,can_focus=True):
    def __init__(self,ids):
        super().__init__(id='timeline',markup=False)
        self.ids=ids
        self.cells={}
        self.columns=[]
        self.title=Text()
        self.years=Text()
        for era,name,year,count in ERAS:
            self.title.append((era[:count*5-1].ljust(count*5,'─') if LANG=='eng' else ui(name)+'─'*(count*5-4)),'bold #f1bd87')
            self.years.append(year.ljust(count*5),'#90a4bb')
            self.columns.extend(era+str(i) for i in range(count))
        for row in pr.EPOCHS:
            x=self.columns.index(row['era'])
            self.cells[x,row['pos']]=row
        self.cursor=(0,0)

    def on_mount(self):self.select(self.cursor)
    def detail(self,row):
        status='已解锁' if row['id'] in self.ids else '未解锁'
        owner=next((label+' · ' for name,label in pr.HEROES.items() if row['id'].startswith(name)),'')
        return color_items(Text(f"{owner}{row['title']}  ·  {ui(status)}\n{row['effect']}\n{ui('条件')}  {row['need']}"))
    def select(self,pos):
        if pos not in self.cells:return
        self.cursor=pos
        t=Text()
        for y in range(4,-1,-1):
            for x in range(len(self.columns)):
                row=self.cells.get((x,y))
                if row:
                    label=short(row)
                    unlocked=row['id'] in self.ids
                    style='bold #9bebce' if unlocked else '#8994a6'
                    if pos==(x,y):style='bold #121b22 on #ffd099'
                    t.append(('◆' if unlocked else '·')+label+' '*(4-cell_len(label)),style)
                else:t.append('     ')
            t.append('\n')
        t.append_text(self.title)
        t.append('\n')
        t.append_text(self.years)
        self.update(t)
        self.screen.query_one('#detail').update(self.detail(self.cells[pos]))
    def on_mouse_move(self,event):
        xy=event.get_content_offset(self)
        if xy is None:return
        pos=(xy.x//5,4-xy.y)
        if pos in self.cells:
            if self.cursor!=pos:self.select(pos)
        else:self.tooltip=None
    def on_key(self,event):
        if event.key=='enter':
            event.stop();event.prevent_default()
            self.screen.call_later(self.screen.action_back)
            return
        if event.key not in ('up','down','left','right'):return
        event.stop();event.prevent_default()
        x,y=self.cursor
        if event.key in ('up','down'):
            options=[p for p in self.cells if p[0]==x and (p[1]>y if event.key=='up' else p[1]<y)]
            if options:self.select(min(options,key=lambda p:abs(p[1]-y)))
        else:
            x+=1 if event.key=='right' else -1
            if 0<=x<len(self.columns):
                self.select(min((p for p in self.cells if p[0]==x),key=lambda p:abs(p[1]-y)))
                panel=self.parent
                if x*5<panel.scroll_x:panel.scroll_to(x=x*5,animate=False)
                elif x*5+5>panel.scroll_x+panel.content_size.width:panel.scroll_to(x=x*5+5-panel.content_size.width,animate=False)

class StartMenu(ModalScreen):
    BINDINGS=[('left','back','返回'),('ctrl+q','quit_game','退出')]
    DEFAULT_CSS="""
    StartMenu {align:center middle;background:#11171f}
    StartMenu #startbox {width:70;max-width:98%;height:auto;max-height:98%;background:#19212c;border:round #526476;padding:0 1}
    StartMenu #startbox.wide {width:123}
    StartMenu #headline {height:2;color:#f7c58d;text-style:bold;padding:0 1}
    StartMenu #summary {height:auto;min-height:2;color:#9de4cf;padding:0 1}
    StartMenu #choices, StartMenu #choices:focus {height:auto;max-height:10;padding:0;border:none;background:#19212c}
    StartMenu #choices > .option-list--option {padding:0 2}
    StartMenu #choices > .option-list--option-highlighted {background:#294942;color:#dbfff4;text-style:bold}
    StartMenu #choices > .option-list--option-hover {background:#354454}
    StartMenu #foot {width:1fr;height:auto;color:#9fb1c5;padding:0 1}
    StartMenu #track {height:8;scrollbar-size-horizontal:1}
    StartMenu #timeline {width:115;height:7}
    StartMenu #detail {height:auto;min-height:3;color:#e2edfd;background:#232e3c;padding:0 1}
    StartMenu #actions {height:auto;align:right top;margin-top:1}
    StartMenu #seed, StartMenu #slotname {height:3}
    """
    def __init__(self,n,*,abandon_run=False):
        super().__init__()
        self.n=n
        self.abandon_run=abandon_run
        self.busy=False
        self.page='home'
        self.mode='standard';self.mods=[]
        self.editing=None;self.positions={}
        self.hero=None
        self.preload_timer=None
        self.level=0
    def compose(self):
        with VerticalScroll(id='startbox'):
            yield Static(id='headline')
            yield Static(id='summary')
            yield OptionList(id='choices')
            yield Input(id='seed',placeholder=ui('可选种子 · 留空随机'),max_length=16)
            yield Input(id='slotname',max_length=16,placeholder=ui('存档名称'))
            yield HorizontalScroll(id='track')
            yield Static(id='detail')
            with Horizontal(id='actions'):
                yield Static(id='foot')
                yield PanelAction(ui('保存'),id='save_name',classes='primary')
                yield PanelAction('↑',id='prev')
                yield PanelAction('↓',id='next')
                yield PanelAction('← 返回',id='return_home')
    async def on_mount(self):
        self.choices=self.query_one(OptionList)
        self.seed=self.query_one('#seed')
        if self.abandon_run:
            self.state,self.stamp=await asyncio.to_thread(pr.inspect,self.n)
            if self.state and not self.state.get('ended'):
                await self.show_page('abandon')
                return
            self.abandon_run=False
        await self.show_page('home')
        import portable
        warning=await asyncio.to_thread(portable.compatibility)
        if warning:self.notify(warning,severity='warning',timeout=10)

    async def show_page(self,page):
        if self.choices.highlighted is not None:self.positions[self.page]=self.choices.highlighted
        self.page=page
        self.arrows(False)
        if page=='home':
            self.state,self.stamp=await asyncio.to_thread(pr.inspect,self.n)
            from spire_client import request_at
            self.run_worker(asyncio.to_thread(request_at,self.n,['preheat']),exit_on_error=False)
        elif page=='modes':
            from spire_client import request_at
            self.run_worker(asyncio.to_thread(request_at,self.n,['preheat-new']),exit_on_error=False)
        ids,levels=await asyncio.to_thread(pr.progress,self.n)
        self.levels=levels
        current=bool(self.state and not self.state.get('ended'))
        label=pr.LABELS[self.n]
        title='◆  SPIRE    /    '+label
        summary=await asyncio.to_thread(pr.describe,self.state)
        hint='↑↓ 选择  ·  Enter 确认'
        opts=[]
        def add(key,text,disabled=False):opts.append(Option(ui(text) if isinstance(text,str) else text,id=key,disabled=disabled))
        def later(key,text):add(key,Text(ui(text),style='italic #828b99'),True)
        if page=='home':
            add('resume','继续游戏',not current)
            add('new','开始新游戏')
            add('abandon','放弃当前游戏',not current)
            add('timeline',f'时间线                       {len(ids)} / {len(pr.EPOCHS)}')
            add('slots','存档位                       '+label)
            add('settings','设置')
            later('library','百科')
            add('quit','退出')
        elif page=='slots':
            title='◆  选择存档位'
            summary='当前存档  ·  '+label
            slots=list(pr.LABELS.items())
            descriptions=await asyncio.to_thread(lambda:[pr.describe(pr.inspect(n)[0]) for n,_ in slots])
            for (n,name),description in zip(slots,descriptions):
                add('slot'+n,('◆ ' if n==self.n else '  ')+name+'   '+description)
            add('create','＋ 新建存档位')
            add('native','↓ 从原版导入')
            if pr.DELETED:add('trash',f'回收站  ({len(pr.DELETED)})')
        elif page=='native':
            title='◆  从原版导入'
            self.sources=await asyncio.to_thread(lambda:list(pr.native_slots()))
            summary='选择存档以创建独立副本' if self.sources else '未找到原版存档'
            for i,(name,info,data) in enumerate(self.sources):
                add('copy_'+str(i),Text(name+'    '+info),data is None)
            add('cancel','返回')
        elif page=='trash':
            title='◆  回收站'
            summary='选择存档位进行恢复'
            for n,name in pr.DELETED.items():add('recover_'+n,Text(name))
        elif page in ('manage','delete'):
            name=pr.LABELS[self.target]
            title='◆  '+name
            state,_=await asyncio.to_thread(pr.inspect,self.target)
            summary=await asyncio.to_thread(pr.describe,state)
            if page=='manage':
                summary+=f"  ·  时间线 {len((await asyncio.to_thread(pr.progress,self.target))[0])}/{len(pr.EPOCHS)}"
                add('use','当前存档' if self.target==self.n else '切换存档位',self.target==self.n)
                add('rename','重命名')
                add('delete','删除存档位',len(pr.LABELS)==1)
                if len(pr.LABELS)==1:hint='至少保留一个存档位'
            else:
                title='◆  移至回收站？  '+name
                add('cancel','取消')
                add('remove','确认删除')
        elif page in ('create','rename'):
            title='◆  '+('新建存档位' if page=='create' else '重命名')
            summary=(pr.HEROES['IRONCLAD']+' A0 · '+ui('时间线')+' 0') if page=='create' else pr.LABELS[self.target]
            hint='Enter 保存  ·  Tab 选择返回'
        elif page=='timeline':
            title='◆  时间线    /    '+label+f'    {len(ids)} / {len(pr.EPOCHS)}'
            summary='◆ 已解锁    · 未解锁      战 猎 储 灵 机 愚  /  白 无色  遗 遗物  药 药水  事 事件'
            if LANG=='eng':summary='◆ Unlocked    · Locked'
            if pr.tracks(self.n):
                import json
                data=await asyncio.to_thread(lambda:json.loads((pr.folder(self.n)/'progress.save').read_text('utf-8-sig')))
                title+=('    Score ' if LANG=='eng' else '    积分 ')+str(data.get('current_score',0))
            hint='方向键浏览  ·  Enter 返回'
            track=self.query_one('#track')
            await track.remove_children()
            await track.mount(Timeline(ids))
        elif page=='modes':
            title+='    /    选择模式'
            summary='单人游戏'
            add('standard','普通模式')
            add('custom','自定义模式','CUSTOM_AND_SEEDS_EPOCH' not in ids)
            add('dread','恐惧模式','DREAD_EPOCH' not in ids or 10 not in levels.values())
            later('daily','每日挑战')
            later('blitz','极速模式')
        elif page in ('level','mods'):
            title+='    /    '+pr.MODES[self.mode]
            if self.mode=='dread':self.streaks=await asyncio.to_thread(pr.streaks,self.state,self.n,True)
            summary=self.run_summary()
            for k in ('hero','level','seed','play'):
                if k=='level' and self.mode=='dread':continue
                if k=='seed' and 'CUSTOM_AND_SEEDS_EPOCH' not in ids:continue
                add(k,self.field_label(k))
        if page=='mods':
            for key in pr.RULES['ids']:
                if key in pr.UNAVAILABLE:
                    later(key,'    '+(pr.MODS[key][0] if key in pr.MODS else '其他角色卡牌'))
                    continue
                name,desc=pr.MODS[key]
                add(key,('◆  ' if key in self.mods else '◇  ')+name+'  ·  '+desc)
        elif page in ('abandon','replace'):
            title='◆  '+('放弃当前游戏？' if page=='abandon' else '备份当前游戏并新开一局？')
            add('cancel','取消')
            add('confirm','确认放弃' if page=='abandon' else '备份并开始')
            hint='↑↓ 选择  ·  Enter 确认'
        naming=page in ('create','rename')
        field=self.query_one('#slotname')
        field.display=self.query_one('#save_name').display=naming
        self.query_one('#startbox').set_class(page in ('timeline','mods','native'),'wide')
        for widget,show in (('#return_home',page!='home'),('#track',page=='timeline'),('#detail',page=='timeline'),('#choices',page!='timeline' and not naming),('#seed',False)):
            self.query_one(widget).display=show
        self.query_one('#return_home').label=ui('Enter 返回' if page=='timeline' else '返回' if naming else '← 返回')
        self.query_one('#headline').update(ui(title))
        self.query_one('#summary').update(ui(summary))
        self.query_one('#foot').update(ui(hint))
        self.choices.styles.max_height=max(3,min(16 if page=="mods" else 11,self.app.size.height-(15 if page=="mods" else 13)))
        self.fields=[o.id for o in opts]
        self.choices.clear_options().add_options(opts)
        if naming:
            field.value='' if page=='create' else pr.LABELS[self.target]
            field.focus()
        elif page=='timeline':self.query_one(Timeline).focus()
        else:
            enabled=[i for i,o in enumerate(opts) if not o.disabled]
            i=0 if page in ('abandon','replace','delete','manage') else self.positions.get(page,-1)
            self.choices.highlighted=i if i in enabled else next(iter(enabled),None)
            self.choices.focus()

    def field_label(self,k):
        if k=='play':return Text(ui('开始游戏'),'bold #9de4cf')
        label={'hero':'角色','level':'进阶','seed':'种子'}[k]
        value={'hero':pr.HEROES[self.hero],'level':f'A{self.level}','seed':self.seed.value.strip().upper() or '随机'}[k]
        t=Text(ui(label)+' '*25)
        editing=self.editing==k
        t.append(ui(value),'bold #ffbd82' if editing else '#9de4cf')
        if editing and k!='seed':
            up,down=self.directions()
            t.append('  '+('↑' if up else ' ')+' '+('↓' if down else ' '),'bold #ffbd82')
        return t

    def refresh_fields(self):
        for k,enabled in zip(('prev','next'),self.directions()):
            self.query_one('#'+k).disabled=not enabled
        self.query_one('#return_home').label=ui('Enter 应用' if self.editing else '← 返回')
        for k in ('hero','level','seed'):
            if k in self.fields:self.choices.replace_option_prompt(k,self.field_label(k))
        self.query_one('#summary').update(ui(self.run_summary()))

    def directions(self):
        if self.editing=='level':return self.level<self.levels[self.hero],self.level>0
        multiple=sum(self.mode!='dread' or a==10 for a in self.levels.values())>1
        return multiple,multiple

    def arrows(self,show):
        for k in ('prev','next'):self.query_one('#'+k).display=show

    def finish_field(self,cancel=False):
        self.arrows(False)
        if cancel:
            self.hero,self.level,self.seed.value=self.previous
            if self.editing=='hero':self.schedule_preload()
        self.editing=None
        self.seed.display=False
        self.refresh_fields()
        self.choices.focus()
        self.query_one('#foot').update(ui('↑↓ 选择  ·  Enter 确认'))

    def run_summary(self):
        label=pr.HEROES[self.hero]
        if self.mode=='dread':return label+'  ·  ⛓ '+str(self.streaks.get(self.hero,0))
        label+=f'  A{self.level}'
        return label+(f'    已选 {len(self.mods)} 项' if self.mode=='custom' else '')
    def on_key(self,event):
        if self.editing not in ('hero','level'):return
        if event.key=='enter':
            event.stop();event.prevent_default()
            self.finish_field()
            return
        if event.key not in ('up','down'):return
        event.stop();event.prevent_default()
        self.change_field(1 if event.key=='up' else -1)
    def schedule_preload(self):
        if self.preload_timer:self.preload_timer.stop()
        def send():
            if self.busy or self.page not in ('level','mods') or not self.is_mounted:return
            from spire_client import request_at
            self.run_worker(asyncio.to_thread(request_at,self.n,['preload-hero',self.hero]),exit_on_error=False)
        self.preload_timer=self.set_timer(.25,send)

    def change_field(self,step):
        if self.editing=='hero':
            heroes=[h for h,a in self.levels.items() if self.mode!='dread' or a==10]
            self.hero=heroes[(heroes.index(self.hero)-step)%len(heroes)]
            self.level=min(self.level,self.levels[self.hero])
            self.schedule_preload()
        else:self.level=max(0,min(self.levels[self.hero],self.level+step))
        self.refresh_fields()

    async def on_option_list_option_selected(self,event):
        # Selection messages queued during a slow operation can outlive the page.
        i=event.option_index
        if (self.busy or event.option_list is not self.choices or event.option.disabled
                or not 0<=i<self.choices.option_count or self.choices.get_option_at_index(i) is not event.option):
            return
        if self.editing:self.finish_field()
        k=event.option.id
        if k=='quit':self.app.exit()
        elif k=='resume':self.enter_run('resume '+self.stamp)
        elif k=='new':await self.show_page('modes')
        elif k in pr.MODES:
            self.mode=k;self.mods=[]
            eligible=[h for h,a in self.levels.items() if k!='dread' or a==10]
            if self.hero not in eligible:self.hero=eligible[0]
            self.level=self.levels[self.hero]
            self.seed.value=''
            await self.show_page('mods' if k=='custom' else 'level')
            self.schedule_preload()
        elif k=='play':await self.start()
        elif k in ('hero','level','seed'):
            self.previous=self.hero,self.level,self.seed.value
            self.editing=k
            self.refresh_fields()
            if k=='seed':
                self.seed.display=True;self.seed.focus()
                self.query_one('#foot').update(ui('留空随机  ·  Enter 应用'))
            else:
                self.arrows(True)
                self.set_focus(None)
                self.query_one('#foot').update(ui('↑↓ 调整  ·  Enter 应用'))
        elif self.page=='mods':
            if k in self.mods:self.mods.remove(k)
            else:
                self.mods=[m for m in self.mods if not any(k in g and m in g for g in pr.RULES['conflicts'])]
                self.mods.append(k)
            for i,m in enumerate(pr.RULES['ids']):
                if m not in pr.UNAVAILABLE:self.choices.replace_option_prompt_at_index(self.fields.index(m),('◆  ' if m in self.mods else '◇  ')+'  ·  '.join(pr.MODS[m]))
            self.query_one('#summary').update(ui(self.run_summary()))
        elif k=='settings':
            from solver_panel import SolverSettings
            self.app.push_screen(SolverSettings('settings',profile=self.n))
        elif k in ('slots','timeline','abandon'):await self.show_page(k)
        elif k.startswith('slot'):
            self.target=k[4:]
            await self.show_page('manage')
        elif k in ('create','rename','delete','trash','native'):await self.show_page(k)
        elif k.startswith('copy_'):await self.modify_slot('import',snapshot=self.sources[int(k[5:])][2])
        elif k=='use':await self.switch_slot(self.target)
        elif k=='remove':await self.modify_slot('delete',self.target)
        elif k.startswith('recover_'):await self.modify_slot('restore',k[8:])
        elif k=='cancel':await self.action_back()
        elif k=='confirm':
            if self.page=='replace':self.enter_run(self.launch)
            elif self.page=='abandon':
                from spire_client import request_at
                if self.abandon_run:
                    self.abandon_run=False
                    self.app.gen+=1
                    self.app.scoring=False
                self.busy=True
                self.choices.disabled=True
                self.query_one('#foot').update(ui('正在备份并放弃当前对局…'))
                try:
                    result=await asyncio.to_thread(request_at,self.n,['abandon',self.stamp])
                    if result.strip()!='已放弃':self.notify(ui('存档已变化或放弃失败，已刷新')+' '+result.partition('\n@view ')[0].strip().rpartition('\n')[-1][:160],severity='error')
                finally:
                    self.choices.disabled=False
                    await self.show_page('home')
                    self.busy=False
    async def switch_slot(self,n):
        if self.n!=n:
            from spire_client import request_at
            await asyncio.to_thread(request_at,self.n,['detach'])
        self.n=self.app.profile_id=n
        if self.app.history:self.app.history.select(n)
        await asyncio.to_thread(pr.remember,n)
        await self.show_page('home')

    async def modify_slot(self,action,n=None,snapshot=None):
        if self.busy:return
        self.busy=True
        try:
            if action=='delete':
                from spire_client import request_at
                await asyncio.to_thread(request_at,n,['stop'])
            slot=await asyncio.to_thread(pr.update_slot,action,n,self.query_one('#slotname').value,snapshot)
            if action in ('create','import'):await self.switch_slot(slot)
            else:
                if self.n not in pr.LABELS:
                    self.n=self.app.profile_id=await asyncio.to_thread(pr.last)
                    if self.app.history:self.app.history.select(self.n)
                    await asyncio.to_thread(pr.remember,self.n)
                    self.state,self.stamp=await asyncio.to_thread(pr.inspect,self.n)
                if slot in pr.LABELS:self.positions['slots']=list(pr.LABELS).index(slot)
                await self.show_page('slots')
        except (ValueError,OSError) as exc:
            self.notify(ui(str(exc)),severity='error')
        finally:self.busy=False

    async def save_name(self):
        if self.page in ('create','rename'):
            await self.modify_slot(self.page,None if self.page=='create' else self.target)

    def enter_run(self,key):
        self.busy=True
        self.dismiss()
        self.app.call_after_refresh(self.app.enter_profile,self.n,key)
    async def start(self):
        seed=self.seed.value.strip().upper()
        if seed and not re.fullmatch('[A-Z0-9]{1,16}',seed):
            self.notify(ui('种子只支持英文字母与数字'),severity='warning');return
        self.launch=f'launch {self.stamp} {self.hero} {self.level} {seed}'.strip()
        if self.mode!='standard':
            self.launch=f"launch {self.stamp} {self.hero} {self.level} {seed or '-'} {self.mode} {','.join(self.mods)}".strip()
        if self.state and not self.state.get('ended'):await self.show_page('replace')
        else:self.enter_run(self.launch)
    async def on_input_submitted(self,event):
        event.stop()
        if event.input.id=='slotname':await self.save_name()
        elif self.editing:self.finish_field()
    async def on_button_pressed(self,event):
        if event.button.id=='save_name':await self.save_name()
        elif event.button.id in ('prev','next'):
            if self.editing in ('hero','level'):self.change_field(1 if event.button.id=='prev' else -1)
            self.set_focus(None)
        elif self.editing:self.finish_field()
        elif not self.busy:await self.action_back()
    async def action_back(self):
        if self.abandon_run and not self.busy:
            self.dismiss()
            return
        if self.editing:
            self.finish_field(cancel=True)
            return
        if not self.busy and self.page!='home':
            await self.show_page({'native':'slots','manage':'slots','create':'slots','rename':'manage','delete':'manage','trash':'slots','level':'modes','mods':'modes','replace':'mods' if self.mode=='custom' else 'level'}.get(self.page,'home'))
    def action_quit_game(self):self.app.exit()
