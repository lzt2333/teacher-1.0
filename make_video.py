#!/usr/bin/env python3
"""老师1.0 发布会整活竖屏视频：Piper 本地中文配音 + PIL 发布会画面，无 BGM。"""
import json, math, os, re, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets")
os.makedirs(ASSETS, exist_ok=True)
W, H, FPS = 720, 1280, 30

LINES = [
    "数百万年进化，新一代碳基大模型，老师一点零，正式发布！",
    "超长上下文：你三年前犯的错，它记得比你还清楚。",
    "多模态感知：一个眼神，全班自动静音。",
    "强大推理：一道错题，就能推出你昨晚没写作业。",
    "幻觉率极低，唯独坚信：这道题，我讲过八百遍了！",
    "全天续航：六点五十看早读，晚自习陪到熄灯。工资不高，操心不少，寒暑假换个地方改作业。",
    "被学生气到内伤，还要保持微笑。老师一点零，价格无价，有点费嗓子。",
]
SUBS = [
    "历经数百万年进化\n新一代碳基大模型 · 老师1.0 正式发布！",
    "超长上下文：你三年前犯的错\n它记得比你还清楚",
    "多模态感知：一个眼神\n全班自动静音",
    "强大推理：一道错题\n推出你昨晚没写作业",
    "幻觉率极低，唯独坚信：\n这道题，我讲过八百遍了！",
    "06:50看早读，晚自习陪到熄灯\n工资不高操心不少，寒暑假换个地方改作业",
    "被学生气到内伤，还要保持微笑\n老师1.0 价格无价，就是有点费嗓子",
]

# ---------- TTS: pypinyin -> phonemes -> Piper ----------
def text_to_phonemes(text):
    from pypinyin import pinyin, Style
    initials = ["zh", "ch", "sh", "b", "p", "m", "f", "d", "t", "n", "l",
                "g", "k", "h", "j", "q", "x", "r", "z", "c", "s", "y", "w"]
    ph = []
    for ch in text:
        if ch in "，。！？：；、":
            ph.append(ch); continue
        if not ('\u4e00' <= ch <= '\u9fff'):
            continue
        syl = pinyin(ch, style=Style.TONE3)[0][0]
        m = re.match(r"^([a-zü]+)([1-5])?$", syl)
        body, tone = m.group(1), m.group(2) or "5"
        ini = ""
        for i in initials:
            if body.startswith(i):
                ini = i; body = body[len(i):]; break
        fin = body.replace("ü", "v")
        fin = {"iou": "iu", "uei": "ui", "uen": "un"}.get(fin, fin)
        if ini in ("j", "q", "x") and fin.startswith("u"):
            fin = "v" + fin[1:]
        if ini == "y" and fin.startswith("u"):
            fin = "v" + fin[1:]
        if ini:
            ph.append(ini)
        if fin:
            ph.append(fin)
        ph.append(tone)
    return ph

def make_voice():
    from piper import PiperVoice
    from piper.config import SynthesisConfig
    voice = PiperVoice.load(os.path.join(ASSETS, "zh.onnx"))
    sr = voice.config.sample_rate
    cfg = SynthesisConfig(length_scale=0.72, noise_scale=0.45, noise_w_scale=0.3)
    durs, audios = [], []
    for i, line in enumerate(LINES):
        ids = voice.phonemes_to_ids(text_to_phonemes(line))
        audio = voice.phoneme_ids_to_audio(ids, cfg)
        if isinstance(audio, tuple):
            audio = audio[0]
        audio = np.asarray(audio, dtype=np.float32)
        audios.append(audio)
        durs.append(len(audio) / sr)
        print(f"line{i} {durs[-1]:.2f}s {line}")
    return audios, durs, sr

# ---------- drawing helpers ----------
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
def font(size, bold=True):
    return ImageFont.truetype(BOLD if bold else REG, size, index=2)

WHITE = (245, 247, 255); MUTED = (160, 170, 200); CYAN = (80, 220, 255)
GOLD = (255, 205, 70); PINK = (255, 110, 170); GREEN = (90, 240, 170)

