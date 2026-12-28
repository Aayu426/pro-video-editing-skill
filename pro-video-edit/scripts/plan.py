#!/usr/bin/env python3
"""plan.py: from a talking clip and its words to a first edit file, paced like the reference reels.

  python plan.py tighten talk.mp4 words.json -o talk_cut.mp4      cut the pauses and filler sounds, keep words.json in step
  python plan.py draft talk_cut.mp4 words_cut.json -o edit.json   propose shots, layouts, chapter marks and pictures to find

  python plan.py montage song.m4a clips/* --info info.json -o edit.json   event promo: every clip once, cuts on the beat

info.json for a montage: {"title": "RAAS\nNIGHT", "kicker": "...", "date": null, "time": null, "venue": null, "link": null, "slang": ["...", "..."],
"stops": ["#7A0BC0", "#FF2E63", "#FFB01F", "#1A0B3D"]}. A fact you were not given stays null and prints as [DATE].

What the draft does: every cut lands on the first word of a phrase; the first cut comes before 1.5 s; shots run about 1.6 s in the
first five seconds and 1.9 s after; turning-point lines go full frame; the rest is split screen with an empty top panel that says
what picture is needed. Empty panels render as a grey card with that text, so nothing missing can slip into a final.
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rk import captions as C
from rk.comp import probe

FILL = {'um', 'uh', 'uhm', 'umm', 'hmm', 'mm', 'erm', 'aa', 'aah'}
TURN = r"^(but|now|so|and that|here is|here's|this is|that is|that's|the reason|because|imagine|think|not a single|not even|turns out|what if|and this|the best part|the problem|lekin|par|ab|toh|socho)\b"
CHAP = r"^(number|no\.?|step|part|feature|tip|reason|point|#)\s*(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b|^(first|second|third|fourth|fifth|firstly|secondly|finally|pehla|dusra|teesra)\b"
NUM = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten'.split())}; NUM.update(first=1, second=2, third=3, fourth=4, fifth=5, firstly=1, secondly=2, pehla=1, dusra=2, teesra=3)
CTA = r'\b(follow|subscribe|comment|save this|share this|link in|dm me|join)\b'


def load(p): d = json.load(open(p)); return d.get('words', d) if isinstance(d, dict) else d


def tighten(src, words, out, keep=0.14, longest=0.34):
    """Silences longer than `longest` shrink to `keep` on each side; filler sounds go. Cuts sit in the quiet part between words."""
    pr = probe(src); dur = pr['dur']; fps = pr['fps'] if 10 < pr['fps'] < 61 else 30.0; W = [w for w in words if C.clean(w['w']) not in FILL]; seg = []
    for w in W:
        a, b = max(0, w['t0'] - keep * .6), min(dur, w['t1'] + keep)
        if seg and a - seg[-1][1] < longest - keep: seg[-1][1] = b
        else: seg.append([a, b])
    for s, n in zip(seg, seg[1:]): s[1] = min(s[1], n[0])
    N = [[round(a * fps), round(b * fps)] for a, b in seg]; N[-1][1] = min(N[-1][1], int(dur * fps)); seg = [[a / fps, b / fps] for a, b in N]  # whole frames, so picture and sound stay the same length and the words do not drift
    f = ''.join(f"[0:v]fps={fps:.6f},trim=start_frame={N[i][0]}:end_frame={N[i][1]},setpts=PTS-STARTPTS[v{i}];[0:a]atrim={a:.6f}:{b:.6f},asetpts=PTS-STARTPTS,afade=t=in:d=0.008,afade=t=out:st={max(0, b - a - 0.008):.4f}:d=0.008[a{i}];" for i, (a, b) in enumerate(seg)); f += ''.join(f'[v{i}][a{i}]' for i in range(len(seg))) + f'concat=n={len(seg)}:v=1:a=1[v][a]'
    open(out + '.fc', 'w').write(f); subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', src, '-filter_complex_script', out + '.fc', '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '15', '-c:a', 'aac', '-b:a', '256k', out], check=True); os.remove(out + '.fc'); new, base = [], 0.0
    for a, b in seg:
        new += [dict(w, t0=round(w['t0'] - a + base, 3), t1=round(min(w['t1'], b) - a + base, 3)) for w in W if a - 1e-6 <= w['t0'] < b]; base += b - a
    return new, dur, base, len(seg)


def need(txt):
    """Which kind of picture suits a line. The words decide; the person making the video has the last say."""
    t = txt.lower(); n = re.search(r'(?<![\w.])(\d[\d,.]*)\s*(%|percent|times|x|hours?|minutes?|seconds?|days?|crore|lakh|million|billion|rupees|points?|km|people)?', t)
    if n and n.group(1).strip('.,') and float(n.group(1).replace(',', '').strip('.')) >= 10: return 'counter', f"number card: {n.group(0).strip()}"
    if re.search(r'\b(than|versus|vs|compared|more|less|faster|cheaper|instead)\b', t): return 'compare', 'comparison card with the two real values'
    if re.search(r'\b(said|says|report|study|article|according|news|announced|published|wrote)\b', t): return 'article', 'the real source, re-set as an article card, key words marked'
    if re.search(r'\b(app|screen|click|open|type|website|page|button|tool|phone|dashboard|code)\b', t): return 'phone', 'screen recording or screenshot of the real thing'
    return 'clip', 'clip or photo that shows exactly this'


def draft(src, words, handle=None, first=1.25, hook=1.6, body=1.95, hook_end=5.0, full_gap=8.0):
    dur = probe(src)['dur']; caps = C.chunk(words); S = [c['t0'] for c in caps]; S[0] = 0.0; n = len(S); E = S[1:] + [dur]; want = lambda t: first if t < 0.05 else hook if t < hook_end else body
    best = [(0.0, -1)] + [(1e9, -1)] * n  # which phrase starts become cuts: cheapest path over shot lengths
    for j in range(1, n + 1):
        end = S[j] if j < n else dur
        for i in range(max(0, j - 7), j):
            L = end - S[i]; w = want(S[i]); c = ((L - w) / w) ** 2 + (3 if L < 0.6 else 0) + (4 if L > 4.2 else 0)
            sent = i == 0 or re.search(r'[.!?]$', caps[i - 1]['text']); c -= 0.35 if sent else 0
            if re.match(CHAP, caps[i]['text'].lower()): c -= 3
            if best[i][0] + c < best[j][0]: best[j] = (best[i][0] + c, i)
    cut, j = [], n
    while j > 0: i = best[j][1]; cut.append((i, j)); j = i
    cut.reverse(); shots, over, last_full, todo = [], [], 0.0, []
    for i, j in cut:
        t, end = S[i], (S[j] if j < n else dur); txt = ' '.join(c['text'] for c in caps[i:j]); low = txt.lower(); m = re.match(CHAP, low); s = {'t': round(t, 3)}
        if m and t > 1.0:
            k = next((NUM.get(g, g) for g in re.findall(r'\w+', m.group(0)) if g in NUM or g.isdigit()), len(over) + 1); rest = re.sub(CHAP, '', low).strip(' .,:') or (caps[j]['text'].strip(' .,') if j < n else ''); s.update(layout='full', trans='leak', say=txt); over.append({'type': 'chapter', 't': s['t'], 'end': round(min(end, t + 2.2), 3), 'n': int(k), 'label': rest[:28]}); last_full = t
        elif re.search(CTA, low) and t > dur * 0.7: s.update(layout='full', say=txt); over += [{'type': 'follow', 't': round(t + 0.5, 3), 'end': round(dur, 3), 'handle': handle}] if handle else []
        elif t > 3.0 and end - t < 3.4 and ((re.match(TURN, low) and t - last_full > (4.5 if last_full == 0 else full_gap)) or t - last_full > 15): s.update(layout='full', say=txt); last_full = t
        else: kind, note = need(txt); s.update(layout='split', top={'need': note, 'kind': kind}, say=txt); todo.append((round(t, 2), kind, txt, note))
        shots.append(s)
    z = [1.0, 1.14]; f = 0
    for s in shots:  # two full-frame shots never repeat the same framing
        if s['layout'] == 'full': s['z'] = z[f % 2]; f += 1
    return {'size': [1080, 1920], 'fps': 30, 'look': {'seam': 1048, 'edge': 'hard', 'caption': 'seam-charcoal'}, 'presenter': {'src': os.path.basename(src)}, 'captions': {'words': None, 'hook_end': round(next((x for x in S if x >= 3.8), 4.0), 3)}, 'shots': shots, 'overlays': over, 'audio': {'music': None, 'sfx': 'auto', 'target': -14}}, todo


def liveliest(src, need, step=0.1):
    """Start of the busiest stretch of `need` seconds that has no cut inside it."""
    import numpy as np
    from study import frames
    i = probe(src)
    if i['dur'] <= need + 0.5: return max(0.0, (i['dur'] - need) / 2)
    F = np.stack(list(frames(src, 36, 36, fps=1 / step))).astype(np.int16); d = np.r_[0, np.abs(np.diff(F, axis=0)).mean((1, 2, 3))]; cut = d > np.median(d) * 5 + 14; n = max(1, int(need / step)); best = (-1, 0.3)
    for a in range(3, len(d) - n - 3):
        if cut[a:a + n + 1].any(): continue
        v = float(np.minimum(d[a:a + n], 22).mean())
        if v > best[0]: best = (v, a * step)
    return round(best[1], 2)


def montage(song, clips, info, length=30.0, start=0.0):
    """Cold open on single beats, title on the first strong bar, build, one newspaper beat, info card held to the end."""
    from rk import audio as A; import beats as BT
    x = A.read(song, length + 6, start); r = BT.beats(x); B, bars, en = r['beats'], r['bars'], r['energy']; P = 60 / r['bpm']; end = min(length, len(x) / A.SR); bar4 = 4 * P; hold = max(4.0, 2 * bar4); card = max((b for b in bars if b <= end - 3.2), key=lambda b: -abs(b - (end - hold)), default=end - 4); title = next((b for b in bars if b >= 1.7), 2.0); shots, warn = [], []; pool = list(clips); facts = {k: info.get(k) for k in ('date', 'time', 'venue', 'price', 'link') if k in info or k in ('date', 'time', 'venue')}; stops = info.get('stops', ['#7A0BC0', '#FF2E63', '#FFB01F', '#1A0B3D']); slang = list(info.get('slang', [])); pairs = ['sun', 'milk-red', 'ink-lime', 'ink-pink', 'milk-indigo', 'ink-mango']; PIC = ('.jpg', '.jpeg', '.png', '.webp')
    vids = [c for c in pool if not c.lower().endswith(PIC)]; pics = [c for c in pool if c.lower().endswith(PIC)]; t = 0.0; k = 0; ks = 0
    def nxt(u): return next((b for b in B if b > u + 0.05), end)
    def put(t0, t1):
        nonlocal k, ks
        L = t1 - t0
        if slang and k and k % 5 == 4 and t0 > title: shots.append({'t': round(t0, 3), 'layout': 'scene', 'scene': 'slang', 'text': slang.pop(0), 'pair': pairs[ks % len(pairs)], 'angle': -4 if ks % 2 else 4}); ks += 1
        elif vids: c = vids.pop(0); shots.append({'t': round(t0, 3), 'layout': 'full', 'src': {'src': c, 'in': liveliest(c, L)}})
        elif pics: c = pics.pop(0); shots.append({'t': round(t0, 3), 'layout': 'full', 'src': {'src': c, 'zoom': [1.0, 1.10] if k % 2 else [1.10, 1.0]}})
        else: warn.append(round(t0, 2)); shots.append({'t': round(t0, 3), 'layout': 'scene', 'need': 'one more clip or photo that has not been used', 'top': {'need': 'one more clip or photo'}})
        k += 1
    u = 0.0
    while u < title - 0.05:  # cold open: one beat each
        v = min(title, nxt(u) if nxt(u) - u >= 0.28 else nxt(nxt(u))); v = title if title - v < 0.25 else v; put(u, v); u = v
    ti = next((b for b in bars if b > title + 0.6 * bar4), title + bar4); ti = min(ti, title + 2.4) if ti - title > 2.4 else ti; shots.append({'t': round(title, 3), 'layout': 'scene', 'scene': 'poster', 'title': info['title'], 'kicker': info.get('kicker', ''), 'stops': stops}); u = ti
    paper = info.get('paper'); mid = title + (card - title) * 0.55
    while u < card - 0.05:
        if paper and u >= mid: v = min(card, next((b for b in B if b >= u + 1.7), u + 2)); shots.append({'t': round(u, 3), 'layout': 'scene', 'scene': 'paper', **paper}); paper = None; u = v; continue
        e = en[min(len(en) - 1, max(0, sum(b <= u + 0.02 for b in B) - 1))]; n = 1 if P >= 0.40 and e > 0.6 else 2 if P * 2 <= 1.25 else 1; v = u
        for _ in range(n): v = nxt(v)
        v = card if card - v < 0.3 else min(v, card); put(u, v); u = v
    shots.append({'t': round(card, 3), 'layout': 'scene', 'scene': 'info', 'title': info['title'].replace('\n', ' '), **facts, 'foot': info.get('foot', ''), 'stops': stops[::-1]})
    return {'size': [1080, 1920], 'fps': 30, 'dur': round(end, 3), 'look': {'grain': 0.05}, 'shots': shots, 'overlays': [], 'audio': {'music': song, 'music_in': start, 'music_db': -14, 'sfx': 'none', 'target': -14}}, r, warn, [k for k, v in facts.items() if not v]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); q = p.add_subparsers(dest='cmd', required=True)
    a = q.add_parser('tighten'); a.add_argument('src'); a.add_argument('words'); a.add_argument('-o', '--out', required=True)
    b = q.add_parser('draft'); b.add_argument('src'); b.add_argument('words'); b.add_argument('-o', '--out', default='edit.json'); b.add_argument('--handle', help='the real handle for the follow chip; left out when not given')
    m = q.add_parser('montage'); m.add_argument('song'); m.add_argument('clips', nargs='+'); m.add_argument('--info', required=True); m.add_argument('-o', '--out', default='edit.json'); m.add_argument('--length', type=float, default=30.0); m.add_argument('--start', type=float, default=0.0, help='where in the song to begin')
    o = p.parse_args()
    if o.cmd == 'montage':
        base = os.path.dirname(os.path.abspath(o.out)); rel = lambda f: os.path.relpath(f, base); info = json.load(open(o.info)); e, r, warn, miss = montage(o.song, o.clips, info, o.length, o.start); e['audio']['music'] = rel(o.song)
        for s in e['shots']:
            if isinstance(s.get('src'), dict): s['src']['src'] = rel(s['src']['src'])
        json.dump(e, open(o.out, 'w'), ensure_ascii=False, indent=1); L = [b['t'] - a['t'] for a, b in zip(e['shots'], e['shots'][1:])]; print(f"{o.out}: {len(e['shots'])} shots at {r['bpm']} BPM, median {sorted(L)[len(L) // 2]:.2f} s")
        if warn: print(f'{len(warn)} more clips or photos needed (nothing is repeated); empty slots at', ', '.join(map(str, warn)))
        if miss: print('facts still missing:', ', '.join(miss))
        return
    W = load(o.words)
    if o.cmd == 'tighten':
        new, d0, d1, k = tighten(o.src, W, o.out); w = os.path.splitext(o.out)[0] + '_words.json'; json.dump({'src': os.path.basename(o.out), 'words': new}, open(w, 'w'), ensure_ascii=False, indent=0); print(f'{d0:.1f} s -> {d1:.1f} s in {k} pieces; words in {w}'); return
    e, todo = draft(o.src, W, o.handle); e['captions']['words'] = os.path.relpath(o.words, os.path.dirname(os.path.abspath(o.out))); e['presenter']['src'] = os.path.relpath(o.src, os.path.dirname(os.path.abspath(o.out))); json.dump(e, open(o.out, 'w'), ensure_ascii=False, indent=1); print(o.out, len(e['shots']), 'shots'); print('pictures to find or make:'); [print('  %6.2f  %-8s %s  <- "%s"' % (t, k, note, txt)) for t, k, txt, note in todo]


if __name__ == '__main__':
    main()
