#!/usr/bin/env python3
"""老师1.0 v9 扁平卡通模型: 按参考视频(人脑版)极简构图重做。
平米白底, 模型固定右侧+柔影, 文字左侧小标题+小句, 底部极小状态字。
无徽章/卡片/粒子/光环/渐变/进度条。模型转到角度定住, 文字整组淡入淡出。
音频同v7: 用户3 Strikes截取0.365s起32.8s, 每2小节一段共11段。"""
import math, os, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE=os.path.dirname(os.path.abspath(__file__)); ASSETS=os.path.join(BASE,"assets")
W,H,FPS=1280,720,30
SEG=2.981; SEGS_N=11; TOTAL=SEG*SEGS_N
BG=(247,246,243)
INK=(52,74,80)        # 墨绿灰, 参考人脑版标题色
GRAY=(128,134,132)
ACCENT=(38,110,140)   # 只给数字
BOLD="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG="/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
def font(s,bold=True): return ImageFont.truetype(BOLD if bold else REG,s,index=2)
def clamp01(t): return max(0.,min(1.,t))
def ease(t): t=clamp01(t); return t*t*(3-2*t)

# (标题, 小句, 状态字)  -- 文案保持笑点, 但像参考一样短
SEGS=[
 ("老师 1.0","全新碳基大模型，正式发布。","正在发布"),
 ("超长上下文","三年前的错，记得比你还清楚。","正在记忆"),
 ("多模态感知","一个眼神，全班自动静音。","正在注视"),
 ("强大推理","一道错题，推出你没写作业。","正在推理"),
 ("幻觉率 0.01%","唯独坚信：这道题讲过八百遍。","正在坚信"),
 ("全天续航","06:50 看早读，22:00 晚自习熄灯。","正在值班"),
 ("工资不高","操心不少。寒暑假，换个地方改作业。","正在改作业"),
 ("气到内伤","还要保持微笑。价格无价，有点费嗓子。","正在微笑"),
 ("全兼容","学霸学渣，通通拿捏。","正在兼容"),
 ("现已部署","每一间教室，都有老师 1.0 在岗。","正在在岗"),
 ("老师 1.0","向每一位老师致敬。",""),
]

def load(n): return Image.open(os.path.join(ASSETS,n)).convert("RGBA")
FRONT,TQ,SIDE,BACK=load("v9_front.png"),load("v9_tq.png"),load("v9_side.png"),load("v9_back.png")
def flip(im): return im.transpose(Image.FLIP_LEFT_RIGHT)
KEYS=[(0,FRONT),(45,TQ),(90,SIDE),(135,BACK),(180,BACK),(225,BACK),
      (270,flip(SIDE)),(315,flip(TQ)),(360,FRONT)]