def make_bg():
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        t = y / H
        r = int(6 + 14 * t); g = int(8 + 10 * (1 - t)); b = int(28 + 34 * (1 - abs(t - .35)))
        for x in range(0, W, 4):
            for dx in range(4):
                px[x + dx, y] = (r, g, b)
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-220, 60, 420, 700], fill=(0, 60, 110))
    gd.ellipse([380, 480, 940, 1040], fill=(70, 20, 90))
    gd.ellipse([180, 900, 620, 1340], fill=(0, 70, 60))
    img = Image.blend(img, Image.blend(img, glow, 0.55).filter(ImageFilter.GaussianBlur(90)), 0.8)
    d = ImageDraw.Draw(img, "RGBA")
    rng = np.random.default_rng(7)
    for _ in range(140):
        x, y = rng.uniform(0, W), rng.uniform(0, H); r = rng.uniform(1, 2.6)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, int(rng.uniform(40, 150))))
    for gx in range(40, W, 60):
        for gy in range(120, H - 200, 60):
            d.ellipse([gx - 1.5, gy - 1.5, gx + 1.5, gy + 1.5], fill=(120, 160, 255, 36))
    return img

BG = make_bg()

def center(d, y, text, f, fill=WHITE, spacing=6):
    d.multiline_text((W / 2, y), text, font=f, fill=fill, anchor="ma",
                     align="center", spacing=spacing)

def rrect(d, box, r, fill, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)

def ease(t):
    t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3

def fade_slide(img, t):
    """apply global fade-in for scene start"""
    if t >= 0.35:
        return img
    a = ease(t / 0.35)
    return Image.blend(BG, img, a)

def frog(d, cx, cy, s=1.0):
    r = 34 * s
    d.ellipse([cx - r, cy - r * .82, cx + r, cy + r * .82], fill=(255, 214, 64, 255))
    for ex in (-0.42, 0.42):
        d.ellipse([cx + ex * r - 11 * s, cy - r * .95, cx + ex * r + 11 * s, cy - r * .95 + 22 * s],
                  fill=(255, 214, 64, 255))
        d.ellipse([cx + ex * r - 4 * s, cy - r * .78, cx + ex * r + 4 * s, cy - r * .78 + 9 * s],
                  fill=(30, 30, 40, 255))
    d.arc([cx - 13 * s, cy - 2 * s, cx + 13 * s, cy + 16 * s], 15, 165, fill=(30, 30, 40, 255), width=max(2, int(3 * s)))
    for bx in (-0.62, 0.62):
        d.ellipse([cx + bx * r - 8 * s, cy + 2 * s, cx + bx * r + 8 * s, cy + 13 * s], fill=(255, 160, 120, 160))

def chrome(d, progress, scene_idx):
    center(d, 42, "CARBON-BASED MODEL · KEYNOTE", font(19), MUTED)
    d.rounded_rectangle([60, 86, W - 60, 92], radius=3, fill=(255, 255, 255, 40))
    pw = max(16, (W - 120) * progress)
    d.rounded_rectangle([60, 86, 60 + pw, 92], radius=3, fill=CYAN + (255,))
    frog(d, W - 72, 150, 0.8)

def subtitle(d, idx):
    rrect(d, [36, H - 196, W - 36, H - 44], 26, (4, 8, 24, 205), (120, 180, 255, 90), 2)
    center(d, H - 178, SUBS[idx], font(31), WHITE, spacing=10)

def bar(d, x, y, w, label, val, color, t, suffix=""):
    d.text((x, y), label, font=font(25), fill=WHITE)
    bw = w * ease(min(1, t * 1.4)) * val / 100
    rrect(d, [x, y + 40, x + w, y + 66], 13, (255, 255, 255, 34))
    if bw > 26:
        rrect(d, [x, y + 40, x + bw, y + 66], 13, color + (255,))
    d.text((x + w + 14, y + 34), f"{int(val * ease(min(1, t * 1.4)))}{suffix}",
           font=font(27), fill=color)

