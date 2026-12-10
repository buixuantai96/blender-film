"""Lớp nhạc chiến đấu cho game (tự tổng hợp, không dùng nhạc có bản quyền).

Phát CHỒNG lên ambient.wav khi có quái gần, nên chỉ "dồn" hơn một chút, giữ chất anime nhẹ nhàng:
  - 92 BPM, trống taiko trầm mềm (phách 1 và 3, thêm nhịp lót cuối ô), shaker móc đơn rất nhỏ
  - pizzicato rải nốt ngũ cung C D E G A (hợp mọi hợp âm của pad nền C - Am - F - G)
  - dây trầm C/G ngân theo ô nhịp
Vòng lặp liền mạch: độ dài đúng 16 ô nhịp, đuôi tiếng vang được cuộn về đầu.
python build/combat_audio.py [ra=game/public/assets/combat.wav]
"""
import os
import sys
import wave

import numpy as np
from scipy.signal import lfilter

SR = 44100
BPM = 92
BEAT = 60 / BPM
BARS = 16
N = int(round(BARS * 4 * BEAT * SR))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "game", "public", "assets", "combat.wav")
rng = np.random.default_rng(5)
mix = np.zeros(N + SR * 3)          # chừa đuôi, cuộn về đầu ở cuối


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def lowpass(x, a):
    return lfilter([a], [1, a - 1], x)


def add(sig, t0, gain=1.0):
    i = int(t0 * SR); mix[i:i + len(sig)] += sig[:len(mix) - i] * gain


def taiko(f0=62, dur=0.7):
    t = np.arange(int(dur * SR)) / SR
    pitch = f0 * (1 + 0.6 * np.exp(-t * 18))
    body = np.sin(2 * np.pi * np.cumsum(pitch) / SR) * np.exp(-t * 6.5)
    skin = lowpass(rng.standard_normal(len(t)), 0.08) * np.exp(-t * 40) * 0.35
    return body + skin


def shaker(dur=0.09):
    t = np.arange(int(dur * SR)) / SR
    x = rng.standard_normal(len(t)); x = x - lowpass(x, 0.35)          # bỏ trầm, còn tiếng xào
    return x * np.sin(np.pi * t / t[-1]) ** 2


def pizz(m, dur=0.55):
    t = np.arange(int(dur * SR)) / SR; f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(4 * np.pi * f * t) + 0.18 * np.sin(6 * np.pi * f * t)
    return s * np.exp(-t * 7) * (1 - np.exp(-t * 600))


def bass(m, dur):
    t = np.arange(int(dur * SR)) / SR; f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)
    e = np.minimum(1, t / 0.04) * np.exp(-t * 1.2)
    return lowpass(s * e, 0.2)


PENTA = [60, 62, 64, 67, 69, 72, 74, 76]
ROOT = [36, 36, 33, 33, 41, 41, 43, 43] * 2          # C C A A F F G G (trùng tiến trình pad nền, nhưng không cần khớp thời điểm)
for bar in range(BARS):
    b0 = bar * 4 * BEAT
    # trống: phách 1, 3 (+ nốt lót ở 3.5 mỗi ô chẵn), ô cuối mỗi 4 ô thêm dồn nhẹ 4, 4.5
    hits = [(0, 1.0), (2, 0.8)] + ([(3.5, 0.45)] if bar % 2 else [])
    if bar % 4 == 3: hits += [(3, 0.5), (3.5, 0.6)]
    for beat, g in hits: add(taiko(), b0 + beat * BEAT, g)
    for e8 in range(8): add(shaker(), b0 + e8 * BEAT / 2, 0.10 if e8 % 2 else 0.16)
    add(bass(ROOT[bar], 4 * BEAT), b0, 0.55)
    # pizzicato: móc đơn, đường giai điệu đi lên xuống trong ngũ cung, thưa ở nửa đầu bài
    idx = rng.integers(0, 4)
    for e8 in range(8):
        if bar < 4 and e8 % 2: continue
        idx = int(np.clip(idx + rng.choice([-1, 1, 1, 2, -2]), 0, len(PENTA) - 1))
        add(pizz(PENTA[idx]), b0 + e8 * BEAT / 2 + rng.uniform(0, 0.006), 0.22 if e8 % 2 else 0.3)

tail = mix[N:].copy(); mix = mix[:N]; mix[:len(tail)] += tail           # vòng lặp liền
mix = mix / np.abs(mix).max() * 0.7
st = np.stack([mix, np.roll(mix, int(0.009 * SR))], 1)
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype(np.int16).tobytes())
print("ok", OUT, f"{N / SR:.1f}s")
