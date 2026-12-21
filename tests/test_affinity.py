"""Test Windows thread/process partition in disposable child processes."""
import ctypes as c
import subprocess,sys
import portable

api=c.WinDLL('kernel32')
def allowed():
    mask,system=c.c_size_t(),c.c_size_t()
    assert api.GetProcessAffinityMask(c.c_void_p(-1),c.byref(mask),c.byref(system))
    return mask.value

def run(role,mask):
    subprocess.run([sys.executable,'-I','-B',__file__,role,str(mask)],check=True)

if __name__=='__main__':
    if len(sys.argv)==1:
        full=allowed()
        first=full & -full
        for mask in sorted({first,first | (1<<(full.bit_length()-1)),full}):
            run('ui',mask)
            print('verified',hex(mask))
        assert portable.cpu_split(0)==(0,0)
        assert portable.cpu_split(0xA0)==(0x20,0x80)
    else:
        role,mask=sys.argv[1],int(sys.argv[2])
        if role=='ui':
            assert api.SetProcessAffinityMask(c.c_void_p(-1),c.c_size_t(mask))
            ui=portable.isolate_cpu(frontend=True)
            assert allowed()==mask
            if mask.bit_count()>1:
                assert ui==1<<api.GetCurrentProcessorNumber()
            else:assert ui is None
            run('server',mask)
        elif role=='server':
            assert allowed()==mask
            workers=portable.isolate_cpu(frontend=False)
            expected=(mask & (mask-1)) or mask
            assert (workers or mask)==allowed()==expected
            run('worker',expected)
        else:assert allowed()==mask
