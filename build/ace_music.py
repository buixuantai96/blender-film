"""Gen nhạc nền trận đấu bằng ACE-Step 1.5 (MIT, chạy trên máy, không gọi API trả phí).

Chạy bằng môi trường của ACE-Step:
  ../ace-step-1.5/.venv/Scripts/python build/ace_music.py [tên_cue ...]
Card 4 GB: DiT 2B turbo, không dùng LM, lượng tử int8 + đẩy mô hình sang CPU khi rảnh.
-> audio/ace/<cue>_<seed>.wav
"""
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ACE = os.path.abspath(os.path.join(ROOT, "..", "ace-step-1.5"))
sys.path.insert(0, ACE)
os.chdir(ACE)
from acestep import gpu_config  # noqa: E402
from acestep.core.generation.handler import memory_utils  # noqa: E402

# T1200 (Turing) tính float16 bị tràn -> NaN. Ép bfloat16 (PyTorch giả lập trên Turing: chậm hơn nhưng không tràn).
if os.environ.get("ACE_BF16", "1") == "1":
    gpu_config.cuda_supports_bfloat16 = lambda *a, **k: True
    memory_utils.cuda_supports_bfloat16 = lambda *a, **k: True
from acestep.handler import AceStepHandler  # noqa: E402
from acestep.inference import GenerationConfig, GenerationParams, generate_music  # noqa: E402

OUT = os.path.join(ROOT, "audio", "ace")
CUES = {
    "tension": dict(bpm=70, duration=20, keyscale="D minor", caption=(
        "cinematic anime film score, tense standoff before a duel, low sustained cellos and basses, "
        "sparse deep taiko hits, dark ambient pad, slow crescendo, instrumental")),
    "fight": dict(bpm=150, duration=60, keyscale="D minor", caption=(
        "epic anime battle orchestral score, fast taiko drums, driving staccato string ostinato, "
        "powerful brass stabs, choir accents, high energy sword fight, instrumental")),
    "after": dict(bpm=72, duration=40, keyscale="F major", caption=(
        "gentle anime piano piece with soft strings, calm after the battle, bittersweet then hopeful, "
        "slow and tender, instrumental")),
    # thử nghiệm: tả phong cách nhạc cảnh đánh trong video tham khảo bằng lời (không tên nhạc sĩ, không đưa audio gốc vào)
    "hf_fight": dict(bpm=150, duration=60, keyscale="D minor", caption=(
        "dark epic anime battle score, aggressive solo violin with fast virtuosic runs over driving string ostinato, "
        "dramatic choir chanting in an invented language, pounding taiko and hybrid electronic drums, distorted synth bass, "
        "brass hits, relentless intensity, cinematic, instrumental")),
    "hf_full": dict(bpm=150, duration=185, keyscale="D minor", lyrics=(
        "[Intro - dark ambient drones, distant choir]\n\n[Build - low strings, heartbeat drums]\n\n"
        "[Main Theme - fast violin and choir, full percussion]\n\n[Breakdown - suspended strings]\n\n"
        "[Climax - full orchestra, choir, violin solo]\n\n[Outro - fading choir]"), caption=(
        "dark epic anime film battle score, aggressive solo violin with fast runs, driving string ostinato, "
        "dramatic choir chanting in an invented language, pounding taiko and hybrid electronic drums, distorted synth bass, "
        "brass stabs, starts quiet and tense then explodes into relentless intensity, instrumental")),
}
SEEDS = [int(s) for s in os.environ.get("ACE_SEEDS", "11,42").split(",")]

os.makedirs(OUT, exist_ok=True)
dit = AceStepHandler()
t = time.time()
msg, ok = dit.initialize_service(project_root=ACE, config_path="acestep-v15-turbo", device="cuda",
                                 offload_to_cpu=True, offload_dit_to_cpu=True, quantization="int8_weight_only")
print("@@INIT", ok, round(time.time() - t), "s", msg[:300])
DUR = float(os.environ.get("ACE_DUR", "0"))          # thử nhanh: ghi đè độ dài
for name in (sys.argv[1:] or CUES):
    c = CUES[name]
    for seed in SEEDS:
        t = time.time()
        p = GenerationParams(caption=c["caption"], lyrics=c.get("lyrics", "[Instrumental]"), instrumental=True, bpm=c["bpm"],
                             keyscale=c["keyscale"], timesignature="4", duration=DUR or c["duration"], inference_steps=8,
                             shift=3.0, seed=seed, thinking=False, use_cot_metas=False, use_cot_caption=False,
                             use_cot_language=False)
        r = generate_music(dit, None, p, GenerationConfig(batch_size=1, use_random_seed=False, seeds=[seed], audio_format="wav"),
                           save_dir=OUT)
        if not r.success: print("@@FAIL", name, seed, r.error); continue
        src = r.audios[0]["path"]; dst = os.path.join(OUT, f"{name}_{seed}.wav")
        os.replace(src, dst)
        print("@@OK", name, seed, round(time.time() - t), "s", dst)
