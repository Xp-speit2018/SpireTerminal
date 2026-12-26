from terminal import *
import language
import solver_options as so
import eventpaths as ep
from face_text import clean_face
import base64,time,random,concurrent.futures as cf,io,traceback
from multiprocessing.connection import Listener,Client
from contextlib import redirect_stdout
import portable
# Cover resident, speculative and fallback engines as well as both advisor bridges.
worker_mask=None
if __name__=='__main__' and sys.argv[1:]==['serve'] and os.getenv('SPIRE_CHILD')=='1':
 worker_mask=portable.isolate_cpu(frontend=False)
names.update(CardReward='打开奖励牌',CardRewardAlternative='替代奖励',RelicReward='领取遗物',PotionReward='领取药水',GoldReward='领取金币',Remove='移除卡牌',SpecialCardReward='取回卡牌')
for _option,_title in language.tables['rest_site_ui'].items():
 if _option.startswith('OPTION_') and _option.endswith('.name'):
  names[_option[7:-5].title().replace('_','')+'RestSiteOption']=_title
import profiles
profile=profiles.key()
slot=profiles.stem(profile)
pipe=r'\\.\pipe\py_'+portable.PIPE+os.environ['USERNAME']+slot
file=root/(slot+'.json')
pool=cf.ThreadPoolExecutor(5)
# Preserve the order of observations for the model's per-game history.
inference=cf.ThreadPoolExecutor(1)
def evaluate(net,frame,key,step,prev=-1,temporary=False):
 model=net.result()
 try:return model.infer(req_id=step,game=key,frame_bytes=base64.b64decode(frame),prev_action=action_index(prev))
 finally:
  if temporary:model.reset_game(key)

resident_net=None
resident_worker=None

def advisor(hero):
 global resident_net
 if resident_net is None or (resident_net.done() and (resident_net.exception() or resident_net.result().p.poll() is not None)):
  resident_net=pool.submit(portable.Advisor,hero)
 return resident_net

def reset_history(net,key):
 if net and not net.cancelled() and not net.exception():
  model=net.result()
  if model.p.poll() is None:model.reset_game(key)

def shutdown_recommendations():
 global resident_net,resident_worker
 if resident_worker:
  resident_worker.close()
  resident_worker=None
 if resident_net:
  def release(task):
   if not task.cancelled() and not task.exception():task.result().close()
  resident_net.add_done_callback(release)
  resident_net=None

def recommendations(s):
 global resident_worker
 if resident_worker is None:resident_worker=RewardWorker(s)
 return resident_worker

preload_target=None
def preload_hero(hero):
 global preload_target
 if not prefs['net'] or hero not in profiles.HEROES:return
 net=advisor(hero)
 target=(net,hero)
 if preload_target==target:return
 preload_target=target
 def load():
  global preload_target
  try:
   model=net.result()
   if preload_target==target and resident_net is net and getattr(model,'cpu',False):
    model.call(preload=hero)
  except Exception:
   if preload_target==target:preload_target=None
   traceback.print_exc(file=sys.stderr)
 inference.submit(load)

def warm_recommendations(state):
 if not prefs['net']:return
 state=state or {}
 s=state if state.get('hero') and not state.get('ended') else dict(hero='IRONCLAD',level=0,seed='WARMUP',profile=profile,legacy_travel=-1)
 net=advisor(s['hero'])
 worker=recommendations(s)
 if not preload_target or preload_target[0] is not net or (state.get('hero') and not state.get('ended')):
  preload_hero(s['hero'])
 if getattr(worker,'primed',None) is net:return
 worker.primed=net
 def prime():
  try:
   if getattr(net.result(),'cpu',False):return
   worker.warm()
   if worker.closed or not worker.frame:return
   inference.submit(evaluate,net,worker.frame,'warm-'+secrets.token_hex(8),0,-1,True).result()
  except Exception:
   worker.primed=None
   if not worker.closed:traceback.print_exc(file=sys.stderr)
 pool.submit(prime)
def room_dir():
 folder=file.parent/'terminal-saves'/file.stem
 folder.mkdir(parents=True,exist_ok=True)
 return folder
RETURN_ROOMS=('Reward','Shop','Event','Rest','Treasure')
def card_request(a):
 return dict(CardId=a['card'],CardOccurrence=a['occ'],CardStateKey=a.get('stateKey'),
             CardStateOccurrence=a.get('stateOcc') or 0,CardUpgradeLevel=a['up'])

def ends_turn(a):
 return a['kind']=='EndTurn' or bool(a.get('endsTurn'))

def batch_action(a):
 data=dict(kind=a['kind'],round=a['round'],endsTurn=ends_turn(a))
 if a['kind']=='PlayCard':
  data.update(target=a['target'],id=a['id'],resolve=card_request(a))
 elif a['kind']=='UsePotion':
  data.update(target=a['target'],id=a['id'],slot=a['slot'],potion=a['potion'])
 return data


class ReplayBatch:
 # The host may run ahead, but read() still records each decision in order.
 # Match every returned index, including zero, before consuming the next one.
 def __init__(self,actions):
  self.plan=[batch_action(a) for a in actions]
  self.offset=0
  self.engine_round=None
  self.queued=self.resolved=None
 def resolve(self,payload):
  if (not self.offset or self.plan[self.offset-1].get('resolve')!=payload
      or type(self.resolved) is not int):
   raise ValueError('批量执行卡牌实例不匹配')
  index,self.resolved=self.resolved,None
  return index
 def advance(self,p,k):
  if self.queued is None:
   command=dict(k) if isinstance(k,dict) else dict(action=k)
   # Only queue within the current engine round. Extra turns can reuse it.
   tail=[]
   for i in range(self.offset,len(self.plan)):
    if not self.offset or ends_turn(self.plan[self.offset-1]):break
    a=self.plan[i]
    if a['round']!=self.plan[self.offset-1]['round'] or a['kind'] not in ('EndTurn','PlayCard'):break
    tail.append(dict(a,round=self.engine_round))
    if ends_turn(a):break
   d=read_raw(p,dict(command,replay=True,batch=tail))
  else:
   if type(self.queued) is not int or self.queued!=k or self.resolved is not None:
    raise ValueError('批量执行行动不匹配')
   d=read_raw(p)
  self.queued=d.pop('queued',None)
  self.resolved=d.pop('resolved',None)
  return d

def read(p,k=None):
 batch=getattr(p,'replay_batch',None)
 d=batch.advance(p,k) if batch is not None and k is not None else read_raw(p,k)
 if getattr(p,'carry',None) and d.get('type')=='decision':
  if combat(d):p.carry=None
  else:d.update(p.carry)
 # Actions between acts can have no map coordinate, but still occupy a move.
 if getattr(p,'record_rooms',False) and d.get('type')=='decision':
  prev=getattr(p.journal,'d',None)
  point=getattr(p,'return_point',None)
  p.return_point=None
  if k is not None:
   if prev and d.get('kind')=='Map' and all(prev.get(x)==d.get(x) for x in ('act_index','floor')):
    a=prev['actions'][action_index(k)]
    if prev.get('kind') in RETURN_ROOMS and a['verb']=='Proceed' and getattr(p,'snapshot',None):
     src=checkpoint_of(p)
     src.saved_journal=p.saved_journal
     p.return_point=(p.action_count,prev,src,[])
    elif point and prev.get('kind')=='Map' and a['verb'] in ('DiscardPotion','UsePotion'):
     point[3].append(a)
     p.return_point=point
   p.action_count+=1
  p.journal.observe(d,action_index(k),p.action_count)
  revision=d['save_revision']
  if revision!=getattr(p,'room_key',None):
   if getattr(p,'snapshot',None) and p.entry.get('floor')==d.get('floor'):
    p.room_origin=(p.snapshot,p.room_step,p.entry)
   else:p.room_origin=None
   p.saved_journal=p.journal.fork()
   p.room_key=revision
   p.entry=d
   p.room_step=p.action_count
   p.snapshot=None
   if revision:
    print('snapshot',file=p.stdin,flush=True)
    snap=read_raw(p)
    p.snapshot=snap.get('snapshot')
    if snap.get('room_progress'):p.entry['_room_progress']=snap['room_progress']
 return d
def action_index(k):
 return k['action'] if isinstance(k,dict) else k

def read_raw(p,k=None):
 if k!=None:print(json.dumps(k if isinstance(k,dict) else dict(action=k)),file=p.stdin,flush=True)
 for line in p.stdout:
  if line.startswith('{'):
   response=json.loads(line)
   p.episode_ended=response.get('type')=='result'
   return response
 raise RuntimeError('引擎退出')
def spawn(s,w=False,tree=False,solver=False,setup=None,record=None):
 active=(not w and __name__=='__main__') if record is None else record
 if active:w=tree=True
 extra=[]
 if profiles.tracks(s.get('profile','0')):
  directory=profiles.folder(s['profile'])
  extra=['--progress-copy',directory/'progress.save']
  if s.get('imported'):extra+=['--save-file',directory/'current_run.save']
 extra+=['--manual-map','--auto-travel-through',str(s.get('legacy_travel',len(s.get('moves',[]))))]
 mode=s.get('mode','standard')
 if mode=='dread':extra+=['--dread']
 if mode=='custom':
  extra+=['--custom']
  if s.get('mods'):extra+=['--mods',','.join(s['mods'])]
 setup_env={}
 if setup:
  floor,turn,policy=setup
  setup_env=dict(SPIRE_SETUP_POLICY=json.dumps(policy),SPIRE_SETUP_FLOOR=str(floor),SPIRE_SETUP_ROUND=str(turn))
 p=subprocess.Popen([host/'GameRuntime.exe',portable.runtime(),host/'SpireHost.dll','--probe-saved',*extra,*(['--mobile'] if tree else []),'--worker' if w else '--mobile','--character',s['hero'],'--seed',s['seed'],'--ascension',str(s['level']),'--game-dir',portable.game_dir(),'--vocab-dir',host/'vocab',*(['--legacy-gold'] if s.get('legacy') else []),'--game-log','off'],stdin=-1,stdout=-1,text=True,encoding='utf8',env=dict(os.environ,**setup_env,SPIRE_CLOCK_ORIGIN=str(s.get('clock_origin','')),SPIRE_TERMINAL_LOC=str(language.GAME),SPIRE_ROOM_SAVE='1' if active else '0'))
 if solver and os.getenv('SPIRE_SOLVER_MASK'):
  try:
   requested=int(os.environ['SPIRE_SOLVER_MASK'],0)
   mask=((requested & worker_mask) or worker_mask) if worker_mask else requested
   pin_cpu(mask,p)
  except Exception:
   p.terminate()
   raise
 p.native_resolver=True;p.record_rooms=active;p.action_count=0
 if active:
  from journal import Journal
  p.journal=Journal()
 return p
# One spare per profile, handed over exclusively to the next new game.
standby=None
def apply_progress(state):
 global standby,resident_worker
 if not state.get('progress_after'):return
 profiles.sync_progress(profile,state)
 discard_resume()
 if standby:standby.add_done_callback(dispose_spare);standby=None
 if resident_worker:resident_worker.close();resident_worker=None

def prepare_run():
 p=spawn(dict(hero='IRONCLAD',level=0,seed='WARMUP',profile=profile,legacy_travel=-1),__name__!='__main__',True)
 try:
  d=read(p)
  if d.get('type')!='decision':raise RuntimeError('warmup')
  if d.get('evdata'):
   print('foresee',file=p.stdin,flush=True)
   read_raw(p)
  if p.record_rooms:
   from journal import Journal
   p.journal=Journal()
   p.room_key=p.snapshot=p.room_origin=None
  read_raw(p,-1)
  return p
 except Exception:
  p.terminate()
  raise

resume_task=None

def discard_resume():
 global resume_task
 if resume_task:
  _,task=resume_task
  resume_task=None
  if not task.cancel():
   def release(done):
    if not done.exception():done.result()[0].terminate()
   task.add_done_callback(release)

def restore_episode(s):
 s.setdefault('legacy_travel',len(s['moves']))
 if 'elapsed' in s and not s.get('ended'):s['clock_origin']=int(time.time())-s['elapsed']
 saved=s.get('checkpoint')
 if not saved and s['moves']:
  raise ValueError('旧档缺少房间快照，无法直接恢复。请使用旧版继续此局')
 if saved:
  src=load_checkpoint(saved,s)
 p=spawn(s,record=True)
 try:
  d=read_raw(p) if saved else read(p)
  if saved:
   d=restore_at(p,src,s['moves'],saved['target'])
   if saved.get('back'):
    n,prev,cp,potions=saved['back']
    p.return_point=(n,prev,load_room(cp),potions)
  elif s.get('opening_sig') and sig(d)!=s['opening_sig']:
   raise ValueError('初始局面与存档不一致')
  if d.get('outcome')=='Aborted':raise ValueError(str(d.get('abort'))[:180])
  return p,d,saved.get('pack') if saved else None
 except Exception:
  p.terminate()
  raise

def preheat(new=False):
 global standby,resume_task
 if not new:
  state,stamp=profiles.inspect(profile)
  warm_recommendations(state)
  if state and not state.get('ended'):
   if game is not None:return
   if resume_task and resume_task[0]==stamp:return
   discard_resume()
   resume_task=(stamp,pool.submit(restore_episode,state))
   return
 if standby is None:standby=pool.submit(prepare_run)

def resume_game(expected=None):
 state,stamp=profiles.inspect(profile)
 if expected and stamp!=expected:raise ValueError("存档已更新，请返回主菜单刷新")
 restored=take_episode(state,stamp)
 current=Game(state,restored)
 current.saved_stamp=stamp
 return current

def take_episode(state,stamp):
 global resume_task
 if resume_task and resume_task[0]==stamp:
  _,task=resume_task
  resume_task=None
  restored=task.result()
  if restored[0].poll() is None:
   if profiles.inspect(profile)[1]!=stamp:
    restored[0].terminate()
    raise ValueError('存档已更新，请返回主菜单刷新')
   return restored
 discard_resume()
 return restore_episode(state)

