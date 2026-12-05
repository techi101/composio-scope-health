"""Record a captioned walkthrough of the live Composio proof pages, synced to the cloned-voice lines in vo/ (l0..l8.wav).
Run: python video/record.py  ->  video/composio_walkthrough.mp4 and video/poster.jpg
Adapted from the Agnost walkthrough recorder (agnost-growth/video/record.py)."""
import subprocess, time, wave
from pathlib import Path
from playwright.sync_api import sync_playwright
import imageio_ffmpeg

HERE = Path(__file__).parent
VO = HERE / "vo_slow"   # natural pace; see slow_vo.py
N = len(list(VO.glob("l*.wav")))
DUR = []
for i in range(N):
    with wave.open(str(VO / f"l{i}.wav")) as w:
        DUR.append(w.getnframes() / w.getframerate())
MARKS, T0, LINE = [], [0.0], [0]

SH = "https://composio-scope-health.cf-hub.workers.dev"
TL = "https://composio-tool-lint.cf-hub.workers.dev"
W, H = 1440, 810

CSS = """
#vocap{position:fixed;left:50%;bottom:30px;transform:translateX(-50%) translateY(12px);max-width:1000px;width:calc(100% - 120px);
 background:rgba(15,15,15,.93);color:#fff;font:500 24px/1.4 Geist,system-ui,sans-serif;padding:16px 26px;z-index:99999;
 opacity:0;transition:opacity .35s cubic-bezier(.23,1,.32,1),transform .35s cubic-bezier(.23,1,.32,1);text-align:center}
#vocap.on{opacity:1;transform:translateX(-50%)}
#vocap b{color:#9fa4ff;font-weight:600}
#tagline{position:fixed;top:14px;right:18px;z-index:99999;font:500 13px Geist,sans-serif;color:#55555c;background:#fff;border:1px solid #e2e2e2;padding:5px 10px}
.vo-hl{outline:3px solid #0007cd !important;outline-offset:6px;transition:outline-color .3s}
"""


def setup(pg):
    pg.add_style_tag(content=CSS)
    pg.evaluate("""()=>{const c=document.createElement('div');c.id='vocap';document.body.appendChild(c);
      const t=document.createElement('div');t.id='tagline';t.textContent='Nitesh for Composio';document.body.appendChild(t);}""")


def say(pg, html):
    i = LINE[0]; LINE[0] += 1
    pg.evaluate("""h=>{const c=document.getElementById('vocap');c.classList.remove('on');setTimeout(()=>{c.innerHTML=h;c.classList.add('on')},260)}""", html)
    MARKS.append(time.time() - T0[0] + 0.3)
    time.sleep(DUR[i] + 1.3)   # a real pause between sentences


def focus(pg, selector, offset=90, dur=1.2):
    pg.evaluate("""([s,o])=>{document.querySelectorAll('.vo-hl').forEach(e=>e.classList.remove('vo-hl'));
      const e=document.querySelector(s); if(!e) return; e.classList.add('vo-hl');
      window.scrollTo({top:e.getBoundingClientRect().top+scrollY-o,behavior:'smooth'})}""", [selector, offset])
    time.sleep(dur)


def clear(pg):
    pg.evaluate("()=>document.querySelectorAll('.vo-hl').forEach(e=>e.classList.remove('vo-hl'))")


def open_page(pg, url):
    pg.goto(url, wait_until="networkidle")
    pg.evaluate("document.fonts.ready")
    setup(pg)
    time.sleep(1.0)


with sync_playwright() as p:
    b = p.chromium.launch(args=["--mute-audio"])
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=1,
                        record_video_dir=str(HERE / "raw"), record_video_size={"width": W, "height": H})
    ctx.route("**/*.mp4", lambda r: r.abort())  # the page embeds this video; do not download it while filming
    pg = ctx.new_page()
    T0[0] = time.time()

    open_page(pg, SH + "/live")
    say(pg, "Hey Jeevesh, Nitesh here. Before our call, I wanted to use Composio <b>the way your customers actually do</b>. So I connected my own Zoom and Outlook, and tried a few things.")
    focus(pg, "#flow", 20, 0.8)
    pg.click("#replay")
    say(pg, "One thing really surprised me. I asked it to add someone to a Zoom whiteboard, and <b>Composio told me it worked.</b> But Zoom had actually said no.")
    say(pg, "So an agent would happily tell its user &ldquo;done, it's added&rdquo;, <b>when nothing actually happened.</b> Someone else ran into the same thing earlier this year.")

    open_page(pg, SH + "/#zoom")
    focus(pg, ".liverun", 90)
    say(pg, "The reason Zoom says no is a missing permission. <b>Composio's Zoom app doesn't ask for whiteboard access</b>, so every whiteboard tool runs into this.")

    open_page(pg, SH + "/live")
    focus(pg, "#found", 30)
    say(pg, "So I built a check that compares what each tool needs with what each app asks for. It flags <b>the same HubSpot tools a customer complained about.</b>")

    open_page(pg, TL + "/#zoom")
    focus(pg, ".proof", 160)
    say(pg, "I also checked the instructions that come with every tool. Some show agents <b>an example the tool itself rejects.</b> Zoom's is one, and I confirmed it live.")

    open_page(pg, SH + "/live")
    focus(pg, "#fixes", 40)
    say(pg, "The fixes are mostly small. The most important one: <b>when the app says no, mark the call as failed</b>, so the agent and your alerts can see it.")
    focus(pg, "#weekly", 40)
    say(pg, "And going forward, I'd run these checks every week, <b>so problems like this get caught before a customer finds them.</b>")
    clear(pg)
    pg.evaluate("window.scrollTo({top:0,behavior:'smooth'})"); time.sleep(1.0)
    say(pg, "I'd love to walk you through it on our call. <b>Thanks, Jeevesh.</b>")
    pg.screenshot(path=str(HERE / "poster_last.png"))

    ctx.close()
    raw = pg.video.path()
    b.close()

ff = imageio_ffmpeg.get_ffmpeg_exe()
out = HERE / "composio_walkthrough.mp4"
ins, flt = [], []
for i, m in enumerate(MARKS):
    ins += ["-i", str(VO / f"l{i}.wav")]
    flt.append(f"[{i+1}:a]aresample=48000,adelay={int(m*1000)}|{int(m*1000)}[a{i}]")
mix = "".join(f"[a{i}]" for i in range(len(MARKS))) + f"amix=inputs={len(MARKS)}:normalize=0,apad[aout]"
subprocess.run([ff, "-y", "-i", str(raw), *ins, "-filter_complex", ";".join(flt) + ";" + mix, "-map", "0:v", "-map", "[aout]",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22", "-preset", "medium", "-c:a", "aac", "-b:a", "128k",
                "-shortest", "-movflags", "+faststart", str(out)], check=True, capture_output=True)
subprocess.run([ff, "-y", "-ss", "6", "-i", str(out), "-frames:v", "1", "-q:v", "3", str(HERE / "poster.jpg")], check=True, capture_output=True)
print("marks", [round(m, 1) for m in MARKS])
print("video:", out, round(out.stat().st_size / 1e6, 2), "MB")
