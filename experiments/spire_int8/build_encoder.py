"""Build a standalone NumPy encoder from a locally installed advisor."""
import ast,ctypes,json,shutil,sys
from pathlib import Path
from dataclasses import asdict
dll=ctypes.WinDLL(r'C:\Windows\System32\msvcp140.dll')
import torch,infer
from spire.tokenize import TokenizerConfig

root=Path(sys.argv[1])
dest=Path('build/tokenizer/spire_cpu')
dest.mkdir(parents=True,exist_ok=True)
src=root/'server/spire'
guard=(src.parent/'ux_guard.py').read_text('utf8').replace('from spire.proto import','from .proto import')
(dest/'ux_guard.py').write_text(guard,encoding='utf8')
for name in ('__init__','proto','schema','vocab','history','cycle','removal'):
    shutil.copyfile(src/(name+'.py'),dest/(name+'.py'))
rules=ast.parse((src/'rules.py').read_text('utf8'))
modes=next(n for n in rules.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='RULES_MODES')
(dest/'rules.py').write_text(ast.unparse(modes)+'\n',encoding='utf8')
class NumpyOnly(ast.NodeTransformer):
    def visit_Call(self,n):
        if ast.unparse(n.func)=='torch.from_numpy':return self.visit(n.args[0])
        return self.generic_visit(n)
tree=ast.parse((src/'tokenize.py').read_text('utf8'))
tree.body=tree.body[:next(i for i,n in enumerate(tree.body) if getattr(n,'name','')=='batch_to')]
tree.body=[n for n in tree.body if not (isinstance(n,ast.Import) and n.names[0].name=='torch' or isinstance(n,ast.ImportFrom) and n.module=='torch')]
code=ast.unparse(NumpyOnly().visit(tree)).replace('Batch = dict[str, Tensor]','Batch = dict[str, np.ndarray]')
if 'torch.' in code:raise RuntimeError('Unexpected torch dependency')
(dest/'tokenize.py').write_text(code+'\n',encoding='utf8')
for f in sorted((root/'models').glob('*.pt')):
    hero=f.stem.split('-')[0]
    extra=torch.load(f,map_location='cpu',weights_only=True)['extra']
    vocab,path,catalog,_=infer.resolve_vocab_and_catalog(f,extra,root/'vocab')
    cfg=dict(extra['tokenizer'])
    folder=dest/hero
    folder.mkdir(exist_ok=True)
    shutil.copyfile(path,folder/'vocab.json')
    if cfg.get('removal_rule'):
        ratings=infer.resolve_removal_ratings(f,vocab,str(cfg.get('removal_ratings','')),root/'vocab')
        shutil.copyfile(ratings,folder/'ratings.json')
        cfg['removal_ratings']='ratings.json'
    else:cfg['rules_mode']='mask'
    from ux_guard import UXGuard
    import spire.schema as schema
    curses=UXGuard(vocab,schema,catalog=catalog).curse_card_ids
    (folder/'curses.json').write_text(json.dumps(sorted(curses)))
    config=infer._build_dataclass(TokenizerConfig,cfg)
    (folder/'config.json').write_text(json.dumps(asdict(config)),encoding='utf8')
    print(hero,config.public_history,config.cycle_ban,config.rules_mode)
