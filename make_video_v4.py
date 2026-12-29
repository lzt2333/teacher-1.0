#!/usr/bin/env python3
"""老师1.0 v4: AI生成可爱Q版老师四视图抠图转圈 + 发布会UI环绕。复用v1配音。"""
import json, math, os, subprocess, glob
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets")
W, H, FPS = 720, 1280, 30

timing = json.load(open(os.path.join(ASSETS, "timing_v4.json")))
SCENE_DURS = timing["scene_durs"]; TOTAL = timing["total"]
STARTS = np.cumsum([0] + SCENE_DURS)

SUBS = [
    "历经数百万年进化\n新一代碳基大模型 · 老师1.0 正式发布！",
    "超长上下文：你三年前犯的错\n它记得比你还清楚",
    "多模态感知：一个眼神\n全班自动静音",
    "强大推理：一道错题\n推出你昨晚没写作业",
    "幻觉率极低，唯独坚信：\n这道题，我讲过八百遍了！",
    "06:50看早读，晚自习陪到熄灯\n工资不高操心不少，寒暑假换个地方改作业",
    "被学生气到内伤，还要保持微笑\n老师1.0 价格无价，就是有点费嗓子",
]
FEATURES = [
    ("参数 01 / CONTEXT", "超长上下文", "3 年", "记忆跨度", 99, 72, "", "记忆力 Benchmark"),
    ("参数 02 / MULTIMODAL", "多模态感知", "1 个眼神", "全班静音", 100, 61, "", "课堂降噪 Benchmark"),
    ("参数 03 / REASONING", "强大推理", "1 道错题", "还原真相", 97, 78, "", "推理能力 Benchmark"),
    ("参数 04 / HALLUCINATION", "幻觉率极低", "0.01%", "官方宣称*", 1, 38, "%", "幻觉率（越低越好）"),
]

BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
def font(s, bold=True): return ImageFont.truetype(BOLD if bold else REG, s, index=2)
WHITE=(245,247,255); MUTED=(165,175,205); CYAN=(80,220,255); GOLD=(255,205,70)
PINK=(255,110,170); GREEN=(90,240,170)
def ease(t): t=max(0.,min(1.,t)); return 1-(1-t)**3
def ease_io(t): t=max(0.,min(1.,t)); return t*t*(3-2*t)

