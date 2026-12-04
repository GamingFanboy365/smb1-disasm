#!/usr/bin/env python3
"""Generate the per-level wiki pages (wiki/pages/World_N-N*.wiki) from a ROM.

    python3 tools/wiki_levels.py baserom.nes

Counts every level's area objects and enemy entries from the level data and
writes a general and a technical page for each of the 32 levels. The pages
contain only counts and descriptions, no data from the game.
"""

import argparse
import pathlib
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import disasm  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = str(ROOT / "wiki" / "pages") + "/"

KIND={'W':'underwater','G':'outdoor','U':'underground','C':'castle'}
TIME={0:'none',1:400,2:300,3:200}
STYLE={0:'tree platforms',1:'mushroom platforms',2:'cannons',3:'alternate terrain'}
REPEAT={'5-3':'1-3','5-4':'2-4','6-4':'1-4','7-2':'2-2','7-3':'2-3'}
EN={0x00:('Koopa Troopa','green Koopa Troopa'),0x01:('Koopa Troopa','red Koopa Troopa'),0x02:('Buzzy Beetle','Buzzy Beetle'),
 0x03:('Koopa Troopa','red Koopa Troopa'),0x05:('Hammer Bro','Hammer Bro'),0x06:('Goomba','Goomba'),0x07:('Blooper','Blooper'),
 0x08:('Bullet Bill','Bullet Bill'),0x0C:('Podoboo','Podoboo'),0x0E:('Koopa Paratroopa','green Koopa Paratroopa (hopping)'),
 0x0F:('Koopa Paratroopa','red Koopa Paratroopa'),0x10:('Koopa Paratroopa','green Koopa Paratroopa (flying)'),0x11:('Lakitu','Lakitu'),
 0x2D:('Bowser','Bowser')}
FB={0x1B:'Fire Bar',0x1C:'fast Fire Bar',0x1D:'Fire Bar (other direction)',0x1F:'long Fire Bar'}
LIFT={0x24:'pair of balance lifts',0x25:'up-and-down lift',0x26:'rising lift',0x27:'sinking lift',0x28:'side-to-side lift',
 0x29:'lift that drops when stood on',0x2A:'lift that moves right when stood on',0x2B:'rising lift pair',0x2C:'sinking lift pair'}
def plural(n,s):
    if n==1: return f'1 {s}'
    if s.endswith('y') and not s.endswith('ey'): s=s[:-1]+'ie'
    if s.endswith('Bro'): s=s+'s'
    elif s.endswith('(hopping)') or s.endswith('(flying)') or s.endswith('direction)'):
        i=s.index(' ('); s=s[:i]+'s'+s[i:]
    elif s.endswith('when stood on'): s=s.replace('lift that','lifts that').replace('drops','drop').replace('moves','move')
    elif s.endswith('Bill') or s.endswith('Bar') or s.endswith('lift') or s.endswith('pair') or s.endswith('lifts'): s=s+'s'
    elif s=='Bowser': pass
    else: s=s+'s'
    return f'{n} {s}'
def expand(entries):
    norm=Counter(); hard=Counter()
    for i,h in entries:
        tgt=hard if h else norm
        if 0x37<=i<=0x3E:
            k=i-0x37; n=3 if k&1 else 2; e=0x06 if k<4 else 0x00
            tgt[e]+=n
        else: tgt[i]+=1
    return norm,hard
def enemy_lines(c,real=True):
    out=[]
    for i,n in sorted(c.items()):
        if i in EN:
            txt=plural(n,EN[i][1])
            if i==0x2D: txt='Bowser' if real else 'Bowser (an impostor)'
            out.append((EN[i][0],txt))
        elif i in FB: out.append(('Fire Bar',plural(n,FB[i])))
    return out