FEATURES = [
    # scene1..4: kicker, title, metric, metric_label, desc, teacher, silicon, suffix, note
    ("参数 01 / CONTEXT", "超长上下文", "3 年", "记忆跨度", "学生三年前犯的错\n记得比本人还清楚", 99, 72, "", "记忆力 Benchmark"),
    ("参数 02 / MULTIMODAL", "多模态感知", "1 个眼神", "全班静音", "无需唤醒词\n目光扫过，自动降噪", 100, 61, "", "课堂降噪 Benchmark"),
    ("参数 03 / REASONING", "强大推理", "1 道错题", "还原真相", "从错题反推：\n你昨晚没写作业", 97, 78, "", "推理能力 Benchmark"),
    ("参数 04 / HALLUCINATION", "幻觉率极低", "0.01%", "官方宣称*", "*唯独坚信：\n「这道题，我讲过八百遍了」", 1, 38, "%", "幻觉率（越低越好）"),
]

def render_frame(scene, t, dur, progress):
    img = BG.copy()
    d = ImageDraw.Draw(img, "RGBA")
    chrome(d, progress, scene)
    p = ease(min(1, t / 0.7))  # entrance
    dy = int((1 - p) * 46)

    if scene == 0:
        cx, cy = W // 2, 430
        for i, rr in enumerate([250, 205, 162]):
            ang = t * (26 + i * 14) * (1 if i % 2 == 0 else -1)
            d.arc([cx - rr, cy - rr, cx + rr, cy + rr], ang, ang + 250,
                  fill=[CYAN, PINK, GOLD][i] + (200,), width=5)
        frog(d, cx, cy - 8, 2.1)
        center(d, 716 + dy, "新一代碳基大模型", font(40), CYAN)
        center(d, 772 + dy, "老师 1.0", font(118), WHITE)
        center(d, 922 + dy, "TEACHER 1.0 · 正式发布", font(34), GOLD)
        chips = ["碳基", "全天候", "有点费嗓子"]
        x = W // 2 - 252
        for c in chips:
            wch = 150 if len(c) < 4 else 204
            rrect(d, [x, 992 + dy, x + wch, 1044 + dy], 26, (255, 255, 255, 26), (255, 255, 255, 90), 2)
            d.text((x + wch / 2, 1002 + dy), c, font=font(26), fill=WHITE, anchor="ma")
            x += wch + 18
    elif 1 <= scene <= 4:
        kicker, title, metric, mlabel, desc, tv, sv, suffix, note = FEATURES[scene - 1]
        center(d, 168 + dy, kicker, font(27), CYAN)
        center(d, 214 + dy, title, font(76), WHITE)
        rrect(d, [70, 336 + dy, W - 70, 636 + dy], 34, (10, 16, 44, 190), (110, 180, 255, 110), 2)
        center(d, 376 + dy, metric, font(104), GOLD)
        center(d, 512 + dy, mlabel, font(34), MUTED)
        center(d, 676 + dy, desc, font(37), WHITE, spacing=12)
        d.text((70, 806), note, font=font(25, False), fill=MUTED)
        bar(d, 70, 848, 470, "老师 1.0", tv, GREEN, t / max(dur, .1), suffix)
        bar(d, 70, 946, 470, "硅基大模型", sv, (150, 160, 190), t / max(dur, .1), suffix)
    elif scene == 5:
        center(d, 168 + dy, "参数 05 / ENDURANCE", font(27), CYAN)
        center(d, 214 + dy, "全天续航", font(76), WHITE)
        items = [("06:50", "看早读", "闹钟都不敢这么早"),
                 ("12:30", "午休值班", "休息？不存在的"),
                 ("22:00", "晚自习", "陪到熄灯才下班")]
        y = 350 + dy
        for time_, name, joke in items:
            rrect(d, [70, y, W - 70, y + 104], 24, (10, 16, 44, 190), (110, 180, 255, 90), 2)
            d.text((100, y + 26), time_, font=font(42), fill=GOLD)
            d.text((262, y + 20), name, font=font(36), fill=WHITE)
            d.text((262, y + 64), joke, font=font(24, False), fill=MUTED)
            y += 126
        rrect(d, [70, y + 8, W - 70, y + 168], 24, (90, 30, 60, 200), (255, 130, 180, 130), 2)
        center(d, y + 28, "工资不高 · 操心不少", font(40), PINK)
        center(d, y + 88, "寒暑假 = 换个地方改作业", font(33), WHITE)
    elif scene == 6:
        center(d, 168 + dy, "DEPLOYED · 已部署", font(27), CYAN)
        center(d, 220 + dy, "每一间教室", font(72), WHITE)
        rows = [("上下文", "3 年", "128K"), ("静音速度", "1 个眼神", "等它打字"),
                ("续航", "早读→熄灯", "还得充电"), ("价格", "无价", "按 token 收费")]
        y = 360 + dy
        rrect(d, [60, y - 18, W - 60, y + 4 * 86 + 26], 28, (10, 16, 44, 195), (110, 180, 255, 100), 2)
        for name, a, b in rows:
            d.text((92, y + 14), name, font=font(30), fill=MUTED)
            d.text((268, y + 10), a, font=font(34), fill=GREEN)
            d.text((W - 92, y + 14), b, font=font(28, False), fill=(170, 178, 200), anchor="ra")
            y += 86
        center(d, 812 + dy, "价格无价", font(64), GOLD)
        center(d, 900 + dy, "就是有点费嗓子", font(40), WHITE)
    elif scene == 7:  # ending card
        cx, cy = W // 2, 420
        for i, rr in enumerate([215, 172]):
            ang = t * (22 + i * 16)
            d.arc([cx - rr, cy - rr, cx + rr, cy + rr], ang, ang + 260,
                  fill=[GOLD, CYAN][i] + (210,), width=5)
        frog(d, cx, cy - 6, 1.9)
        center(d, 700, "老师 1.0", font(96), WHITE)
        center(d, 832, "向每一位老师致敬", font(44), GOLD)
        center(d, 910, "工资不高，操心不少；嗓子很费，初心不改", font(27, False), MUTED)
    if scene <= 6:
        subtitle(d, scene)
    return fade_slide(img, t)

