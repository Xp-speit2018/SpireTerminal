"""Interactive client for the shared Spire session."""
import re
from console_ui import render

HELP = """  sl                  备份并回到本房间入口\n  net on/off          开关 SpireNet 推荐\n  interval 3/5/10/20/30  求解汇报等待秒数\n  preview on/off      开关事件预演，关闭后显示原始选择概率\n  auto [step|loot|all] [on|off]   自动步进 / 自动领奖 / 两项\n  new                 新局 · 默认机器人 A10，旧局自动备份
  new 战士 10 [种子]  机器人 / 战士 / 猎人 / 摄政王 / 亡灵契约师
  数字 / P2           选菜单项 / 采用预演分支    more 继续预演
  R3.2 R2             先拿第3组第2张，再领第2项
  A1 / leave          按 A 编号弃药 / 放弃剩余奖励
  d / deck / map      紧凑牌组 / 牌组和遗物 / 地图
  on / off / solve    自动搜索开关 / 手动求解
  e / w / c           执行当前胜线 / 等10秒 / 取消搜索
  回车 / ? / q        刷新状态 / 帮助 / 退出终端，保留进度"""
HEROES = dict(zip('机器人 战士 猎人 摄政王 亡灵契约师'.split(),
                  'DEFECT IRONCLAD SILENT REGENT NECROBINDER'.split()))
ALIASES = dict(zip('e w c m s 执行 等待 取消 牌组 地图 开局 继续预演'.split(),
                   'execute wait cancel map status execute wait cancel d map new more'.split()))

def play(request):
 print('◆ 尖塔终端  ·  SpireNet + CombatSolver  ·  战斗按 e 执行')
 print('  ? 帮助   d 牌组   m 地图   e 执行   w 等待   q 退出')
 args=['status']
 while True:
  try:
   if args:
    result=request(args)
    if result.startswith("{'type': 'result', 'outcome': 'Win'"):
     print('🏆 上局已通关。输入 new 开始机器人 A10，或 ? 查看帮助。')
    else:print(render(result))
   args=[]
   parts=input('\n尖塔 > ').split() or ['status']
   cmd=parts[0].lower()
   cmd=ALIASES.get(cmd,cmd)
   if cmd in ('q','quit','exit','退出'):return
   if cmd in ('?','help','帮助'):print(HELP);continue
   if cmd=='new':
    if len(parts)>4:print('new 角色 进阶 种子');continue
    if len(parts)>1:parts[1]=HEROES.get(parts[1],parts[1])
    if input('备份旧局并开新局？[y/N] ').strip().lower() not in ('y','yes','是'):continue
   elif re.fullmatch(r'r\d+(?:\.\d+)?',cmd) and len(parts)>1:
    args=['take',*parts];continue
   elif not re.fullmatch(r'\d+|[pla]\d+|r\d+(?:\.\d+)?|take|status|map|d|deck|piles|paths|more|leave|execute|wait|cancel|on|off|solve|hint|sl|auto|preview|net|interval|best',cmd):
    print('无法识别，输入 ? 查看命令。');continue
   args=[cmd,*parts[1:]]
  except (EOFError,KeyboardInterrupt):return
  except OSError as ex:
   args=[]
   print('连接中断，请先按回车核对当前状态。',ex)