def start_episode(s):
 global standby
 if standby is not None and s.get('legacy_travel')==-1 and not s.get('moves') and not s.get('imported') and not s.get('legacy') and s.get('profile')==profile:
  task,standby=standby,None
  p=None
  try:
   p=task.result(timeout=8)
   config={k:s[k] for k in ('hero','level','seed','mode','mods')}
   config['origin']=str(s.get('clock_origin',''))
   print('launch '+json.dumps(config),file=p.stdin,flush=True)
   d=read(p)
   if d.get('type')!='decision' or d.get('floor')!=1:raise RuntimeError('unexpected opening')
   return p,d
  except Exception:
   if p is not None:p.terminate()
   elif not task.done():task.add_done_callback(dispose_spare)
   traceback.print_exc(file=sys.stderr)
 p=spawn(s,record=True)
 try:return p,read(p)
 except Exception:
  p.terminate()
  raise

def dispose_spare(task):
 if not task.cancelled() and task.exception() is None:task.result().terminate()

from chart115 import chart
ALT_NAMES={'SKIP':'跳过','REROLL':'重抽','SACRIFICE':'献祭'}
def pack_order(d):
 rows=list(range(len(d['actions'])))
 if d.get('kind')!='CardReward':return rows
 def order(i):
  a=d['actions'][i]
  if a['verb']=='PickOfferCard':return 0,a['source_index']
  if a['source_kind']=='CardRewardAlt':return 1,a['source_index']
  return 2,i
 return sorted(rows,key=order)

def ui_order(d):
 # Fixed coordinate / shelf / reward commands already have stable engine IDs.
 if d.get('kind')=='Map':
  return [i for i,a in enumerate(d['actions']) if a['verb']=='Travel']
 if d.get('shop') or d.get('sphere') or d.get('rewards'):
  return list(range(len(d['actions'])))
 return [i for i in pack_order(d) if d['actions'][i]['verb'] not in ('UsePotion','DiscardPotion')]

def ui_numbers(d):
 return {i:str(n) for n,i in enumerate(ui_order(d),1)}

def alt_id(d,a):return d['alternatives'][a['source_index']].upper()
def enchant_label(info):
 e=(info or {}).get('enchant')
 if not e:return ''
 amount=e.get('amount')
 delta=(info.get('current') or {}).get('delta') or []
 suffix=str(amount) if amount is not None else '/'.join(f'{x:+g}' for x in delta)
 return '【'+ep.clean(e['name'])+suffix+'】'

def card_name(key,info):
 info=info or {}
 title=(info.get('current') or {}).get('title') or tr(key)
 return title+('〔'+info['count']+'〕' if info.get('count') else '')+enchant_label(info)

def deck_labels(d):
 labels=[];groups={}
 for key,info in zip(d['deck'],d.get('card_info') or [None]*len(d['deck'])):
  name=card_name(key,info)
  variants=groups.setdefault(name,[])
  state=(key,info,d["deck_state"][len(labels)] if d.get("deck_state") else None)
  if state not in variants:variants.append(state)
  labels.append((name,variants.index(state)+1))
 return [name if len(groups[name])==1 else name+'〔'+str(index)+'〕' for name,index in labels]
def selected_label(d,i):
 idx=(d.get('card_indices') or [-1]*len(d['actions']))[i]
 return enchant_label(d['card_info'][idx]) if idx>=0 and d.get('card_info') else ''
def reward_card_name(item):
 return card_name(item['desc'],item.get('special'))
def relic_extras(view):
 return view.get('more',[])

def inventory(d):
 details={}; comparisons={}
 def put(name,text):
  if text:details[name]=clean_face(text)
 def add_card(name,info,details=details,comparisons=comparisons):
  if not info:return
  face=info.get('current')
  if not face:
   if info.get('text'):details[name]=clean_face(info['text'])
   return
  def description(f):
   body=clean_face(f['text'])
   return body+('\n'+enchant_label(info)+ep.clean(f['desc']) if f.get('desc') else '')
  details[name]=description(face)
  details.setdefault('_raw',{})[name]=face['text']
  if 'more' in face:details.setdefault('_hover',{})[name]=face['more']
  pair=[face]
  if info.get('other'):pair.append(info['other'])
  pair.sort(key=lambda f:f['level'])
  labels=('不可升级',) if len(pair)==1 else ('当前','再升级一次') if info['maxLevel']>1 else ('升级前','升级后')
  details.setdefault("_compare_hover",{})[name]={f["title"]:f["more"] for f in pair if "more" in f}
  comparisons[name]=[(label,f['title'],description(f)) for label,f in zip(labels,pair)]
 offers={}
 for reward in d.get('rewards') or []:
  prefix='R'+str(reward['index']+1)
  for n,info in enumerate(reward.get('faces') or [],1):
   if info and info.get('current'):
    scoped={'details':{},'comparisons':{}}
    add_card(info['current']['title'],info,**scoped)
    offers[prefix+'.'+str(n)]=scoped
 for field in ('offered','reward_text','potion_text'):
  for item in d.get(field) or []:
   key=tr(item['id'])
   view=item.get('view') or {}
   put(key,view.get('body') or item['text'])
   if view:details.setdefault('_hover',{})[key]=relic_extras(view)
 for reward in d.get('rewards') or []:
  if view:=reward.get('potionView'):
   key=tr(reward['desc'])
   put(key,view.get('body'))
   details.setdefault('_hover',{})[key]=view['more']
  add_card(reward_card_name(reward),reward.get('special'))
 cards=deck_labels(d) if d.get('deck') else []
 for name,info in zip(cards,d.get('card_info') or []):add_card(name,info)
 gear=[];gear_views=[]
 for i,key in enumerate(d.get('relics') or []):
  status=d['wax'][i] if d.get('wax') else None
  name=language.wax_name(tr(key)) if status else tr(key)
  count=d['counters'][i] if d.get('counters') else None
  text=d['relic_text'][i] if d.get('relic_text') else None
  view=d['relic_views'][i] if d.get('relic_views') else {}
  stack=view.get('stack',1)
  if stack>1:name+='〔×'+str(stack)+'〕'
  if status=='melted':
   name+='【'+language.MELTED+'】'
   count=None
  if count is not None:
   text=(text or '')+'\n'+language.ui('当前计数 ')+str(count)
   name+='〔'+str(count)+'〕'
  state=('melted' if status=='melted' else 'used' if view.get('used') else view.get('status','Normal'))
  body=clean_face(view.get('body') or text)
  if view.get('body') and count is not None:body+='\n'+language.ui('当前计数 ')+str(count)
  extra=relic_extras(view)
  gear_views.append(dict(state=state,body=body,extra=extra))
  if not status and tr(key) not in details:put(tr(key),text)
  if name not in details:put(name,text)
  if extra:details.setdefault('_hover',{}).setdefault(name,extra)
  gear.append(name)
 return dict(gear_views=gear_views,cards='  '.join(cards) or '—',gear='  '.join(gear) or '—',offers=offers,details=details,comparisons=comparisons)

def bundle_label(d,i):
 cards=d['bundles'][i] if d.get('bundles') else None
 return '  ·  '.join(map(tr,cards)) if cards else '牌组 '+str(d['actions'][i]['source_index']+1)
def label(a):
 v=a['verb'];s=a['source'];t=a['target']
 if s=='Player':s='槽'+str(a['source_index']+1)
 return (('' if s and v in ['PlayCard','ChooseOption','Travel'] else ACTION_LABELS.get(v,v)+' ')+tr(s)+('→'+tr(t)+(str(a['target_index']+1) if a['target_index']>=0 else '') if t else '')).strip()
class PlanSelectionError(ValueError):pass

def native_resolution(p,payload,field):
 print('resolve '+json.dumps(payload),file=p.stdin,flush=True)
 answer=read_raw(p)
 if field=='indices' and 'error' in answer:
  raise PlanSelectionError(f"{payload.get('SourceId')}: {answer['error']}")
 if field not in answer:raise ValueError(answer.get('error','原生执行器未能解析方案'))
 return answer[field]

def select_instance(d,index):
 options=d['selection']['options']
 chosen=next((o for o in options if o['index']==index),None)
 if not chosen or chosen['used']:raise ValueError('选牌实例不匹配')
 for i,b in enumerate(d['actions']):
  if b['verb']=='SelectCard' and b['source_index']==chosen['ordinal']:
   if sum(o['ordinal']==chosen['ordinal'] and not o['used'] for o in options)>1:
    return dict(action=i,instance=chosen['index'])
   return i
 raise ValueError('选牌候选已不可用')

def apply_choices(p,d,a,path,*,defer_setup=False):
 choices=list(a.get('choices') or [])
 choices.extend(a.get('start') or [])
 def take(k):
  path.append((k,sig(d)))
  return read(p,k)
 for choice in choices:
  if not d.get('selection'):break
  indices=native_resolution(p,choice,'indices')
  for pos,index in enumerate(indices):
   if (d.get('selection') or {}).get('picked')!=pos:
    raise ValueError('选牌阶段已切换')
   d=take(select_instance(d,index))
  # A full prompt may auto-close into another selection. Never finish the next one.
  pending=d.get('selection')
  if not pending or pending['picked']!=len(indices):continue
  verbs=('ConfirmSelection',) if indices else ('Skip','Cancel')
  k=next((i for v in verbs for i,b in enumerate(d['actions']) if b['verb']==v),None)
  if k is None:raise ValueError('选牌数量未满足当前要求')
  d=take(k)
 if d.get('selection') and not (defer_setup and turn_setup(d)):
  raise ValueError('求解路线缺少选牌步骤')
 return d

def legacy_sig(d):
 import hashlib
 return hashlib.sha256(json.dumps([d.get(k) for k in 'floor hp kind actions hand enemies energy deck gold potions relics'.split()]).encode()).hexdigest()
def sig(d):
 fields='floor act_index current hp max_hp kind actions hand enemies energy deck gold slots potions relics deck_state relic_state alternatives'.split()
 if combat(d):fields.extend('round block powers orbs draw discard hand_state selection'.split())
 data={k:d.get(k) for k in fields}
 data['rewards']=[(x['index'],x['type'],x['desc'],x.get('packActions')) for x in d.get('rewards') or []]
 return 'v2-'+hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()

def matches(d,expected):
 return (sig(d) if expected.startswith('v2-') else legacy_sig(d))==expected

def final_win(d):
 return d.get('type')=='result' and d.get('outcome')=='Win' and not d.get('abort') and not d.get('truncated')

def validate_potions(plan,actual):
 # Passive triggers appear in history and the solver total, not in the action list.
 active=[x['potion'] for x in plan['actions'] if x['kind']=='UsePotion']
 remaining=iter(actual)
 if len(actual)!=plan.get('potions',len(active)) or not all(x in remaining for x in active):
  raise ValueError('预计药耗与执行结果不一致')

def used_potions(initial,end):
 if final_win(end):
  used=end['plan_potions']
  return '使用'+join(used) if used else '未用药'
 old=initial['history']['potions_used'] or []
 used=(end['history']['potions_used'] or [])[len(old):]
 return '使用'+join(used) if used else '未用药'
def foes(d):
 counts=Counter(monster_name(d,e['name']) for e in d.get('enemies') or [])
 return '、'.join(k+(f'×{v}' if v>1 else '') for k,v in counts.items()) or '未知敌人'
def turn_setup(d):
 return d.get('kind')=='CardSelect' and bool((d.get('selection') or {}).get('turn_setup'))
def combat(d):return d.get('kind')=='Combat' or bool(d.get('enemies'))
from collections import Counter,deque
import hashlib
def stamp(d):
 return hashlib.sha256(json.dumps({k:v for k,v in d.items() if k not in ('frame_b64','map','step','save_revision','timeline','healing','card_changes','transforms')},sort_keys=True).encode()).hexdigest()
def diff(a,b):
 if b['type']=='result':return b['outcome']
 out=[]
 for k,t in [('hp','HP'),('max_hp','上限'),('gold','金')]:
  v=b[k]-a[k]
  if v:out.append(t+f'{v:+}')
 for k in ['deck','relics','potions']:
  for x,y,sign in [(a,b,'+'),(b,a,'-')]:
   delta=Counter(deck_labels(y))-Counter(deck_labels(x)) if k=='deck' else Counter(y[k])-Counter(x[k])
   for name,n in delta.items():out.append(sign+tr(name)+(f'×{n}' if n>1 else ''))
 if b.get('rewards'):out.append('待领 '+'；'.join(('金币' if x['type']=='GoldReward' else '')+tr(x['desc']) for x in b['rewards']))
 if b['kind']!='Map':out.append('→'+b['kind'])
 return ' '.join(out) or '无可见变化'
def branch_start(g):
 return g.d.get('kind') in ['Event','CardSelect','CardReward','Bundle','Confirm','Crystal'] and not combat(g.d)
