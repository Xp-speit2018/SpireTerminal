"""One encoder per live game. Speculative frames never commit tracker changes."""
import copy,json
from pathlib import Path
import spire_cpu
import numpy as np
from spire_cpu import schema
from spire_cpu.ux_guard import UXGuard
from spire_cpu.proto import parse_frame
from spire_cpu.tokenize import Tokenizer,TokenizerConfig
from spire_cpu.vocab import Vocab
from spire_cpu.removal import load_rule
from spire_cpu.history import PublicHistory
from spire_cpu.cycle import CycleBan,CycleStatus

class Encoder:
    def __init__(self,hero):
        if not hero.isascii() or not hero.isalpha():raise ValueError(hero)
        folder=Path(spire_cpu.__file__).parent/hero.upper()
        cfg=json.loads((folder/'config.json').read_text('utf8'))
        cfg['token_buckets']=tuple(cfg['token_buckets'])
        tc=TokenizerConfig(**cfg)
        vocab=Vocab.load(folder/'vocab.json')
        self.guard=UXGuard(vocab,schema)
        self.guard.curse_card_ids.update(json.loads((folder/'curses.json').read_bytes()))
        self.response=None
        self.tok=Tokenizer(vocab,tc)
        removal=load_rule(vocab,folder/'ratings.json') if tc.removal_rule else None
        self.cycle=CycleBan(vocab,commit_select=tc.commit_select,removal=removal,mode=tc.rules_mode,
            mask_dominated_potion_discard=tc.mask_dominated_potion_discard,
            mask_reward_relic_before_card=tc.mask_reward_relic_before_card) if tc.cycle_ban else None
        self.history=PublicHistory(self.tok.width) if tc.public_history else None
        self.pending=None
        self.last=None

    def reset(self):
        self.guard.clear_all()
        self.response=None
        if self.cycle is not None:self.cycle.clear()
        if self.history is not None:self.history.clear()
        self.pending=None
        self.last=None

    def encode(self,frame_bytes,prev_action=-1,*,peek=False,prev_step_id=None):
        frame=parse_frame(frame_bytes)
        if not peek and self.pending and prev_action<0 and self.last[0]==frame_bytes:
            return {k:v.copy() for k,v in self.last[1].items()}
        enc=self.tok.encode_batch([frame],sort=True)
        sample=enc.samples()[0]
        cyc=copy.copy(self.cycle)
        hist=copy.deepcopy(self.history)
        if cyc is not None:
            cyc.observed=None
            cyc=cyc.fork()
            if peek:
                cyc.active_bans=()
                cyc.status=CycleStatus()
                cyc.rule_row=cyc.rule_class=None
            else:cyc.observed=self.cycle.observed
        if self.pending and not peek:
            pf,ps=self.pending
            if (0<=prev_action<pf.n_actions and pf.episode_id==frame.episode_id
                    and (prev_step_id is None or prev_step_id==pf.step_id)
                    and (cyc is None or prev_action not in cyc.active_bans)):
                if cyc is not None:cyc.record(pf,prev_action)
                if hist is not None:hist.record(pf,ps,prev_action)
            else:
                if cyc is not None:cyc.clear()
                if hist is not None:hist.clear()
        if hist is not None:enc.history[0]=hist.observe(frame)
        if cyc is not None:
            cyc.observed=None
            cyc.observe(frame,sample)
        batch=self.tok.collate_encoded(enc,0,1)
        if not peek:
            self.history=hist
            self.last=bytes(frame_bytes),{k:v.copy() for k,v in batch.items()}
            self.cycle=cyc
            self.pending=frame,sample
        return batch

    def recommend(self,model,frame,raw,prev_action=-1,*,peek=False,prev_step_id=None):
        if not peek and self.response and prev_action<0 and self.response[0]==raw:
            return self.response[1]
        # Commit state only after inference and guard evaluation succeed.
        trial=copy.copy(self)
        guard=trial.guard=copy.copy(self.guard)
        guard._ep={key:state.clone() for key,state in self.guard._ep.items()}
        guard.stats=copy.deepcopy(self.guard.stats)
        if self.pending and not peek:
            pf,_=self.pending
            floor=int(schema.G.TOTAL_FLOOR)
            if pf.episode_id!=frame.episode_id or frame.gvals[floor]<pf.gvals[floor]:
                guard.reset_env(0)
            elif (prev_step_id is None or prev_step_id==pf.step_id) and 0<=prev_action<pf.n_actions:
                guard.observe_action(0,pf,prev_action)
        batch=trial.encode(raw,prev_action,peek=peek,prev_step_id=prev_step_id)
        out=model.predict(batch)
        n=frame.n_actions
        scores=np.where(batch['act_mask'][0,:n],out['logits'][0,:n],-np.inf)
        def preinfer(pre,index):
            enc=self.tok.encode_batch([pre],sort=True)
            if trial.history is not None:
                hist=trial.history.fork()
                hist.record(frame,self.tok.encode_batch([frame],sort=True).samples()[0],index)
                enc.history[0]=hist.observe(pre)
            return model.predict(self.tok.collate_encoded(enc,0,1))['logits'][0,:pre.n_actions]
        decision=guard.evaluate(0,frame,scores,orig_action=int(scores.argmax()),peek=peek,
                                observe=False,preinfer_fn=preinfer)
        scores[list(decision.extra_banned)]=-np.inf
        legal=np.isfinite(scores)
        if not legal.any():raise ValueError('No legal action')
        weights=np.exp(scores-scores.max())
        if decision.event=='poison_lethal':
            weights.fill(0)
            weights[decision.chosen]=1
        probs=weights/weights.sum()
        actions=[dict(row=i,prob=float(probs[i]),banned=not bool(legal[i])) for i in range(n)]
        actions.sort(key=lambda a:(a['banned'],-a['prob'],-scores[a['row']],a['row']))
        result=dict(actions=actions,pwin=float(1/(1+np.exp(-float(out['win'].item())))),
                    ux_guard_event=decision.event,ux_guard_reason=decision.reason)
        if not peek:
            trial.response=raw,result
            self.__dict__.update(trial.__dict__)
        return result
