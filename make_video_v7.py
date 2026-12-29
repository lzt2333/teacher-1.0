#!/usr/bin/env python3
"""老师1.0 v5 卡点版: 合成128BPM卡点节拍(原创,非3 Strikes原曲),
每2小节一段: 模型逐拍转90度转满一圈+标题逐字弹出, 第二小节金句打字机生成。
纯BGM+大字幕, 复用v3可爱Q版老师四视图素材。"""
import math, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets")
W, H, FPS = 1280, 720, 30  # 16:9 landscape
BPM = 161.0  # 3 Strikes 80.5 BPM double-time
BEAT = 60.0 / BPM          # 0.46875s
BAR = BEAT * 4             # 1.875s
SEG_BARS = 2
SEG = BAR * SEG_BARS       # 3.75s per segment

# (kicker, headline, punchline, accent, badge)
SEGS = [
    ("新一代碳基大模型", "老师 1.0", "正式发布！", (225,145,0), "TEACHER 1.0"),
    ("参数01 · CONTEXT", "超长上下文", "三年前的错，记得比你还清楚", (0,130,220), "记忆 3年"),
    ("参数02 · MULTIMODAL", "多模态感知", "一个眼神，全班自动静音", (0,170,110), "静音 1个眼神"),
    ("参数03 · REASONING", "强大推理", "一道错题，推出你没写作业", (235,95,40), "推理 97分"),
    ("参数04 · HALLUCINATION", "幻觉率 0.01%", "唯独坚信：这道题讲过八百遍", (230,60,140), "幻觉率极低*"),
    ("参数05 · ENDURANCE", "全天续航", "06:50看早读 → 22:00晚自习熄灯", (90,100,230), "早读到熄灯"),
    ("真实测评 · REVIEW", "工资不高", "操心不少，寒暑假换个地方改作业", (230,60,140), "有点惨"),
    ("真实测评 · REVIEW", "气到内伤", "还要保持微笑，价格无价有点费嗓子", (225,145,0), "费嗓子"),
    ("参数06 · COMPATIBILITY", "全兼容", "学霸学渣，通通拿捏", (0,170,110), "全兼容"),
    ("现已部署 · DEPLOYED", "每一间教室", "都有老师1.0在岗", (0,130,220), "已部署"),
    ("老师 1.0", "向每一位老师", "致 敬", (225,145,0), "TEACHER 1.0"),
]
TOTAL = SEG * len(SEGS)    # 33.75s
WHITE=(22,26,42); MUTED=(110,118,140); CYAN=(0,130,220); GOLD=(230,150,0)
BOLD="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG="/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
def font(s,bold=True): return ImageFont.truetype(BOLD if bold else REG,s,index=2)
def ease(t): t=max(0.,min(1.,t)); return 1-(1-t)**3
def clamp01(t): return max(0.,min(1.,t))

# ---------- sprites ----------
def load(name): return Image.open(os.path.join(ASSETS,name)).convert("RGBA")
FRONT,TQ,SIDE,BACK = load("v3_front.png"),load("v3_tq.png"),load("v3_side.png"),load("v3_back.png")
def flip(im): return im.transpose(Image.FLIP_LEFT_RIGHT)
KEYS=[(0,FRONT),(45,TQ),(90,SIDE),(135,BACK),(180,BACK),(225,BACK),
      (270,flip(SIDE)),(315,flip(TQ)),(360,FRONT)]
