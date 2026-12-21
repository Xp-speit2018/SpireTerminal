def connectors(edges,terminal=False):
    if not edges:return ['   ·']
    src={a for a,b in edges}
    dst={b for a,b in edges}
    gap=max(abs(a-b) for a,b in edges)
    if (terminal or gap>1) and min(len(src),len(dst))==1 and gap:
        left,right=min(src|dst),max(src|dst)
        line=[' ']*(5+4*right)
        for x in range(4+4*left,5+4*right):line[x]='─'
        for c in src|dst:
            if c in src and c in dst:g='├' if c==left else '┤' if c==right else '┼'
            elif c in src:g='┌' if c==left else '┐' if c==right else '┬'
            else:g='└' if c==left else '┘' if c==right else '┴'
            line[4+4*c]=g
        return [center_junctions(''.join(line))]
    # Keep independent routes separate, including unusual long parallel edges.
    n=max(1,gap)
    rows=[]
    for i in range(n):
        line=[' ']*(5+4*max(src|dst))
        for a,b in edges:
            x=4+4*b+round(4*(a-b)*(i+.5)/n)
            ch='│' if a==b else '╱' if a<b else '╲'
            line[x]=ch if line[x] in (' ',ch) else '╳'
        rows.append(center_stems(''.join(line).rstrip()))
    return rows

def center_stems(line):
    # Each diagonal spans four cells. Combine dots where paths overlap.
    line=line.replace('▕▏','│ ')
    if not any(c in line for c in '│╱╲╳'):return line
    dots=[0]*(len(line)+2)
    for x,ch in enumerate(line):
        if ch=='│':
            dots[x]|=0xb8
            dots[x+1]|=0x47
        for i,mask in enumerate((0x09,0x12,0x24,0xc0)):
            if ch in '╲╳':dots[x-1+i]|=mask
            if ch in '╱╳':dots[x+2-i]|=mask
    return ''.join(chr(0x2800+m) if m else ' ' for m in dots).rstrip()

# Braille rows 1..4, vertical strokes on the two inner dot columns.
def center_junctions(line):
    if '─' not in line:return line
    buf=list(line+' ')
    for i,ch in enumerate(line):
        if ch=='─':
            if buf[i]=='─':buf[i]='⠤'
            continue
        if ch not in '┌┬┐└┴┘├┼┤':continue
        left,right=0x20,0x04
        if ch in '┬┐┴┘┼┤':left|=0x04
        if ch in '┌┬└┴├┼':right|=0x20
        if ch in '└┴┘├┼┤':left|=0x18;right|=0x03
        if ch in '┌┬┐├┼┤':left|=0x80;right|=0x40
        buf[i:i+2]=[chr(0x2800+left),chr(0x2800+right)]
    return ''.join(buf).rstrip()
