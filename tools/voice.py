"""Tạo giọng cho từng câu thoại bằng edge-tts (miễn phí), rồi xếp vào dòng thời gian của phim.

Ra: audio/lines/*.wav, audio/dialogue.wav, timeline.json (mỗi câu: shot, nhân vật, start/end, từng chữ).
Chạy: PYTHONIOENCODING=utf-8 python tools/voice.py
"""
import asyncio, json, pathlib, subprocess, time, wave
import edge_tts

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "audio" / "lines"; OUT.mkdir(parents=True, exist_ok=True)
SR = 48000

VOICES = {
    "TU":   dict(voice="vi-VN-NamMinhNeural", rate="-12%", pitch="-14Hz"),
    "LINH": dict(voice="vi-VN-HoaiMyNeural",  rate="-4%",  pitch="+0Hz"),
    "HUY":  dict(voice="vi-VN-NamMinhNeural", rate="+0%",  pitch="+6Hz"),
}

# (shot, nhân vật, lời, khoảng lặng TRƯỚC câu, tính bằng giây)
LINES = [
    (2,  "LINH", "Ông ơi, mai con đi chuyến sáu giờ. Ông ở một mình được không?", 7.0),
    (3,  "TU",   "Đồng hồ trong tiệm này còn chạy, thì ông còn có việc.", 1.0),
    (4,  "HUY",  "Bác ơi, bác sửa giúp cháu. Của bố cháu. Nó dừng đúng hôm bố cháu mất.", 3.6),
    (5,  "HUY",  "Thứ bảy này cháu cưới. Cháu muốn đeo nó.", 0.9),
    (6,  "TU",   "Dây cót không đứt. Chỉ một bánh răng nhỏ bị lệch.", 1.6),
    (7,  "TU",   "Mắt ông không còn theo kịp tay nữa rồi.", 3.4),
    (8,  "LINH", "Ông nói, con làm.", 2.6),
    (9,  "TU",   "Nghiêng nhíp. Nhẹ thôi. Đừng ép nó. Bánh răng nào cũng có chỗ của nó.", 1.2),
    (11, "HUY",  "Nó chạy rồi. Bao nhiêu tiền ạ, bác?", 4.2),
    (12, "TU",   "Cháu cứ đeo nó vào ngày cưới. Thế là đủ.", 0.8),
    (13, "TU",   "Con thấy chưa. Bánh răng nào cũng có chỗ của nó. Chỗ của con không phải ở đây.", 3.4),
    (14, "LINH", "Thế còn ông?", 1.1),
    (15, "TU",   "Ông sẽ lên dây cót cho chúng nó. Mỗi sáng. Đến khi con về.", 1.3),
]
TAIL = 9.0  # cảnh kết + tiêu đề


async def synth(i, who, text):
    mp3 = OUT / f"{i:02d}_{who}.mp3"; js = OUT / f"{i:02d}_{who}.json"
    if mp3.exists() and js.exists() and json.loads(js.read_text("utf-8")).get("text") == text:
        return json.loads(js.read_text("utf-8"))["words"]
    for attempt in range(6):
        try:
            c = edge_tts.Communicate(text, boundary="WordBoundary", **VOICES[who])
            words, audio = [], bytearray()
            async for ch in c.stream():
                if ch["type"] == "audio": audio += ch["data"]
                elif ch["type"] == "WordBoundary":
                    s = ch["offset"] / 1e7
                    words.append(dict(text=ch["text"], start=s, end=s + ch["duration"] / 1e7))
            mp3.write_bytes(audio)
            js.write_text(json.dumps(dict(text=text, words=words), ensure_ascii=False), "utf-8")
            return words
        except Exception as e:  # mạng chập chờn: thử lại
            print(f"  retry {i} ({e.__class__.__name__})"); time.sleep(2 + attempt * 2)
    raise SystemExit(f"edge-tts failed on line {i}")


def to_wav(mp3, wav):
    # cắt lặng đầu/cuối nhẹ, mono 48 kHz
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-af",
                    "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse",
                    "-ac", "1", "-ar", str(SR), str(wav)], check=True)
    with wave.open(str(wav)) as w: return w.getnframes() / w.getframerate()


def main():
    t, timeline, parts = 0.0, [], []
    for i, (shot, who, text, gap) in enumerate(LINES):
        words = asyncio.run(synth(i, who, text))
        wav = OUT / f"{i:02d}_{who}.wav"
        dur = to_wav(OUT / f"{i:02d}_{who}.mp3", wav)
        lead = words[0]["start"] if words else 0.0  # lặng đầu đã bị cắt: dời mốc chữ
        t += gap
        timeline.append(dict(i=i, shot=shot, who=who, text=text, start=round(t, 3), end=round(t + dur, 3),
                             words=[dict(text=w["text"], start=round(t + max(0, w["start"] - lead), 3),
                                         end=round(t + max(0, w["end"] - lead), 3)) for w in words]))
        parts.append((t, wav)); t += dur
        print(f"{i:02d} shot{shot:<3}{who:<5}{timeline[-1]['start']:7.2f}-{timeline[-1]['end']:7.2f}  {text}")
    total = round(t + TAIL, 3)
    # ghép dialogue.wav đúng mốc
    inputs, filt = [], []
    for k, (st, wav) in enumerate(parts):
        inputs += ["-i", str(wav)]; d = int(st * 1000); filt.append(f"[{k}]adelay={d}|{d}[a{k}]")
    filt.append("".join(f"[a{k}]" for k in range(len(parts))) + f"amix=inputs={len(parts)}:normalize=0,apad=whole_dur={total}[out]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[out]",
                    "-ac", "1", "-ar", str(SR), str(ROOT / "audio" / "dialogue.wav")], check=True)
    (ROOT / "timeline.json").write_text(json.dumps(dict(total=total, fps=24, lines=timeline), ensure_ascii=False, indent=1), "utf-8")
    print("total", total)


if __name__ == "__main__":
    main()