def read_levels(P):
    # Tables, as named in annotations/45-level-data.txt: WorldAreaOffsets $9CB4,
    # AreaPointers $9CBC, EnemyDataTypeOffsets $9CE0, EnemyDataPtrLo/Hi
    # $9CE4/$9D06, AreaDataTypeOffsets $9D28, AreaDataPtrLo/Hi $9D2C/$9D4E.
    # Area pointer $29 is the entrance scene (ground area 9) and is not a level.
    b = lambda a: P[a - 0x8000]
    wofs=[b(0x9CB4+i) for i in range(8)]+[0x24]
    def area_ptr(p):
        typ=(p>>5)&3; idx=p&31; e=b(0x9D28+typ)+idx
        return b(0x9D2C+e)|b(0x9D4E+e)<<8
    def enemy_ptr(p):
        typ=(p>>5)&3; idx=p&31; e=b(0x9CE0+typ)+idx
        return b(0x9CE4+e)|b(0x9D06+e)<<8
    def objs(p):
        a=area_ptr(p); h1,h2=b(a),b(a+1); a+=2; out=[]; page=0
        while b(a)!=0xFD:
            x,y=b(a),b(a+1)
            if y&0x80: page+=1
            row=x&15; bits=(y>>4)&7; low=y&15
            if row==14: ix=0x2E
            elif row==13:
                if y&0x40: ix=0x22+(y&0x3F)
                else: page=y&0x1F; a+=2; continue
            elif row<12: ix=(0x16+low) if bits==0 else (0 if (bits==7 and y&8) else bits)
            else: ix=(8 if row==12 else 0x10)+bits
            out.append((page,x>>4,row,ix,low,y)); a+=2
        return h1,h2,out
    def enemies(p):
        a=enemy_ptr(p); out=[]; page=0
        while b(a)!=0xFF:
            x,y=b(a),b(a+1); row=x&15
            if row==14: a+=3; continue
            if row==15: page=y&0x1F; a+=2; continue
            if y&0x80: page+=1
            out.append((page,y&0x3F,bool(y&0x40))); a+=2
        return out
    levels=[]
    for w in range(8):
        lvl=1; intro=False
        for i in range(wofs[w],wofs[w+1]):
            p=b(0x9CBC+i)&0x7F
            if p==0x29: intro=True; continue
            if lvl>4: break
            h1,h2,ob=objs(p)
            backdrop=h1&7 if h1&7>=4 else 0
            for o in ob:
                if o[3]==0x2E and o[0]==0 and o[5]&0x40 and o[5]&7>=4: backdrop=o[5]&7
            levels.append(dict(level=f'{w+1}-{lvl}',area=f'{"WGUC"[(p>>5)&3]}{p&31:02X}',intro=intro,
                timer=h1>>6,style=h2>>6,objs=[o[3] for o in ob],enemies=[(e[1],e[2]) for e in enemies(p)],
                backdrop=backdrop,scenery=(h2>>4)&3,
                pages=max([o[0] for o in ob]+[0])+1))
            lvl+=1; intro=False
    return levels


