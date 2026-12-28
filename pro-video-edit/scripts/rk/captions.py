"""Caption chunking and drawing. Numbers come from the reference reels unless a comment says otherwise."""
import re

from . import text as T

# words a new caption likes to start with, and words a caption must not end on
STARTERS = set('and but or so because when while if that which who where then than from with without in on at to for of by into over after before as is are was were has have had will can could would should not just only every a an the his her their my your our its this these those how why what ke aur par toh ki ka ko se mein'.split())
HANGERS = set('a an the of to in on at for with and but or his her their my your our its is are was were that this so if as by from into very more most'.split())

STYLES = {
    # measured on the pothole reel: box 58 px high, radius 11, centred on the seam, Montserrat SemiBold 38 px at -3.5 %
    'seam': dict(role='caption', size=38, track=-0.035, color='#FFFFFF', box='#0B0B0B', r=11, padx=17, h=58),
    # measured on the pigeon and Telegram reels: Figtree on charcoal
    'seam-charcoal': dict(role='caption2', size=43, track=-0.01, color='#FFFFFF', box='#2B2B2BEB', r=14, padx=14, h=60),
    # measured on the Muse reel: black Figtree Medium 43 px on sky blue, radius 6
    'sky': dict(role='caption2', size=43, track=0.0, color='#0A0A0A', box='#B1D0F2', r=6, padx=11, h=61),
    'lime': dict(role='caption2', size=43, track=0.0, color='#0A0A0A', box='#E8FF28', r=6, padx=11, h=61),
}


def clean(w):
    return re.sub(r'[^\w\u0900-\u097f\u0a80-\u0aff\'%₹$.-]', '', w).lower().strip(".'-")


def chunk(words, max_chars=27, max_words=6, max_hold=1.5, gap=0.35):
    """Split words [{w,t0,t1}] into captions of 1-6 words that break where a speaker would.
    Dynamic programme: every possible split gets a price, the cheapest wins."""
    n = len(words)
    best = [(0.0, 0)] + [(1e9, 0)] * n
    for j in range(1, n + 1):
        for i in range(max(0, j - max_words), j):
            txt = ' '.join(w['w'] for w in words[i:j])
            if len(txt) > max_chars and j - i > 1:
                continue
            c = 1.0
            inner = words[i:j]
            for a, b in zip(inner, inner[1:]):
                if re.search(r'[.!?:]$', a['w']): c += 8
                elif a['w'].endswith((',', ';', '—')): c += 3
                if b['t0'] - a['t1'] > gap: c += 5
            hold = inner[-1]['t1'] - inner[0]['t0']
            if hold > max_hold: c += (hold - max_hold) * 3
            if hold < 0.35: c += 1.2
            if j < n:
                last, nxt = inner[-1]['w'], words[j]['w']
                if clean(last) in HANGERS and not re.search(r'[.,!?;:]$', last): c += 2.2
                if clean(nxt) in STARTERS: c -= 0.7
                if re.search(r'[.,!?;:]$', last): c -= 1.2
            if j - i == 1 and len(txt) < 9: c += 1.0
            if best[i][0] + c < best[j][0]:
                best[j] = (best[i][0] + c, i)
    out, j = [], n
    while j > 0:
        i = best[j][1]; out.append((i, j)); j = i
    caps = []
    for i, j in reversed(out):
        caps.append({'t0': words[i]['t0'], 't1': words[j - 1]['t1'], 'text': ' '.join(w['w'] for w in words[i:j]), 'i': i, 'j': j})
    return hold_on(caps)


def hold_on(caps, bridge=0.6):
    """A caption stays until the next one starts, unless there is a real pause."""
    for a, b in zip(caps, caps[1:]):
        a['t1'] = b['t0'] if b['t0'] - a['t1'] < bridge else a['t1'] + 0.2
    if caps:
        caps[-1]['t1'] += 0.25
    return caps


