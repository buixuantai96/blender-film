"""Nhạc + tiếng động cho previz trận đấu (tự tổng hợp hoàn toàn, không dùng nhạc/âm thanh có bản quyền).

Khớp theo blend/fight_shots.json (frame phim, 24 fps). Cấu trúc nhạc (Rê thứ):
  0.0-7.4 s   căng: dây trầm D-A ngân, trống taiko thưa dần dồn, lớp ngân cao
  7.4-9.9 s   dồn: taiko móc đơn tăng dần, ostinato dây vào nhỏ, tiếng riser
  9.9-11.1 s  tua chậm mũi giáo: nhạc chìm, chỉ còn trầm + nhịp tim
  11.2-20.1 s giao chiến: 150 BPM, taiko + ostinato dây móc kép + bass, hợp âm Dm-Bb-C-A, stab ở mỗi khung chớp
  20.1-21.0 s tua chậm trước khi đóng băng: riser ngược
  21.1-25.0 s ĐÓNG BĂNG: cắt nhạc, chỉ còn chuông + lớp ngân cao + tiếng tích tắc
  25.1 s      va chạm đỉnh: hợp âm lớn + cuộn trống
  26.7-34.2 s dư âm: piano nhẹ kiểu anime, Rê thứ về Fa trưởng
Tiếng động: va kiếm-giáo (kim loại phi điều hoà + vang), vút gió, bước chân, tiếp đất, xích, móc cắm đất + đá vụn,
lăn, trượt đất, tim đập, "dừng thời gian", tra kiếm vào vỏ, gió nền.
python build/fight_audio.py -> review/fight_audio.wav (+ ghép vào review/fight_previz.mp4)
"""
import json
import os
import subprocess
import wave

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SR = 44100
FPS = 24
SHOTS = json.load(open(os.path.join(ROOT, "blend", "fight_shots.json"), encoding="utf-8"))
NF = SHOTS[-1]["out1"] + 1
DUR = NF / FPS
N = int((DUR + 3) * SR)
rng = np.random.default_rng(3)
music = np.zeros((N, 2)); sfx = np.zeros((N, 2)); verb = np.zeros((N, 2))


def T(frame):                                       # frame phim -> giây
    return frame / FPS


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def tt(d):
    return np.arange(int(d * SR)) / SR


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def lp(x, f, order=2):
    return sosfilt(butter(order, f, "lowpass", fs=SR, output="sos"), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, "highpass", fs=SR, output="sos"), x)


def put(bus, sig, t0, gain=1.0, pan=0.0, rev=0.0):
    i = int(t0 * SR)
    if i >= N: return
    sig = sig[:N - i] * gain
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    bus[i:i + len(sig), 0] += sig * l * 1.41; bus[i:i + len(sig), 1] += sig * r * 1.41
    if rev:
        verb[i:i + len(sig), 0] += sig * l * rev; verb[i:i + len(sig), 1] += sig * r * rev


def stretch(x, k):
    """tua chậm: kéo dài k lần (giọng trầm xuống như phim quay chậm)"""
    n = int(len(x) * k); return np.interp(np.arange(n) / k, np.arange(len(x)), x)


def env_ad(n, a, d):
    t = np.arange(n) / SR; return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)


# ---------------------------------------------------------------- tiếng động
def clash(big=1.0):
    d = 1.6 + 2.0 * big; t = tt(d)
    base = rng.uniform(430, 620)
    s = np.zeros(len(t))
    for k, (ratio, dec, g) in enumerate(((1, 1.4, 1), (2.76, 0.9, .7), (5.40, 0.5, .5), (8.93, 0.3, .35), (13.3, 0.18, .25), (3.9, 0.7, .4))):
        f = base * ratio * rng.uniform(0.99, 1.01)
        s += g * np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t / (dec * (0.6 + big))) * (1 + 0.3 * np.sin(2 * np.pi * rng.uniform(3, 7) * t))
    s *= 0.35
    click = hp(rng.standard_normal(len(t)), 2500) * np.exp(-t / 0.012) * 1.2
    grind = bp(rng.standard_normal(len(t)), 1800, 7000) * np.exp(-t / 0.08) * 0.5
    out = s + click + grind
    if big > 0.5:                                   # thêm tiếng nổ trầm
        f = 70 * (1 + 1.5 * np.exp(-t * 14)); out += 0.9 * big * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.45)
        out += 0.5 * big * lp(rng.standard_normal(len(t)), 400) * np.exp(-t / 0.25)
    return out