class Tree:
 def __init__(self,g):
  self.estimates={};self.g=g;self.root=g.d;self.state=dict(g.s,moves=list(g.s['moves']));self.todo=deque();self.items=[];self.workers=[];self.bad=0
  self.checkpoint=checkpoint_of(g.p)
  self.expand(g.d,[])
 def expand(self,d,path):
  for i,a in enumerate(d['actions']):
   if a['verb']=='DiscardPotion':continue
   name=label(a)
   if a['source_kind']=='Bundle':name=bundle_label(d,i)
   if a['verb']=='CrystalClick':name='点击'+str(i+1)
   if a['source_kind']=='EventOption':
    o=next((o for j,o in ep.options(d) if j==i),None)
    if o:name=ep.describe(o) or name
   name+=selected_label(d,i)
   self.todo.append(path+[(i,stamp(d),name)])
 def replay(self,p,path):
  read_raw(p)
  d=restore_at(p,self.checkpoint,self.state['moves'],sig(self.root))
  moves=[]
  for k,h,name in path:
   if isinstance(k,tuple):
    pos,area=k
    k=next(j for j,c in enumerate(d['crystal']) if d['actions'][j]['source_index']==pos and c['cells']==area)
   elif stamp(d)!=h:raise ValueError('分支已变化')
   moves.append([k,sig(d)]);d=read(p,k)
  return d,moves
 def one(self,p,path):
  try:
   d,_=self.replay(p,path)
   extra=''
   if combat(d):
    try:
     result=self.g.verify_battle(p,d)
     if result:extra=' · '+foes(d)+' · 预计第%d回合胜，剩%d HP，%s '%(result[2],result[1],used_potions(d,result[-1]))+diff(d,result[-1])
     else:extra=' · 未找到胜线'
    except Exception:
     p.terminate()
     return d,' · 战损未确认'
   if d['type']=='decision':read(p,-1)
   print('again',file=p.stdin,flush=True)
   return d,extra
  except Exception:
   p.terminate();raise
 def scan(self):
  deadline=time.monotonic()+8
  count=0
  while self.todo and count<60 and time.monotonic()<deadline:
   n=min(3,len(self.todo))
   while len(self.workers)<n:
    # Event branches enter combat before the first policy decision.
    # Arm turn-one capture just as the main setup solver does.
    options=so.policy(self.g.solver_values(),self.root.get('slots') or [])
    worker=spawn(self.state,True,True,solver=True,setup=(self.root['floor'],1,options))
    worker.options=options
    self.workers.append(worker)
   jobs=[(self.todo.popleft(),p) for p in self.workers[:n]]
   tasks=[pool.submit(self.one,p,path) for path,p in jobs]
   for (path,p),task in zip(jobs,tasks):
    count+=1
    try:d,extra=task.result(timeout=max(.1,deadline-time.monotonic()+1))
    except cf.TimeoutError:
     p.terminate();self.workers.remove(p);self.todo.appendleft(path);continue
    except Exception:
     p.terminate();self.workers.remove(p);self.bad+=1;continue
    if p.poll()!=None:self.workers.remove(p)
    if d.get('crystal') and not isinstance(path[-1][0],tuple):
     from crystal_sl import routes
     self.crystal=True
     for route in routes(d):
      self.todo.append(path+[(click,None,'') for click in route])
     continue
    if d.get('kind') in ['Event','CardSelect','CardReward','Bundle','Confirm'] and not combat(d) and d['floor']==self.root['floor'] and len(path)<16 and any(a['verb']!='DiscardPotion' for a in d['actions']):
     self.expand(d,path);continue
    if isinstance(path[-1][0],tuple) and any(h==stamp(d) for _,h,_,_ in self.items):continue
    value='—'
    if prefs['net'] and d.get('frame_b64'):
     try:
      task=inference.submit(evaluate,self.g.net,d['frame_b64'],'sl-'+secrets.token_hex(8),d['step'],-1,True)
      if quick:self.estimates[len(self.items)+1]=task
      else:value=f"{task.result()['pwin']:.1%}"
     except Exception:pass
    self.items.append((path,stamp(d),diff(self.root,d)+extra,value))
  self.show()
 def show(self):
  print('SL 预演 · 叶子局面估值 · 主局未动')
  if getattr(self,'crystal',False):print('水晶球 · 多目标候选，非穷举 · P编号执行完整点选')
  groups={}
  for i,(path,h,desc,v) in enumerate(self.items,1):
   task=self.estimates.get(i)
   if task and (task.done() or not quick):
    try:v=f"{task.result()['pwin']:.1%}"
    except Exception:pass
   labels=[x[2] for x in path if x[2] and x[2]!='继续']
   key=(v,desc,tuple(sorted(labels)))
   groups.setdefault(key,[]).append('P'+str(i))
  for (v,desc,labels),codes in groups.items():
   path=self.items[int(codes[0][1:])-1][0]
   print('/'.join(codes),v,'→'.join(x[2] for x in path if x[2] and x[2]!='继续') or '继续','｜',desc)
  if not self.todo:self.close()
  if self.todo:print('还有',len(self.todo),'个分支待展开 · more')
  if self.bad:print(self.bad,'个分支未通过复演')
 def choose(self,i):
  if not 1<=i<=len(self.items):print('无此路径');return
  path,h,_,_=self.items[i-1];g=self.g
  if g.d is not self.root:print('已过期');return
  p=spawn(self.state,record=True)
  try:
   d,moves=self.replay(p,path)
   if stamp(d)!=h:raise ValueError('结果不一致，未执行')
   old,previous=g.s,g.p;g.s=dict(old,moves=old['moves']+moves);g.p=p
   try:g.persist(d)
   except Exception:g.s,g.p=old,previous;raise
  except Exception:
   p.terminate();raise
  for f in self.estimates.values():f.cancel()
  previous.terminate();g.d=d;g.cache=None;g.preview=None;g.tree=None;self.close()
  if combat(d) and g.s['auto']:g.solve()
  else:g.display()
 def close(self):
  for p in self.workers:
   if p.poll()==None:p.terminate()
  self.workers=[]

def camp_options(d):
 options=d.get('rest_options') or []
 numbers=ui_numbers(d)
 actions={a['source_index']:numbers[i] for i,a in enumerate(d['actions']) if a['verb']=='ChooseOption'}
 return [dict(cmd=actions.get(i,''),title=o['title'] or '火堆选项',description=ep.clean(o.get('description') or '')) for i,o in enumerate(options)]

def free_reward(d):
 if d.get('kind')!='Reward':return None
 items=d.get('rewards') or []
 if not items:return next((i for i,a in enumerate(d['actions']) if a['verb']=='Proceed'),None)
 available={a['source_index']:i for i,a in enumerate(d['actions']) if a['source_kind']=='Reward'}
 for kind in ('GoldReward','RelicReward','PotionReward'):
  if kind=='PotionReward' and not d.get('free_slots'):continue
  for item in items:
   if item['type']==kind and item['index'] in available:return available[item['index']]
 return None
prefs_file=root/(slot+'-automation.json')
prefs={'foresee':True,'step':False,'loot':False,'preview':True,'net':False,'interval':10}
if prefs_file.exists():prefs.update(json.loads(prefs_file.read_text()))
if not portable.plugin():prefs['net']=False
def sphere_view(g):
 d=g.d
 if d.get('sphere'):
  board=d['sphere']
  layout=[x if prefs['foresee'] or not x['hidden'] else dict(x,item=None,group=-1,rarity=None) for x in board['layout']]
  clicks=[[a['source_index'],c['cells']] for a,c in zip(d['actions'],d['crystal'])]
  return dict(board,layout=layout,clicks=clicks,left=d['crystal'][0]['left'],see=prefs['foresee'])
 if not prefs['foresee'] or (d.get('evdata') or {}).get('id')!='CRYSTAL_SPHERE' or not getattr(g.p,'snapshot',None):return
 choices=[i for i,a in enumerate(d['actions']) if a['source_kind']=='EventOption' and a['source'].endswith(('UNCOVER_FUTURE','PAYMENT_PLAN'))]
 if not choices or g.p.room_step!=len(g.s['moves']):return
 if getattr(g,'sphere_state',None) is d:return g.sphere_preview
 if not g.reward_worker:g.reward_worker=recommendations(g.s)
 worker=g.reward_worker
 worker.warm()
 with worker.lock:
  p=worker.p
  if not p:return
  try:
   layouts=[]
   for index in choices:
    entry=restore_at(p,g.p,g.s['moves'],sig(d),ready=True)
    layouts.append(read_raw(p,index)['sphere'])
    read_raw(p,-1)
   if layouts[0] and all(b==layouts[0] for b in layouts):
    g.sphere_preview=dict(layouts[0],see=True,clicks=[])
    g.sphere_state=d
    return g.sphere_preview
  finally:
   if len(layouts)!=len(choices):
    p.terminate();worker.p=None

def forecast(g):
 if not prefs['foresee'] or not g.d.get('evdata') or g.d.get('kind')!='Event':return {}
 if getattr(g,'forecast_state',None) is not g.d:
  print('foresee',file=g.p.stdin,flush=True)
  data=read_raw(g.p).get('tips') or {}
  forecasts={}
  numbers=ui_numbers(g.d)
  for i,opt in ep.options(g.d):
   items=data.get(str(opt['i'])) or []
   labels=[tr(x).replace('|','、') for x in items if x]
   labels=[x for x in labels if not re.search('[a-zA-Z]_',x)]
   if labels:forecasts[numbers[i]]=labels
  g.forecast_state,g.forecast_tips=g.d,forecasts
 return g.forecast_tips

def configure(args):
 flag='foresee' if quick else 'preview'
 if args:
  if args in (['on'],['off']):args=['all',args[0]]
  if len(args)!=2 or args[0] not in ('step','loot',flag,'all') or args[1] not in ('on','off','toggle'):
   print('auto [step|loot|preview|all] [on|off]');return
  for k in ('step','loot',flag):
   if args[0]==k or (args[0]=='all' and k!=flag):prefs[k]=not prefs[k] if args[1]=='toggle' else args[1]=='on'
  save_prefs()
 print('自动步进'+('开' if prefs['step'] else '关')+' · 自动领奖'+('开' if prefs['loot'] else '关')+(' · 事件预测' if quick else ' · 事件预演')+('开' if prefs[flag] else '关'))
import threading
class RewardWorker:
 def __init__(self,s):
  self.lock=threading.Lock()
  self.p=None
  self.closed=False
  self.s=dict(s)
  self.frame=None
  pool.submit(self.warm)
 def warm(self):
  with self.lock:
   if self.closed or (self.p and self.p.poll() is None):return
   self.p=None
   p=spawn(self.s,True,True)
   try:
    self.frame=read(p).get("frame_b64");read_raw(p,-1)
    self.p=p
    if self.closed:p.terminate()
   except Exception:
    p.terminate()
 def close(self):
  self.closed=True
  if self.p:self.p.terminate()

def comparable_event(ev):
 if not ev or ev.get('id')!='TRIAL':return ev
 import copy
 result=copy.deepcopy(ev)
 for opt in result['options']:
  for var in opt['vars']:
   if var['Key']=='EntrantNumber':
    result['body']=(result.get('body') or '').replace('[blue]'+str(var['Value'])+'[/blue]号进入者','[blue]#[/blue]号进入者')
    var['Value']=0
 return result

def validate_room(p,entry,r):
 if r.get('type')!='decision':raise ValueError(r.get('detail') or '没有决策')
 p.carry=None
 if not combat(entry) and not combat(r) and (r.get('energy') is None or
    (entry['kind']==r['kind']=='Reward' and not r.get('hand'))):
  p.carry={k:entry.get(k) for k in ('hand','energy')}
  r.update(p.carry)
 keys='map'.split()
 diff=[k for k in keys if r.get(k)!=entry.get(k)]
 if sig(r)!=sig(entry):diff.append('signature')
 if comparable_event(entry.get('evdata'))!=comparable_event(r.get('evdata')):diff.append('event')
 if diff:raise ValueError('自动保存点不一致 '+','.join(diff))
 # An ancient can initially expose the last combat state and clear it on page two.
 if not combat(entry) and not entry.get('hand'):
  p.carry={k:entry.get(k) for k in ('hand','energy')}

def pin_cpu(mask,p=None):
 # Only constrain the requested child or the benchmark's own process.
 import ctypes as c
 api=c.WinDLL('kernel32',use_last_error=True)
 handle=c.c_void_p(int(p._handle) if p else -1)
 if not api.SetProcessAffinityMask(handle,c.c_size_t(mask)):
  raise c.WinError(c.get_last_error())
 actual,system=c.c_size_t(),c.c_size_t()
 if not api.GetProcessAffinityMask(handle,c.byref(actual),c.byref(system)):
  raise c.WinError(c.get_last_error())
 if actual.value!=mask:raise RuntimeError('CPU affinity mismatch')

def checkpoint_of(src):
 from types import SimpleNamespace
 return SimpleNamespace(**{k:getattr(src,k,None) for k in ('snapshot','room_step','entry','room_origin','saved_journal')})

def room_data(src):
 if not getattr(src,'snapshot',None):raise ValueError('引擎未提供房间快照')
 def compact(d):return {k:v for k,v in d.items() if k!='frame_b64'}
 origin=getattr(src,'room_origin',None)
 if origin and origin[2]['kind']==src.entry['kind']=='Event':
  origin=[origin[0],origin[1],compact(origin[2])]
 else:origin=None
 return dict(snapshot=src.snapshot,room_step=src.room_step,entry=compact(src.entry),
             room_origin=origin,journal=src.saved_journal.dump())

def load_room(data):
 from types import SimpleNamespace
 from journal import Journal
 return SimpleNamespace(**data,saved_journal=Journal.load(data['journal'],data['entry']))

def save_checkpoint(p,s,d,pack):
 cp=room_data(p)
 point=getattr(p,'return_point',None)
 if point:
  n,prev,src,potions=point
  cp['back']=[n,{k:v for k,v in prev.items() if k!='frame_b64'},room_data(src),potions]
 cp.update(version=1,seed=s['seed'],hero=s['hero'],count=len(s['moves']),target=sig(d),
           pack=pack if d.get('kind')=='CardReward' else None)
 return cp

def load_checkpoint(data,s):
 if (data.get('version'),data.get('seed'),data.get('hero'),data.get('count'))!=(1,s['seed'],s['hero'],len(s['moves'])):
  raise ValueError('存档与房间快照不匹配')
 return load_room(data)

