from panel_actions import PanelAction
import json,asyncio
from rich.cells import cell_len
from rich.text import Text
from itemtips import color_items
from textual.containers import Vertical,Horizontal
from textual.screen import ModalScreen
from textual.widgets import Static,Input,OptionList,Button
import solver_options as so
import language
from language import ui

from textual.binding import Binding

class SettingNumber(Input):
    BINDINGS=[Binding('up','step(1)',priority=True),Binding('down','step(-1)',priority=True)]
    def action_step(self,delta):
        key=self.screen.editing
        lo,hi=so.LIMITS.get(key,(-1,99))
        try:n=int(self.value)
        except ValueError:n=self.screen.v[key]
        self.value=str(max(lo,min(hi,n+delta)))

class SolverSettings(ModalScreen):
    BINDINGS=[('left','back','返回')]
    DEFAULT_CSS="""
    SolverSettings {align:center middle;background:#000000 58%}
    SolverSettings #box {width:70;max-width:98%;height:28;max-height:98%;padding:0 1;border:round #526476;background:#19212c}
    SolverSettings #crumb {height:2;padding:0 1;color:#f7c58d;text-style:bold}
    SolverSettings OptionList {background:#19212c;border:none;padding:0;height:1fr}
    SolverSettings OptionList:focus {border:none}
    SolverSettings OptionList > .option-list--option-highlighted {background:#294942;color:#ecfff9}
    SolverSettings OptionList > .option-list--option-hover {background:#354454}
    SolverSettings #hint {height:3;color:#c1cedd;padding:0 1;background:#232e3c;content-align:left middle}
    SolverSettings Horizontal {height:1;align:right middle;margin-top:1}
    SolverSettings #edit {display:none}
    """
    def __init__(self,page='main',profile=None):
        super().__init__()
        self.page=page
        self.profile=profile
        self.stack=[] if page=='settings' else [('settings',2)]
        self.rows=[]
        self.editing=None

    def compose(self):
        with Vertical(id='box'):
            yield Static(id='crumb')
            yield OptionList(id='options')
            yield SettingNumber(type='integer',id='edit')
            yield Static(id='hint')
            with Horizontal():
                yield PanelAction(ui('← 返回'),id='back')

    async def profile_data(self,*args):
        from spire_client import request_at
        data=json.loads(await asyncio.to_thread(request_at,self.profile,['profile-settings',*args]))
        if 'error' in data:raise ValueError(data['error'])
        return data

    async def on_mount(self):
        self.original=dict(so.DEFAULTS,net=False,foresee=True,step=False,loot=False)
        if self.profile is not None:
            self.query_one('#crumb').update(ui('◆ 设置   正在读取…'))
            self.slots=[]
            try:self.original.update(await self.profile_data())
            except Exception:
                self.notify(ui('设置读取失败，请重启后台后重试'),severity='error')
                self.dismiss()
                return
        else:
            self.slots=self.app.slot_ids
            self.original.update(auto=self.app.search_enabled,interval=self.app.report_seconds)
            self.original.update(self.app.solver_values)
            self.stamp=self.app.solver_stamp
        for i,p in enumerate(self.slots):
            if p and p not in so.PASSIVE:
                self.original.setdefault(so.potion(i,p),'Smart')
                self.original.setdefault('hp:'+p,-1)
        self.original['language']=language.LANG
        self.v=self.original.copy()
        self.listing=self.query_one(OptionList)
        self.field=self.query_one(Input)
        self.draw()

    def items(self):
        v=self.v
        self.rows=[]
        def row(k,label,hint='',choices=None):
            self.rows.append((k,label,hint,choices))
        def sub(k,label,hint=''):row('>'+k,label,hint)
        auto_hint='新对局进入战斗时自动搜索，执行仍需确认。' if self.profile is not None else '进入战斗自动搜索，执行仍需确认。关闭将取消当前方案。对本局和新局生效。'
        if self.page=='settings':
            title='设置'
            import portable
            if portable.plugin():row('net','SpireNet','显示胜率、选项概率与推荐标记。')
            row('auto','自动求解',auto_hint)
            sub('main','战斗求解器','调整搜索预算、药水、遗物与成长策略。')
            row('foresee','事件预测','悬停查看随机结果 · Random Foreseer')
            row('step','自动步进','只有一条可走路线时自动前进。')
            row('loot','自动领奖','领取金币、遗物及可放入空槽的药水。')
            row('language','Language' if language.LANG=='eng' else '语言 / Language','退出设置后重新加载界面和对局。',language.LANGS)
        elif self.page=='main':
            title='战斗求解器'
            row('auto','自动求解',auto_hint)
            row('interval','远程汇报 · 秒','仅远程命令生效。本地实时显示最佳方案。',{i:str(i) for i in (3,5,10,20,30)})
            row('MaxCombatSolveSeconds','单场搜索预算 · 秒','求解器实际搜索时间上限，与汇报等待独立。')
            row('SearchMaxDegreeOfParallelism','并行线程','0 自动分配，1 单线程，2 至 16 指定并行上限。')
            if self.profile is None:sub('potions','药水策略','按槽位保护或强制使用，省血阈值按种类保存。')
            row('PredictPotionReward','预知战后药水','提前读取战后药水掉落，满栏时调整智能用药。')
            sub('relics','遗物计数','设置战斗结束时的目标计数和愿意支付的额外战损。')
            sub('growth','成长策略','为每次局外收益设置可接受的额外战损。')
            row('ActTransitionBossHpStrategy','前两幕 Boss','通关优先按战后回复 80% 折算血量，倾向保留药水。',so.BOSS)
            row('FinalBossHpStrategy','最终 Boss','通关优先只要求存活并优先保留资源。',so.BOSS)
            row('TheftPolicy','偷窃应对','只在求解器识别出偷窃战斗时生效。',so.THEFT)
            row('StopAtAcceptableBattleHpLoss','达标停止搜索','满足用药与成长条件的胜线达到目标后可提前停止。')
            row('AcceptableBattleHpLoss','目标战损 · HP','整场累计扣血，0 表示无伤。')
            sub('advanced','高级设置','分别配置普通战、精英战与 Boss 战的搜索时间。')
            row('!reset','恢复求解器默认值','重置求解器参数，退出设置时生效。')
        elif self.page=='advanced':
            title='高级设置 · 分战斗预算'
            for key,name in so.ROOMS.items():row(key,name+' · 秒','0 跟随单场预算。只调整搜索时限，不影响汇报等待。')
        elif self.page=='potions':
            title='药水策略'
            for i,p in enumerate(self.slots):
                if p and p not in so.PASSIVE:
                    row(so.potion(i,p),f'{i+1}  {self.app.pots[i]}','指令绑定本局槽位与种类。强制用药可能导致无解。',so.MODES)
                    row('hp:'+p,'    省血阈值 · HP','仅智能模式生效。按药水种类跨局保存，-1 恢复原版默认。')
            for key,name in [('Smart','全部智能'),('Disabled','全部保护'),('Force','全部强制'),('Only','仅用已强制')]:
                row('!'+key,name,'批量应用到当前持有的药水。')
            row('!hp','重置全部阈值','包括当前未持有的药水。')
        elif self.page=='growth':
            title='成长策略'
            row('IgnoreLongTermRewards','忽略局外收益','开启后暂停成长预算，至亮之焰限制仍然生效。')
            row('BrightestFlameMaxHpLossLimit','至亮之焰 · 最大生命消耗','单场上限，-1 不限制，0 禁用。')
            for k,label in so.GROWTH.items():row(k,label,'每次触发可额外付出的 HP，逐次累计。0 仍争取同战损下的收益。')
        elif self.page=='relics':
            title='遗物计数'
            row('RelicStrategyEnabled','启用计数策略','关闭后保留已配置的规则。')
            for k,(label,period) in so.RELICS.items():
                sub(k,label+('  · 已持有' if self.profile is None and ui(label) in [x.partition('〔')[0] for x in self.app.held.split('  ')] else ''),'可提前配置尚未持有的遗物。')
        else:
            k=self.page
            title=so.RELICS[k][0]
            row(k,'启用本条规则','需同时开启遗物计数策略。')
            if k!='MeatOnTheBone':
                row(k+'Min','结束计数 · 最小值')
                row(k+'Max','结束计数 · 最大值')
            row(k+'Cost','愿付额外战损 · HP','按净战损权衡半血回血。' if k=='MeatOnTheBone' else '为达到目标计数最多额外付出的血量。')
        return title

    def draw(self,index=0):
        title=self.items()
        if self.page!='settings':title='设置 / '+title
        self.query_one('#box').styles.height=16 if self.page=='settings' else 28
        v=self.v
        self.query_one('#crumb').update('◆ '+ui(title)+'    '+ui('↑↓ 选择  Enter 确认  ← 返回  ·  退出自动保存'))
        lines=[]
        for key,label,_,choices in self.rows:
            value=v.get(key)
            if key.startswith('>'):
                name=key[1:]
                if name=='main':desc='策略与预算'
                elif name=='advanced':desc='分战斗预算'
                elif name=='relics':desc='开' if v['RelicStrategyEnabled'] else '关'
                elif name=='growth':desc='已暂停' if v['IgnoreLongTermRewards'] else '按收益'
                elif name=='potions':desc=' / '.join(so.MODES[v[so.potion(i,p)]] for i,p in enumerate(self.slots) if p and p not in so.PASSIVE) or '空槽'
                else:desc=('已启用' if v[name] else '关')
                desc+='  …'
            elif key.startswith('!'):desc='应用'
            elif choices:desc=choices[value]
            elif type(value) is bool:desc='● 开' if value else '○ 关'
            elif key in so.ROOMS and value==0:desc='跟随'
            elif key=='SearchMaxDegreeOfParallelism' and value==0:desc='自动'
            elif value==-1:desc='默认' if key.startswith('hp:') else '不限'
            else:desc=str(value)
            text=color_items(Text('  '+ui(label)))
            text.append(' '*max(1,min(35,self.app.size.width-23)-text.cell_len))
            text.append(ui(desc) if key!='language' else desc,'bold #ffbd82' if v.get(key)!=self.original.get(key) else '#9de4cf')
            lines.append(text)
        self.query_one('#back').label=ui('← 返回')
        self.listing.clear_options().add_options(lines)
        self.listing.highlighted=index
        self.listing.focus()
        self.hint()

    def hint(self):
        i=self.listing.highlighted
        if i is None or i>=len(self.rows):return
        key,_,hint,_=self.rows[i]
        limits=so.LIMITS.get(key,(-1,99) if key.startswith('hp:') else None)
        if limits:hint=ui(hint)+f'  {ui("范围")} {limits[0]}–{limits[1]}'
        self.query_one('#hint').update(color_items(Text(hint if limits else ui(hint))))

    def on_option_list_option_highlighted(self,event):self.hint()
    def on_option_list_option_selected(self,event):self.action_open_item()
    def action_open_item(self):
        if self.editing:return
        i=self.listing.highlighted
        if i is None:return
        key,label,_,choices=self.rows[i]
        v=self.v
        if key.startswith('>'):
            self.stack.append((self.page,i))
            self.page=key[1:]
            self.draw()
            return
        if key=='!reset':
            for k in v:
                if k in so.UI_KEYS or k=='language':continue
                v[k]=so.DEFAULTS.get(k,True if k=='auto' else 10 if k=='interval' else -1 if k.startswith('hp:') else 'Smart')
        elif key=='!hp':
            for k in v:
                if k.startswith('hp:'):v[k]=-1
        elif key.startswith('!'):
            for k in v:
                if k.startswith('slot:'):
                    if key!='!Only':v[k]=key[1:]
                    elif v[k]!='Force':v[k]='Disabled'
        elif choices:
            keys=list(choices)
            v[key]=keys[(keys.index(v[key])+1)%len(keys)]
        elif type(v[key]) is bool:v[key]=not v[key]
        else:
            self.editing=key
            self.listing.disabled=True
            self.field.display=True
            self.field.value=str(v[key])
            self.field.focus()
            self.query_one('#back').label=ui('Enter 应用')
            self.query_one('#hint').update(ui(label)+'   '+ui('↑↓ 微调  ·  Enter 应用'))
            return
        self.draw(i)

    def finish_edit(self):
        if not self.editing:return True
        key=self.editing
        lo,hi=so.LIMITS.get(key,(-1,99))
        try:n=int(self.field.value)
        except ValueError:n=lo-1
        if not lo<=n<=hi:
            self.query_one('#hint').update(ui('请输入 {lo} 到 {hi} 的整数').format(lo=lo,hi=hi))
            self.field.focus()
            return False
        self.v[key]=n
        self.editing=None
        self.field.display=False;self.listing.disabled=False
        self.draw(self.listing.highlighted or 0)
        return True

    def on_input_submitted(self,event):
        event.stop()
        self.finish_edit()
    async def on_button_pressed(self,event):
        if self.editing:self.finish_edit()
        else:await self.action_back()
    async def action_back(self):
        if self.editing:
            self.editing=None
            self.field.display=False;self.listing.disabled=False
            self.listing.focus()
            self.hint()
        elif self.stack:
            self.page,i=self.stack.pop()
            self.draw(i)
        else:await self.action_save()
    async def action_save(self):
        if not self.finish_edit():return
        diff={k:v for k,v in self.v.items() if v!=self.original[k]}
        try:so.validate({k:v for k,v in self.v.items() if k not in so.UI_KEYS and k!='language'},self.slots)
        except ValueError as e:
            self.query_one('#hint').update(str(e))
            return
        locale=diff.pop('language',None)
        if diff and self.profile is not None:
            try:await self.profile_data(json.dumps(diff))
            except Exception as e:
                self.query_one('#hint').update(Text(ui('未保存 · '+str(e)[:48])))
                return
            self.notify(ui('设置已保存'))
            diff={}
        if locale:
            if diff:
                payload=json.dumps(diff,separators=(',',':'))
                result=await asyncio.to_thread(self.app.request,['solver-save',self.stamp,payload])
                if '设置未保存' in result or 'Traceback' in result:
                    self.notify(ui('设置未保存'),severity='error');return
            await asyncio.to_thread(language.save_language,locale)
            self.app.exit(result=('language',self.profile is not None,self.app.profile_id))
            return
        self.dismiss()
        if diff:
            payload=json.dumps(diff,separators=(',',':'))
            self.app.call_after_refresh(self.app.go,'solver-save '+self.stamp+' '+payload)