def whoosh(d=0.45, f0=350, f1=2200, g=1.0):
    n = int(d * SR); x = rng.standard_normal(n); out = np.zeros(n); blk = 512
    for i in range(0, n, blk):                       # băng lọc trượt theo thời gian
        u = i / n; fc = f0 * (f1 / f0) ** u
        out[i:i + blk] = bp(x[max(0, i - 2048):i + blk], fc * 0.6, min(fc * 1.7, 18000))[-len(x[i:i + blk]):]
    e = np.sin(np.pi * np.linspace(0, 1, n)) ** 1.6
    return out * e * g * 1.6


def step():
    t = tt(0.16)
    return 0.8 * np.sin(2 * np.pi * 75 * t) * np.exp(-t / 0.035) + bp(rng.standard_normal(len(t)), 300, 2500) * np.exp(-t / 0.04) * 0.6


def thud(g=1.0):
    t = tt(0.7); f = 55 * (1 + 1.2 * np.exp(-t * 20))
    return g * (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.18) + 0.6 * lp(rng.standard_normal(len(t)), 900) * np.exp(-t / 0.09))


def chain(d=0.6, dens=70):
    n = int(d * SR); out = np.zeros(n)
    for _ in range(int(dens * d)):
        i = rng.integers(0, n - 2000); t = tt(0.03); f = rng.uniform(2500, 6500)
        out[i:i + len(t)] += np.sin(2 * np.pi * f * t) * np.exp(-t / 0.006) * rng.uniform(0.2, 0.6)
    return out


def debris(d=1.2):
    n = int(d * SR); out = np.zeros(n)
    for _ in range(40):
        i = int(min(n - 6000, abs(rng.normal(0, 0.3)) * SR)); t = tt(0.12); f = rng.uniform(300, 1800)
        out[i:i + len(t)] += bp(rng.standard_normal(len(t)), f * 0.7, f * 1.5) * np.exp(-t / 0.02) * rng.uniform(0.2, 0.8)
    return out + lp(rng.standard_normal(n), 600) * np.exp(-np.arange(n) / SR / 0.35) * 0.4


def scrape(d=0.45):
    n = int(d * SR); x = bp(rng.standard_normal(n), 200, 3000)
    return x * (0.6 + 0.4 * np.sin(np.linspace(0, 40, n))) * np.sin(np.pi * np.linspace(0, 1, n)) * 0.7


def heartbeat():
    t = tt(0.5); b = np.sin(2 * np.pi * 48 * t) * np.exp(-t / 0.06)
    out = np.zeros(int(0.8 * SR)); out[:len(t)] += b; i = int(0.22 * SR); out[i:i + len(t)] += 0.7 * b
    return lp(out, 200)


def bell(f=1760, d=4.0):
    t = tt(d); s = sum(g * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (d * k)) for r, g, k in ((1, 1, .4), (2.0, .4, .25), (2.76, .3, .18), (5.4, .15, .08)))
    return s * (1 - np.exp(-t * 400))


def tick():
    t = tt(0.05); return hp(rng.standard_normal(len(t)), 3000) * np.exp(-t / 0.005) + 0.4 * np.sin(2 * np.pi * 2200 * t) * np.exp(-t / 0.01)


def rev_swell(d=1.0):
    n = int(d * SR); x = hp(rng.standard_normal(n), 1500)
    return x * np.linspace(0, 1, n) ** 3


def cloth(d=0.25):
    n = int(d * SR); return bp(rng.standard_normal(n), 400, 3500) * np.sin(np.pi * np.linspace(0, 1, n)) ** 2 * 0.5