def restore_checkpoint(p,src,moves,*,ready=False):
 if not getattr(src,'snapshot',None):raise ValueError('缺少房间快照，已停止恢复')
 if not 0<=src.room_step<=len(moves):raise ValueError('房间快照步数越界')
 entry=src.entry
 saved,step,first=src.snapshot,src.room_step,entry
 # Nested event combats can save a completed CombatRoom with no resumable screen.
 origin=getattr(src,'room_origin',None)
 if origin and entry['kind']=='Event' and origin[2]['kind']=='Event':
  saved,step,first=origin
  if not 0<=step<=src.room_step:raise ValueError("事件入口步数越界")
 if not ready:read_raw(p,-1)
 progress=first.get('_room_progress')
 command='checkpoint '+json.dumps([progress,saved]) if progress else 'restore '+json.dumps(json.loads(saved))
 print(command,file=p.stdin,flush=True)
 r=read_raw(p)
 if progress:r['_room_progress']=progress
 validate_room(p,first,r)
 recording=p.record_rooms
 p.record_rooms=False
 try:
  for k,h in moves[step:src.room_step]:
   if not matches(r,h):raise ValueError('房间内步骤不一致')
   r=read(p,k)
 finally:p.record_rooms=recording
 if first is not entry:validate_room(p,entry,r)
 return r

def read_solution(p,options,notify=None):
 print('solve '+json.dumps(options),file=p.stdin,flush=True)
 while True:
  r=read(p)
  if not r.get('progress'):return r
  if notify:notify(r)

def replay_tail(p,d,moves,expected):
 for k,h in moves:
  if not matches(d,h):raise ValueError('房间快照步骤不匹配')
  d=read(p,k)
 if sig(d)!=expected:raise ValueError('房间快照不匹配')
 return d

def restore_at(p,src,moves,expected,*,ready=False):
 p.return_point=None
 p.carry=None
 d=restore_checkpoint(p,src,moves,ready=ready or getattr(p,'episode_ended',False))
 if p.record_rooms:
  p.action_count=src.room_step;p.room_key=d['save_revision']
  p.entry=d;p.snapshot=src.snapshot;p.room_step=src.room_step
  p.journal=src.saved_journal.fork();p.saved_journal=p.journal.fork()
  p.room_origin=getattr(src,'room_origin',None)
 d=replay_tail(p,d,moves[src.room_step:],expected)
 p.restore_mode='snapshot'
 return d

def prime_solver(p,options):
 # A disposable episode in the worker only. Never advance the player's host.
 d=read(p)
 for i in range(12):
  if d.get('kind')=='Combat':
   policy={k:v for k,v in options.items() if k=='SearchMaxDegreeOfParallelism'}
   result=read_solution(p,dict(policy,MaxCombatSolveSeconds=1))
   return bool(result.get('solver'))
  if d.get('type')!='decision':raise RuntimeError('warmup episode ended')
  k=next((j for j,a in enumerate(d['actions']) if a['verb'] not in ('DiscardPotion','UsePotion')),None)
  if k is None:break
  d=read(p,k)
 return False

class BattleTiming:
 # Monotonic wall times within one solve.
 def __init__(self):
  self.lock=threading.Lock()
  self.start=self.end=self.freeze_at=self.ready_at=None
 def search(self,p,progress):
  with self.lock:self.start=time.monotonic()
  try:return read_solution(p,p.options,progress)
  finally:
   with self.lock:
    if self.end is None:self.end=time.monotonic()
 def freeze(self):
  with self.lock:
   self.freeze_at=time.monotonic()
   if self.end is None:self.end=self.freeze_at
 def ready(self):
  with self.lock:self.ready_at=time.monotonic()
 def snapshot(self):
  with self.lock:
   now=time.monotonic()
   if self.ready_at is not None:phase='ready'
   elif self.freeze_at is not None:phase='frozen'
   elif self.end is not None:phase='ready'
   elif self.start is None:phase='preparing'
   else:phase='searching'
   search=(self.end if self.end is not None else now)-self.start if self.start is not None else 0
   wait=None if self.freeze_at is None else round(1000*((self.ready_at if self.ready_at is not None else now)-self.freeze_at))
   return dict(phase=phase,search_ms=round(1000*max(0,search)),freeze_ms=wait)

def solver_health(d,b):
 # Solver snapshots precede victory relics. Damage is gross even on a net gain.
 loss=b.get('loss')
 hp=b.get('hp')
 if hp is None:hp=d['hp']-(loss or 0)
 post=(b.get('postHeal') or 0) if b.get('won') else 0
 heal=max(0,hp-d['hp']+loss)+post if loss is not None else None
 return dict(hp=hp+post,loss=loss,heal=heal,post=post,source=tr(b['healSource']) if post and b.get('healSource') else None)

