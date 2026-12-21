import re
from language import ui

def clean_face(text):
    text=re.sub(r'(\d+)\[img\][^[]*energy[^[]*\[/img\]',r'\1点能量',text or '')
    text=re.sub(r'\[img\](.*?)\[/img\]',lambda m:'★' if 'star' in m[1] else '⚡' if 'energy' in m[1] else '',text)
    text=re.sub('⚡+',lambda m:str(len(m[0]))+'点能量',text.replace('未花费的⚡',ui('未花费的能量')))
    text=text.replace('点能量',ui('点能量'))
    return '\n'.join(line for line in re.sub(r'\[/?[^\]]+\]','',text).splitlines() if line.strip())
