#!/usr/bin/env python3
"""transcribe.py: spoken words with start and end times, on this machine, without an account.

  python transcribe.py talk.mp4 -o words.json                 English (Parakeet TDT 0.6b v2)
  python transcribe.py talk.mp4 -o words.json --lang gu       Gujarati, Hindi, Hinglish and 1000+ more (Omnilingual CTC)
  python transcribe.py talk.mp4 -o words.json --fix "Pankaj=Pankaj,royal enfield=Royal Enfield"

First run downloads the model from the sherpa-onnx releases on GitHub (about 480 MB for English) into ~/.cache/pro-video-edit.
Needs: pip install sherpa-onnx soundfile numpy   (add --break-system-packages in a sandbox, or use a venv on Arch)
Always read the result before using it: names, brands and numbers are where speech models go wrong.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tarfile
import urllib.request

import numpy as np

REL = 'https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/'
MODELS = {
    'en': 'sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8',
    'multi': 'sherpa-onnx-omnilingual-asr-1600-languages-300M-ctc-int8-2025-11-12',
}
CACHE = os.environ.get('PVE_MODELS', os.path.expanduser('~/.cache/pro-video-edit'))


def fetch(name):
    d = os.path.join(CACHE, name)
    if glob.glob(d + '/*.onnx') or os.path.isfile(d):
        return d
    os.makedirs(CACHE, exist_ok=True)
    f = d if name.endswith('.onnx') else d + '.tar.bz2'
    print('downloading', name, file=sys.stderr)
    subprocess.run(['curl', '-L', '--fail', '-sS', '-o', f + '.part', REL + os.path.basename(f)], check=True); os.replace(f + '.part', f)
    if f.endswith('.tar.bz2'):
        with tarfile.open(f) as t:
            t.extractall(CACHE, filter='data')
        os.remove(f)
    return d


def audio(path):
    b = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', path, '-vn', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(b, np.float32)


def pieces(x, sr=16000, longest=24.0):
    """Cut long audio at its quietest points so no piece is longer than `longest` seconds."""
    out, a = [], 0; h = 160; e = np.sqrt(np.convolve(x[:len(x) // h * h].reshape(-1, h).astype(np.float64).__pow__(2).mean(1), np.ones(20) / 20, 'same'))
    while len(x) - a > longest * sr:
        lo, hi = (a + int(longest * 0.55 * sr)) // h, (a + int(longest * sr)) // h; b = (lo + int(np.argmin(e[lo:hi]))) * h; out.append((a, b)); a = b
    return out + [(a, len(x))]


def recogniser(lang, threads):
    import sherpa_onnx as so
    if lang == 'en':
        d = fetch(MODELS['en']); g = lambda k: glob.glob(f'{d}/{k}*.onnx')[0]
        return so.OfflineRecognizer.from_transducer(encoder=g('encoder'), decoder=g('decoder'), joiner=g('joiner'), tokens=d + '/tokens.txt', num_threads=threads, model_type='nemo_transducer')
    d = fetch(MODELS['multi']); return so.OfflineRecognizer.from_omnilingual_asr_ctc(model=glob.glob(d + '/*.onnx')[0], tokens=d + '/tokens.txt', num_threads=threads)


def words(res, off):
    """Join sub-word pieces (or characters) into words with times."""
    T, S = res.tokens, res.timestamps; D = list(getattr(res, 'durations', []) or []); out = []; cur = None
    for i, (tk, s) in enumerate(zip(T, S)):
        e = s + (D[i] if i < len(D) and D[i] > 0 else 0.08); new = tk.startswith((' ', '\u2581')) or cur is None; q = tk.replace('\u2581', ' ')
        if q.strip() == '' and q:            # a bare space token (character models)
            cur = None; continue
        if new:
            cur = {'w': q.strip(), 't0': off + s, 't1': off + e}; out.append(cur)
        else:
            cur['w'] += q; cur['t1'] = off + e
    return out


def tidy(ws):
    for a, b in zip(ws, ws[1:]):             # no overlaps, no swallowed gaps
        a['t1'] = min(max(a['t1'], a['t0'] + 0.06), b['t0'])
    return [{'w': w['w'], 't0': round(w['t0'], 3), 't1': round(w['t1'], 3)} for w in ws if w['w'].strip()]


def fix(ws, rules):
    """'heard=meant' pairs; a phrase may be replaced by one with the same number of words."""
    for r in [r for r in (rules or '').split(',') if '=' in r]:
        a, b = [p.split() for p in r.split('=', 1)]; n = len(a)
        for i in range(len(ws) - n + 1):
            if [re.sub(r'\W', '', w['w']).lower() for w in ws[i:i + n]] == [re.sub(r'\W', '', q).lower() for q in a]:
                for k in range(min(n, len(b))):
                    tail = re.search(r'[.,!?;:]*$', ws[i + k]['w']).group(); ws[i + k]['w'] = b[k] + tail
    return ws


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('src'); p.add_argument('-o', '--out', default='words.json'); p.add_argument('--lang', default='en', help='en, or any other code for the multilingual model'); p.add_argument('--fix'); p.add_argument('--threads', type=int, default=os.cpu_count() or 2)
    a = p.parse_args(); x = audio(a.src); r = recogniser('en' if a.lang == 'en' else 'multi', a.threads); ws = []
    for s, e in pieces(x):
        st = r.create_stream(); st.accept_waveform(16000, x[s:e]); r.decode_stream(st); ws += words(st.result, s / 16000)
    ws = fix(tidy(ws), a.fix); json.dump({'src': os.path.basename(a.src), 'lang': a.lang, 'dur': round(len(x) / 16000, 3), 'words': ws}, open(a.out, 'w'), ensure_ascii=False, indent=0); print(f"{len(ws)} words -> {a.out}"); print(' '.join(w['w'] for w in ws))


if __name__ == '__main__':
    main()
