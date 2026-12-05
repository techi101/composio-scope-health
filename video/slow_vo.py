"""Slow each voice line to a natural pace (~150 words per minute) without changing pitch.
Reads video/vo/l*.wav + video/lines.json, writes video/vo_slow/l*.wav."""
import json, subprocess, wave
from pathlib import Path
import imageio_ffmpeg

HERE = Path(__file__).parent
FF = imageio_ffmpeg.get_ffmpeg_exe()
TARGET_WPS = 2.5            # words per second, about 150 wpm
lines = json.loads((HERE / "lines.json").read_text(encoding="utf-8"))
(HERE / "vo_slow").mkdir(exist_ok=True)
for i, text in enumerate(lines):
    src = HERE / "vo" / f"l{i}.wav"
    with wave.open(str(src)) as w:
        dur = w.getnframes() / w.getframerate()
    words = len(text.split())
    tempo = max(0.8, min(1.0, dur * TARGET_WPS / words))   # <1 slows down
    out = HERE / "vo_slow" / f"l{i}.wav"
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(src), "-filter:a", f"atempo={tempo:.3f}", "-ar", "24000", str(out)], check=True)
    with wave.open(str(out)) as w:
        nd = w.getnframes() / w.getframerate()
    print(f"l{i}: {words} words, {dur:.1f}s -> {nd:.1f}s, {words/dur*60:.0f} -> {words/nd*60:.0f} wpm")
