#!/usr/bin/env python3
"""老师1.0 v2: 中央3D老师模型全程旋转 + 发布会UI环绕。复用v1配音。"""
import json, math, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets")
W, H, FPS = 720, 1280, 30

timing = json.load(open(os.path.join(ASSETS, "timing.json")))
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

# ============ 3D mesh building ============
verts=[]; faces=[]; fcolors=[]
def add_face(idxs,color):
    for i in range(1,len(idxs)-1):
        faces.append((idxs[0],idxs[i],idxs[i+1])); fcolors.append(color)
def V(p): verts.append(p); return len(verts)-1

def sphere(c,r,color,scale=(1,1,1),seg=20,rings=14,lat0=-math.pi/2,lat1=math.pi/2):
    idx={}
    for i in range(rings+1):
        lat=lat0+(lat1-lat0)*i/rings
        for j in range(seg):
            lon=2*math.pi*j/seg
            p=(c[0]+r*scale[0]*math.cos(lat)*math.sin(lon),
               c[1]+r*scale[1]*math.sin(lat),
               c[2]+r*scale[2]*math.cos(lat)*math.cos(lon))
            idx[(i,j)]=V(p)
    for i in range(rings):
        for j in range(seg):
            j2=(j+1)%seg
            add_face([idx[(i,j)],idx[(i+1,j)],idx[(i+1,j2)],idx[(i,j2)]],color)

def box(c,size,color,rz=0,rx=0,ry=0):
    sx,sy,sz=[s/2 for s in size]; ids=[]
    for x,y,z in [(-sx,-sy,-sz),(sx,-sy,-sz),(sx,sy,-sz),(-sx,sy,-sz),
                  (-sx,-sy,sz),(sx,-sy,sz),(sx,sy,sz),(-sx,sy,sz)]:
        # rotate z,x,y
        x,y=x*math.cos(rz)-y*math.sin(rz),x*math.sin(rz)+y*math.cos(rz)
        y,z=y*math.cos(rx)-z*math.sin(rx),y*math.sin(rx)+z*math.cos(rx)
        x,z=x*math.cos(ry)+z*math.sin(ry),-x*math.sin(ry)+z*math.cos(ry)
        ids.append(V((c[0]+x,c[1]+y,c[2]+z)))
    for f in [(0,1,2,3),(5,4,7,6),(4,0,3,7),(1,5,6,2),(3,2,6,7),(4,5,1,0)]:
        add_face([ids[i] for i in f],color)

def cyl(p1,p2,r1,r2,color,seg=14,cap=True):
    a=np.array(p1,float); b=np.array(p2,float); axis=b-a; axis/=np.linalg.norm(axis)
    tmp=np.array([0,1,0.]) if abs(axis[1])<0.9 else np.array([1,0,0.])
    u=np.cross(axis,tmp); u/=np.linalg.norm(u); v=np.cross(axis,u)
    ring=[]
    for c,r in [(a,r1),(b,r2)]:
        ring.append([V(tuple(c+r*(math.cos(2*math.pi*j/seg)*u+math.sin(2*math.pi*j/seg)*v))) for j in range(seg)])
    for j in range(seg):
        j2=(j+1)%seg
        add_face([ring[0][j],ring[1][j],ring[1][j2],ring[0][j2]],color)
    if cap:
        ca,cb=V(tuple(a)),V(tuple(b))
        for j in range(seg):
            j2=(j+1)%seg
            add_face([ca,ring[0][j2],ring[0][j]],color)
            add_face([cb,ring[1][j],ring[1][j2]],color)

def torus(c,R,r,color,seg=26,tseg=10,arc=(0,2*math.pi)):
    idx={}
    n=max(3,int(seg*(arc[1]-arc[0])/(2*math.pi)))
    for i in range(n+1):
        a=arc[0]+(arc[1]-arc[0])*i/n
        for j in range(tseg):
            b=2*math.pi*j/tseg
            rr=R+r*math.cos(b)
            idx[(i,j)]=V((c[0]+rr*math.cos(a),c[1]+rr*math.sin(a),c[2]+r*math.sin(b)))
    for i in range(n):
        for j in range(tseg):
            j2=(j+1)%tseg
            add_face([idx[(i,j)],idx[(i+1,j)],idx[(i+1,j2)],idx[(i,j2)]],color)

