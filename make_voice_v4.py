#!/usr/bin/env python3
"""v4 配音：拼音层强制多音字读音（假 jià4、长 cháng2 等），其余同 v1。"""
import json, os, re, wave
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets")

LINES = [
    "数百万年进化，新一代碳基大模型，老师一点零，正式发布！",
    "超长上下文：你三年前犯的错，它记得比你还清楚。",
    "多模态感知：一个眼神，全班自动静音。",
    "强大推理：一道错题，就能推出你昨晚没写作业。",
    "幻觉率极低，唯独坚信：这道题，我讲过八百遍了！",
    "全天续航：六点五十看早读，晚自习陪到熄灯。工资不高，操心不少，寒暑假换个地方改作业。",
    "被学生气到内伤，还要保持微笑。老师一点零，价格无价，有点费嗓子。",
]

# (短语, 短语内字序号, 强制拼音TONE3) —— 多音字/轻声/变调逐句核对后确定
OVERRIDES = [
    ("超长", 1, "chang2"),      # 长 cháng（非 zhǎng）★用户指出
    ("寒暑假", 2, "jia4"),      # 假 jià 四声假期（非 jiǎ）★用户指出
    ("记得", 1, "de5"),         # 轻声
    ("讲过", 1, "guo5"),        # 轻声
    ("一个", 1, "ge5"),         # 轻声
    ("换个", 1, "ge5"),         # 轻声
    ("一代", 0, "yi2"),         # 一变调
    ("一点", 0, "yi4"),         # 一变调
    ("一个", 0, "yi2"),
    ("一道", 0, "yi2"),
    ("还清楚", 0, "hai2"),      # 还 hái（防词组模式误读 huán）
    ("还要", 0, "hai2"),
    ("数百万", 0, "shu4"),
    ("模型", 0, "mo2"),
    ("幻觉率", 2, "lv4"),
    ("没写", 0, "mei2"),
    ("看早读", 0, "kan4"),
    ("不少", 1, "shao3"),
    ("价格", 0, "jia4"),
    ("无价", 1, "jia4"),
]

def syllables(text):
    from pypinyin import pinyin, Style
    syls = []
    for ch in text:
        if '\u4e00' <= ch <= '\u9fff':
            syls.append(pinyin(ch, style=Style.TONE3)[0][0])
        else:
            syls.append(ch)
    # apply overrides by phrase position
    for phrase, idx, forced in OVERRIDES:
        start = 0
        while True:
            pos = text.find(phrase, start)
            if pos < 0:
                break
            syls[pos + idx] = forced
            start = pos + 1
    return syls

def text_to_phonemes(text):
    initials = ["zh", "ch", "sh", "b", "p", "m", "f", "d", "t", "n", "l",
                "g", "k", "h", "j", "q", "x", "r", "z", "c", "s", "y", "w"]
    ph = []
    for ch, syl in zip(text, syllables(text)):
        if ch in "，。！？：；、":
            ph.append(ch); continue
        if not ('\u4e00' <= ch <= '\u9fff'):
            continue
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

def main():
    # verify forced readings in syllable layer
    for line in LINES:
        print(line)
        print("  ", " ".join(syllables(line)))
    assert "chang2" in syllables(LINES[1]) and "zhang3" not in syllables(LINES[1])
    assert syllables(LINES[5])[LINES[5].index("假")] == "jia4"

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
        audios.append(audio); durs.append(len(audio) / sr)
        print(f"line{i} {durs[-1]:.2f}s")

    gap = 0.25
    scene_durs = [d + gap for d in durs] + [2.0]
    total = sum(scene_durs)
    track = np.zeros(int(total * sr) + sr, dtype=np.float32)
    pos = 0.15
    for audio, sd in zip(audios, scene_durs):
        s = int(pos * sr)
        track[s:s + len(audio)] += audio
        pos += sd
    track = track[:int(total * sr)]
    peak = np.max(np.abs(track)) or 1
    pcm = (track / peak * 0.89 * 32767).astype(np.int16)
    out = os.path.join(ASSETS, "voice_v4.wav")
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    json.dump({"scene_durs": scene_durs, "total": total, "lines": LINES},
              open(os.path.join(ASSETS, "timing_v4.json"), "w"), ensure_ascii=False, indent=1)
    print("total", round(total, 2), "voice", out)

if __name__ == "__main__":
    main()
