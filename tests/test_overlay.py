import asyncio
from test_refresh import Probe
import tower_ui as t
async def test():
    app=Probe(lambda a:'')
    async with app.run_test(size=(125,42)) as p:
        await app.show_rows(t.solver_panel('Test · CombatSolver 当前最佳 · 预计胜利 · 第2回合 · HP 90→85 · 未用药 · 未执行',True))
        for i in range(1,3):
            await app.query_one('#potions').mount(t.Slot(i-1,'Potion',[]))
        await p.press('slash')
        for width in (125,124,122,120,112,106,100,90):
            await p.resize_terminal(width,42)
            await p.pause(.1)
            menu=app.query_one('#commands')
            # Position a lower widget edge in the middle of the second CJK glyph.
            edge=menu.region.x+19
            app.query_one('#left').styles.width=edge
            await p.pause(.1)
            strips=app.screen._compositor.render_strips()
            for cmd,label in [('execute','采用并执行'),('solve','重新求解'),('cancel','取消方案')]:
                line=next(s.text for s in strips if '/'+cmd+' ' in s.text)
                assert t.ui(label) in line,(width,line)
if __name__=='__main__':asyncio.run(test())