class Game:
 timing=None
 card_cache=None
 tree=None
 def __init__(self,s,restored=None):
  s.setdefault('legacy_travel',len(s['moves']))
  if 'elapsed' in s and not s.get('ended'):s['clock_origin']=int(time.time())-s['elapsed']
  self.sl_spare=None
  self.preview=None;self.pending=None;self.s=s;self.work=[];self.cache=None
  if restored is None and (s.get("moves") or s.get("imported")):restored=restore_episode(s)
  if restored is None:self.p,self.d=start_episode(s)
  else:
   self.p,self.d,pack=restored
   if pack is not None:self.opened_pack=pack
  self.model_key=secrets.token_hex(16)
  self.net=self.reward_worker=None
  try:
   if self.d.get('outcome')=='Aborted':raise ValueError(str(self.d.get('abort'))[:180])
   self.net=advisor(s['hero']) if prefs['net'] else None
   self.reward_worker=recommendations(s) if prefs['net'] else None
   self.sl_spare=spawn(s)
   self.sl_spare.ready_sl=pool.submit(read_raw,self.sl_spare)
   if s.get('auto') and not combat(self.d):self.prime()
  except Exception:
   self.close()
   raise
 prediction_state=None
 def predict(self,wait=True):
  if not prefs['net']:return None
  if self.net is None or (self.net.done() and (self.net.exception() or self.net.result().p.poll() is not None)):
   self.net=advisor(self.s['hero'])
   self.prediction_state=self.cache=None
  if self.cache is None:
   if self.prediction_state is not self.d:
    moves=self.s['moves']
    self.ticket=secrets.token_hex(10)
    self.prediction=inference.submit(evaluate,self.net,self.d['frame_b64'],getattr(self,'model_key',self.s['seed']),len(moves),moves[-1][0] if moves else -1)
    self.prediction_state=self.d
   if not wait and not self.prediction.done():return None
   self.cache=self.prediction.result()
  return self.cache
 def score_update(self,ticket):
  if not prefs['net'] or self.prediction_state is not self.d or self.ticket!=ticket:return {'expired':True}
  result=self.predict(False)
  if result is None:return None
  probs={}
  numbers=ui_numbers(self.d)
  for x in result['actions']:
   i=x['row'];a=self.d['actions'][i]
   key=numbers.get(i,'')
   if a['source_kind']=='Reward':key='R'+str(a['source_index']+1)
   elif self.d.get('rewards'):key='leave' if a['verb']=='Proceed' else 'A'+key
   if a['verb'] in ('UsePotion','DiscardPotion'):key='belt '+str(i)
   probs[key]=[f"{x['prob']:.1%}",i==result['actions'][0]['row']]
  leaves={}
  waiting=False
  if self.tree:
   for k,f in self.tree.estimates.items():
    if not f.done():waiting=True;continue
    if not f.exception():leaves['P'+str(k)]=f"{f.result()['pwin']:.1%}"
  return dict(win=f"{result['pwin']:.1%}" if 'pwin' in result else '—',scores=probs,leaves=leaves,waiting=waiting)
 def act_names(self):
  snapshot=getattr(self.p,'snapshot',None)
  if not snapshot:return None
  if getattr(self,'names_snapshot',None) is not snapshot:
   try:
    acts=json.loads(snapshot)['acts']
    self.names=[language.title('acts',a['id'].split('.')[-1],'') for a in acts]
   except (ValueError,KeyError,TypeError):return None
   self.names_snapshot=snapshot
  return self.names
 def export_room(self):
  p=self.p
  if not getattr(p,'snapshot',None) or getattr(p,'exported',None)==p.room_key:return
  folder=room_dir()
  tmp=folder/'room.tmp'
  tmp.write_bytes(p.snapshot.encode('utf8'))
  tmp.replace(folder/'room.save')
  p.exported=p.room_key
 def can_restart(self):
  p=self.p
  return bool(self.d.get('type')=='decision' and getattr(p,'snapshot',None)
              and p.room_step<len(self.s['moves']) and matches(p.entry,self.s['moves'][p.room_step][1]))
 def return_room(self):
  point=getattr(self.p,'return_point',None)
  if not point or self.d.get('kind')!='Map':return False
  n,prev,src,potions=point
  moves=self.s['moves'][:n]
  p=self.sl_spare
  self.sl_spare=None
  old=self.p,self.d,self.s
  try:
   if p is None or p.poll() is not None:
    p=spawn(self.s,record=True)
    read_raw(p)
   if getattr(p,'ready_sl',None):p.ready_sl.result();p.ready_sl=None
   d=restore_at(p,src,moves,sig(prev))
   # Preserve belt changes made while browsing routes.
   for action in potions:
    fields=('verb','source','source_index','target','target_index')
    k,=[i for i,a in enumerate(d['actions']) if all(a.get(f)==action.get(f) for f in fields)]
    moves.append([k,sig(d)])
    d=read(p,k)
   if potions and d.get('kind')=='Map' and sig(d)==sig(self.d):
    # The host automatically proceeds when the last available action disappears.
    p.terminate()
    self.p.return_point=None
    print('当前房间已结束')
    return False
   if d.get('kind')!=prev['kind'] or d.get('slots')!=self.d.get('slots'):
    raise ValueError('返回房间校验失败')
   p.exported=None
   self.p,self.d,self.s=p,d,dict(self.s,moves=moves)
   self.persist()
  except Exception:
   self.p,self.d,self.s=old
   traceback.print_exc(file=sys.stderr)
   if p and p.poll() is None:p.terminate()
   print('无法返回，已保留当前进度')
   return False
  self.sl_spare=old[0]
  self.cache=self.card_cache=self.prediction_state=self.advice_state=None
  if self.net:inference.submit(reset_history,self.net,self.model_key)
  self.model_key=self.s['seed']+'-back-'+secrets.token_hex(6)
  return True
 def restart_room(self):
  if not self.can_restart():
   print('当前无法回退 · 没有更早的有效自动保存点')
   if self.preview:self.report()
   elif self.pending:self.solve(0)
   else:self.display(manual=True)
   return
  import shutil
  p=self.p;entry=p.entry;i=p.room_step
  self.export_room()
  shutil.copyfile(file,room_dir()/('before-sl-'+str(time.time_ns())+'.json'))
  src=p
  p=self.sl_spare
  self.sl_spare=None
  try:
   if p is None or p.poll() is not None:
    p=spawn(self.s)
    read_raw(p)
   if getattr(p,'ready_sl',None):p.ready_sl.result();p.ready_sl=None
   restored=restore_checkpoint(p,src,self.s['moves'])
  except Exception:
   traceback.print_exc(file=sys.stderr)
   if p and p.poll() is None:p.terminate()
   print('自动保存无法还原，已保留原局',str(sys.exception())[:160])
   self.display(manual=True);return
  self.cancel()
  self.p=p;self.d=restored;p.action_count=i;p.return_point=None
  p.snapshot=src.snapshot;p.room_step=i;p.room_origin=getattr(src,'room_origin',None)
  p.saved_journal=src.saved_journal
  p.journal=p.saved_journal.fork()
  self.sl_spare=src
  p.room_key=restored['save_revision'];p.entry=restored;p.exported=None
  if self.tree:self.tree.close();self.tree=None
  self.s=dict(self.s,moves=self.s['moves'][:i]);self.persist()
  self.cache=self.card_cache=self.prediction_state=None
  if self.net:inference.submit(reset_history,self.net,self.model_key)
  self.model_key=self.s['seed']+'-sl-'+secrets.token_hex(6)
  if combat(self.d) and self.s['auto'] and not quick:self.solve()
  else:self.display(manual=True)
 def solver_values(self):
  slots=self.d.get('slots') or []
  allowed={so.potion(i,x) for i,x in enumerate(slots) if x}
  directives={k:v for k,v in self.s.get('directives',{}).items() if k in allowed}
  return dict(prefs.get('solver',{}),**directives,interval=prefs['interval'],auto=self.s['auto'])
 def save_solver(self,changes):
  flags={k:changes.pop(k) for k in so.UI_KEYS if k in changes}
  before=self.solver_values()
  values={**before,**changes}
  so.validate(values,self.d.get('slots') or [])
  old_policy=so.policy(before,self.d.get('slots') or [])
  new_policy=so.policy(values,self.d.get('slots') or [])
  if 'auto' in changes:flags['auto']=changes['auto']
  commit_settings(values,flags)
  self.s['directives']={k:v for k,v in values.items() if k.startswith('slot:') and v!='Smart'}
  self.s['auto']=values['auto']
  self.persist()
  changed=old_policy!=new_policy or before['auto']!=values['auto']
  if changed and combat(self.d):
   self.cancel()
   if self.s['auto']:self.solve();return
  if self.pending:self.solve(0)
  elif self.preview:self.report()
  else:self.display(manual=True)
 def persist(self,after=None):
  current=after or self.d
  if current.get('type')=='decision':
   self.s['summary']=f"{current['act_index']+1}幕{current['floor']}层 · HP {current['hp']}/{current['max_hp']} · 金币 {current['gold']}"
  elif current.get('type')=='result':
   if self.s.get('mode')=='dread' and not self.s.get('ended') and current.get('outcome') in ('Win','Loss','Lose'):
    counts=profiles.streaks(self.s,profile)
    hero=self.s['hero']
    counts[hero]=counts.get(hero,0)+1 if current['outcome']=='Win' else 0
    self.s['dread_counts']=counts
   if current.get('outcome') in ('Win','Loss','Lose'):profiles.stage_progress(profile,self.s,current)
   self.s['ended']=True
   if current.get('settlement'):self.s['settlement']=current['settlement']
  if 'clock_origin' in self.s:self.s['elapsed']=max(0,int(time.time())-self.s['clock_origin'])
  if self.s.get('directives'):
   slots=(after or self.d).get('slots') or []
   allowed={so.potion(i,x) for i,x in enumerate(slots) if x}
   self.s['directives']={k:v for k,v in self.s['directives'].items() if k in allowed}
  if current.get('type')=='decision' and not self.s['moves'] and not getattr(self.p,'snapshot',None):
   self.s.pop('checkpoint',None)
   self.s['opening_sig']=sig(current)
  elif current.get('type')=='decision':
   self.s['checkpoint']=save_checkpoint(self.p,self.s,current,getattr(self,'opened_pack',None))
  else:self.s.pop('checkpoint',None)
  self.export_room()
  raw=json.dumps(self.s).encode()
  tmp=file.with_suffix('.tmp');tmp.write_bytes(raw);tmp.replace(file)
  self.saved_stamp=hashlib.sha256(raw).hexdigest()
  apply_progress(self.s)
 def move(self,k):
  self.card_cache=None
  if self.tree:
   for f in self.tree.estimates.values():f.cancel()
   self.tree.close();self.tree=None
  if self.preview:self.cancel()
  if not 0<=k<len(self.d['actions']):raise ValueError('编号超出范围')
  before=self.d
  new=read(self.p,k)
  if before.get('kind')=='Reward' and new.get('kind')=='CardReward':
   self.opened_pack=before['actions'][k]['source_index']
  if before.get('kind')=='CardReward' and new.get('kind')=='Reward':
   a=before['actions'][k]
   if a['source_kind']=='CardRewardAlt' and alt_id(before,a)=='SKIP' and hasattr(self,'opened_pack'):
    self.folded_packs=getattr(self,'folded_packs',set())|{(before['floor'],self.opened_pack)}
  if new.get('kind') not in ('Reward','CardReward'):self.folded_packs=set()
  self.s['moves'].append([k,sig(self.d)]);self.d=new;self.cache=None;self.persist()
 resident=None
 def prime(self):
  if self.resident and self.resident.poll() is None:return
  if self.d.get('type')!='decision':return
  try:
   p=spawn(self.s,True,True,solver=True)
   self.resident=p
   p.primed=pool.submit(prime_solver,p,so.policy(self.solver_values(),[]))
  except Exception:
   if self.resident:self.resident.terminate()
   self.resident=None
   traceback.print_exc(file=sys.stderr)
 def search_root(self,p,src,moves,expected,timing):
  # Consume the opening decision once, including a cold start on resume.
  if not getattr(p,'solver_ready',False):
   if getattr(p,'primed',None):p.primed.result()
   else:read(p)
   if getattr(p,'episode_ended',False):raise ValueError('worker ended during startup')
   p.solver_ready=True
  d=restore_at(p,src,moves,expected)
  setup=turn_setup(d)
  def progress(r):
   if p in self.work and (not setup or r.get('setupChoices')):self.interim=r
  return timing.search(p,progress)
 offered=None
 def verify_battle(self,p,d):
  # Event path exploration needs the actual next decision on its own branch.
  if d.get('kind')=='CardSelect' and not turn_setup(d):return None
  return self.apply_plan(p,d,read_solution(p,p.options))
 def apply_plan(self,p,d,r):
  if not (r.get('won') and getattr(p,'native_resolver',False)):
   return self._apply_plan(p,d,r,None)
  batch=ReplayBatch(r['actions'])
  p.replay_batch=batch
  try:
   result=self._apply_plan(p,d,r,batch)
   if batch.queued is not None:raise ValueError('批量执行还有未校验的行动')
   return result
  finally:p.replay_batch=None
 def _apply_plan(self,p,d,r,batch):
  initial=d
  if not r['solver']:raise ValueError(r['error'])
  if not r['won']:return None
  path=[]
  if d.get('kind')=='CardSelect':
   if not r.get('setupChoices'):raise ValueError('求解方案缺少开场选牌')
   d=apply_choices(p,d,dict(start=r['setupChoices']),path)
  # Solver turns count player turns. An extra turn can reuse the engine round.
  last_round=expected_turn=initial.get('round')
  engine_round=d['round']
  auto_end=False
  completed=0
  for index,a in enumerate(r['actions']):
   if not combat(d):break
   completed=index+1
   if batch is not None:
    batch.offset=completed
    batch.engine_round=engine_round
   if a['round']!=expected_turn:
    raise ValueError(f"求解回合不匹配: step={index} expected={expected_turn} actual={a['round']} engine={d['round']}")
   last_round=expected_turn
   if ends_turn(a):expected_turn+=1
   if auto_end:
    auto_end=False
    if d['round'] not in (engine_round,engine_round+1):raise ValueError('引擎轮次异常')
    engine_round=d['round']
    if turn_setup(d):d=apply_choices(p,d,dict(start=a.get('start')),path)
    continue
   if d['round']!=engine_round:raise ValueError('引擎轮次不匹配')
   if a['kind']=='EndTurn':
    k=next((i for i,b in enumerate(d['actions']) if b['verb']=='EndTurn'),-1)
   elif batch is not None and batch.queued is not None:
    k=batch.queued
    hand=batch.resolve(card_request(a))
    if d['actions'][k]['source_index']!=hand:raise ValueError('批量执行手牌不匹配')
   else:
    k=native_resolution(p,batch_action(a),'index')
   if not 0<=k<len(d['actions']) or d['actions'][k]['verb']!=a['kind']:raise ValueError('方案行动不可用')
   path.append((k,sig(d)));d=read(p,k)
   following=r['actions'][index+1] if index+1<len(r['actions']) else {}
   pending_end=following.get('kind')=='EndTurn' and following['round']==a['round']
   d=apply_choices(p,d,a,path,defer_setup=pending_end and bool(following.get('start')))
   # The host can auto-pass with no legal actions. An extra player turn
   # starts even when the engine round counter does not change.
   auto_end=pending_end and (d.get('turn_started') or d.get('round')==engine_round+1)
   if ends_turn(a) and combat(d):
    if d['round'] not in (engine_round,engine_round+1):raise ValueError('引擎轮次异常')
    engine_round=d['round']
  if p is getattr(self,'p',None):
   if not final_win(d) and (combat(d) or d.get('type')!='decision'):
    raise ValueError('方案执行中断')
   return path,d
  # Final victory ends the host stream without a reward decision or HP/history.
  if final_win(d) and path and last_round==r['turn'] and r['actions'] and completed==len(r['actions']):
   used=[a['potion'] for a in r['actions'] if a['kind']=='UsePotion']
   end=dict(d,plan_potions=used)
   hp=r.get('hp')
   if hp is None:hp=initial['hp']-r['loss']
   return path,hp,last_round,r['loss'],sig(end),end
  if combat(d) or d['type']!='decision' or not path or d['hp']<=0:raise ValueError('执行结果与胜线不符')
  h=d['history']
  actual=(h['potions_used'] or [])[len(initial['history']['potions_used'] or []):]
  validate_potions(r,actual)
  # A lethal end-of-turn effect can resolve after the engine increments
  # its counter, without the player taking another action.
  turns=h['rooms'][-1]['turns']
  boundary=(completed==len(r['actions']) and ends_turn(r['actions'][-1])
            and last_round==r['turn'] and turns==last_round+1)
  damage=h['damage_taken']-(initial['history']['damage_taken'] or 0)
  if damage!=r['loss'] or (turns!=r['turn'] and not boundary):
   raise ValueError((last_round,r['turn'],d['hp'],d['kind'],h['rooms'][-1],damage,r['loss']))
  return path,d['hp'],turns,damage,sig(d),d
 live_id=None
 frozen=False
 def live_frame(self):
  b=self.interim
  token=None
  timing=self.timing.snapshot() if self.timing else {}
  if b and b.get('won') and b.get('actions'):
   if not self.candidates or next(reversed(self.candidates.values()))!=b:
    self.candidates[secrets.token_hex(10)]=b
    if len(self.candidates)>32:self.candidates.pop(next(iter(self.candidates)))
   token=next(reversed(self.candidates))
  best={k:b.get(k) for k in ('won','hp','enemy','potions','turn')} if b else None
  if best:best.update(solver_health(self.d,b))
  # Final solver responses omit some progress-only fields.
  if best and best['won']:
   if best['potions'] is None:best['potions']=sum(a['kind']=='UsePotion' for a in b['actions'])
  return dict(id=self.live_id,timing=timing,enemy=foes(self.d),
              hp=self.d['hp'],token=token,best=best)
 def freeze(self,token):
  b=self.candidates.get(token)
  if not b:
   print('方案已更新，请重新冻结')
   self.solve(0);return
  if self.timing:self.timing.freeze()
  self.cancel()
  self.frozen=True
  self.set_plan(b)
  self.report()
 def poll_ready(self):
  return self.pending.done()
 def cancel(self):
  self.live_id=None;self.candidates={};self.frozen=False;self.offered=None
  for p in self.work:
   if (self.pending and self.pending.done() and not self.pending.cancelled()
       and getattr(self,'reusable_solver',False) and not self.pending.exception()
       and self.pending.result().get('solver') and p.poll() is None):
    self.resident=p
   elif p.poll() is None:p.terminate()
  self.work=[];self.pending=None;self.preview=None
 def solve(self,timeout=None,*,report=True):
  setup=turn_setup(self.d)
  if self.d.get('kind')=='CardSelect' and combat(self.d) and not setup:
   self.display(manual=True)
   return
  if timeout is None:timeout=prefs['interval']
  if not combat(self.d):print('当前没有战斗');return
  if self.pending is None:
   self.cancel()
   self.interim=None
   options=so.policy(self.solver_values(),self.d.get("slots") or [])
   self.reusable_solver=not setup
   if setup:
    p=spawn(self.s,True,True,solver=True,setup=(self.d['floor'],self.d['round'],options))
   else:
    p,self.resident=self.resident,None
    if not p or p.poll() is not None:p=spawn(self.s,True,True,solver=True)
   p.options=options
   self.work=[p]
   self.timing=BattleTiming()
   self.pending=pool.submit(self.search_root,p,checkpoint_of(self.p),list(self.s['moves']),sig(self.d),self.timing)
  if quick:
   if not self.live_id:self.live_id=secrets.token_hex(10)
   if not self.pending.done():return
   timeout=0
  try:
   result=self.pending.result(timeout=timeout)
   if not result.get('solver'):raise ValueError(result.get('error'))
  except cf.TimeoutError:
   b=self.interim
   if b:
    self.offered=b if b.get('actions') and b.get('won') else None
    print('可直接采用' if b.get('actions') and b.get('won') else '尚无可采用胜线')
    outcome='预计胜利' if b['won'] else '暂未胜利，敌剩余 HP '+str(b['enemy'])
    print(foes(self.d),f"· 搜索中当前最佳 · {outcome} · 第{b['turn']}回合 · HP {self.d['hp']}→{solver_health(self.d,b)['hp']} · 用药{b['potions']}瓶 · 未执行")
   else:print(foes(self.d),'· 搜索中，求解器尚未返回候选路线 · 未执行')
   return
  except Exception as e:
   traceback.print_exc(file=sys.stderr)
   self.cancel();print(foes(self.d),'· CombatSolver 未确认胜线，已暂停。',str(e)[:160]);return
  self.cancel()
  if not result.get('won'):print(foes(self.d),'· CombatSolver 未找到胜线，已暂停。');return
  self.set_plan(result)
  if report:self.report()
 def set_plan(self,plan):
  self.preview=plan
  self.interim=None
  if self.timing:self.timing.ready()
 def report(self):
  plan=self.preview
  hp=solver_health(self.d,plan)['hp']
  used=[a['potion'] for a in plan['actions'] if a['kind']=='UsePotion']
  potions='使用'+join(used) if used else '未用药'
  print(f"{foes(self.d)} · CombatSolver 当前最佳 · 预计胜利 · 第{plan['turn']}回合 · HP {self.d['hp']}→{hp} · {potions} · 未执行")
 def execute(self):
  if not self.preview:print('没有可执行的路线');return
  enemy=foes(self.d)
  plan=self.preview
  self.frozen=False
  self.preview=self.cache=self.card_cache=self.interim=None
  old=self.s
  try:
   path,d=self.apply_plan(self.p,self.d,plan)
   self.s=dict(old,moves=old['moves']+path)
   self.persist(d)
  except Exception as exc:
   # The live host may already have advanced. Recover only on failure.
   self.s=old
   self.p.terminate()
   self.p,self.d,self.opened_pack=restore_episode(old)
   traceback.print_exc(file=sys.stderr)
   print('方案选牌失败，已恢复到执行前，请重新求解' if isinstance(exc,PlanSelectionError) else '执行失败，已恢复到执行前')
   return
  before=self.d.get('history') or {}
  self.d=d
  hp=d.get('hp')
  if d.get('type')=='decision':
   if self.sl_spare is None:
    try:
     self.sl_spare=spawn(self.s)
     self.sl_spare.ready_sl=pool.submit(read_raw,self.sl_spare)
    except Exception:traceback.print_exc(file=sys.stderr)
   if self.s.get('auto'):self.prime()
  if final_win(d):print(enemy,'· 已执行 · 胜利 · 通关')
  else:
   after=d.get('history') or {}
   changes=''
   if all(after.get(k) is not None for k in ('damage_taken','hp_healed')):
    loss=after['damage_taken']-(before.get('damage_taken') or 0)
    gain=after['hp_healed']-(before.get('hp_healed') or 0)
    if min(loss,gain)>=0:changes=f'  损血 −{loss}  回血 +{gain}'
   print(enemy,'· 已执行 · 胜利 · 剩余 HP',hp,changes)
  self.display()
 def take(self,tokens):
  if self.d.get('kind')!='Reward':print('当前没有奖励列表');return
  original={r['index']+1:r for r in self.d['rewards']}
  seen=set();plan=[]
  for token in tokens:
   m=re.fullmatch(r'[rR]?(\d+)(?:[.](\d+))?',token)
   if not m:print('格式示例 take R2.3 R1');return
   n=int(m[1]);c=int(m[2]) if m[2] else None
   if n not in original or n in seen:print('无效或重复编号，未执行');return
   item=original[n]
   if c is not None and (item['type']!='CardReward' or not 1<=c<=len(item['desc'].split(' / '))):print('牌号无效，未执行');return
   seen.add(n);plan.append((n,c))
  for n,c in plan:
   if self.d.get('kind')!='Reward' or original[n] not in self.d['rewards']:print('奖励已变化，暂停');break
   i=next((i for i,a in enumerate(self.d['actions']) if a['source_kind']=='Reward' and a['source_index']==n-1),None)
   if i is None:print('暂不可领取，暂停');break
   self.move(i)
   if c is not None:
    expected=original[n]['desc'].split(' / ')[c-1]
    i=next((i for i,a in enumerate(self.d.get('actions',[])) if a['verb']=='PickOfferCard' and a['source_index']==c-1 and a['source']==expected),None)
    if i is None:print('牌组发生变化，暂停');break
    self.move(i)
   if not (quick and c is None and original[n]['type']=='CardReward'):print('已处理 R'+str(n),tr(expected if c else original[n]['desc']))
   if self.d.get('kind')!='Reward':break
  self.display()
 def queue_advice(self,d,p,moves):
  import copy
  if not self.reward_worker:self.reward_worker=recommendations(self.s)
  if getattr(self,'advice_task',None):self.advice_task.cancel()
  self.advice_state=d
  snapshot=copy.copy(self)
  snapshot.d=d
  snapshot.card_cache=None
  snapshot.s=dict(self.s,moves=list(moves))
  snapshot.advice_task=None
  snapshot.checkpoint=checkpoint_of(p)
  snapshot.stale=lambda:self.d is not d
  self.advice_id=secrets.token_hex(8)
  self.partial_picks={}
  ticket=self.advice_id
  def publish(scores):
   if self.advice_id==ticket and self.advice_state is d:self.partial_picks=scores.copy()
  snapshot.publish_picks=publish
  self.advice_task=pool.submit(snapshot.card_preview)
 def advice_update(self,ticket):
  if getattr(self,'advice_state',None) is not self.d or ticket!=self.advice_id:return {'expired':True}
  done=self.advice_task.done()
  if done and not self.advice_task.cancelled() and (err:=self.advice_task.exception()):
   return dict(done=True,picks=self.partial_picks,error=str(err)[:160])
  return dict(done=done,picks=self.partial_picks)
 def reward_advice(self):
  if self.card_cache is not None:return self.card_cache
  if not any(x['type']=='CardReward' for x in self.d['rewards']):return []
  if getattr(self,'advice_state',None) is not self.d:
   self.queue_advice(self.d,self.p,self.s['moves'])
  if not self.advice_task.done():
   print('抓牌推荐计算中')
   return self.partial_picks
  try:self.card_cache=self.advice_task.result()
  except Exception:
   traceback.print_exc(file=sys.stderr);self.card_cache=[]
  return self.card_cache
 def card_preview(self):
  if self.card_cache is not None:return self.card_cache
  self.card_cache=[]
  items=self.d['rewards']
  if not any(x['type']=='CardReward' for x in items):return []
  if not self.reward_worker:self.reward_worker=recommendations(self.s)
  worker=self.reward_worker
  checkpoint=getattr(self,'checkpoint',None) or checkpoint_of(self.p)
  if not checkpoint.snapshot:raise ValueError('抓牌推荐缺少房间快照')
  worker.warm()
  with worker.lock:
   if worker.closed or not worker.p:return []
   try:return self.preview_from_save(worker.p,checkpoint)
   finally:
    if not getattr(worker.p,'ready',False):
     worker.p.terminate()
     worker.p=None
 def preview_from_save(self,p,checkpoint):
  items=self.d['rewards']
  def start():
   if getattr(self,'stale',None) and self.stale():raise ValueError('stale')
   p.ready=False
   return restore_at(p,checkpoint,self.s['moves'],sig(self.d),ready=True)
  def take(d,x):
   if not any(t['index']==x['index'] for t in d.get('rewards') or []):raise ValueError()
   return read(p,next(i for i,a in enumerate(d['actions']) if a['source_kind']=='Reward' and a['source_index']==x['index']))
  def rewind():
   read_raw(p,-1);p.ready=True
  # Each distribution is conditional on opening that pack next.
  scores={}
  for card in items:
   if card['type']!='CardReward' or not prefs['net']:continue
   if not any(a['source_kind']=='Reward' and a['source_index']==card['index'] for a in self.d['actions']):continue
   try:
    first=take(start(),card)
    if first['kind']!='CardReward':continue
    rewind()
    r=inference.submit(evaluate,self.net,first['frame_b64'],'reward-'+secrets.token_hex(8),first['step'],-1,True).result()
    lines=[]
    for x in r['actions']:
     a=first['actions'][x['row']]
     if a['verb']=='PickOfferCard':name=str(a['source_index']+1)+'.'+tr(a['source'])
     elif a['source_kind']=='CardRewardAlt':
      alt=first['alternatives'][a['source_index']]
      name=ALT_NAMES.get(alt.upper(),alt)
     else:continue
     lines.append(f"{name} {x['prob']:.2%}")
    scores['R'+str(card['index']+1)]=lines
    if hasattr(self,'publish_picks'):self.publish_picks(scores)
   except Exception as exc:
    if getattr(self,'stale',None) and self.stale():break
    print('抓牌推荐失败',card['index'],repr(exc),file=sys.stderr)
    raise
   finally:
    if not p.ready and p.poll() is None:rewind()
  self.card_cache=scores
  return self.card_cache

 def loot(self):
  while self.d.get('kind')=='Treasure':
   choices=[(i,a) for i,a in enumerate(self.d['actions']) if a['verb'] not in ('DiscardPotion','Skip')]
   if len(choices)!=1:break
   k,a=choices[0]
   if a['verb']=='ChooseOption':
    self.move(k)
    print('自动领取',tr(a['source']))
   elif a['verb'] in ('OpenChest','Proceed'):
    old=self.d['gold'];self.move(k)
    if self.d.get('gold',old)>old:print('宝箱金币 +',self.d['gold']-old)
   else:break
  while self.d.get('kind')=='Reward':
   k=free_reward(self.d)
   if k is None:break
   before=self.d
   a=before['actions'][k]
   if a['verb']=='Proceed':
    self.move(k);break
   item=next(x for x in before['rewards'] if x['index']==a['source_index'])
   self.move(k)
   if item['type']=='GoldReward':print('自动领取金币',f"{self.d.get('gold',before['gold'])-before['gold']:+d}")
   else:print('自动领取',tr(item['desc']))
   if item in (self.d.get('rewards') or []):break
 def display(self,manual=False):
  while not manual:
   if prefs['loot']:self.loot()
   if quick and getattr(self.p,'return_point',None):break
   if not prefs['step'] or self.d.get('kind')!='Map':break
   routes=[(i,a) for i,a in enumerate(self.d['actions']) if a['verb']=='Travel']
   if len(routes)!=1:break
   k,a=routes[0]
   print('唯一路线 →',tr(a['source']))
   self.move(k)
   if combat(self.d) and self.s['auto']:
    self.solve();return
  if self.d.get('evdata') and self.d.get('current','').endswith(' Ancient'):chart(self.d)
  d=self.d
  if d['type']=='result':print({'Win':'胜利……？','Loss':'失败','Lose':'失败','Aborted':'对局中止'}.get(d.get('outcome'),'对局结束'));return
  print(f"{self.s['hero']} A{self.s['level']} · {d['act_index']+1}幕{d['floor']}层 · {d['hp']}/{d['max_hp']} HP · 金{d['gold']} · 搜索{'开' if self.s['auto'] else '关'}")
  if combat(d) and d['kind']=='CardSelect':
   print(tr((d.get('selection') or {}).get('source') or '' ))
  elif combat(d):
   print('T',d['round'],'能量',d['energy'],'格挡',d['block'],join(d['orbs']),join(d['powers']))
   for e in d['enemies']:print(e['idx']+1,monster_name(d,e['name']),e['hp'],'盾',e['block'])
   print(join(d['hand']))
  if not combat(d) and (d['kind'] in ('Event','CardSelect','CardReward','Rest','Shop','Bundle','Confirm') or any('Card' in x['type'] for x in d.get('rewards') or [])):
   compact(d)
  if d['potions']:print('药水',join(d['potions']))
  try:
   r=self.predict(not quick) or {'actions':[{'row':-1,'prob':0}]}
   probs={a['row']:a['prob'] for a in r['actions'] if a['row']>=0}
  except Exception as e:
   print('模型不可用',e)
   if not quick and not d.get('rewards'):show(d);return
   r={'actions':[{'row':-1,'prob':0}]};probs={}
  if "pwin" in r:print(f"SpireNet 胜率 {r['pwin']:.1%} · #{len(self.s['moves'])}")
  elif quick:print(f"SpireNet 胜率 — · #{len(self.s['moves'])}")
  if d['kind']=='Map':chart(d,r if probs else None,numbers=ui_numbers(d) if quick else None)
  ev=d.get('evdata') or {}
  if ev and not quick:
   print(ep.event_title(ev))
   body=ep.event_body(ev)
   if body:print(body)
  if ev and not quick and not prefs['preview']:print('原始选项 · SpireNet 选择概率' if prefs['net'] else '原始选项')
  if ev and not quick and prefs['preview'] and branch_start(self):
   if self.tree is None:self.tree=Tree(self);self.tree.scan()
   else:self.tree.show()
   if self.tree.items and not self.tree.todo and not self.tree.bad and not any(a['verb']=='DiscardPotion' for a in d['actions']):return
  details={i:ep.describe(o) for i,o in ep.options(d)}
  if d.get('rewards'):
   picks=(self.reward_advice() if quick else self.card_preview()) if prefs['net'] else []
   print('按顺序领取 · R编号.牌号')
   for item in d['rewards']:
    n=item['index']
    j=next((j for j,a in enumerate(d['actions']) if a['source_kind']=='Reward' and a['source_index']==n),None)
    pack_picks=picks.get('R'+str(n+1),[]) if isinstance(picks,dict) else []
    if quick and item['type']=='CardReward' and j is not None:
     if (d['floor'],n) not in getattr(self,'folded_packs',set()):
      options=[f'{k}.{tr(c)}' for k,c in enumerate(item['desc'].split(' / '),1)]
      options.extend(ALT_NAMES.get(a.upper(),a) for a in item.get('packActions') or [])
      scores={line.rpartition(' ')[0]:line.rpartition(' ')[2] for line in pack_picks}
      print(f'R{n+1} 抓牌建议',*(name+' '+scores.get(name,'—') for name in options),sep='  ')
      continue
    if not quick and pack_picks and item['type']=='CardReward':
     print(f'R{n+1} 抓牌建议',*pack_picks,sep='  ');continue
    desc=reward_card_name(item)
    if item['type']=='CardReward':desc='  '.join(f'{k}.{tr(c)}' for k,c in enumerate(item['desc'].split(' / '),1))
    title={'SpecialCardReward':'取回卡牌','GoldReward':'金币','RelicReward':'遗物','PotionReward':'药水','CardReward':'选牌'}.get(item['type'],item['type'])
    print('★' if j==r['actions'][0]['row'] else ' ',f'R{n+1}',title,desc,'不可领' if j is None else f'{probs[j]:.1%}' if j in probs else '—')
  for number,i in enumerate(ui_order(d) if quick else range(len(d['actions'])),1):
   a=d['actions'][i]
   if a['source_kind']=='Reward' or (quick and a['verb'] in ('DiscardPotion','UsePotion')):continue
   if d.get('rewards'):
    print('★' if i==r['actions'][0]['row'] else ' ', ('leave 离开' if quick else 'leave 放弃剩余奖励并继续') if a['verb']=='Proceed' else 'A'+str(i+1)+' '+label(a),f'{probs[i]:.1%}' if i in probs else '—');continue
   if d['kind']=='Map' and a['verb']=='Travel':continue
   desc=bundle_label(d,i) if a['source_kind']=='Bundle' else details.get(i) or label(a)+selected_label(d,i)
   if d.get('rest_options') and a['verb']=='ChooseOption':desc=camp_options(d)[a['source_index']]['title']
   if combat(d) and a['verb']=='SelectCard':desc=tr(a['source'])
   if a['source_kind']=='CardRewardAlt':
    alt=alt_id(d,a)
    desc=('包内操作 ' if quick else '')+ALT_NAMES.get(alt,alt)
   print('★' if i==r['actions'][0]['row'] else ' ',number,desc,f"{probs[i]:.1%}" if i in probs else '—')
 def close(self):
  if self.resident:self.resident.terminate()
  if self.sl_spare:self.sl_spare.terminate()
  for name in ('draft_task','advice_task','prediction'):
   task=getattr(self,name,None)
   if task:task.cancel()
  if self.net:inference.submit(reset_history,self.net,self.model_key)
  if self.tree:self.tree.close()
  self.p.terminate()
  for w in self.work:w.terminate()