def teacher_layer(angle_deg):
    a=angle_deg%360
    for i in range(len(KEYS)-1):
        a0,im0=KEYS[i]; a1,im1=KEYS[i+1]
        if a0<=a<=a1:
            t=(a-a0)/max(a1-a0,1)
            t=1/(1+math.exp(-(t-0.5)*9))
            layer=im0.copy() if im0 is im1 else Image.blend(im0,im1,t)
            squash=1.0-0.22*math.sin(math.pi*t) if im0 is not im1 else 1.0
            if squash<0.999:
                nw=int(layer.width*squash)
                layer=layer.resize((nw,layer.height),Image.LANCZOS)
                c=Image.new("RGBA",(720,920),(0,0,0,0))
                c.alpha_composite(layer,((720-nw)//2,0)); layer=c
            return layer
    return FRONT

# ---------- background ----------
def make_bg():
    img=Image.new("RGB",(W,H)); px=img.load()
    for yy in range(H):
        t=yy/H
        c=(int(252-14*t),int(253-10*t),int(255-4*t))
        for xx in range(W): px[xx,yy]=c
    glow=Image.new("RGB",(W,H),(255,255,255)); gd=ImageDraw.Draw(glow)
    gd.ellipse([-260,-160,460,520],fill=(205,232,255))
    gd.ellipse([820,60,1500,620],fill=(255,222,238))
    gd.ellipse([360,430,980,900],fill=(255,240,205))
    img=Image.blend(img,glow.filter(ImageFilter.GaussianBlur(110)),0.75)
    d=ImageDraw.Draw(img,"RGBA"); rng=np.random.default_rng(11)
    for _ in range(90):
        x,y=rng.uniform(0,W),rng.uniform(0,H); r=rng.uniform(1,2.4)
        d.ellipse([x-r,y-r,x+r,y+r],fill=(150,165,195,int(rng.uniform(30,90))))
    # soft floor shadow ellipse under pedestal
    d.ellipse([W/2-330,560,W/2+330,660],fill=(190,200,225,90))
    return img
BG=make_bg()

def center(d,y,text,f,fill=WHITE):
    d.text((W/2,y),text,font=f,fill=fill,anchor="ma",align="center")
def rrect(d,box,r,fill,outline=None,width=1):
    d.rounded_rectangle(box,radius=r,fill=fill,outline=outline,width=width)

def beat_phase(gt):
    """returns (beat_index, phase_in_beat 0..1, pulse 0..1 decaying after beat)"""
    bi=int(gt/BEAT); ph=(gt-bi*BEAT)/BEAT
    return bi,ph,math.exp(-ph*5.5)

TURN_DUR=1.05  # seconds to rotate to the segment's angle, then hold still
ANGLE_STEP=72.0
def smooth(t):
    t=clamp01(t); return t*t*(3-2*t)
def angle_in_segment(st, seg_idx, gt=0):
    # Reference-video rhythm: rotate to a new angle at segment start, then HOLD.
    target=ANGLE_STEP*seg_idx
    prev=target-ANGLE_STEP
    return prev+(target-prev)*smooth(st/TURN_DUR)

def pop_text(d, cy, text, fsize, t_start, per_char, gt, base_color=WHITE, accent=GOLD):
    """chars pop in one by one on the grid; newest char flashes accent + bounces"""
    f=font(fsize)
    widths=[d.textlength(ch,font=f) for ch in text]
    total=sum(widths); x=(W-total)/2
    for i,ch in enumerate(text):
        appear=t_start+i*per_char
        age=gt-appear
        if age>=0 and ch!=" ":
            pop=ease(clamp01(age/0.16))
            dy=-int(26*(1-pop)) - int(6*math.exp(-age*7)*abs(math.sin(age*14)))
            col=accent if age<0.22 else base_color
            # shadow
            d.text((x+3,cy+dy+3),ch,font=f,fill=(190,198,220,170),anchor="la")
            d.text((x,cy+dy),ch,font=f,fill=col,anchor="la")
        x+=widths[i]
    return total

def paste_teacher(img, gt, angle, cy=800, scale=0.92, cx=None):
    if cx is None: cx=cx
    d=ImageDraw.Draw(img,"RGBA")
    bi,ph,pulse=0,0,0.0
    bob=0
    sc=scale
    py=cy+12
    # pedestal rings flash on beat
    for i,(rw,rh,col) in enumerate([(300,58,CYAN),(252,46,(230,60,140)),(205,36,GOLD)]):
        rw*=sc; rh*=sc
        a0=gt*(10+i*6)*(1 if i%2==0 else -1)
        alpha=int(150+105*pulse)
        for k in range(3):
            d.arc([cx-rw,py-rh,cx+rw,py+rh],a0+k*120,a0+k*120+80,fill=col+(alpha,),width=5+int(3*pulse))
    d.ellipse([cx-190*sc,py-30*sc,cx+190*sc,py+30*sc],fill=(255,255,255,225),outline=(150,180,225,200),width=2)
    d.ellipse([cx-120*sc,py-16*sc,cx+120*sc,py+16*sc],fill=(175,188,215,120))
    parts=[]
    for i in range(14):
        pha=gt*0.3+i*2*math.pi/14
        parts.append((math.sin(pha),cx+math.cos(pha)*285*sc,cy-300*sc+math.sin(pha)*80*sc))
    for s,px,pyy in parts:
        if s<0: d.ellipse([px-5,pyy-5,px+5,pyy+5],fill=CYAN+(200,))
    layer=teacher_layer(angle)
    th=int(640*sc); tw=int(layer.width*th/layer.height)
    layer=layer.resize((tw,th),Image.LANCZOS)
    img.paste(layer,(int(cx-tw/2),int(cy+35*sc-th+bob)),layer)
    d=ImageDraw.Draw(img,"RGBA")
    for s,px,pyy in parts:
        if s>=0: d.ellipse([px-6,pyy-6,px+6,pyy+6],fill=GOLD+(230,))
    return d

def render_frame(gt):
    seg_idx=min(int(gt/SEG),len(SEGS)-1)
    st=gt-seg_idx*SEG
    kicker,headline,punch,accent,badge=SEGS[seg_idx]
    img=BG.copy()
    d=ImageDraw.Draw(img,"RGBA")
    # chrome
    center(d,20,"CARBON-BASED MODEL · KEYNOTE",font(17),MUTED)
    rrect(d,[80,50,W-80,56],3,(30,40,70,36))
    rrect(d,[80,50,80+max(16,(W-160)*gt/TOTAL),56],3,CYAN+(255,))
    # --- text block: whole product-intro block fades/slides in together, then holds ---
    # in over 0.5s at segment start, out over last 0.3s
    tin=ease(clamp01(st/0.5))
    tout=1.0-ease(clamp01((st-(SEG-0.3))/0.3)) if seg_idx<len(SEGS)-1 else 1.0
    alpha=tin*tout
    dy=int((1-tin)*34)
    A=lambda c,a=255:(c[0],c[1],c[2],int(a*alpha))
    center(d,84+dy,kicker,font(26),A(accent))
    hsize=76 if len(headline)<=6 else 62
    hf=font(hsize)
    d.text((W/2+3,121+dy),headline,font=hf,fill=A((190,198,220),170),anchor="ma")
    d.text((W/2,118+dy),headline,font=hf,fill=A(WHITE),anchor="ma")
    # teacher: rotates to segment angle in ~1s, then holds still
    ang=angle_in_segment(st,seg_idx,gt)
    intro=0.7+0.3*ease(clamp01(gt/1.05)) if seg_idx==0 else 1.0
    # gentle camera push during the turn, then steady during hold
    cam=0.96+0.08*smooth(st/TURN_DUR) if seg_idx%2==0 else 1.04-0.08*smooth(st/TURN_DUR)
    if seg_idx==len(SEGS)-1: cam=1.04-0.10*smooth(st/TURN_DUR)
    d=paste_teacher(img,gt,ang,cy=602,scale=0.68*intro*cam,cx=W/2)
    d=ImageDraw.Draw(img,"RGBA")
    # badge + punchline card: part of same text block, whole, slight 0.12s stagger
    tin2=ease(clamp01((st-0.12)/0.5)); alpha2=tin2*tout; dy2=int((1-tin2)*30)
    A2=lambda c,a=255:(c[0],c[1],c[2],int(a*alpha2))
    bw,bh=260,56; bx=64; by=300+dy2
    rrect(d,[bx,by,bx+bw,by+bh],28,A2((255,255,255),235),A2(accent),2)
    d.text((bx+bw/2,by+10),badge,font=font(30),fill=A2(accent),anchor="ma")
    # spec card right side (product intro style)
    spec=[("上下文","3年"),("响应","1个眼神"),("价格","无价")]
    sx,sy2,sw,sh=W-64-250,272+dy2,250,150
    rrect(d,[sx,sy2,sx+sw,sy2+sh],22,A2((255,255,255),225),A2((170,185,215),160),2)
    for i,(k,v) in enumerate(spec):
        yy=sy2+18+i*44
        d.text((sx+24,yy),k,font=font(24,False),fill=A2(MUTED),anchor="la")
        d.text((sx+sw-24,yy-2),v,font=font(27),fill=A2(WHITE),anchor="ra")
    # punchline whole line in bottom card
    psize=40 if len(punch)<=20 else 35
    rrect(d,[190,H-104+dy2,W-190,H-24+dy2],24,A2((255,255,255),238),A2((170,185,215),160),2)
    d.text((W/2,H-88+dy2),punch,font=font(psize),fill=A2(WHITE),anchor="ma")
    if gt>TOTAL-0.4:
        img=Image.blend(img,BG,ease((gt-(TOTAL-0.4))/0.4)*0.85)
    return img

# ---------- BGM synth (original composition) ----------
SR=44100
def synth_bgm(path):
    n=int(TOTAL*SR)+SR//2
    L=np.zeros(n); R=np.zeros(n)
    rng=np.random.default_rng(7)
    def add(sig,t0,pan=0.0,gain=1.0):
        i=int(t0*SR); m=min(len(sig),n-i)
        if m<=0: return
        L[i:i+m]+=sig[:m]*gain*math.sqrt((1-pan)/2*2)/1.414*1.414
        R[i:i+m]+=sig[:m]*gain
        # simple: L/R same except pan scaling below
        L[i:i+m]*=1.0
    def add_stereo(sig,t0,pan=0.0,gain=1.0):
        i=int(t0*SR); m=min(len(sig),n-i)
        if m<=0: return
        gl=gain*math.cos((pan+1)*math.pi/4)*1.414
        gr=gain*math.sin((pan+1)*math.pi/4)*1.414
        L[i:i+m]+=sig[:m]*gl; R[i:i+m]+=sig[:m]*gr
    def env(dur,decay):
        t=np.arange(int(dur*SR))/SR
        return t,np.exp(-t/decay)
    def kick():
        t,e=env(0.30,0.11)
        f=48+110*np.exp(-t*38)
        ph=np.cumsum(2*np.pi*f/SR)
        return np.sin(ph)*e*1.15
    def snare():
        t,e=env(0.20,0.055)
        noise=rng.standard_normal(len(t))
        hp=np.diff(np.concatenate([[0],noise]))
        return (hp*0.7+np.sin(2*np.pi*190*t)*0.35)*e
    def hat(open_=False):
        t,e=env(0.28 if open_ else 0.07,0.09 if open_ else 0.022)
        noise=rng.standard_normal(len(t))
        hp=np.diff(np.concatenate([[0],noise])); hp=np.diff(np.concatenate([[0],hp]))
        return hp*e*0.5
    def bass(freq,dur=BEAT/2):
        t,e=env(dur,0.16)
        s=np.sin(2*np.pi*freq*t)+0.45*np.sin(2*np.pi*freq*2*t)+0.18*np.sin(2*np.pi*freq*3*t)
        return s*e*0.55
    def stab(freqs,dur=0.34):
        t,e=env(dur,0.13)
        s=np.zeros(len(t))
        for f in freqs:
            s+=np.sin(2*np.pi*f*t)+0.4*np.sin(2*np.pi*f*2*t)+0.15*np.sin(2*np.pi*f*3.01*t)
        return s/len(freqs)*e*0.5
    def riser(dur):
        t=np.arange(int(dur*SR))/SR
        noise=rng.standard_normal(len(t))
        hp=np.diff(np.concatenate([[0],noise]))
        return hp*(t/dur)**2*0.35
    K,SN,HC,HO=kick(),snare(),hat(False),hat(True)
    # chord roots per segment: Am F C G Am F Dm E Am (original progression)
    roots=[110.0,87.31,130.81,98.0,110.0,87.31,73.42,82.41,110.0]
    chords=[[220,261.63,329.63],[174.61,220,261.63],[261.63,329.63,392],
            [196,246.94,293.66],[220,261.63,329.63],[174.61,220,261.63],
            [146.83,174.61,220],[164.81,207.65,246.94],[220,261.63,329.63]]
    bass_pat=[0,0,12,0, 0,10,0,12]  # semitone offsets, 8ths per bar
    total_beats=int(TOTAL/BEAT)
    for b in range(total_beats):
        t0=b*BEAT; seg=min(int(t0/SEG),len(SEGS)-1); root=roots[seg]
        last_seg = seg==len(SEGS)-1
        add_stereo(K,t0,0,1.0)
        if b%4 in (1,3): add_stereo(SN,t0,0,0.75)
        # hats on 8ths
        add_stereo(HC,t0,-0.25,0.55)
        add_stereo(HO if b%2==1 else HC,t0+BEAT/2,0.25,0.6 if b%2==1 else 0.4)
        # bass 8ths
        for e8 in range(2):
            idx=(b%4)*2+e8
            semi=bass_pat[idx]
            f=root*(2**(semi/12))
            add_stereo(bass(f),t0+e8*BEAT/2,0,0.9)
        # stab on bar starts + syncopation
        if b%4==0: add_stereo(stab(chords[seg]),t0,0,0.85)
        if b%4==2: add_stereo(stab(chords[seg],0.22),t0+BEAT/2,0.15,0.5)
        # segment downbeat impact layer
        if abs(t0-seg*SEG)<1e-6:
            add_stereo(stab([c*2 for c in chords[seg]],0.5),t0,0,0.45)
    # riser into final segment + final hit
    add_stereo(riser(BAR),(len(SEGS)-1)*SEG-BAR,0,0.8)
    add_stereo(stab([220,261.63,329.63,440],1.6),(len(SEGS)-1)*SEG,0,0.9)
    # fade out
    fade=int(0.5*SR)
    L[-fade:]*=np.linspace(1,0,fade); R[-fade:]*=np.linspace(1,0,fade)
    mix=np.stack([L,R],axis=1)
    peak=np.max(np.abs(mix)); mix=mix/peak*0.89
    pcm=(mix*32767).astype(np.int16)
    import wave
    with wave.open(path,"wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return mix

def synth_guide(path):
    """metronome guide: click every beat (161BPM), accent bar, strong segment downbeat. t=0 is beat 1."""
    n=int(TOTAL*SR)+SR//4
    mix=np.zeros((n,2))
    def click(freq,dur,decay,gain):
        t=np.arange(int(dur*SR))/SR
        return np.sin(2*np.pi*freq*t)*np.exp(-t/decay)*gain
    total_beats=int(round(TOTAL/BEAT))
    for b in range(total_beats):
        t0=b*BEAT; i=int(t0*SR)
        if b%(SEG_BARS*4)==0: sig=click(1560,0.16,0.045,0.95)   # segment downbeat
        elif b%4==0: sig=click(1170,0.12,0.035,0.75)            # bar downbeat
        else: sig=click(880,0.09,0.028,0.5)                      # beat
        m=min(len(sig),n-i); mix[i:i+m,0]+=sig[:m]; mix[i:i+m,1]+=sig[:m]
    peak=np.max(np.abs(mix)); mix=mix/peak*0.89
    import wave
    with wave.open(path,"wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((mix*32767).astype(np.int16).tobytes())
    print(f"guide beats={total_beats} beat={BEAT:.5f}s bar={BAR:.5f}s seg={SEG:.5f}s total={TOTAL:.3f}s")
    for i,seg in enumerate(SEGS):
        print(f"seg{i+1} {i*SEG:6.3f}s  {seg[1]}")

def encode(out,audio_args):
    cmd=["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-"]+audio_args+[
         "-c:v","libx264","-pix_fmt","yuv420p","-crf","19","-preset","medium",
         "-c:a","aac","-b:a","160k","-t",f"{TOTAL:.3f}",out]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
    nframes=int(round(TOTAL*FPS))
    for f in range(nframes):
        proc.stdin.write(render_frame(f/FPS).tobytes())
    proc.stdin.close(); proc.wait()
    print("frames",nframes,"out",out)

def main():
    guide=os.path.join(ASSETS,"guide_v7.wav"); synth_guide(guide)
    # formal: silent audio track (no BGM) for overlaying original in platform music library
    # clip: intro hook from 0.365s (first downbeat/lyric), 11 bars = TOTAL
    src=os.path.expanduser("~/workspace/user/files/3_Strikes__Explicit_-Terror_Jr.mp3")
    clip_start=0.365
    final=os.path.join(BASE,"teacher-1.0-v7.mp4")
    encode(final,["-ss",f"{clip_start}","-i",src,
                  "-af",f"afade=t=out:st={TOTAL-0.6:.3f}:d=0.6,volume=0.92"])
    print(f"audio clip {clip_start:.3f}s -> {clip_start+TOTAL:.3f}s from {src}")
    shots=[]
    for seg in [0,1,3,5,7,9,10]:
        for off in [0.55,SEG-0.6]:
            shots.append(render_frame(seg*SEG+off).resize((427,240)))
    sheet=Image.new("RGB",(427*3,240*5),(10,10,20))
    for i,sh in enumerate(shots): sheet.paste(sh,((i%3)*427,(i//3)*240))
    sheet.save(os.path.join(ASSETS,"v7_check.png"))
    render_frame(0).save(os.path.join(ASSETS,"v7_frame0.png"))

if __name__=="__main__":
    main()