SKIN=(255,205,170); HAIR=(92,54,38); NAVY=(38,58,120); TEAL=(20,150,160)
# legs + shoes
for sx in (-0.24,0.24):
    cyl((sx,0.78,0),(sx,0.16,0),0.17,0.14,(52,58,86))
    sphere((sx,0.10,0.10),0.17,(30,30,42),scale=(1.0,0.55,1.55),seg=14,rings=10)
# body blazer (frustum) + shirt + tie + buttons
cyl((0,0.72,0),(0,1.86,0),0.52,0.44,NAVY,seg=22)
sphere((0,1.84,0),0.46,NAVY,scale=(1.15,0.55,0.92),seg=20,rings=12)
box((0,1.42,0.40),(0.42,0.78,0.16),(245,246,250))
box((0,1.50,0.50),(0.13,0.55,0.05),(214,48,72))
sphere((0,1.80,0.50),0.085,(214,48,72),seg=10,rings=8)
for by in (1.05,0.88):
    sphere((0.30,by,0.40),0.045,GOLD,seg=8,rings=6)
# arms: left(+x) holds book, right(-x) holds pointer
cyl((0.48,1.72,0),(0.82,1.30,0.14),0.15,0.12,NAVY)
cyl((0.82,1.30,0.14),(0.92,1.02,0.34),0.11,0.10,NAVY)
sphere((0.94,0.98,0.38),0.13,SKIN,seg=12,rings=9)
box((1.02,1.08,0.34),(0.56,0.72,0.13),(198,44,58),rz=-0.22,ry=-0.25)
box((1.04,1.08,0.42),(0.46,0.62,0.03),(250,244,220),rz=-0.22,ry=-0.25)
box((1.04,1.24,0.45),(0.34,0.10,0.02),GOLD,rz=-0.22,ry=-0.25)
cyl((-0.48,1.72,0),(-0.84,1.34,0.12),0.15,0.12,NAVY)
cyl((-0.84,1.34,0.12),(-0.98,1.12,0.32),0.11,0.10,NAVY)
sphere((-1.0,1.10,0.35),0.13,SKIN,seg=12,rings=9)
cyl((-1.0,1.10,0.35),(-1.62,2.05,0.48),0.028,0.018,(240,190,90),seg=8)
sphere((-1.64,2.08,0.48),0.06,PINK,seg=10,rings=8)
# neck + head + ears
cyl((0,1.86,0),(0,2.06,0),0.13,0.13,SKIN)
sphere((0,1.92,0),0.34,NAVY,scale=(1.25,0.5,1.0),seg=18,rings=10)
sphere((0,2.52,0),0.72,SKIN,scale=(0.96,1.02,0.94),seg=26,rings=19)
for sx in (-0.68,0.68):
    sphere((sx,2.50,0),0.15,SKIN,scale=(0.55,1,0.8),seg=12,rings=9)
# hair cap + fringe + bun
sphere((0,2.62,-0.10),0.75,HAIR,scale=(0.99,1.0,0.97),seg=26,rings=16,lat0=-0.12,lat1=math.pi/2)
sphere((0,3.02,0.42),0.42,HAIR,scale=(1.45,0.62,0.85),seg=20,rings=12)
sphere((0,3.28,-0.38),0.33,HAIR,seg=16,rings=12)
sphere((0.28,3.38,-0.30),0.09,GOLD,seg=10,rings=8)
# face: eyes, brows, nose, smile, cheeks
for sx in (-0.27,0.27):
    sphere((sx,2.54,0.63),0.075,(35,30,40),scale=(1,1.25,0.6),seg=12,rings=9)
    sphere((sx+0.025,2.58,0.69),0.026,(255,255,255),seg=8,rings=6)
    cyl((sx-0.13,2.76,0.62),(sx+0.13,2.79,0.62),0.032,0.032,HAIR,seg=8)
    sphere((sx*1.75,2.34,0.55),0.11,(255,150,140),scale=(1.2,0.7,0.45),seg=12,rings=8)