game=None
progress_pipe=None
quick=False
def compact(d):
 import unicodedata
 def width(t):return sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in t)
 def row(title,cards):
  cards=cards or []
  line=f'{title} {len(cards)}'
  for card,n in Counter(cards).items():
   item=tr(card)+(f'×{n}' if n>1 else '')
   if width(line+'  '+item)>32:print(line);line=item
   else:line+='  '+item
  print(line)
 row('牌组',inventory(d)['cards'].split('  ') if d.get('deck') else [])
 if combat(d):
  row('手牌',d.get('hand'))
  row('抽牌·无序',d.get('draw'))
  row('弃牌',d.get('discard'))
def save_prefs():
 tmp=prefs_file.with_suffix('.tmp')
 tmp.write_text(json.dumps(prefs));tmp.replace(prefs_file)

def set_net(enabled):
 if enabled and not prefs['net']:
  spec=portable.plugin()
  if not spec:raise ValueError('SpireNet 未安装或不完整，请重新解压插件包')
  if spec[0] is None:portable.verify_plugin(spec[1])
 if game and enabled!=prefs['net']:
  if game.tree:game.tree.close();game.tree=None
  for name in ('prediction','advice_task','draft_task'):
   future=getattr(game,name,None)
   if future:future.cancel()
  game.cache=game.prediction_state=game.card_cache=game.advice_state=None
  game.model_key=game.s['seed']+'-net-'+secrets.token_hex(6)
 changed=enabled!=prefs['net']
 prefs['net']=enabled
 if changed:
  if game:game.net=game.reward_worker=None
  if enabled:
   warm_recommendations(game.s if game else profiles.inspect(profile)[0])
   if game:game.net,game.reward_worker=resident_net,resident_worker
  else:shutdown_recommendations()