def split_two(words):
    """Lead-in for the light line, pay-off for the serif line. The pay-off gets the longer, heavier half."""
    n = len(words)
    if n < 3:
        return [], words
    best = None
    for k in range(1, n):
        a, b = ' '.join(w['w'] for w in words[:k]), ' '.join(w['w'] for w in words[k:])
        c = abs(len(a) / max(1, len(a) + len(b)) - 0.36) * 4 + (1.2 if clean(words[k - 1]['w']) in {'a', 'the', 'an', 'his', 'her', 'my', 'your'} else 0) + (0.8 if len(b) > 26 else 0) + (0.5 if len(a) > 20 else 0)
        if best is None or c < best[0]:
            best = (c, k)
    return words[:best[1]], words[best[1]:]


def boxed(txt, style='seam', **kw):
    """Caption in its box. Returns a sprite that is to be centred on the seam."""
    s = dict(STYLES[style] if isinstance(style, str) else STYLES['seam'], **(style if isinstance(style, dict) else {})); s.update(kw)
    f = {k: s[k] for k in ('role', 'size', 'track')}
    w = T.width(txt, f['role'], f['size'], f['track'], s.get('wght'))
    if w > 860:
        f['size'] *= 860.0 / w; w = 860
    sp, m = T.box(w + 2 * s['padx'], s['h'], s['r'], s['box'])
    return T.put_text(sp, txt, m + s['padx'], m + s['h'] / 2 + 0.5, f['role'], f['size'], s['color'], f['track'], s.get('wght'), 'lm')


# measured two-tier caption: light sans at a fixed 64 px, serif italic scaled so the line is 660-790 px wide.
# Baseline to baseline is 16 px + 0.81 x the serif size (73 px at size 70, 94 px at size 96).
TWO = dict(light=64, light_track=-0.037, serif_w=735, serif_lo=60, serif_hi=100, serif_track=-0.03)


def two_tier(lead, punch, color='#FFFFFF', shade=(7, 0.35, 2), **kw):
    """Returns [(name, sprite, ink box, baseline in sprite, baseline offset from the caption centre), ...]."""
    p = dict(TWO, **kw); out = []
    size = T.fit_size(punch, 'serif', p['serif_w'], p['serif_lo'], p['serif_hi'], p['serif_track'])
    sp, ink, base = T.line(punch, 'serif', size, color, p['serif_track'], shade=shade)
    if not lead:
        return [('punch', sp, ink, base, size * 0.25)]
    ls = T.fit_size(lead, 'light', 700, 40, p['light'], p['light_track'])
    d = 16 + 0.81 * size; top = ls * 0.70; foot = size * 0.22      # block runs from the caps of line 1 to the descenders of line 2
    b1 = -(top + d + foot) / 2 + top
    l, li, lb = T.line(lead, 'light', ls, color, p['light_track'], shade=shade)
    return [('lead', l, li, lb, b1), ('punch', sp, ink, base, b1 + d)]


# measured on the podcast clip (1080 wide): condensed caps up to 860 px wide and 215-275 px tall, small Title Case line above left,
# trailing words small and grey below right; the big word fades up over 0.4 s while it is being said
POWER = {'guest': '#2BFF0A', 'host': '#FFFF14', 'bad': '#E0202C', 'plain': '#FFFFFF'}


def power(before, word, after='', color='guest', w=860, hmax=255):
    """Sprites for one power caption, laid out round the word's own box: [(name, sprite, x, y)] with y=0 at the word's foot."""
    size = T.fit_size(word.upper(), 'cond', w, 90, hmax / 0.73); m, b, base = T.text_mask(word.upper(), 'cond', size); W, H = b[2] - b[0], b[3] - b[1]
    big, ink, _ = T.line(word.upper(), 'cond', size, POWER.get(color, color), shade=(10, 0.30, 3)); out = [('word', big, -W / 2 - ink[0], -H - ink[1])]
    title = lambda s: ' '.join(x[:1].upper() + x[1:] for x in s.split())
    if before:
        q, i, bs = T.line(title(before), 'ui', 48, '#FFFFFF' if color != 'host' else POWER['host'], -0.045, 500, (7, 0.4, 2)); out.append(('before', q, -W / 2 - i[0], -H - 14 - i[3]))
    if after:
        q, i, bs = T.line(title(after), 'ui', 48, '#B9B9B9', -0.045, 500, (7, 0.4, 2)); out.append(('after', q, W / 2 - i[2], 14 - i[1]))
    return out
