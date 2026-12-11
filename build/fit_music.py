"""Khớp một bản nhạc gen sẵn vào cảnh đánh: kéo nhịp về đúng BPM của cảnh, dời phách để nhát chém rơi đúng phách.
Chạy bằng venv của ACE (có librosa):  python build/fit_music.py <vào.wav> <ra.wav> [bpm=147]
"""
import sys, json, subprocess, numpy as np, librosa, soundfile as sf

SR = 44100
src, dst = sys.argv[1], sys.argv[2]
BPM = float(sys.argv[3]) if len(sys.argv) > 3 else 147.0
HITS = np.array([268, 406, 434, 602]) / 24          # khung chớp (giây trên video)
SECT = [("cang 0-9", 0, 9.1), ("lao toi 9-11", 9.1, 11.2), ("giao chien 11-20", 11.2, 20.1),
        ("dong bang 20-25", 20.1, 25.1), ("dinh 25-27", 25.1, 26.7), ("ket 27-34", 26.7, 34.2)]

y, _ = librosa.load(src, sr=SR, mono=False)
mono = y.mean(0)
P = 60 / BPM
tempo, _ = librosa.beat.beat_track(y=mono, sr=SR, start_bpm=BPM)
tempo = float(np.atleast_1d(tempo)[0])
est = min((tempo * k for k in (0.5, 1, 2)), key=lambda v: abs(v - BPM))
rate = BPM / est if abs(BPM / est - 1) < 0.08 else 1.0       # chỉ kéo nhẹ, không méo tiếng
if rate != 1.0:
    y = np.stack([librosa.effects.time_stretch(c, rate=rate) for c in y])
mono = y.mean(0)

# pha phách: dùng onset envelope gấp theo chu kỳ phách, tìm pha mạnh nhất
hop = 256
env = librosa.onset.onset_strength(y=mono, sr=SR, hop_length=hop)
tt = np.arange(len(env)) * hop / SR
ph = np.linspace(0, P, 96, endpoint=False)
score = [env[np.clip(np.round((np.arange(p, tt[-1], P)) * SR / hop).astype(int), 0, len(env) - 1)].sum() for p in ph]
phase = ph[int(np.argmax(score))]                            # phách của nhạc nằm ở phase + k*P
shift = ((HITS[0] - phase) % P)                              # dời để có phách tại khung chớp đầu
if shift > P / 2: shift -= P                                 # dời ít nhất (âm = cắt bớt đầu)
n = int(round(shift * SR))
y = np.concatenate([np.zeros((2, n)), y], 1) if n > 0 else y[:, -n:]
L = 34.3
y = y[:, :int(L * SR)]
if y.shape[1] < int(L * SR): y = np.pad(y, ((0, 0), (0, int(L * SR) - y.shape[1])))
sf.write(dst, y.T, SR, subtype="FLOAT")

# báo cáo: nhát chém có trúng phách/điểm nhấn của nhạc không, và độ to từng đoạn
mono = y.mean(0)
env = librosa.onset.onset_strength(y=mono, sr=SR, hop_length=hop); med = np.median(env) + 1e-9
hit = [float(env[max(0, int(h * SR / hop) - 4):int(h * SR / hop) + 5].max() / med) for h in HITS]
rms = {nm: round(float(20 * np.log10(np.sqrt((mono[int(a * SR):int(b * SR)] ** 2).mean()) + 1e-9)), 1) for nm, a, b in SECT}
print("@@FIT", json.dumps(dict(file=src.split("/")[-1], tempo=round(tempo, 1), stretch=round(rate, 3), shift=round(shift, 3),
                               hit_strength=[round(h, 1) for h in hit], rms=rms), ensure_ascii=False))