def settings_values():
 return {k:prefs[k] for k in so.UI_KEYS}

def commit_settings(values,flags):
 if any(type(v)!=bool for v in flags.values()):raise ValueError('开关值无效')
 if 'net' in flags:set_net(flags['net'])
 prefs.update(flags)
 prefs['solver']={k:v for k,v in values.items() if k in so.DEFAULTS or (k.startswith('hp:') and v>=0)}
 prefs['interval']=values['interval']
 save_prefs()

def profile_settings(args):
 values=dict(prefs.get('solver',{}),interval=prefs['interval'],auto=prefs.get('auto',True))
 if args:
  changes=json.loads(args[0])
  flags={k:changes.pop(k) for k in (*so.UI_KEYS,'auto') if k in changes}
  values.update(changes)
  so.validate(values,[])
  commit_settings(values,flags)
 return dict(values,auto=prefs.get('auto',True),**settings_values())

def pick_id(a):
 return a['source_index'],a['source']

def pick_targets(d,commands):
 pick=d['deck_pick']
 targets=[]
 order=ui_order(d)
 for cmd in commands:
  if not cmd.isdecimal() or not 1<=int(cmd)<=len(order):raise ValueError('选牌编号无效')
  i=order[int(cmd)-1]
  a=d['actions'][i]
  if a['verb']!='SelectCard' or commands.count(cmd)>pick['counts'][i]:raise ValueError('选牌数量无效')
  targets.append(pick_id(a))
 return targets

def pick_row(d,target):
 if d.get('deck_pick'):
  for i,a in enumerate(d['actions']):
   if a['verb']=='SelectCard' and pick_id(a)==target:return i
 raise ValueError('选牌状态已变化')

def draft_frame(worker,src,state,root,targets):
 moves=state["moves"]
 worker.warm()
 with worker.lock:
  p=worker.p
  if worker.closed or not p:raise ValueError('选牌预览不可用')
  try:
   d=restore_at(p,src,moves,sig(root),ready=True)
   if d.get('deck_pick')!=root['deck_pick']:raise ValueError('选牌状态已变化')
   for target in targets:d=read(p,pick_row(d,target))
   if not d.get('deck_pick') or len(d['deck_pick']['picked'])!=len(root['deck_pick']['picked'])+len(targets):
    raise ValueError('选牌状态已变化')
   read_raw(p,-1)
   return d
  except Exception:
   p.terminate();worker.p=None
   raise

def draft_scores(g,root,src,state,targets):
 if g.d is not root:return {'expired':True}
 d=draft_frame(g.reward_worker,src,state,root,targets) if targets else root
 if g.d is not root:return {'expired':True}
 def peek():
  return g.net.result().infer(req_id=1,game=getattr(g,'model_key',g.s['seed']),
    frame_bytes=base64.b64decode(d['frame_b64']),prev_action=-1,peek=True)
 result=inference.submit(peek).result()
 numbers=ui_numbers(root)
 commands={pick_id(a):numbers[i] for i,a in enumerate(root['actions']) if a['verb']=='SelectCard'}
 scores={}
 for rank,x in enumerate(result['actions']):
  if x['row']<0:continue
  a=d['actions'][x['row']]
  if a['verb']=='SelectCard':cmd=commands.get(pick_id(a))
  elif a['verb']=='ConfirmSelection':cmd='ok'
  else:cmd=next((numbers.get(i) for i,b in enumerate(root['actions']) if a==b),None)
  if cmd:scores[cmd]=[f"{x['prob']:.1%}",rank==0]
 return dict(win=f"{result['pwin']:.1%}" if 'pwin' in result else '—',scores=scores)

def draft_request(g,args):
 if not g or not prefs['net'] or not g.d.get('deck_pick') or sig(g.d)!=args[1]:return {'expired':True}
 if args[0]=='draft-poll':
  if getattr(g,'draft_id',None)!=args[2]:return {'expired':True}
  return g.draft_task.result() if g.draft_task.done() else None
 targets=pick_targets(g.d,args[2:])
 if len(targets)+len(g.d['deck_pick']['picked'])>=g.d['deck_pick']['max']:return {'expired':True}
 if not g.reward_worker:g.reward_worker=recommendations(g.s)
 if g.net is None:g.net=advisor(g.s['hero'])
 if getattr(g,'draft_task',None):g.draft_task.cancel()
 g.draft_id=secrets.token_hex(10)
 g.draft_task=pool.submit(draft_scores,g,g.d,checkpoint_of(g.p),dict(g.s,moves=list(g.s['moves'])),targets)
 return {'id':g.draft_id}

def commit_pick(g,stamp,commands):
 d=g.d
 pick=d.get('deck_pick')
 if not pick or sig(d)!=stamp or not commands:return False
 total=len(pick['picked'])+len(commands)
 if not pick['min']<=total<=pick['max']:return False
 try:
  for target in pick_targets(d,commands):g.move(pick_row(g.d,target))
 except ValueError:return False
 after=g.d.get('deck_pick')
 if after and len(after['picked'])==total:
  confirm=next((i for i,a in enumerate(g.d['actions']) if a['verb']=='ConfirmSelection'),None)
  if confirm is not None:g.move(confirm)
 return True

def command(args):
 global game
 cmd=args[0] if args else 'status'
 if cmd in ('launch','abandon','resume'):
  state,stamp=profiles.inspect(profile)
  if len(args)<2 or args[1]!=stamp:raise ValueError('存档已更新，请返回主菜单刷新')
  if cmd=='abandon':
   if not state or state.get('ended'):raise ValueError('没有可放弃的对局')
   import shutil
   shutil.copyfile(file,room_dir()/('abandoned-'+str(time.time_ns())+'.json'))
   end=dict(dread_counts=profiles.streaks(state,profile,True),mode=state.get('mode'),seeded=state.get('seeded'))
   if profiles.tracks(profile) and not end['seeded'] and end['mode']!='custom':
    # Finish mutates engine progress. Retire the consumed host even on failure.
    live=(game is not None and getattr(game,'saved_stamp',None)==stamp
          and game.p.poll() is None and game.d.get('type')=='decision'
          and game.p.action_count==len(state['moves']))
    proc=game.p if live else take_episode(state,stamp)[0]
    try:
     print('abandon-progress',file=proc.stdin,flush=True)
     profiles.stage_progress(profile,end,read_raw(proc))
    finally:
     if live:
      game.close()
      game=None
     else:proc.terminate()
   end['ended']=True
   tmp=file.with_suffix('.tmp');tmp.write_text(json.dumps(end));tmp.replace(file)
   apply_progress(end)
   if game:game.close();game=None
   discard_resume()
   print('已放弃');return
  if cmd=='launch':
   args=['new',*args[2:]];cmd='new'
  elif not state or state.get('ended'):raise ValueError('没有可继续的对局')
  else:cmd='status'
 if cmd=='solver-save':
  if not game or len(args)!=3 or args[1]!=sig(game.d):
   print('局面已变化，设置未保存');return
  game.save_solver(json.loads(args[2]));return
 setting=cmd in ('net','interval')
 if setting:
  value=args[1] if len(args)==2 else ''
  if cmd=='interval':
   if value not in ('3','5','10','20','30'):print('interval 3/5/10/20/30');return
   prefs['interval']=int(value)
  else:
   if value not in ('toggle','on','off'):print('net on/off/toggle');return
   enabled=not prefs['net'] if value=='toggle' else value=='on'
   set_net(enabled)
  save_prefs()
  cmd='status'
 if quick and (cmd in ('preview','paths','more') or re.fullmatch('[PpLl][0-9]+',cmd)):
  if game:game.display()
  return
 if cmd in ('auto','preview'):
  configure(args[1:] if cmd=='auto' or len(args)==1 else ['preview',*args[1:]])
  if game and not prefs['preview'] and game.tree:game.tree.close();game.tree=None
  return
 if not prefs['preview'] and (cmd in ('paths','more') or re.fullmatch('[PpLl][0-9]+',cmd)):
  print('事件预演已关闭，输入 preview on 开启');return
 if cmd=='sl':
  if not game:
   if not file.exists():print('没有存档');return
   game=resume_game()
  if len(args)>1 and args[1]!=str(len(game.s['moves'])):print('局面已改变，请刷新后重试');return
  game.restart_room();return
 if game and cmd=='d':compact(game.d);return
 if quick and cmd=='freeze':
  if game and game.pending and len(args)==2:game.freeze(args[1])
  elif game and game.preview:game.report()
  else:print('当前无可冻结方案')
  return
 if game and game.pending is not None and cmd!='new':
  if quick and cmd=='execute':
   game.solve(0);return
  if cmd in ['off','cancel']:
   game.cancel()
   if cmd=='off':game.s['auto']=False;game.persist()
   print('已取消，主局未推进');return
  if cmd=='execute':
   if game.offered:
    plan=game.offered
    game.cancel();game.set_plan(plan);game.execute();return
   if game.pending.done():game.solve(0,report=False)
   else:print('No executable winning candidate yet');return
   if game.preview:game.execute()
   return
  if cmd not in ['status','wait']:print('搜索待确认，请先 wait 或 cancel');return
  game.solve(timeout=prefs['interval'] if cmd=='wait' else 0);return

 if cmd=='new':
  hero=args[1].upper() if len(args)>1 else 'IRONCLAD'
  level=int(args[2]) if len(args)>2 else 0
  mode=args[4] if len(args)>4 else 'standard'
  mods=args[5].split(',') if len(args)>5 else []
  seeded=len(args)>3 and args[3]!='-'
  seed=args[3].upper() if seeded else secrets.token_hex(6).upper()
  if hero not in 'DEFECT IRONCLAD SILENT REGENT NECROBINDER FOOL'.split() or not 0<=level<=10 or not re.fullmatch('[A-Z0-9]{1,16}',seed):raise ValueError('角色、进阶或种子无效')
  ids,levels=profiles.progress(profile)
  if hero not in levels or level>levels[hero]:raise ValueError('当前档位未解锁此角色或进阶')
  profiles.check_mode(mode,ids,level,mods)
  if seeded and 'CUSTOM_AND_SEEDS_EPOCH' not in ids:raise ValueError('未解锁指定种子')
  candidate=Game(dict(seeded=seeded,dread_counts=profiles.streaks(profiles.inspect(profile)[0],profile,True),legacy_travel=-1,elapsed=0,mode=mode,mods=mods,hero=hero,level=level,seed=seed,profile=profile,auto=prefs.get("auto",True),moves=[]))
  try:
   if file.exists():
    import shutil
    shutil.copyfile(file,room_dir()/('before-new-'+str(time.time_ns())+'.json'))
   candidate.persist()
  except Exception:candidate.close();raise
  if game:game.close()
  discard_resume()
  game=candidate
  print(seed)
 if not game:
  if not file.exists():print('new DEFECT 10 [seed]');return
  saved=json.loads(file.read_text())
  if saved.get('ended') and not (args==['status'] and saved.get('moves') and saved.get('hero')):print('暂无对局，请开始新游戏');return
  game=resume_game(args[1] if args and args[0]=='resume' else None)
  if quick and cmd=='status' and game.s['auto'] and turn_setup(game.d):
   game.solve()
   return
 g=game;d=g.d
 if quick and cmd in ('back','leave'):
  if len(args)>1 and args[1]!=str(len(g.s['moves'])):print('过期编号，未执行')
  elif cmd=='back':g.return_room()
  elif d.get('kind') in RETURN_ROOMS:
   i=next((i for i,a in enumerate(d['actions']) if a['verb']=='Proceed'),None)
   if i is not None:g.move(i)
  g.display(manual=True);return
 if d['type']=='result':g.display();return
 if args and args[0]=='resume' and not g.preview:
  if combat(d) and g.s['auto']:g.solve()
  else:g.display(manual=True)
  return
 if quick and cmd=='deck-confirm':
  if not commit_pick(g,args[1],args[2:]):print('选牌状态已变化，请重新选择')
  g.display(manual=True);return
 if cmd=='packalt':
  n=int(args[1])-1
  item=next((x for x in d.get('rewards') or [] if x['index']==n and x['type']=='CardReward'),None)
  i=next((i for i,a in enumerate(d['actions']) if a['source_kind']=='Reward' and a['source_index']==n),None)
  if not item or i is None or args[3]!=str(len(g.s['moves'])):
   print('卡包已变化，请重新选择');g.display();return
  g.move(i)
  j=next((j for j,a in enumerate(g.d.get('actions',[])) if a['source_kind']=='CardRewardAlt' and alt_id(g.d,a)==args[2]),None)
  if j is None:print('选项已变化，请在打开的卡包中重新选择')
  else:
   g.move(j)
   if args[2]=='SKIP' and item in (g.d.get('rewards') or []):
    g.folded_packs=getattr(g,'folded_packs',set())|{(d['floor'],n)}
  g.display();return
 if cmd=='belt':
  i=int(args[1])
  if len(args)!=3 or args[2]!=sig(d) or combat(d) or not 0<=i<len(d['actions']) or d['actions'][i]['verb'] not in ('DiscardPotion','UsePotion'):
   print('药水操作已过期，请重新选择');return
  g.move(i);g.display();return
 if re.fullmatch('[Ll][0-9]+',cmd):ep.follow(g,cmd.upper());return
 if cmd in ['paths','more']:
  if not branch_start(g):print('当前没有可预演事件或选牌');return
  compact(d)
  if g.tree is None:g.tree=Tree(g);g.tree.scan()
  elif cmd=='more':g.tree.scan()
  else:g.tree.show()
  return
 if re.fullmatch('[Pp][0-9]+',cmd):
  if not g.tree:print('请先 paths');return
  g.tree.choose(int(cmd[1:]));return
 if cmd=='map':chart(d,g.predict(not quick),numbers=ui_numbers(d) if quick else None);return
 if cmd=='d':compact(d);return
 if cmd=='deck':
  items=inventory(d);print(items['cards'],items['gear']);return
 if cmd=='piles':print('抽',join(d['draw']),'弃',join(d['discard']));return
 if d.get('rewards') and re.fullmatch('[Aa][0-9]+',cmd):
  i=int(cmd[1:])-1
  if 0<=i<len(d['actions']) and d['actions'][i]['verb']=='DiscardPotion':g.move(i)
  g.display();return
 if d.get('rewards') and cmd=='leave':
  i=next((i for i,a in enumerate(d['actions']) if a['verb']=='Proceed'),None)
  if i is not None:g.move(i)
  g.display();return
 if d.get('rewards') and cmd.isdecimal():
  if len(args)>1 and args[1]!=str(len(g.s['moves'])):print('步号过期，未执行');g.display();return
  if not quick:g.take([cmd]);return
  args=['take','R'+cmd];cmd='take'
 if cmd=='take' or re.fullmatch(r'[rR]\d+(?:[.]\d+)?',cmd):
  tokens=args[1:] if cmd=='take' else args
  if tokens and tokens[0].startswith('@'):
   if tokens[0]!='@'+str(len(g.s['moves'])):print('步号过期，未执行');g.display();return
   tokens=tokens[1:]
  if quick and len(tokens)==1 and re.fullmatch(r'[rR]?\d+',tokens[0]):
   pack=(d['floor'],int(tokens[0].lstrip('rR'))-1)
   if any(x['type']=='CardReward' and x['index']==pack[1] for x in d.get('rewards') or []):
    if pack not in getattr(g,'folded_packs',set()):g.display(manual=True);return
   if pack in getattr(g,'folded_packs',set()):
    g.folded_packs.remove(pack)
    g.display(manual=True);return
  g.take(tokens);return
 if cmd=='execute':g.execute();return
 if cmd in ['status','wait'] and g.preview:g.report();return
 if cmd=='wait':print('没有待确认搜索');return
 if cmd in ['cancel','off']:
  g.cancel()
  if cmd=='off':g.s['auto']=False;g.persist()
  print('已取消，主局未推进');return
 if cmd=='on':g.s['auto']=cmd=='on';g.persist()
 elif cmd in ['solve','hint']:g.solve();return
 elif cmd.isdecimal() or cmd=='best':
  if len(args)>1 and int(args[1])!=len(g.s['moves']):print('过期编号，未执行');g.display();return
  if cmd=='best' and not prefs['net']:print('SpireNet 已关闭');return
  k=int(cmd)-1 if cmd!='best' else g.predict()['actions'][0]['row']
  if quick and cmd.isdecimal():
   order=ui_order(d)
   if not 0<=k<len(order):print('无效编号');g.display(manual=True);return
   k=order[k]
   if d['actions'][k]['verb'] in ('DiscardPotion','UsePotion'):g.display(manual=True);return
  g.move(k)

 if g.s['auto'] and combat(g.d) and (cmd=='on' or cmd.isdecimal() or cmd=='best'):g.solve();return
 g.display(manual=setting or cmd=='on')
