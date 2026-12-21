"""Run non-game integration tests with generated placeholders."""
import json,sys,runpy,tempfile,os
from pathlib import Path
import game_cache,portable
with tempfile.TemporaryDirectory() as folder:
    root=Path(folder)
    game_cache.resources=lambda:root
    game_cache.descriptions=lambda lang:root
    os.environ['SPIRE_LANG']='zhs'
    tables={g:{} for g in 'cards epochs potions relics monsters encounters events ancients acts powers modifiers characters enchantments rest_site_ui gameplay_ui'.split()}
    tables['relics']['TOY_BOX.waxRelicPrefix']='Wax {Title}'
    tables['gameplay_ui'].update(RELIC_IS_MELTED='Melted',RELIC_USED_UP='Used')
    vocab=json.loads((portable.RESOURCES/'host/export115/vocab.json').read_bytes())
    for cat in ['card','relic','potion']:
        for code in vocab['categories'][cat]['entries']:
            if code:tables[cat+'s'][code+'.title']='Mock '+code
    (root/'zhs.json').write_text(json.dumps(tables))
    (root/'items.jsonl').write_text(json.dumps(dict(cards=[dict(id=k,info=dict(text='Base'),upgraded=dict(text='Upgrade')) for k in ['ZAP','DUALCAST']],potions=[],relics=[])))
    (root/'upgrades.jsonl').write_text('')
    for test in sys.argv[1:]:
        runpy.run_path(str(Path(__file__).with_name('test_'+test+'.py')),run_name='__main__')