def sheathe():
    s = whoosh(0.25, 2500, 6000, 0.4); t = tt(0.25)
    c = np.zeros(len(s) + int(0.3 * SR)); c[:len(s)] += s
    i = len(s); cl = (0.5 * hp(rng.standard_normal(len(t)), 2000) * np.exp(-t / 0.008) + 0.4 * np.sin(2 * np.pi * 3100 * t) * np.exp(-t / 0.05))
    c[i:i + len(cl)] += cl[:len(c) - i]; return c


# ---------------------------------------------------------------- tiếng thu thật (Kenney Impact Sounds + RPG Audio, CC0)
KEN = os.path.join(ROOT, "audio", "sfx_kenney")


def smp(name):
    """đọc 1 mẫu .ogg của Kenney -> mono float"""
    p = next((os.path.join(dp, f) for dp, _, fs in os.walk(KEN) for f in fs if f == name + ".ogg"), None)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64); return x / (np.abs(x).max() + 1e-9)


def pitch(x, k):
    """đổi cao độ bằng đổi tốc độ (k>1 cao hơn, ngắn hơn)"""
    n = int(len(x) / k); return np.interp(np.arange(n) * k, np.arange(len(x)), x)


def mixin(*parts):
    n = max(len(p) + int(o * SR) for p, o, g in parts); out = np.zeros(n)
    for p, o, g in parts: i = int(o * SR); out[i:i + len(p)] += p * g
    return out


_ci = [0]


def clash_real(big=1.0):
    """va kiếm-giáo bằng tiếng thật nhiều lớp: chát (kim loại nhẹ + chặt), ngân thép (nồi kim loại), lưỡi trượt 'sing',
    độ nặng (tấm thép / chuông cho cú lớn) + nổ trầm tổng hợp nhẹ"""
    i = _ci[0]; _ci[0] += 1; v = lambda k: f"{i % k:03d}"
    hit = smp("impactMetal_light_" + v(5)); crack = smp("chop")
    ring = pitch(smp(f"metalPot{1 + i % 3}"), rng.uniform(1.15, 1.35))
    sing = hp(smp("knifeSlice" + ("" if i % 2 else "2")), 1500)
    body = smp("impactPlate_heavy_" + v(5)) if big >= 0.6 else smp("impactPlate_light_" + v(5))
    parts = [(hit, 0, 1.0), (crack, 0, 0.5), (ring, 0.005, 0.55 + 0.2 * big), (sing, 0.02, 0.35), (body, 0, 0.5 + 0.3 * big)]
    if big >= 1.0: parts.append((pitch(smp("impactBell_heavy_00" + str(i % 2)), 1.6), 0.01, 0.45 * big))
    out = mixin(*parts)
    t = np.arange(len(out)) / SR
    if big > 0.5:                                   # nổ trầm nhẹ cho cú lớn (tiếng thu thật thiếu dải trầm)
        f = 70 * (1 + 1.5 * np.exp(-t * 14)); out += 0.5 * big * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.4)
    return out * 0.8


if os.path.isdir(KEN):
    clash_synth, scrape_synth, step_synth, sheathe_synth = clash, scrape, step, sheathe
    clash = clash_real
    scrape = lambda d=0.45: stretch(hp(smp("knifeSlice2"), 800), max(1.0, d / 0.57)) * 0.8
    _st = [0]
    def step():
        _st[0] += 1; return smp(f"footstep_grass_{_st[0] % 5:03d}") * 0.6
    sheathe = lambda: mixin((smp("drawKnife3"), 0, 1.0), (smp("metalClick"), 0.42, 0.6))
    print("@@SFX real (Kenney CC0)")

