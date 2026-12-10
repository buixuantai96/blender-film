"""Âm thanh nền tự tổng hợp (không dùng nhạc có bản quyền): gió + pad hợp âm êm + vài tiếng chim.
python build/ambient_audio.py [giây=45] [ra=review/final_ambient.wav]
"""
import os
import sys
import wave

import numpy as np
from scipy.signal import lfilter

SR = 44100
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 45.0
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "..", "review", "final_ambient.wav")
rng = np.random.default_rng(3)
n = int(SR * DUR); t = np.arange(n) / SR


def lowpass(x, a):
    """lọc thấp IIR một cực"""
    return lfilter([a], [1, a - 1], x)


def env_adsr(L, att, rel):
    e = np.ones(L); a, r = int(att * SR), int(rel * SR)
    e[:a] = np.linspace(0, 1, a) ** 2; e[-r:] = np.linspace(1, 0, r) ** 2
    return e


# gió: nhiễu lọc thấp, cường độ lên xuống chậm
wind = lowpass(rng.standard_normal(n), 0.02)
wind *= 0.5 + 0.5 * np.sin(2 * np.pi * t / 9.0 + 1) * np.sin(2 * np.pi * t / 4.3) ** 2
wind = wind / np.abs(wind).max() * 0.22

# pad: Cmaj9 - Am9 - Fmaj7 - G6sus, mỗi hợp âm ~ DUR/4, sine + bội âm nhẹ, chorus nhẹ
CH = [[48, 55, 64, 71, 74], [45, 52, 60, 67, 71], [41, 48, 57, 64, 67], [43, 50, 59, 62, 64]]
pad = np.zeros(n); seg = DUR / len(CH)
for k, chord in enumerate(CH):
    i0 = int(k * seg * SR); i1 = min(n, int((k + 1) * seg * SR + 2.5 * SR)); L = i1 - i0; tt = np.arange(L) / SR
    e = env_adsr(L, 2.5, 3.0)
    for m in chord:
        f = 440 * 2 ** ((m - 69) / 12)
        for det in (-0.12, 0.12):
            ff = f * 2 ** (det / 12)
            pad[i0:i1] += e * (np.sin(2 * np.pi * ff * tt) + 0.25 * np.sin(4 * np.pi * ff * tt) + 0.08 * np.sin(6 * np.pi * ff * tt))
pad = lowpass(pad, 0.12); pad = pad / np.abs(pad).max() * 0.30

# chuông nhẹ (pentatonic) rải thưa
bell = np.zeros(n)
for k in range(18):
    st = rng.uniform(2, DUR - 3); m = rng.choice([72, 74, 76, 79, 81, 84]); f = 440 * 2 ** ((m - 69) / 12)
    i0 = int(st * SR); L = int(2.5 * SR); tt = np.arange(min(L, n - i0)) / SR
    bell[i0:i0 + len(tt)] += np.exp(-tt * 2.2) * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2.76 * f * tt))
bell = bell / max(1e-9, np.abs(bell).max()) * 0.10

# chim: tiếng hót ngắn quét tần số
bird = np.zeros(n)
for k in range(14):
    st = rng.uniform(1, DUR - 2); i0 = int(st * SR)
    for j in range(rng.integers(2, 5)):
        L = int(rng.uniform(0.05, 0.12) * SR); tt = np.arange(L) / SR
        f0, f1 = rng.uniform(2800, 4200), rng.uniform(3500, 5200)
        ph = 2 * np.pi * np.cumsum(np.linspace(f0, f1, L)) / SR
        s = np.sin(ph) * np.sin(np.pi * tt / tt[-1]) ** 2
        a = i0 + int(j * 0.14 * SR)
        if a + L < n: bird[a:a + L] += s
bird *= 0.05

mix = wind + pad + bell + bird
fade = np.ones(n); fi, fo = int(2.0 * SR), int(4.0 * SR)
fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
mix *= fade
st = np.stack([mix, np.roll(mix, int(0.011 * SR))], 1)          # stereo rộng nhẹ
st = st / np.abs(st).max() * 0.8
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype(np.int16).tobytes())
print("ok", OUT, f"{DUR}s")
