#!/usr/bin/env python3
"""qc.py: check a finished reel against the numbers of the reference reels before anyone sees it.

  python qc.py out.mp4 --edit edit.json          tall talking-head reel
  python qc.py ad.mp4 --style ad                 product film

Prints PASS / LOOK / FIX per line. FIX means it will be noticed. Also writes out_qc.jpg, one picture per shot, which must be looked at:
no script can tell whether a picture fits the sentence.
"""
import argparse
import json
import os
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rk import audio as A
from rk.comp import probe
from study import cuts, rhythm, sheet, still

# middle half of shot lengths and medians, measured: seven talking-head reels, three letterbox reels, four ads
TARGET = {'explainer': dict(first=2.2, med=(1.5, 2.8), longest=9.7, first5=1.8), 'letterbox': dict(first=5.3, med=(1.5, 2.0), longest=8.7, first5=5.0), 'podcast': dict(first=1.7, med=(2.0, 2.9), longest=9.9, first5=5.0), 'ad': dict(first=1.8, med=(0.8, 2.2), longest=10.1, first5=1.8), 'event': dict(first=0.8, med=(0.4, 1.2), longest=5.2, first5=0.9)}  # event numbers come from client feedback, not from a measured reel


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('src'); p.add_argument('--edit'); p.add_argument('--style', default='explainer', choices=list(TARGET)); a = p.parse_args(); i = probe(a.src); T = TARGET[a.style]; out = []; say = lambda lv, k, m: out.append((lv, k, m))
    ed = None
    if a.edit: from reel import Edit; ed = Edit(a.edit)
    C = [(s_['t'],) for s_ in ed.shots if s_['t'] > 0.02] if ed else cuts(a.src, i)  # the edit file knows every cut; two text cards on one ground look alike to a cut finder
    r = rhythm([c[0] for c in C], i['dur']); say('PASS' if r['first_cut'] <= T['first'] else 'FIX', 'first change', f"{r['first_cut']} s (target: by {T['first']} s)"); say('PASS' if T['med'][0] <= r['median'] <= T['med'][1] else 'LOOK', 'median shot', f"{r['median']} s (references {T['med'][0]}-{T['med'][1]} s)"); L = r['longest'][0]; lim = 2.4 if a.style == 'event' else 4.6; say('PASS' if L <= lim else 'LOOK' if L <= T['longest'] else 'FIX', 'longest hold', f"{L} s" + ('' if L <= lim else ': fine for the info card, nothing else' if a.style == 'event' else ': fine only if something keeps moving in it (a proof clip, an animated graphic)'))
    s = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', a.src, '-vf', 'blackdetect=d=0.12:pix_th=0.06,freezedetect=n=0.0006:d=1.2', '-an', '-f', 'null', '-'], capture_output=True, text=True).stderr; bl = [l.split('black_start:')[1].split()[0] for l in s.splitlines() if 'black_start:' in l]; fr = [l.split('freeze_start: ')[1] for l in s.splitlines() if 'freeze_start:' in l]
    if ed:  # a black word card or a letterbox is black on purpose, and an end card stands still
        dark = lambda c: isinstance(c, str) and c[:1] == '#' and len(c) >= 7 and sum(int(c[k:k + 2], 16) for k in (1, 3, 5)) < 120
        bl = [b for b in bl if not dark(ed.shots[ed.shot_at(float(b) + 0.03)].get('bg')) and ed.shots[ed.shot_at(float(b) + 0.03)].get('layout') not in ('square', 'strip', 'card')]; fr = [x for x in fr if float(x) < ed.shots[-1]['t']]
    say('FIX' if bl else 'PASS', 'black frames', ('at ' + ', '.join(bl[:6])) if bl else 'none'); say('LOOK' if fr else 'PASS', 'frozen picture', ('over 1.2 s from ' + ', '.join(x[:6] for x in fr[:6])) if fr else 'none')
    try:
        m = A.loudness(a.src); I, tp = float(m['input_i']), float(m['input_tp']); say('PASS' if -15.2 <= I <= -13 else 'FIX', 'loudness', f'{I:.1f} LUFS (references -14.1 and -14.7)'); say('PASS' if tp <= -0.7 else 'FIX', 'true peak', f'{tp:.1f} dBTP (keep under -1)')
    except Exception: say('LOOK', 'sound', 'no audio track')
    if (i['w'], i['h']) not in ((1080, 1920), (1920, 1080), (1080, 1350)): say('LOOK', 'size', f"{i['w']}x{i['h']}")
    if ed:
        caps = [c for c in ed.caps if c['mode'] in ('seam', 'two')]
        if caps:
            t = lambda c: c.get('text') or (c.get('lead', '') + ' ' + c.get('punch', '')).strip(); long = [c for c in caps if len(t(c)) > (28 if c['mode'] == 'seam' else 40)]; fast = [c for c in caps if len(t(c)) / max(.1, c['end'] - c['t']) > 26]; say('LOOK' if long else 'PASS', 'caption length', f"{len(long)} too long: " + '; '.join(t(c) for c in long[:3]) if long else 'all short enough'); say('LOOK' if len(fast) > len(caps) * .15 else 'PASS', 'reading speed', f'{len(fast)} of {len(caps)} captions run past 26 letters a second')
            bad = []
            for c in caps[::max(1, len(caps) // 14)]:
                tm = (c['t'] + c['end']) / 2 + .02; f = still(a.src, tm); y = ed.cap_y(c, tm); q = f[int(max(0, y - 66)):int(y + 66), 200:880]
                if c['mode'] == 'two':
                    g = cv2.cvtColor(q, cv2.COLOR_BGR2GRAY); b = float(np.percentile(g[g < 215], 75)) if (g < 215).any() else 255; lum = (b / 255) ** 2.2; cr = 1.05 / (lum + .05)
                    if cr < 2.6: bad.append('%.1f s (%.1f:1)' % (c['t'], cr))
            say('FIX' if bad else 'PASS', 'white type on picture', 'weak at ' + ', '.join(bad[:5]) if bad else 'readable in every sampled frame')
        src = {}
        for s_ in ed.shots:
            q = s_.get('top') or s_.get('src'); k = (q.get('src'), round(q.get('in', 0), 1)) if isinstance(q, dict) and q.get('src') else (q, 0) if isinstance(q, str) else None
            if k: src.setdefault(k, []).append(s_['t'])
        rep = {k: v for k, v in src.items() if len(v) > 1}; say('PASS' if not rep or a.style == 'ad' else 'FIX', 'repeated picture', '; '.join(f'{os.path.basename(k[0])} at {v}' for k, v in rep.items()) if rep else 'no clip used twice'); need = ed.holes(); say('FIX' if need else 'PASS', 'empty picture slots', ', '.join(map(str, need)) or 'none')
        ws = ed.d.get('captions', {}); wp = ed.path(ws['words']) if isinstance(ws, dict) and ws.get('words') else None
        if wp:
            W = json.load(open(wp)); W = W.get('words', W) if isinstance(W, dict) else W; off = [min(abs(s_['t'] - w['t0']) for w in W) for s_ in ed.shots[1:]]; n = sum(o > .09 for o in off); say('PASS' if n <= len(off) * .1 else 'LOOK', 'cuts on words', f'{len(off) - n} of {len(off)} cuts land within 3 frames of a word start')
    E = [0] + [c[0] for c in C] + [i['dur']]; pic = os.path.splitext(a.src)[0] + '_qc.jpg'; sheet(a.src, [(x + y) / 2 for x, y in zip(E, E[1:])][:72], pic, info=i); w = max(len(o[1]) for o in out)
    for lv, k, m in out: print(f'{lv:4}  {k:<{w}}  {m}')
    print('look at', pic)


if __name__ == '__main__':
    main()
