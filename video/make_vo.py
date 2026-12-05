"""Synthesise the walkthrough lines in Nitesh's cloned voice (Gnani vachana-vc-v1) and transcribe each back to check the words.
Run from anywhere: python video/make_vo.py   (needs the board-room project's .env with GNANI_API_KEY and the local voice embedding)."""
import asyncio, json, sys
from pathlib import Path

BOARD = Path(r"C:/Users/Lenovo/Projects/board-room")
sys.path.insert(0, str(BOARD))
from backend import app as _  # noqa: F401  loads .env
from backend import gnani

HERE = Path(__file__).parent
VO = HERE / "vo"
EMB = Path(r"C:/Users/Lenovo/Downloads/my_voice_en_embedding.json")


async def main():
    VO.mkdir(exist_ok=True)
    lines = json.loads((HERE / "lines.json").read_text(encoding="utf-8"))
    emb = json.loads(EMB.read_text())
    for i, text in enumerate(lines):
        out = VO / f"l{i}.wav"
        if not out.exists():
            out.write_bytes(await gnani.speak_cloned(text, emb, "en-IN", "wav"))
        try:
            back = await gnani.transcribe(out.read_bytes(), "en-IN")
        except Exception as e:  # STT is only a check; a timeout must not stop synthesis
            back = f"(STT check failed: {str(e)[:60]})"
        print(f"l{i}: {back}")


asyncio.run(main())
