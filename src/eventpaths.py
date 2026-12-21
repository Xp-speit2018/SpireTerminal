import json,re
from face_text import clean_face
from pathlib import Path
from language import tables,LANG,ui
texts={**tables['events'],**tables['ancients']}
def options(d):
 ev=d.get('evdata') or {}
 return [(i,o) for i,a in enumerate(d.get('actions',[])) if a['source_kind']=='EventOption' for o in ev.get('options',[]) if a['source_index']==o['i']]
enchants={v for k,v in tables['enchantments'].items() if k.endswith('.title')}
terms={'Uncommon':'罕见','Common':'普通','Rare':'稀有','Attack':'攻击','Skill':'技能','Power':'能力','Respond':'回应','Continue':'继续','Proceed':'继续','Explain':'解释','Threaten':'威胁'}
def clean(s):
 s=' '.join(clean_face(s).split())
 if LANG=='eng':return s
 s=s.replace('Add 苦恼',ui('将苦恼加入')).replace('Add Writhe',ui('将苦恼加入'))
 return re.sub('|'.join(terms),lambda m:ui(terms[m[0]]),s)
def event_title(ev):
 return texts.get(ev['id']+'.title',ui('涅奥') if ev['id']=='NEOW' else ev['id'])

def event_body(ev):
 text=ev.get('body') or texts.get(ev.get('page'),'')
 if not text:return ''
 values={v['Key']:v['Value'] for o in ev.get('options',[]) for v in o.get('vars',[])}
 text=re.sub(r'\{(\w+)(?::[^{}]*)?\}',lambda m:str(values.get(m[1],m[0])),text)
 if '{' in text:return ''
 return '\n'.join(clean(line) for line in text.splitlines()).strip()

def describe(o):
 k=o['key'];v={p['Key']:p['Value'] for p in o['vars']}
 formatted=o.get('formatted') or {}
 parts=[]
 for field in ('title','description'):
  text=formatted.get(field) or texts.get(k+'.'+field,'')
  text=re.sub(r'\{(\w+)(?::[^{}]*)?\}',lambda m:str(v.get(m[1],'未解析')),clean(text))
  if text:parts.append(text)
 hints=clean(formatted.get('hints')).split('；')
 for hint in hints:
  name=hint.partition('：')[0]
  if name not in enchants:continue
  if '附魔' not in ''.join(parts):
   related=next((h for h in hints if '附魔' in h and name in h),None)
   if not related:continue
   parts.append(related)
  if name=='迅速':parts=[p.replace('迅捷','迅速') for p in parts]
  parts.append(hint)
 return '  '.join(dict.fromkeys(parts))
def leaves(d):
 ev=d.get('evdata') or {}
 if ev.get('id')!='COLOSSAL_FLOWER':return {}
 keys={o['key'].split('.')[-1] for i,o in options(d)}
 steps=['REACH_DEEPER_1','REACH_DEEPER_2','POLLINOUS_CORE']
 exits=['EXTRACT_CURRENT_PRIZE_1','EXTRACT_CURRENT_PRIZE_2','EXTRACT_INSTEAD']
 start=next((i for i,k in enumerate(exits) if k in keys),None)
 if start is None:return {}
 result={}
 for j in range(start,4):
  path=steps[start:j]+exits[j:j+1]
  if path[0] not in keys:continue
  cost=sum([5,6,7][start:j])
  result['L'+str(j+1)]=(path,f'失去 {cost} HP · '+(str(ev['prizes'][j])+' 金币' if j<3 else '花粉核心')+(' · 可能致命' if cost>=d['hp'] else ''))
 return result
def follow(g,key):
 plan=leaves(g.d).get(key)
 if not plan:print('当前没有该路线');return
 for step in plan[0]:
  matches=[i for i,o in options(g.d) if o['key'].endswith('.'+step)]
  if len(matches)!=1 or (g.d.get('evdata') or {}).get('id')!='COLOSSAL_FLOWER':
   print('分支变化，已暂停');break
  g.move(matches[0])
 g.display()