# ============ cute teacher sprites: magenta keying ============
def load_sprites():
    path = sorted(glob.glob(os.path.join(ASSETS, "media-generation-character-turnaround*.webp")))[-1]
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    r, g, b = a[:,:,0], a[:,:,1], a[:,:,2]
    # magenta-ness: high R,B low G
    mag = np.minimum(r, b) - g
    alpha = np.clip((140 - mag) / 90.0, 0, 1)  # mag>140 -> transparent
    # despill: pull R,B down toward G on semi pixels
    spill = np.clip(mag - 30, 0, None) * (alpha > 0)
    a[:,:,0] -= spill * 0.55; a[:,:,2] -= spill * 0.55
    rgba = np.dstack([np.clip(a,0,255), alpha*255]).astype(np.uint8)
    full = Image.fromarray(rgba, "RGBA")
    # split into 4 characters by column occupancy gaps
    occ = (alpha > 0.5).sum(axis=0)
    cols = np.where(occ > 5)[0]
    groups, start, prev = [], cols[0], cols[0]
    for c in cols[1:]:
        if c - prev > 25:
            groups.append((start, prev)); start = c
        prev = c
    groups.append((start, prev))
    assert len(groups) == 4, f"expected 4 characters, got {groups}"
    sprites = []
    for (x0, x1) in groups:
        crop = full.crop((max(0,x0-6), 0, min(full.width,x1+7), full.height))
        bbox = crop.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
        crop = crop.crop(bbox)
        sprites.append(crop)
    # normalize: same height 900, feet aligned, centered on 720-wide canvas
    norm = []
    for s in sprites:
        h = 900; w = int(s.width * h / s.height)
        s = s.resize((w, h), Image.LANCZOS)
        canvas = Image.new("RGBA", (720, 920), (0,0,0,0))
        canvas.alpha_composite(s, ((720-w)//2, 920-h))
        norm.append(canvas)
    names = ["v3_front.png","v3_tq.png","v3_side.png","v3_back.png"]
    for n, s in zip(names, norm): s.save(os.path.join(ASSETS, n))
    return norm  # front, three-quarter, side(right), back

FRONT, TQ, SIDE, BACK = load_sprites()
def flip(im): return im.transpose(Image.FLIP_LEFT_RIGHT)
# keyframes around full turn
KEYS = [(0, FRONT), (45, TQ), (90, SIDE), (135, BACK), (180, BACK),
        (225, BACK), (270, flip(SIDE)), (315, flip(TQ)), (360, FRONT)]

def teacher_layer(angle_deg):
    """crossfade + horizontal squash between keyframe views -> rotation feel"""
    a = angle_deg % 360
    for i in range(len(KEYS)-1):
        a0, im0 = KEYS[i]; a1, im1 = KEYS[i+1]
        if a0 <= a <= a1:
            t = (a - a0) / max(a1 - a0, 1)
            t = 1/(1+math.exp(-(t-0.5)*9))
            if im0 is im1:
                layer = im0.copy()
            else:
                layer = Image.blend(im0, im1, t)
            # squash near side/back transitions for 3D turn feel
            squash = 1.0 - 0.22 * math.sin(math.pi * t) if im0 is not im1 else 1.0
            if squash < 0.999:
                nw = int(layer.width * squash)
                layer = layer.resize((nw, layer.height), Image.LANCZOS)
                canvas = Image.new("RGBA", (720, 920), (0,0,0,0))
                canvas.alpha_composite(layer, ((720-nw)//2, 0))
                layer = canvas
            return layer
    return FRONT

# ============ background / UI ============
def make_bg():
    img=Image.new("RGB",(W,H)); px=img.load()
    for yy in range(H):
        t=yy/H
        c=(int(6+14*t),int(8+10*(1-t)),int(28+34*(1-abs(t-.35))))
        for xx in range(W): px[xx,yy]=c
    glow=Image.new("RGB",(W,H),(0,0,0)); gd=ImageDraw.Draw(glow)
    gd.ellipse([-240,40,420,720],fill=(0,55,105))
    gd.ellipse([360,420,960,1060],fill=(66,18,88))
    gd.ellipse([150,880,640,1360],fill=(0,64,56))
    img=Image.blend(img,Image.blend(img,glow,0.55).filter(ImageFilter.GaussianBlur(90)),0.8)
    d=ImageDraw.Draw(img,"RGBA"); rng=np.random.default_rng(11)
    for _ in range(160):
        x,y=rng.uniform(0,W),rng.uniform(0,H); r=rng.uniform(1,2.6)
        d.ellipse([x-r,y-r,x+r,y+r],fill=(255,255,255,int(rng.uniform(35,140))))
    return img
BG=make_bg()

def center(d,y,text,f,fill=WHITE,spacing=6):
    d.multiline_text((W/2,y),text,font=f,fill=fill,anchor="ma",align="center",spacing=spacing)
def rrect(d,box,r,fill,outline=None,width=1):
    d.rounded_rectangle(box,radius=r,fill=fill,outline=outline,width=width)

def angle_at(gt):
    # opening extra spin + continuous rotation; ending ease to front
    a=2*math.pi*(gt/6.0)+2*math.pi*1.5*ease(min(gt/4.5,1))
    end_start=STARTS[7]
    if gt>end_start:
        a0=2*math.pi*(end_start/6.0)+2*math.pi*1.5
        target=math.ceil(a0/(2*math.pi))*2*math.pi
        a=a0+(target-a0)*ease_io((gt-end_start)/max(SCENE_DURS[7],.1))
    return a

def paste_teacher(img,gt,scene,t,cy=800,scale=1.0):
    """pedestal + orbit rings + rotating teacher centered ~cy"""
    d=ImageDraw.Draw(img,"RGBA")
    bob=math.sin(gt*2.2)*9
    # pedestal
    py=cy+10
    for i,(rw,rh,col) in enumerate([(300,58,CYAN),(252,46,PINK),(205,36,GOLD)]):
        rw*=scale; rh*=scale
        a0=gt*(40+i*26)*(1 if i%2==0 else -1)
        for k in range(3):
            d.arc([W/2-rw,py-rh,W/2+rw,py+rh],a0+k*120,a0+k*120+78,fill=col+(215,),width=5)
    d.ellipse([W/2-190*scale,py-30*scale,W/2+190*scale,py+30*scale],fill=(16,24,60,190),outline=(130,190,255,160),width=2)
    d.ellipse([W/2-120*scale,py-16*scale,W/2+120*scale,py+16*scale],fill=(0,0,0,110))
    # orbit particles behind
    parts=[]
    for i in range(14):
        ph=gt*1.5+i*2*math.pi/14
        px=W/2+math.cos(ph)*285*scale; pyy=cy-300*scale+math.sin(ph)*80*scale
        parts.append((math.sin(ph),px,pyy))
    for s,px,pyy in parts:
        if s<0: d.ellipse([px-5,pyy-5,px+5,pyy+5],fill=CYAN+(200,))
    # teacher
    ang=angle_at(gt)
    layer=teacher_layer(math.degrees(ang))
    th=int(650*scale); tw=int(layer.width*th/layer.height)
    layer=layer.resize((tw,th),Image.LANCZOS)
    img.paste(layer,(int(W/2-tw/2),int(cy+35*scale-th+bob)),layer)
    d=ImageDraw.Draw(img,"RGBA")
    for s,px,pyy in parts:
        if s>=0: d.ellipse([px-6,pyy-6,px+6,pyy+6],fill=GOLD+(230,))
    return d

def chrome(d,progress):
    center(d,40,"CARBON-BASED MODEL · KEYNOTE",font(19),MUTED)
    rrect(d,[60,84,W-60,90],3,(255,255,255,40))
    rrect(d,[60,84,60+max(16,(W-120)*progress),90],3,CYAN+(255,))

def subtitle(d,idx):
    rrect(d,[36,H-196,W-36,H-44],26,(4,8,24,210),(120,180,255,95),2)
    center(d,H-178,SUBS[idx],font(31),WHITE,spacing=10)

def bar(d,x,y,w,label,val,color,p,suffix=""):
    d.text((x,y),label,font=font(23),fill=WHITE)
    bw=w*ease(min(1,p*1.5))*val/100
    rrect(d,[x,y+34,x+w,y+56],11,(255,255,255,34))
    if bw>22: rrect(d,[x,y+34,x+bw,y+56],11,color+(255,))
    d.text((x+w+12,y+28),f"{int(val*ease(min(1,p*1.5)))}{suffix}",font=font(25),fill=color)

def render_frame(scene,t,dur,progress):
    gt=STARTS[scene]+t
    img=BG.copy(); d=ImageDraw.Draw(img,"RGBA"); chrome(d,progress)
    p=ease(min(1,t/0.7)); dy=int((1-p)*40)
    if scene==0:
        center(d,128+dy,"新一代碳基大模型",font(38),CYAN)
        sc=0.35+0.65*ease(min(1,t/1.6))
        d=paste_teacher(img,gt,scene,t,cy=812,scale=sc*0.95)
        center(d,872+dy,"老师 1.0",font(104),WHITE)
        center(d,1000+dy,"TEACHER 1.0 · 正式发布",font(32),GOLD)
    elif 1<=scene<=4:
        kicker,title,metric,mlabel,tv,sv,suffix,note=FEATURES[scene-1]
        center(d,118+dy,kicker,font(26),CYAN)
        center(d,160+dy,title,font(68),WHITE)
        d=paste_teacher(img,gt,scene,t,cy=795,scale=0.82)
        # floating metric badge alternating side
        bx=44 if scene%2 else W-264
        by=330+int(math.sin(gt*2)*8)
        rrect(d,[bx,by,bx+220,by+128],24,(8,14,42,215),(255,205,70,200),2)
        d.multiline_text((bx+110,by+16),metric,font=font(44),fill=GOLD,anchor="ma",align="center")
        d.multiline_text((bx+110,by+76),mlabel,font=font(25),fill=MUTED,anchor="ma",align="center")
        d.text((70,862),note,font=font(23,False),fill=MUTED)
        bar(d,70,896,460,"老师 1.0",tv,GREEN,t/max(dur,.1),suffix)
        bar(d,70,972,460,"硅基大模型",sv,(150,160,190),t/max(dur,.1),suffix)
    elif scene==5:
        center(d,118+dy,"参数 05 / ENDURANCE",font(26),CYAN)
        center(d,160+dy,"全天续航",font(68),WHITE)
        d=paste_teacher(img,gt,scene,t,cy=782,scale=0.78)
        items=[("06:50","看早读"),("12:30","午休值班"),("22:00","晚自习熄灯")]
        pos=[(36,320),(W-246,430),(36,560)]
        for (tm,name),(bx,by) in zip(items,pos):
            by+=int(math.sin(gt*2+bx)*7)
            rrect(d,[bx,by,bx+210,by+92],22,(8,14,42,215),(110,180,255,150),2)
            d.text((bx+105,by+10),tm,font=font(36),fill=GOLD,anchor="ma")
            d.text((bx+105,by+54),name,font=font(25),fill=WHITE,anchor="ma")
        rrect(d,[70,872,W-70,1046],26,(90,30,60,215),(255,130,180,150),2)
        center(d,892,"工资不高 · 操心不少",font(40),PINK)
        center(d,952,"寒暑假 = 换个地方改作业",font(33),WHITE)
    elif scene==6:
        center(d,118+dy,"DEPLOYED · 已部署",font(26),CYAN)
        center(d,160+dy,"每一间教室",font(64),WHITE)
        d=paste_teacher(img,gt,scene,t,cy=772,scale=0.72)
        rows=[("上下文","3 年","128K"),("静音速度","1 个眼神","等它打字"),
              ("续航","早读→熄灯","还得充电"),("价格","无价","按 token 收费")]
        y=800
        rrect(d,[60,y-14,W-60,y+4*62+18],26,(8,14,42,215),(110,180,255,120),2)
        for name,a,b in rows:
            d.text((92,y+8),name,font=font(27),fill=MUTED)
            d.text((262,y+5),a,font=font(31),fill=GREEN)
            d.text((W-92,y+9),b,font=font(25,False),fill=(170,178,200),anchor="ra")
            y+=62
    elif scene==7:
        d=paste_teacher(img,gt,scene,t,cy=822,scale=0.90)
        center(d,856,"老师 1.0",font(92),WHITE)
        center(d,972,"向每一位老师致敬",font(44),GOLD)
        center(d,1044,"工资不高，操心不少；嗓子很费，初心不改",font(26,False),MUTED)
    if scene<=6: subtitle(d,scene)
    if t<0.3: img=Image.blend(BG,img,ease(t/0.3))
    return img

def main():
    out=os.path.join(BASE,"teacher-1.0-v4.mp4")
    cmd=["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
         "-i",os.path.join(ASSETS,"voice_v4.wav"),
         "-c:v","libx264","-pix_fmt","yuv420p","-crf","19","-preset","medium",
         "-c:a","aac","-b:a","128k","-shortest",out]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
    n=0
    for scene,sd in enumerate(SCENE_DURS):
        for f in range(int(round(sd*FPS))):
            t=f/FPS
            img=render_frame(scene,t,sd,(STARTS[scene]+t)/TOTAL)
            proc.stdin.write(img.tobytes()); n+=1
        render_frame(scene,min(1.4,sd*0.6),sd,STARTS[scene]/TOTAL).save(
            os.path.join(ASSETS,f"v4_scene{scene}.png"))
        print("scene",scene,"done")
    proc.stdin.close(); proc.wait()
    print("frames",n,"out",out)

if __name__=="__main__":
    main()
