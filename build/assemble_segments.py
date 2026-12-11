"""Nối 4 đoạn nhạc gen riêng (căng / đánh / đóng băng / đỉnh+kết) đúng mốc hình, cùng lưới phách 147 BPM.
Chạy bằng venv của ACE (librosa):  python build/assemble_segments.py <thư mục chứa seg1..seg4> <ra.wav>
"""
import sys, os, json, numpy as np, librosa, soundfile as sf

SR, BPM = 44100, 147.0
P = 60 / BPM
HIT1, E3, HIT4, END = 268 / 24, 482 / 24, 602 / 24, 34.3       # nhát chém đầu, bắt đầu tua chậm, va chạm đỉnh, hết phim
d = sys.argv[1]; dst = sys.argv[2]
ld = lambda n: librosa.load(os.path.join(d, n), sr=SR, mono=False)[0]
out = np.zeros((2, int((END + 1) * SR)))
info = {}


def to_bpm(y, name):
    t, _ = librosa.beat.beat_track(y=y.mean(0), sr=SR, start_bpm=BPM)
    t = float(np.atleast_1d(t)[0]); est = min((t * k for k in (0.5, 1, 2)), key=lambda v: abs(v - BPM))
    r = BPM / est if abs(BPM / est - 1) < 0.08 else 1.0
    info[name] = dict(tempo=round(t, 1), stretch=round(r, 3))
    return np.stack([librosa.effects.time_stretch(c, rate=r) for c in y]) if r != 1.0 else y


def first_hit(y, within=1.0):
    """cú nổ đầu đoạn: onset mạnh nhất trong 'within' giây đầu"""
    env = librosa.onset.onset_strength(y=y.mean(0), sr=SR, hop_length=128)
    k = int(np.argmax(env[:int(within * SR / 128)])); return k * 128 / SR


def swell_peak(y, last=3.0):
    """đỉnh to nhất trong 'last' giây cuối (cao trào cuối đoạn)"""
    m = y.mean(0); h = 512; a = max(0, len(m) - int(last * SR))
    e = np.array([np.sqrt((m[i:i + h] ** 2).mean()) for i in range(a, len(m) - h, h)])
    return (a + h * int(np.argmax(e))) / SR


def put(y, start, t_from, t_to, fi, fo, gain=1.0):
    """đặt đoạn y sao cho y[0] nằm ở 'start' (giây trên phim), chỉ giữ phần trên phim [t_from, t_to], fade vào/ra"""
    a, b = int(t_from * SR), int(t_to * SR)
    for i0 in range(a, b):
        break
    s0 = int((t_from - start) * SR); s1 = s0 + (b - a)
    seg = np.zeros((2, b - a)); lo, hi = max(0, s0), min(y.shape[1], s1)
    if hi > lo: seg[:, lo - s0:hi - s0] = y[:, lo:hi]
    n = len(seg[0]); fi, fo = int(fi * SR), int(fo * SR)
    if fi: seg[:, :fi] *= np.linspace(0, 1, fi)
    if fo: seg[:, n - fo:] *= np.linspace(1, 0, fo)
    out[:, a:b] += seg * gain


def norm(y): return y / (np.sqrt((y ** 2).mean()) + 1e-9)


s1 = ld("seg1_intro.wav"); s2 = to_bpm(ld("seg2_combat.wav"), "combat")
s3 = ld("seg3_freeze.wav"); s4 = to_bpm(ld("seg4_climax.wav"), "climax")

# 1) căng: cao trào cuối đoạn rơi ngay trước nhát chém đầu
pk = swell_peak(s1); st1 = HIT1 - 0.03 - pk
if st1 > 0:                                   # nhạc phải có từ giây 0: lặp lại vài phách đầu của đoạn căng (đúng số phách nên không lệch nhịp)
    k = int(np.ceil(st1 / P)); n = int(round(k * P * SR)); xf = int(0.04 * SR)
    head = s1[:, :n].copy(); body = s1.copy()
    body[:, :xf] *= np.linspace(0, 1, xf); head[:, n - xf:] *= np.linspace(1, 0, xf)
    s1 = np.concatenate([head[:, :n - xf], head[:, n - xf:] + body[:, :xf], body[:, xf:]], 1)
    st1 -= (n - xf) / SR; info["intro_extended_beats"] = k
# 2) đánh: cú nổ đầu đoạn đúng nhát chém đầu -> phách sau đó trùng lưới 147 BPM
h2 = first_hit(s2); st2 = HIT1 - h2
# 3) đóng băng: tiếng hít vào cuối đoạn rơi ngay trước va chạm đỉnh
pk3 = swell_peak(s3, 1.5); st3 = HIT4 - 0.03 - pk3
st3 = max(st3, E3 - 1.0)
# 4) đỉnh + kết: cú nổ đầu đoạn đúng va chạm đỉnh
h4 = first_hit(s4); st4 = HIT4 - h4

# mức to tương đối: căng nhỏ, đánh to, đóng băng rất nhỏ, đỉnh to nhất
g1, g2, g3, g4 = 0.55, 1.0, 0.35, 1.1
A = lambda y: norm(y) * 0.12
put(A(s1), st1, 0.0, HIT1 + 0.06, 0.3, 0.06, g1)
put(A(s2), st2, HIT1 - 0.01, E3 + 0.6, 0.01, 0.9, g2)                 # nhạc đánh kéo sang tua chậm rồi tắt dần
put(A(s3), st3, E3 + 0.1, HIT4 + 0.05, 0.8, 0.05, g3)
put(A(s4), st4, HIT4 - 0.01, END, 0.01, 1.5, g4)
out = out[:, :int(END * SR)]
out *= 0.9 / np.abs(out).max()
sf.write(dst, out.T, SR, subtype="FLOAT")

# báo cáo: nhát chém có trúng phách không
m = out.mean(0); env = librosa.onset.onset_strength(y=m, sr=SR, hop_length=256); med = np.median(env) + 1e-9
hits = [268, 406, 434, 602]
info.update(starts=dict(intro=round(st1, 2), combat=round(st2, 2), freeze=round(st3, 2), climax=round(st4, 2)),
            intro_peak=round(pk, 2), combat_hit=round(h2, 2), freeze_swell=round(pk3, 2), climax_hit=round(h4, 2),
            hit_strength=[round(float(env[max(0, int(f / 24 * SR / 256) - 4):int(f / 24 * SR / 256) + 5].max() / med), 1) for f in hits],
            rms={k: round(float(20 * np.log10(np.sqrt((m[int(a * SR):int(b * SR)] ** 2).mean()) + 1e-9)), 1)
                 for k, a, b in (("cang", 0, 9), ("lao", 9.1, 11.1), ("danh", 11.2, 20), ("bang", 21, 25), ("dinh", 25.1, 27), ("ket", 28, 34))})
print("@@SEG", json.dumps(info))
