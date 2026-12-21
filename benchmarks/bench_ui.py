"""Windows: runtime/python.exe -I -B -X utf8 benchmarks/bench_ui.py
Set BENCH_SUBMIT=1 for Enter-to-feedback, BENCH_MASK for a two-CPU mask,
N for sample count and SPIRENET_DIR for the installed CPU plugin.
"""
import sys,os,ctypes as c,time,json,threading,subprocess,asyncio,statistics,math,base64
import portable
clock=time.perf_counter
api=c.WinDLL('kernel32')
def affinity(h=-1):
    mask,system=c.c_size_t(),c.c_size_t()
    assert api.GetProcessAffinityMask(c.c_void_p(h),c.byref(mask),c.byref(system))
    return mask.value

def cpu(p):
    times=[c.c_ulonglong() for _ in range(4)]
    assert api.GetProcessTimes(c.c_void_p(int(p._handle)),*[c.byref(t) for t in times])
    return sum(t.value for t in times[2:])*1e-7

def load():
    if sys.argv[1]=='isolated':portable.isolate_cpu(frontend=False)
    import mobile as m
    p=m.spawn(dict(hero='DEFECT',level=0,seed='PORTTEST'),solver=True,record=False)
    net=None
    try:
        d=m.read_raw(p)
        frame=base64.b64decode(d['frame_b64'])
        for k in (0,0):d=m.read_raw(p,k)
        assert d['kind']=='Combat'
        net=portable.Advisor('DEFECT')
        def solve():
            print('solve {"MaxCombatSolveSeconds":3,"SearchMaxDegreeOfParallelism":4}',file=p.stdin,flush=True)
            r=m.read_raw(p)
            while r.get('progress'):r=m.read_raw(p)
            assert r.get('won'),str(r)[:200]
        def infer():
            assert 'pwin' in net.infer(req_id=1,game='bench',frame_bytes=frame,prev_action=-1,peek=True)
        solve();infer()
        print('ready',affinity(int(p._handle)),affinity(int(net.p._handle)),flush=True)
        input()
        counts=[0,0]
        stop=threading.Event()
        def work(i,f):
            while not stop.is_set():
                f()
                counts[i]+=1
        threads=[threading.Thread(target=work,args=(i,f)) for i,f in enumerate((solve,infer))]
        for t in threads:t.start()
        input()
        def snap():return clock(),cpu(p),cpu(net.p),counts.copy()
        t,a,b,n=snap()
        print('start',flush=True)
        input()
        u,x,y,end=snap()
        stop.set()
        print('seconds',round(u-t,2),'CPU%',round(100*(x-a)/(u-t),1),round(100*(y-b)/(u-t),1),'jobs',[v-w for v,w in zip(end,n)],flush=True)
        for t in threads:t.join()
    finally:
        p.terminate()
        if net:net.close()

async def test():
    import tower_ui as ui
    from textual.events import Key
    from textual.widgets import Input
    submit=os.getenv('BENCH_SUBMIT')=='1'
    class Probe(ui.Tower):
        pending=None
        def on_mount(self):
            self.main_screen=self.screen
            self.phase=''
            self.query_one(Input).focus()
        def _display(self,screen,r):
            if r is not None and hasattr(r,'render_segments') and not self._batch_count:
                ansi=r.render_segments(self.console)
                if self.pending and (('◐' in ansi and self.query_one('#ack').renderable) if submit else
                                     (self.query_one(Input).value==self.pending[1] and any(y>=41 for y,x,z in getattr(r,'spans',[])))):
                    start,expected,signal=self.pending
                    self.pending=None
                    samples.append((clock()-start)*1000)
                    signal.set()
            super()._display(screen,r)
    slots=[dict(group='card',name='Test',cmd=str(i+1),price=20,affordable=True) for i in range(5)]
    def request(args):
        time.sleep(.09)
        return '\n@view '+json.dumps(dict(kind='Shop',slots=['',''],cards='—',gear='—',shop=dict(slots=slots,leave='6')))
    app=Probe(request)
    samples=[]
    def send(n):
        for i in range(n):
            e=threading.Event()
            key=Key('x','x') if not i%2 else Key('backspace',None)
            if submit:
                while app.locked:time.sleep(.005)
                app.call_from_thread(setattr,app.query_one(Input),'value','1')
                time.sleep(.014)
                key=Key('enter','\r')
            start=clock()
            app.pending=(start,'x' if not i%2 else '',e)
            app._driver.process_message(key)
            if not e.wait(2):raise TimeoutError(str(i))
            time.sleep(max(0,.051-(clock()-start)))
    async with app.run_test(size=(130,44)) as pilot:
        f=dict(enemy='Test',hp=80,token='abc',best=dict(turn=2,hp=70,won=True,potions=0))
        if submit:app.go("status")
        else:await app.show_rows(app.live_rows(f))
        def tick():
            title=app.query_one('.solver_title')
            title.update(ui.Text('Test   %.1f'%(clock()%100)))
        if not submit:app.set_interval(.12,tick)
        await pilot.pause(.4)
        await asyncio.to_thread(send,10)
        for mode in (('idle','isolated') if submit else ('idle','isolated','shared')):
            proc=None
            try:
                if mode!='idle':
                    proc=subprocess.Popen([sys.executable,'-I','-B','-X','utf8',__file__,mode],stdin=-1,stdout=-1,text=True)
                    async def line():
                        s=await asyncio.to_thread(proc.stdout.readline)
                        assert s,proc.poll()
                        print(mode,s.strip(),file=sys.__stdout__,flush=True)
                    await line()
                    print('',file=proc.stdin,flush=True)
                    await asyncio.sleep(1)
                    print('',file=proc.stdin,flush=True)
                    await line()
                samples.clear()
                await asyncio.to_thread(send,int(os.getenv('N','300')))
                if proc:
                    print('',file=proc.stdin,flush=True)
                    await line()
                ordered=sorted(samples)
                print(mode,len(samples),[round(ordered[math.ceil(q*len(samples))-1],2) for q in (.5,.95,.99,1)],'over33',sum(x>33 for x in samples),'over50',sum(x>50 for x in samples),file=sys.__stdout__,flush=True)
                with open(('build/ack-' if submit else 'build/latency-')+mode+'.json','w') as file:json.dump(samples,file)
            finally:
                if proc:
                    proc.stdin.close()
                    await asyncio.to_thread(proc.wait,15)
if __name__=='__main__':
    if len(sys.argv)>1:load()
    else:
        mask=int(os.getenv('BENCH_MASK','0x500'),0)
        assert mask.bit_count()==2 and affinity()&mask==mask
        assert api.SetProcessAffinityMask(c.c_void_p(-1),c.c_size_t(mask))
        assert portable.isolate_cpu(frontend=True)==mask & -mask
        asyncio.run(test())