# ---------------------------------------------------------------- đặt tiếng động theo frame phim
F = T
for f in range(200, 238, 5): put(sfx, step(), F(f), 0.45 - 0.1 * (f < 218), pan=0.1)       # Vi lao tới
put(sfx, stretch(whoosh(0.5, 200, 1200), 2.6), F(238), 0.8, rev=0.2)                    # mũi giáo tua chậm
for f in (240, 256): put(sfx, heartbeat(), F(f), 0.9)
put(sfx, clash(1.0), F(268), 1.0, rev=0.5)                                              # KHUNG CHỚP 1
put(sfx, scrape(0.5), F(284), 0.6, pan=-0.2); put(sfx, scrape(0.4), F(285), 0.5, pan=0.2)
put(sfx, whoosh(0.3, 300, 1500), F(301), 0.5); put(sfx, thud(0.7), F(315), 0.8)          # Vi nhảy lùi, tiếp đất
put(sfx, whoosh(0.35, 500, 3000), F(325), 0.7)                                           # phóng xích
put(sfx, chain(1.0, 90), F(323), 0.7, pan=0.2)
put(sfx, stretch(chain(0.5, 120), 1.6), F(332), 0.8, rev=0.15)
put(sfx, thud(1.2), F(345), 1.0); put(sfx, debris(1.4), F(345), 0.9, rev=0.2)            # móc cắm đất
put(sfx, cloth(0.35), F(344), 0.6, pan=0.3); put(sfx, thud(0.5), F(353), 0.6, pan=0.3)   # Linh lăn
put(sfx, chain(0.8, 60), F(358), 0.4, pan=-0.2)                                          # xích rút về
put(sfx, bell(3200, 0.6), F(368), 0.12)                                                  # ánh mắt Linh
for f in range(378, 394, 3): put(sfx, step(), F(f), 0.5)                                # Linh lao tới
put(sfx, whoosh(0.4, 300, 2500), F(380), 0.6)
put(sfx, whoosh(0.22, 600, 4000), F(397), 0.8, pan=-0.2)                                 # chém 1
put(sfx, clash(0.6), F(406), 0.9, pan=-0.1, rev=0.35)                                    # KHUNG CHỚP 2
put(sfx, whoosh(0.2, 600, 4000), F(411), 0.8, pan=0.2)                                   # chém 2
put(sfx, clash(0.5), F(415), 0.85, pan=0.15, rev=0.3)
put(sfx, stretch(whoosh(0.22, 600, 4000), 1.4), F(422), 0.8)                             # chém 3 (x0.7)
put(sfx, clash(0.8), F(434), 1.0, rev=0.4)                                               # KHUNG CHỚP 3
put(sfx, whoosh(0.3, 300, 1400), F(445), 0.5, pan=-0.3); put(sfx, whoosh(0.3, 300, 1400), F(446), 0.5, pan=0.3)
put(sfx, thud(0.6), F(456), 0.6, pan=-0.3); put(sfx, thud(0.6), F(457), 0.6, pan=0.3)
put(sfx, thud(0.8), F(466), 0.7); put(sfx, whoosh(0.5, 250, 1800), F(468), 0.7)          # bật nhảy
put(sfx, whoosh(0.4, 400, 2500), F(474), 0.6)
put(sfx, stretch(whoosh(0.4, 200, 1500), 3.5), F(482), 0.7, rev=0.3)                     # tua chậm trước đóng băng
put(sfx, heartbeat(), F(486), 1.0); put(sfx, heartbeat(), F(498), 1.1)
put(sfx, rev_swell(0.9), F(506) - 0.9, 0.5)                                              # hút vào ... rồi dừng thời gian
put(sfx, bell(1320, 5.0), F(506), 0.35, rev=0.6); put(sfx, bell(1980, 4.0), F(506), 0.2, pan=0.4, rev=0.6)
put(sfx, stretch(clash(0.3), 6.0) * 0.5, F(506), 0.1, rev=0.4)                          # tia lửa đứng yên: vang kim loại kéo dài
for f in range(518, 600, 12): put(sfx, tick(), F(f), 0.25, pan=0.5 * np.sin(f))         # tích tắc
put(sfx, rev_swell(0.35), F(602) - 0.35, 0.8)
put(sfx, clash(1.6), F(602), 1.25, rev=0.6)                                              # VA CHẠM ĐỈNH
put(sfx, whoosh(0.35, 300, 3000), F(606), 0.8, pan=-0.5); put(sfx, whoosh(0.35, 300, 3000), F(608), 0.8, pan=0.5)
put(sfx, stretch(thud(1.0), 1.8), F(625), 0.9)                                           # Linh tiếp đất (x0.5)
put(sfx, thud(0.5), F(649), 0.5, pan=-0.3); put(sfx, thud(0.6), F(661), 0.6, pan=-0.3)   # Vi trúng đòn, khuỵu
put(sfx, cloth(0.4), F(713), 0.5); put(sfx, sheathe(), F(738), 0.6, rev=0.2)             # Linh quay lại, tra kiếm
# gió nền: to ở đầu và cuối, nhỏ khi giao chiến, mất khi đóng băng
t = np.arange(N) / SR
wind = lp(rng.standard_normal(N), 700) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.13 * t) ** 2)
wl = np.interp(t, [0, 7, 11, 20, 21.0, 21.1, 25.0, 25.2, 27, DUR], [0.5, 0.4, 0.15, 0.15, 0.1, 0.0, 0.0, 0.1, 0.3, 0.35])
sfx[:, 0] += wind * wl * 0.35; sfx[:, 1] += np.roll(wind, 800) * wl * 0.35