def main():
    audios, durs, sr = make_voice()
    gap = 0.25
    scene_durs = [d + gap for d in durs] + [2.0]  # + ending card
    total = sum(scene_durs)
    print("scene_durs", [round(x, 2) for x in scene_durs], "total", round(total, 2))

    # voice track (no BGM)
    track = np.zeros(int(total * sr) + sr, dtype=np.float32)
    pos = 0.15
    for audio, sd in zip(audios, scene_durs):
        s = int(pos * sr)
        track[s:s + len(audio)] += audio
        pos += sd
    track = track[:int(total * sr)]
    peak = np.max(np.abs(track)) or 1
    pcm = (track / peak * 0.89 * 32767).astype(np.int16)
    voice_path = os.path.join(ASSETS, "voice.wav")
    with wave.open(voice_path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

    out = os.path.join(BASE, "teacher-1.0.mp4")
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", voice_path,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
           "-c:a", "aac", "-b:a", "128k", "-shortest", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    frame_no = 0
    starts = np.cumsum([0] + scene_durs)
    for scene, sd in enumerate(scene_durs):
        n = int(round(sd * FPS))
        for f in range(n):
            t = f / FPS
            progress = (starts[scene] + t) / total
            img = render_frame(scene, t, sd, progress)
            proc.stdin.write(img.tobytes())
            frame_no += 1
        # save a representative still per scene
        render_frame(scene, min(1.2, sd * 0.6), sd, starts[scene] / total).save(
            os.path.join(ASSETS, f"scene{scene}.png"))
    proc.stdin.close(); proc.wait()
    print("frames", frame_no, "out", out)
    json.dump({"scene_durs": scene_durs, "total": total, "lines": LINES},
              open(os.path.join(ASSETS, "timing.json"), "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