def teacher(angle):
    a=angle%360
    for i in range(len(KEYS)-1):
        a0,im0=KEYS[i]; a1,im1=KEYS[i+1]
        if a0<=a<=a1:
            t=(a-a0)/max(a1-a0,1)
            t=1/(1+math.exp(-(t-0.5)*16))
            layer=im0.copy() if im0 is im1 else Image.blend(im0,im1,t)
            if im0 is not im1:
                sq=1.0-0.18*math.sin(math.pi*t); nw=int(layer.width*sq)
                r=layer.resize((nw,layer.height),Image.LANCZOS)
                c=Image.new("RGBA",layer.size,(0,0,0,0))
                c.alpha_composite(r,((layer.width-nw)//2,0)); layer=c
            return layer
    return FRONT

TURN=1.0
TARGETS=[0,45,90,135,180,180,225,270,315,360,360]  # snap to sprite key angles, no ghost blend at hold
def angle_at(st,idx):
    if idx==0: return 0.0
    return TARGETS[idx-1]+(TARGETS[idx]-TARGETS[idx-1])*ease(st/TURN)

def render(gt):
    idx=min(int(gt/SEG),SEGS_N-1); st=gt-idx*SEG
    title,sub,status=SEGS[idx]
    img=Image.new("RGB",(W,H),BG)
    # text alpha: fade in .45s, hold, fade out last .3s
    a_in=ease(st/0.45)
    a_out=1.0 if idx==SEGS_N-1 else 1.0-ease((st-(SEG-0.3))/0.3)
    alpha=a_in*a_out; dy=int((1-a_in)*14)
    # --- teacher right side, like reference brain at ~72% x ---
    cx,cy=905,385
    bob=math.sin(gt*1.4)*4
    th=430; layer=teacher(angle_at(st,idx))
    tw=int(layer.width*th/layer.height)
    layer=layer.resize((tw,th),Image.LANCZOS)
    # soft shadow only
    sh=Image.new("RGBA",(W,H),(0,0,0,0)); sd=ImageDraw.Draw(sh)
    sd.ellipse([cx-105,cy+th//2-6,cx+105,cy+th//2+22],fill=(60,70,70,70))
    img.paste(Image.alpha_composite(img.convert("RGBA"),sh.filter(ImageFilter.GaussianBlur(10))).convert("RGB"),(0,0))
    img.paste(layer,(int(cx-tw/2),int(cy-th/2+bob)),layer)
    # --- text left, small, left-aligned ---
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(ov)
    A=lambda c:(c[0],c[1],c[2],int(255*alpha))
    x=118
    if idx==0:
        d.text((x,258+dy),"全新碳基大模型",font=font(25,False),fill=A(GRAY),anchor="la")
        d.text((x,296+dy),"老师 1.0",font=font(64),fill=A(INK),anchor="la")
        d.text((x,392+dy),"正式发布。",font=font(26,False),fill=A(GRAY),anchor="la")
    elif idx==SEGS_N-1:
        d.text((x,282+dy),"老师 1.0",font=font(54),fill=A(INK),anchor="la")
        d.text((x,362+dy),"向每一位老师致敬。",font=font(27,False),fill=A(GRAY),anchor="la")
    else:
        d.text((x,272+dy),title,font=font(50),fill=A(INK),anchor="la")
        # subtitle may wrap to 2 lines at punctuation
        lines=[sub]
        if len(sub)>17 and "。" in sub[:-1]:
            p=sub.index("。")+1; lines=[sub[:p],sub[p:]]
        for i,ln in enumerate(lines):
            d.text((x,348+dy+i*40),ln,font=font(26,False),fill=A(GRAY),anchor="la")
    if status:
        d.text((cx,cy+th//2+44),f"· {status} ·",font=font(17,False),
               fill=(150,154,150,int(255*alpha)),anchor="ma")
    img.paste(ov,(0,0),ov)
    return img

def main():
    src=os.path.expanduser("~/workspace/user/files/3_Strikes__Explicit_-Terror_Jr.mp3")
    out=os.path.join(BASE,"teacher-1.0-v9.mp4")
    cmd=["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
         "-ss","0.365","-i",src,
         "-af",f"afade=t=out:st={TOTAL-0.6:.3f}:d=0.6,volume=0.92",
         "-c:v","libx264","-pix_fmt","yuv420p","-crf","19","-preset","medium",
         "-c:a","aac","-b:a","160k","-t",f"{TOTAL:.3f}",out]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
    for f in range(int(round(TOTAL*FPS))):
        p.stdin.write(render(f/FPS).tobytes())
    p.stdin.close(); p.wait(); print("out",out)
    shots=[render(i*SEG+1.6).resize((427,240)) for i in range(SEGS_N)]
    sheet=Image.new("RGB",(427*3,240*4),(255,255,255))
    for i,s in enumerate(shots): sheet.paste(s,((i%3)*427,(i//3)*240))
    sheet.save(os.path.join(ASSETS,"v9_check.png"))
    # side-by-side with reference frames (internal check only)
    try:
        ref=Image.open("/tmp/refv/r2_10.png").convert("RGB").resize((640,360))
        mine=render(1*SEG+1.6).resize((640,360))
        comp=Image.new("RGB",(1280,360),(255,255,255))
        comp.paste(ref,(0,0)); comp.paste(mine,(640,0))
        comp.save(os.path.join(ASSETS,"v9_vs_ref.png"))
    except Exception as e: print("compare skip",e)

if __name__=="__main__": main()