# ---------------------------------------------------------------- nhạc
def string_pad(m, d, att=0.6, rel=1.0, bright=1500):
    t = tt(d); f = hz(m); s = np.zeros(len(t))
    for det in (-0.12, 0.0, 0.11):                   # 3 saw lệch nhẹ
        ph = (f * 2 ** (det / 12) * t + rng.uniform()) % 1; s += 2 * ph - 1
    s = lp(s, bright, 2) * np.minimum(1, t / att) * np.minimum(1, (d - t) / rel).clip(0)
    return s * 0.3


def taiko(f0=58, g=1.0, d=0.8):
    t = tt(d); f = f0 * (1 + 0.6 * np.exp(-t * 18))
    return g * (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6) + 0.3 * lp(rng.standard_normal(len(t)), 1500) * np.exp(-t * 40))


def stacc(m, d=0.12, bright=3000):
    t = tt(d); f = hz(m); ph = (f * t) % 1
    return lp(2 * ph - 1, bright) * np.minimum(1, t / 0.004) * np.exp(-t / 0.06) * 0.35


def piano(m, d=2.5):
    t = tt(d); f = hz(m)
    s = sum(g * np.sin(2 * np.pi * f * k * t * (1 + 0.0004 * k * k)) * np.exp(-t * (1.2 + 0.9 * k)) for k, g in ((1, 1), (2, .45), (3, .22), (4, .1)))
    return s * (1 - np.exp(-t * 500)) * 0.4


def stab(ms, d=1.6):
    s = sum(string_pad(m, d, 0.01, 1.4, 4000) for m in ms); k = taiko(45, 1.2, 1.2)
    s[:len(k)] += k[:len(s)]; return s


Dm, Bb, Cmaj, Amaj = [38, 50, 53, 57, 62], [34, 46, 50, 53, 58], [36, 48, 52, 55, 60], [33, 45, 49, 52, 57]
# 1) căng 0-11.1 s: dây trầm D-A
for m, g in ((38, .9), (45, .7), (50, .35)): put(music, string_pad(m, 11.6, 2.5, 1.5, 900), 0.0, g, rev=0.3)
put(music, sum(string_pad(m, 7.0, 3.0, 2.0, 5000) for m in (74, 81)) * 0.4, 3.0, 0.6, rev=0.5)   # lớp ngân cao
for tb in (0.0, 2.8, 5.0, 6.4, 7.2):
    put(music, taiko(50, 1.0, 1.4), tb, 0.9, rev=0.4)
k = 7.4; dt = 0.42
while k < 9.85:                                     # dồn: taiko nhanh dần + ostinato vào nhỏ
    put(music, taiko(62, 0.5 + 0.5 * (k - 7.4) / 2.4), k, 0.6); k += dt; dt = max(0.16, dt * 0.88)
BEAT = 60 / 150; S16 = BEAT / 4
OST = [62, 62, 65, 62, 69, 62, 65, 62, 62, 62, 65, 62, 70, 69, 65, 64]
for i in range(int(2.4 / S16)):
    put(music, stacc(OST[i % 16] - 12, 0.12, 1800), 7.5 + i * S16, 0.25 + 0.3 * i / (2.4 / S16))