sphere((0,2.42,0.68),0.06,(240,180,145),seg=10,rings=8)
torus((0,2.36,0.63),0.17,0.028,(170,70,70),seg=20,tseg=8,arc=(math.pi*1.12,math.pi*1.88))
# glasses
for sx in (-0.27,0.27):
    torus((sx,2.54,0.66),0.215,0.030,(35,38,55),seg=28,tseg=9)
    cyl((sx+(0.21 if sx>0 else -0.21),2.60,0.62),(sx*2.45,2.56,0.02),0.024,0.024,(35,38,55),seg=8)
cyl((-0.06,2.62,0.66),(0.06,2.62,0.66),0.026,0.026,(35,38,55),seg=8)

VERTS=np.array(verts,float); FACES=np.array(faces); FCOL=np.array(fcolors,float)
print("mesh verts",len(VERTS),"tris",len(FACES))

def render_teacher(angle, ss=2):
    """transparent layer 720x880, teacher centered, feet near bottom"""
    lw,lh=720,880
    img=Image.new("RGBA",(lw*ss,lh*ss),(0,0,0,0))
    d=ImageDraw.Draw(img)
    ca,sa=math.cos(angle),math.sin(angle)
    tilt=0.06; ct,st=math.cos(tilt),math.sin(tilt)
    x=VERTS[:,0]*ca+VERTS[:,2]*sa
    z=-VERTS[:,0]*sa+VERTS[:,2]*ca
    y=VERTS[:,1]
    y2=y*ct-z*st; z2=y*st+z*ct
    scale=172*ss; cx,base=lw*ss/2, 845*ss
    sx=cx+x*scale; sy=base-y2*scale
    tri=FACES
    p0=np.stack([x[tri[:,0]],y2[tri[:,0]],z2[tri[:,0]]],1)
    p1=np.stack([x[tri[:,1]],y2[tri[:,1]],z2[tri[:,1]]],1)
    p2=np.stack([x[tri[:,2]],y2[tri[:,2]],z2[tri[:,2]]],1)
    n=np.cross(p1-p0,p2-p0)
    nl=np.linalg.norm(n,axis=1); nl[nl==0]=1; n=n/nl[:,None]
    keep=n[:,2]>0.02
    light=np.array([-0.45,0.75,0.85]); light/=np.linalg.norm(light)
    diff=np.clip(n@light,0,1)
    shade=0.52+0.55*diff
    cols=np.clip(FCOL*shade[:,None],0,255).astype(int)
    depth=z2[tri].mean(1)
    order=np.argsort(depth)
    pts_x=sx[tri]; pts_y=sy[tri]
    for i in order:
        if not keep[i]: continue
        d.polygon([(pts_x[i,0],pts_y[i,0]),(pts_x[i,1],pts_y[i,1]),(pts_x[i,2],pts_y[i,2])],
                  fill=(int(cols[i,0]),int(cols[i,1]),int(cols[i,2]),255))
    return img.resize((lw,lh),Image.LANCZOS)

print("pre-rendering rotation frames...")
ROT=[render_teacher(2*math.pi*i/180) for i in range(180)]
ROT[0].save(os.path.join(ASSETS,"teacher_front.png"))
ROT[45].save(os.path.join(ASSETS,"teacher_side.png"))
ROT[90].save(os.path.join(ASSETS,"teacher_back.png"))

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
    idx=int(round((ang%(2*math.pi))/(2*math.pi)*180))%180
    layer=ROT[idx]
    if scale!=1.0:
        layer=layer.resize((int(720*scale),int(880*scale)),Image.LANCZOS)
    img.paste(layer,(int(W/2-layer.width/2),int(cy+35*scale-layer.height+bob)),layer)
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
    out=os.path.join(BASE,"teacher-1.0-v2.mp4")
    cmd=["ffmpeg","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
         "-i",os.path.join(ASSETS,"voice.wav"),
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
            os.path.join(ASSETS,f"v2_scene{scene}.png"))
        print("scene",scene,"done")
    proc.stdin.close(); proc.wait()
    print("frames",n,"out",out)

if __name__=="__main__":
    main()