def watch_terminals():
 # Queue cleanup behind any in-flight operation. Recheck on the server thread.
 while True:
  time.sleep(1)
  if portable.attached(slot):continue
  try:
   with Client(pipe,family='AF_PIPE') as client:
    client.send_bytes(b'["stop-idle"]')
    if client.recv_bytes()==b'OK':return
  except (EOFError,OSError):return

if sys.argv[1:] == ['serve'] and os.environ.get('SPIRE_CHILD')=='1':
 with Listener(pipe,family='AF_PIPE') as listener:
  if os.getenv('SPIRE_MANAGED')=='1':
   threading.Thread(target=watch_terminals,daemon=True).start()
  while True:
   with listener.accept() as c:
    try:args=json.loads(c.recv_bytes(65536))
    except (EOFError,OSError):continue
    if args==['stop-idle']:
     if portable.attached(slot):
      c.send_bytes(b'busy');continue
     args=['stop']
    if args==['ui','language']:
     c.send_bytes(language.LANG.encode());continue
    if len(args)==3 and args[:2]==['ui','preload-hero']:
     preload_hero(args[2])
     c.send_bytes(b'OK');continue
    if args in (['ui','preheat'],['ui','preheat-new']):
     try:preheat(args[1]=='preheat-new')
     except Exception:traceback.print_exc(file=sys.stderr)
     c.send_bytes(b'OK');continue
    if args==['stop']:
     discard_resume()
     if standby is not None:standby.add_done_callback(dispose_spare)
     if game:game.close()
     shutdown_recommendations()
     c.send_bytes(b'OK');break
    quick=args[:1]==['ui']
    progress_pipe=c if quick and args[-1:]==['@stream'] else None
    if progress_pipe is not None:args.pop()
    if quick:args=args[1:]
    if quick and args[:1]==['profile-settings']:
     try:payload=profile_settings(args[1:])
     except Exception as exc:payload={'error':str(exc)}
     try:c.send_bytes(json.dumps(payload).encode())
     except OSError:pass
     continue
    if quick and args[:1]==['live-frame']:
     payload={'expired':True}
     if game and game.pending and args[1:]==[game.live_id]:
      payload={'done':True} if game.poll_ready() else game.live_frame()
     try:c.send_bytes(json.dumps(payload).encode())
     except OSError:pass
     continue
    if quick and args[:1] in (['draft-score'],['draft-poll']):
     try:payload=draft_request(game,args)
     except Exception as exc:
      traceback.print_exc(file=sys.stderr)
      payload={'error':str(exc)}
     try:c.send_bytes(json.dumps(payload).encode())
     except OSError:pass
     continue
    if args[:1]==['scores']:
     try:payload=game.score_update(args[1]) if game else {'expired':True}
     except Exception as exc:payload={'error':str(exc)}
     try:c.send_bytes(json.dumps(payload).encode())
     except OSError:pass
     continue
    if args[:1]==['advice']:
     if len(args)>1:
      payload=game.advice_update(args[1]) if game and prefs['net'] else {'expired':True}
     elif game and prefs['net'] and getattr(game,'advice_state',None) is game.d:
      payload=game.partial_picks if game.advice_task.done() else None
     else:payload=[]
     c.send_bytes(json.dumps(payload).encode());continue
    prior_game_id=id(game)
    prior_step=len(game.s['moves']) if game else 0
    out=io.StringIO()
    with redirect_stdout(out):
     try:command(args)
     except Exception:traceback.print_exc(file=out)
    if quick and args[:1] not in (['deck'],['d'],['auto'],['preview'],['map']) and game and game.d.get('type')=='decision':
     meta=dict(chain=profiles.chain(game.s) if game.s.get('mode')=='dread' else None,can_restart=game.can_restart(),solver=dict(game.solver_values(),**settings_values()),stamp=sig(game.d),slot_ids=game.d.get('slots') or [],held=join(game.d.get('relics')),net=prefs['net'],interval=prefs['interval'],search=game.s['auto'],step=len(game.s['moves']),slots=[tr(x) if x else None for x in game.d.get('slots') or []],kind=game.d.get('kind'))
     if getattr(game.p.journal,'battle',None):
      meta['battle']=game.p.journal.battle
     meta['return_room']=bool(getattr(game.p,'return_point',None) and game.d.get('kind')=='Map')
     meta['can_leave']=game.d.get('kind') in RETURN_ROOMS and any(a['verb']=='Proceed' for a in game.d['actions'])
     if prefs['net'] and game.prediction_state is game.d and (game.cache is None or (game.tree and game.tree.estimates)):
      meta['ticket']=game.ticket
     if game.pending and game.live_id:meta['live']=game.live_frame()
     if game.preview:
      meta['health']=solver_health(game.d,game.preview)
      meta['plan_state']='已冻结' if game.frozen else '搜索完成'
      if game.timing:meta['timing']=game.timing.snapshot()
     if getattr(game,'advice_state',None) is game.d:meta['advice_id']=game.advice_id
     if game.d.get('rest_options'):meta['camp']=camp_options(game.d)
     meta.update(inventory(game.d))
     if combat(game.d) and (live:=game.d.get('live_powers')):
      meta['power_groups']=[(profiles.HEROES.get(game.s['hero'],game.s['hero']),live['self'])]+[
       (str(i)+'  '+monster_name(game.d,e['name']),e['powers']) for i,e in enumerate(live['foes'],1)]
     if id(game)==prior_game_id and meta['step']>prior_step and args[:1] not in (['sl'],['resume'],['launch']):
      journal=getattr(game.p,'journal',None)
      meta['changes']=[event[1:] for event in getattr(journal,'notices',()) if prior_step<event[0]<=meta['step']]
     pick=game.d.get('deck_pick')
     if pick:
      actions=game.d['actions']
      indices=game.d['card_indices']
      numbers=ui_numbers(game.d)
      options=[dict(cmd=numbers[i],index=indices[i],count=pick['counts'][i],name=tr(a['source'])) for i,a in enumerate(actions) if a['verb']=='SelectCard']
      if pick['max']>1 or pick['kind'].startswith('Deck') or (options and all(x['index']>=0 for x in options)):
       meta['deck_pick']=dict(pick,prompt=pick.get('prompt') or '',options=options,picked=[tr(c) for c in pick['picked']],
          verbs={numbers[i]:actions[i]['verb'] for i in numbers})
     shop=game.d.get('shop')
     if shop:
      meta['shop']=dict(shop,slots=[dict(x,name=tr(x['name']) if x['name'] else None) for x in shop['slots']])
     ev=game.d.get('evdata')
     if ev and game.d.get('kind')=='Event':
      numbers=ui_numbers(game.d)
      native={numbers[i]:opt['formatted'] for i,opt in ep.options(game.d)
              if i in numbers and 'more' in (opt.get('formatted') or {})}
      meta['event']=dict(title=ep.event_title(ev),body=ep.event_body(ev),tips=native)
     try:meta['sphere']=sphere_view(game)
     except Exception:traceback.print_exc(file=sys.stderr)
     meta['forecasts']=forecast(game)
     if hasattr(game.p,'journal') and game.d.get('map'):
      meta['past'],meta['chart']=game.p.journal.render()
      meta['act_index']=game.p.journal.act
      if act_labels:=game.act_names():meta['act_names']=act_labels
      meta['archives']=game.p.journal.archives
     meta['belt']=[]
     if not combat(game.d) and game.pending is None:
      scores=(game.cache or {}).get('actions',[])
      probs={x['row']:x['prob'] for x in scores}
      for i,a in enumerate(game.d.get('actions',[])):
       if a['verb'] not in ('DiscardPotion','UsePotion'):continue
       target=tr(a.get('target'))
       meta['belt'].append(dict(slot=a['source_index'],discard=a['verb']=='DiscardPotion',target=target,
         prob=f'{probs[i]:.1%}' if i in probs else '—',best=bool(scores and scores[0]['row']==i),
         command=f"belt {i} {meta['stamp']}"))
     out.write('\n@view '+json.dumps(meta)+'\n')
    elif quick and game and game.d.get('type')=='result':
     j=game.p.journal
     result=dict(unlocks=game.s.get("unlocks",[]),ascensions=game.s.get("ascensions",{}),score=game.s.get('settlement') or game.d.get('settlement'),outcome=game.d.get('outcome'),hero=game.s['hero'],level=game.s['level'],seed=game.s.get('seed'),fights=j.fights)
     meta=dict(chain=profiles.chain(game.s) if game.s.get('mode')=='dread' else None,result=result,can_restart=False,search=game.s['auto'],net=prefs['net'])
     if hasattr(j,'d'):
      d=j.d
      result.update({k:d.get(k) for k in ('floor','hp','max_hp','gold')})
      meta.update(inventory(d),slots=[tr(x) if x else None for x in d.get('slots') or []])
      if j.rooms:
       meta['past'],meta['chart']=j.render(finished=True)
       meta.update(act_index=j.act,archives=j.archives)
       if act_labels:=game.act_names():meta['act_names']=act_labels
     out.write('\n@view '+json.dumps(meta)+'\n')
    if game:
     try:game.export_room()
     except OSError as e:print(e,file=sys.stderr)
    try:c.send_bytes(out.getvalue().encode())
    except OSError:pass
else:
 def request(args):
  for i in range(100):
   try:c=Client(pipe,family='AF_PIPE');break
   except FileNotFoundError:
    if i==0:
     with open(slot+'.log','a') as log:subprocess.Popen(portable.command('mobile')+['serve'],stdin=subprocess.DEVNULL,stdout=log,stderr=log,env=dict(os.environ,SPIRE_CHILD='1'),creationflags=0x08000000)
    time.sleep(.1)
  with c:
   c.send_bytes(json.dumps(args).encode());return c.recv_bytes().decode()



 if __name__!='__main__':pass
 elif sys.argv[1:] == ['tui']:
  from tower_ui import Tower
  portable.isolate_cpu(frontend=True)
  Tower(request).run()
 elif sys.argv[1:] == ['interactive']:
  from console_play import play
  play(request)
 else:print(request(sys.argv[1:]))