put(music, rev_swell(2.4), 7.5, 0.25)
# 2) giao chiến 11.17-20.1 s
t0, t1 = T(268), T(482)
CH = [Dm, Bb, Cmaj, Amaj]
nbar = int((t1 - t0) / (4 * BEAT)) + 1
for b in range(nbar):
    bt = t0 + b * 4 * BEAT; ch = CH[b % 4]
    for m in ch[1:4]: put(music, string_pad(m, 4 * BEAT + 0.3, 0.05, 0.3, 2500), bt, 0.32, rev=0.2)
    for beat, g in ((0, 1.0), (1.5, 0.6), (2, 0.85), (3, 0.6), (3.5, 0.7)):
        if bt + beat * BEAT < t1: put(music, taiko(60, g), bt + beat * BEAT, 0.75)
    for i in range(16):
        tt_ = bt + i * S16
        if tt_ >= t1: break
        put(music, stacc(OST[i] + (ch[1] - 50), 0.11), tt_, 0.5, pan=-0.3 + 0.6 * (i % 2))
        if i % 2 == 0: put(music, stacc(ch[0], 0.18, 700) * 1.4, tt_, 0.55)
for f in (406, 434): put(music, stab(Bb if f == 406 else Amaj, 1.2), T(f), 0.5, rev=0.3)
put(music, stab(Dm, 1.8), T(268), 0.6, rev=0.4)
# 3) tua chậm trước đóng băng + đóng băng
put(music, string_pad(38, 1.2, 0.05, 0.4, 600), T(482), 0.8)
put(music, stretch(rev_swell(0.6), 1.6), T(482), 0.35)
for m, g in ((81, .5), (86, .35), (88, .3), (93, .2)):                                  # lớp ngân trong suốt
    put(music, np.sin(2 * np.pi * hz(m) * tt(4.0) * (1 + 0.002 * np.sin(2 * np.pi * 5 * tt(4.0)))) * np.minimum(1, tt(4.0) / 0.8)
        * np.minimum(1, (4.0 - tt(4.0)) / 0.4).clip(0) * 0.15, T(506), g, rev=0.6)
# 4) đỉnh + dư âm
put(music, stab(Dm, 3.0), T(602), 0.9, rev=0.6)
for i in range(14): put(music, taiko(55 + i, 0.4 + 0.04 * i), T(602) + 0.4 + i * 0.07, 0.5)
t_a = T(641)
for i, (ms, d) in enumerate(((Dm, 2.4), (Bb, 2.4), ([36, 48, 52, 55, 60], 2.4), ([41, 53, 57, 60, 65], 3.5))):
    for m in ms[1:4]: put(music, string_pad(m + 12, d + 0.8, 1.0, 1.2, 1200), t_a + i * 2.4, 0.18, rev=0.5)
MEL = [(0, 69), (0.6, 65), (1.2, 67), (1.5, 69), (2.4, 72), (3.0, 70), (3.6, 69), (4.8, 67), (5.4, 65), (6.0, 64),
       (7.2, 65), (7.8, 69), (8.4, 72), (9.0, 77)]
for dtm, m in MEL: put(music, piano(m, 3.0), t_a + dtm, 0.55, pan=0.1, rev=0.5)
for dtm, m in ((0, 50), (2.4, 46), (4.8, 48), (7.2, 41)): put(music, piano(m, 3.5), t_a + dtm, 0.45, rev=0.4)
# cắt nhạc lúc đóng băng (chỉ giữ lớp ngân), giảm nhạc trong lúc tua chậm mũi giáo
g = np.interp(t, [0, T(238) - 0.05, T(238) + 0.2, T(267), T(268), T(482), T(482) + 0.2], [1, 1, 0.35, 0.35, 1, 1, 0.6])
music *= g[:, None]


# ---------------------------------------------------------------- nhạc ACE-Step (build/ace_music.py) thay nhạc tổng hợp
def load(name):
    path = name if os.path.isfile(name) else os.path.join(ROOT, "audio", "ace", name + ".wav")
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path,
                          "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


