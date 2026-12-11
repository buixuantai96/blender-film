"""Phân tích đặc trưng nhạc (tempo, giọng, năng lượng, độ sáng, mật độ nhịp) theo từng cửa sổ thời gian.
Dùng để so nhạc AI với nhạc tham khảo. ../ace-step-1.5/.venv/Scripts/python build/music_analyze.py file.wav [win=10] [json_out]
"""
import json, sys
import librosa, numpy as np
KEYS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def key_of(ch):
    best = None
    for i in range(12):
        for prof, nm in ((MAJ, "major"), (MIN, "minor")):
            r = np.corrcoef(np.roll(prof, i), ch)[0, 1]
            if best is None or r > best[0]: best = (r, f"{KEYS[i]} {nm}")
    return best[1]


def analyze(path, win=10.0):
    y, sr = librosa.load(path, sr=22050, mono=True)
    out = []
    for a in np.arange(0, len(y) / sr - 2, win):
        s = y[int(a * sr):int(min(len(y), (a + win) * sr))]
        if len(s) < sr * 2: break
        tempo = float(np.atleast_1d(librosa.beat.beat_track(y=s, sr=sr)[0])[0])
        on = librosa.onset.onset_detect(y=s, sr=sr)
        ch = librosa.feature.chroma_cqt(y=s, sr=sr).mean(1)
        out.append(dict(t=round(float(a), 1), rms_db=round(float(20 * np.log10(np.sqrt((s ** 2).mean()) + 1e-9)), 1),
                        tempo=round(tempo), key=key_of(ch), onsets_per_s=round(len(on) / (len(s) / sr), 1),
                        centroid_hz=round(float(librosa.feature.spectral_centroid(y=s, sr=sr).mean())),
                        low_ratio=round(float((np.abs(np.fft.rfft(s))[:int(250 * len(s) / sr)] ** 2).sum() / (np.abs(np.fft.rfft(s)) ** 2).sum()), 2)))
    return out


if __name__ == "__main__":
    r = analyze(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10.0)
    for x in r: print(x)
    if len(sys.argv) > 3: json.dump(r, open(sys.argv[3], "w"), indent=1)