def write_pages(L):
    for d in L:
        lv=d['level']; w=int(lv[0]); kind=KIND[d['area'][0]]; o=Counter(d['objs'])
        norm,hard=expand([tuple(x) for x in d['enemies']])
        harder=(w>5) or (w==5 and int(lv[2])>=3)
        if harder:
            norm=norm+hard; hard=Counter()
        title=f'World {lv}'
        g=[f"'''World {lv}''' is the {['first','second','third','fourth'][int(lv[2])-1]} level of world {w} in ''[[Super Mario Bros.]]'', "
           + ('a [[Castle|castle]].' if kind=='castle' else f'an {kind} level.' if kind[0] in 'uo' else f'an {kind} level.')]
        facts=[]
        t=TIME[d['timer']]; facts.append(f'The [[Time limit]] starts at {t}.')
        if d['intro']: facts.append('It begins with a short scene in which Mario walks into a pipe.')
        if lv in REPEAT: facts.append(f'It uses the same layout as [[World {REPEAT[lv]}]], with the extra enemies and other changes of the harder game.')
        for k,v in REPEAT.items():
            if v==lv: facts.append(f'The same layout returns, harder, as [[World {k}]].')
        if kind=='outdoor' and o[1]: facts.append({0:'Its platforms are treetops.',1:'Its platforms are giant mushrooms.',2:'It has [[Bullet Bill|cannons]].'}.get(d['style'],''))
        look={4:'It takes place at night.',5:'Its greenery is white, as if covered in snow.',
          6:'It takes place at night, with white, snow-covered greenery.',7:'It takes place at night in grey tones.'}.get(d['backdrop'])
        if look: facts.append(look)
        if kind=='outdoor': facts.append({1:'The background has only clouds.',2:'The background has hills and bushes.',3:'The background has trees and fences.'}.get(d['scenery'],''))
        g.append(' '.join(f for f in facts if f))
        feats=[]
        if o[0x16]: feats.append(f'? blocks with a power-up: {o[0x16]}')
        if o[0x17]: feats.append(f'? blocks with a coin: {o[0x17]}')
        if o[0x0E]+o[0x0F]: feats.append(f'rows of ? blocks: {o[0x0E]+o[0x0F]}')
        if o[0x18]: feats.append(f'hidden coin blocks: {o[0x18]}')
        if o[0x19]: feats.append('the hidden 1-up block (see [[1-up Mushroom]])')
        for ix,name in ((0x1A,'bricks with a power-up'),(0x1B,'bricks with a [[Vine|vine]]'),(0x1C,'bricks with a [[Starman]]'),(0x1D,'multi-coin bricks'),(0x1E,'bricks with a [[1-up Mushroom]]')):
            if o[ix]: feats.append(f'{name}: {o[ix]}')
        if o[0x00]: feats.append(f'[[Pipe|pipes]] that can be entered: {o[0x00]}')
        if o[0x07]: feats.append(f'other vertical pipes: {o[0x07]}')
        if o[0x14]: feats.append('a side pipe')
        if o[0x1F]: feats.append('a pipe mouth in the wall at the end')
        if o[0x21]: feats.append(f'[[Springboard|springboards]]: {o[0x21]}')
        if o[0x27]: feats.append('a [[Warp Zone]]')
        if o[0x08] and kind=='underwater': feats.append(f'whirlpools: {o[0x08]}')
        if o[0x2A]: feats.append('leaping [[Cheep Cheep|Cheep Cheeps]]')
        if o[0x2B]: feats.append('a stream of [[Cheep Cheep|Cheep Cheeps]]' if kind=='underwater' else 'a stream of [[Bullet Bill|Bullet Bills]]')
        if any(i==0x17 and h for i,h in d['enemies']): feats.append('a stream of [[Bullet Bill|Bullet Bills]]' if harder else 'a stream of [[Bullet Bill|Bullet Bills]] in the [[Second quest]] only')
        if o[0x2D]: feats.append('a maze that loops until the right path is taken')
        if o[0x23]: feats.append('the [[Flagpole]] at the end')
        if o[0x24]: feats.append('the bridge and axe at the end')
        lifts=Counter(i for i,h in d['enemies'] if i in LIFT and (harder or not h))
        for i,n in sorted(lifts.items()): feats.append(f'{LIFT[i]}{"s" if n>1 and not LIFT[i].endswith("lifts") else ""}: {n}'.replace('pair ofs','pairs of').replace('lifts that','lifts that'))
        en=enemy_lines(norm,w==8); hd=enemy_lines(hard,w==8)
        page=['\n\n'.join(g),'== Enemies ==']
        if en:
            page.append('\n'.join(f'* [[{a}|{b}]]' for a,b in en))
        else: page.append('No enemies are placed in the main area; anything that appears comes from the spawners listed under Features.')
        if hd: page.append("Added in the [[Second quest]]:\n"+'\n'.join(f'* [[{a}|{b}]]' for a,b in hd))
        if norm.get(0x11): page.append('[[Spiny|Spinies]] come from Lakitu.')
        if not o[0x2D] and kind=='castle': pass
        if kind=='castle' and norm.get(0x35-0x35+0x0C,0)==0 and not hard.get(0x0C): pass
        page.append('== Features ==\n'+'\n'.join(f'* {f}' for f in feats))
        page.append("Counts cover the level's main area, not its bonus rooms. Groups of enemies are counted one by one.")
        page.append(f'== See also ==\n* [[World {lv}/Technical]]\n* [[World]]')
        page.append('[[Category:Super Mario Bros. levels]]')
        open(OUT+f'World_{lv}.wiki','w').write('\n\n'.join(page)+'\n')
        tech=[f'Technical details for [[World {lv}]].','',
          f"* Area: type {'water ground underground castle'.split()[ 'WGUC'.index(d['area'][0]) ]}, index ${d['area'][1:]} (shown as {d['area']} in [[World/Technical]]).",
          f"* Header: timer setting {d['timer']}, style {d['style']} ({STYLE[d['style']]}), scenery set {d['scenery']}"+(f", backdrop {d['backdrop']} (see [[Scenery/Technical]])" if d['backdrop'] else '')+'.',
          '* Area objects by index: '+', '.join(f'${k:02X}×{v}' for k,v in sorted(o.items()))+'.',
          '* Enemy entries by id (h = only with <code>HarderEnemies</code>): '+', '.join(f'${i:02X}{"h" if h else ""}×{n}' for (i,h),n in sorted(Counter(tuple(x) for x in d['enemies']).items()))+'.',
          '* Group ids $37-$3E count as one entry each here.','','[[Category:Super Mario Bros. technical]]']
        open(OUT+f'World_{lv}__Technical.wiki','w').write('\n'.join(tech)+'\n')



def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rom")
    args = ap.parse_args(argv)
    prg = disasm.load_rom(args.rom)[0]
    write_pages(read_levels(prg))
    return 0


if __name__ == "__main__":
    sys.exit(main())