def downbeat(x, t_from, t_to):
    """đỉnh onset mạnh nhất trong khoảng -> cắt đúng phách"""
    m = x.mean(1); h = 256; a, b = int(t_from * SR), int(t_to * SR)
    e = np.array([np.sqrt((m[i:i + h] ** 2).mean()) for i in range(a, b, h)])
    return (a + h * (int(np.argmax(np.maximum(0, np.diff(e)))) + 1)) / SR


def seg(x, t0, d, fi=0.02, fo=0.3):
    s = x[int(t0 * SR):int((t0 + d) * SR)].copy(); n = len(s)
    s[:int(fi * SR)] *= np.linspace(0, 1, int(fi * SR))[:, None]
    s[n - int(fo * SR):] *= np.linspace(1, 0, int(fo * SR))[:, None]
    return s


def place(bus, s, t0, gain):
    i = int(t0 * SR); n = min(len(s), N - i); bus[i:i + n] += s[:n] * gain


ONE = os.environ.get("MUSIC", "ace")
ACE = (ONE == "ace" and os.path.exists(os.path.join(ROOT, "audio", "ace", "fight_42.wav"))) or os.path.isfile(ONE)
if os.path.isfile(ONE) and os.environ.get("FIT"):
    # bài đã gen đúng độ dài cảnh + đã căn phách (build/fit_music.py): đặt nguyên từ giây 0, không cắt ghép
    music[:] = 0
    place(music, seg(load(ONE), 0.0, DUR + 0.5, fi=0.05, fo=1.0), 0.0, 1.0)
    music *= 0.9 / max(1e-6, np.abs(music).max())
    print("@@FIT", os.path.basename(ONE))
elif os.path.isfile(ONE):
    # MỘT bài liền (Suno/ACE dài): giữ mạch nhạc liền, chỉ cắt ở chỗ thời gian bị bẻ (tua chậm, đóng băng)
    music[:] = 0
    x = load(ONE); m = x.mean(1); L = len(m) / SR
    hop = SR // 2
    e = np.array([20 * np.log10(np.sqrt((m[i:i + hop] ** 2).mean()) + 1e-9) for i in range(0, len(m) - hop, hop)])
    es = np.convolve(e, np.ones(6) / 6, "same")                          # trung bình trượt 3 s
    top = np.percentile(es, 90)
    rise = next((k * 0.5 for k in range(len(es)) if k * 0.5 > 6 and es[k] > top - 5), 20.0)   # lần đầu nhạc "bùng"
    rise = downbeat(x, max(0.1, rise - 1.0), rise + 0.5)
    s0 = rise - T(268)                                                   # đỉnh bùng rơi đúng khung chớp đầu
    pre = max(0.0, -s0); s0 = max(0.0, s0)
    place(music, seg(x, s0, T(482) - pre + 0.3, fi=1.0, fo=0.4), pre, 1.0)                   # căng -> giao chiến, liền mạch
    place(music, lp(seg(x, s0 + T(482) - pre, 1.0, fo=0.7), 900, 2), T(482), 0.5)            # tua chậm: mờ dần
    k = int(np.argmax(es[int((s0 + T(482)) * 2):int((L - 15) * 2)])) + int((s0 + T(482)) * 2) # đoạn mạnh nhất phía sau
    f1 = downbeat(x, max(0.1, k * 0.5 - 1.0), k * 0.5 + 0.5)
    place(music, seg(x, f1, T(641) - T(602) + 0.4, fo=0.8), T(602), 1.0)                     # va chạm đỉnh
    tail = DUR - T(641) + 0.5                                                                # kết: đúng đoạn kết của bài
    place(music, seg(x, max(0.0, L - tail - 0.3), tail, fi=1.0, fo=1.0), T(641), 1.0)
    for m_, gg in ((81, .5), (86, .35), (88, .3), (93, .2)):
        put(music, np.sin(2 * np.pi * hz(m_) * tt(4.0)) * np.minimum(1, tt(4.0) / 0.8)
            * np.minimum(1, (4.0 - tt(4.0)) / 0.4).clip(0) * 0.15, T(506), gg * 0.7, rev=0.6)
    gA = np.interp(t, [0, T(238) - 0.05, T(238) + 0.3, T(267), T(268)], [1, 1, 0.4, 0.4, 1])
    music *= gA[:, None]; music *= 0.9 / max(1e-6, np.abs(music).max())
    print("@@ONE", os.path.basename(ONE), f"len {L:.0f}s rise {rise:.1f}s -> start {s0:.1f}s, climax {f1:.1f}s")
elif ACE:
    music[:] = 0
    ten, fig, aft = load("tension_42"), load("fight_42"), load("after_11")
    # căng: bản tension_42 lớn dần, lấy từ 2 s để đỉnh crescendo rơi đúng khung chớp đầu
    place(music, seg(ten, 2.0, T(268) + 0.25, fi=1.2, fo=0.25), 0.0, 1.0)
    # giao chiến: đoạn dồn nhất của fight_42 (sau 31 s), bắt đầu đúng phách tại khung chớp 1
    f0 = downbeat(fig, 30.6, 31.6)
    place(music, seg(fig, f0, T(482) - T(268) + 0.4, fo=0.5), T(268), 1.0)
    place(music, lp(seg(fig, f0 + T(482) - T(268), 0.9, fo=0.6), 900, 2), T(482), 0.5)    # tua chậm: nhạc mờ dần
    # đỉnh: hợp âm lớn + đoạn mạnh nhất cuối bài
    f1 = downbeat(fig, 43.5, 44.5)
    place(music, seg(fig, f1, 1.9, fo=1.0), T(602), 1.0)
    # dư âm: piano after_11
    place(music, seg(aft, 0.0, DUR - T(641) + 0.5, fi=0.8, fo=1.0), T(641), 1.1)
    # giữ lớp ngân trong suốt lúc đóng băng
    for m, gg in ((81, .5), (86, .35), (88, .3), (93, .2)):
        put(music, np.sin(2 * np.pi * hz(m) * tt(4.0)) * np.minimum(1, tt(4.0) / 0.8)
            * np.minimum(1, (4.0 - tt(4.0)) / 0.4).clip(0) * 0.15, T(506), gg * 0.7, rev=0.6)
    gA = np.interp(t, [0, T(238) - 0.05, T(238) + 0.3, T(267), T(268)], [1, 1, 0.4, 0.4, 1])  # tua chậm mũi giáo: nhạc lùi xuống
    music *= gA[:, None]
    music *= 0.9 / max(1e-6, np.abs(music).max())
    print("@@ACE fight cut", round(f0, 2), round(f1, 2))

# ---------------------------------------------------------------- trộn: vang chung, giảm nhạc khi có va chạm lớn, giới hạn
ir_t = tt(2.4); ir = rng.standard_normal((len(ir_t), 2)) * np.exp(-ir_t / 0.55)[:, None]; ir[:, 0] = lp(ir[:, 0], 6000); ir[:, 1] = lp(ir[:, 1], 6000)
wet = np.stack([fftconvolve(verb[:, c], ir[:, c])[:N] for c in range(2)], 1) * 0.05
MG, SG = (1.0, 0.6) if ACE else (0.55, 0.8)
mix = music * MG + sfx * SG + wet
for nm, bus in (("music", music * MG), ("sfx", sfx * SG)):
    print("@@RMS", nm, " ".join(f"{20 * np.log10(np.sqrt((bus[int(a * SR):int(b * SR)] ** 2).mean()) + 1e-9):.0f}" for a, b in ((0, 7.4), (11.2, 20.1), (21.1, 25), (26.7, 34))))
mix = np.tanh(mix / np.abs(mix).max() * 1.6) / np.tanh(1.6) * 0.92
mix = mix[:int(DUR * SR)]
fade = int(1.0 * SR); mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
TAG = os.environ.get("TAG", "")
out = os.path.join(ROOT, "review", f"fight_audio{TAG}.wav")
with wave.open(out, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())
vid = os.path.join(ROOT, "review", "fight_previz.mp4"); tmp = os.path.join(ROOT, "review", f"fight_previz{TAG}.mp4") if TAG else vid.replace(".mp4", "_tmp.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", out, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k", "-shortest", tmp], check=True)
if not TAG: os.replace(tmp, vid)
print("ok", out, f"{DUR:.1f}s")
