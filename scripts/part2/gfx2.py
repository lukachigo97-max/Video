# Part 2 re-edit graphics: question bubble overlay (RGBA), progress dots, end card
import sys, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
S=sys.argv[1]; sys.path.insert(0,S+"/scripts"); from content import Q
F=S+"/fonts/"; W,H=1080,1920; FPS=30
def KA(w,s): return ImageFont.truetype(F+f"NotoSansGeorgian-{w}.ttf",s)
def EN(w,s): return ImageFont.truetype(F+f"Montserrat-{w}.ttf",s)
def ease(x): x=max(0,min(1,x)); return 1-(1-x)**3
def back(x): x=max(0,min(1,x)); c=1.5; return 1+(c+1)*(x-1)**3+c*(x-1)**2
TMP=ImageDraw.Draw(Image.new("RGBA",(1,1)))
def tl(t,f): return TMP.textlength(t,font=f)
def wrap(t,font,maxw):
    lines=[""]
    for w in t.split():
        c=(lines[-1]+" "+w).strip()
        if tl(c,font)<=maxw: lines[-1]=c
        else: lines.append(w)
    return lines
WTOP=1150; MAXH=1690-WTOP; INK=(20,20,24); RED=(214,69,65); MUTED=(105,108,118)
def bubble(i):
    q=Q[i]; fl=KA(700,30)
    for sz in range(52,36,-2):
        fk=KA(800,sz); fe=EN(600,max(27,int(sz*0.6))); kl=wrap(q["q_ka"],fk,900); el=wrap(q["q_en"],fe,900)
        ka,kd=fk.getmetrics(); ea,ed=fe.getmetrics()
        hh=46+44+18+int((ka+kd)*1.2)*len(kl)+16+int((ea+ed)*1.25)*len(el)+46-8
        if len(kl)<=4 and hh<=MAXH: break
    ka,kd=fk.getmetrics(); lhk=int((ka+kd)*1.2); ea,ed=fe.getmetrics(); lhe=int((ea+ed)*1.25)
    pad=46; bw=int(max(max(tl(l,fk) for l in kl),max(tl(l,fe) for l in el),tl("მითია თუ რეალობა?",fl)+60))+2*pad
    bh=pad+44+18+lhk*len(kl)+16+lhe*len(el)+pad-8
    B=Image.new("RGBA",(bw+80,bh+130),(0,0,0,0)); ox,oy=40,70
    sh=Image.new("RGBA",B.size,(0,0,0,0)); ImageDraw.Draw(sh).rounded_rectangle((ox,oy+14,ox+bw,oy+bh+14),40,fill=(0,0,0,110)); B.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
    d=ImageDraw.Draw(B); d.rounded_rectangle((ox,oy,ox+bw,oy+bh),40,fill=(255,255,255,250))
    d.polygon([(ox+bw/2-34,oy+2),(ox+bw/2+34,oy+2),(ox+bw/2,oy-40)],fill=(255,255,255,250))
    # label chip
    lw=int(tl("მითია თუ რეალობა?",fl))+44; d.rounded_rectangle((ox+pad,oy+pad-4,ox+pad+lw,oy+pad+40),20,fill=(RED[0],RED[1],RED[2],255))
    d.text((ox+pad+22,oy+pad+18),"მითია თუ რეალობა?",font=fl,fill=(255,255,255),anchor="lm")
    y=oy+pad+44+18
    for l in kl: d.text((ox+pad,y),l,font=fk,fill=INK); y+=lhk
    y+=16
    for l in el: d.text((ox+pad,y),l,font=fe,fill=MUTED); y+=lhe
    return B
def dots(i,n=None,alpha=1.0):
    n=n or len(Q); L=Image.new("RGBA",(W,90),(0,0,0,0)); d=ImageDraw.Draw(L)
    gap=14; seg=110; tot=n*seg+(n-1)*gap; x=(W-tot)/2
    for k in range(n):
        col=(255,255,255,int(235*alpha)) if k<=i else (255,255,255,int(80*alpha))
        d.rounded_rectangle((x,38,x+seg,46),4,fill=col); x+=seg+gap
    return L
def out(img): sys.stdout.buffer.write(img.tobytes())
def qoverlay(i,dur,first):
    B=bubble(i); D=dots(i); top=WTOP-70
    fh=KA(700,34); HDR=Image.new("RGBA",(int(tl("ბოტოქსი  ·  ნაწილი 2",fh))+60,70),(0,0,0,0)); hd=ImageDraw.Draw(HDR)
    hd.text((HDR.width/2+2,37),"ბოტოქსი  ·  ნაწილი 2",font=fh,fill=(0,0,0,120),anchor="mm"); hd.text((HDR.width/2,35),"ბოტოქსი  ·  ნაწილი 2",font=fh,fill=(255,255,255,240),anchor="mm")
    for f in range(int(round(dur*FPS))):
        t=f/FPS; c=Image.new("RGBA",(W,H),(0,0,0,0)); c.alpha_composite(D,(0,0))
        if first: c.alpha_composite(HDR,(int(W/2-HDR.width/2),70))
        p=1.0 if first and t<0.001 else (t-0.05)/0.35
        if first: p=max(p,0.85)   # bubble readable from the very first frame (scroll hook)
        tout=(dur-t)/0.22         # quick fade/rise as the answer starts
        if p>0:
            s=0.86+0.14*back(min(1,p)); a=min(1,p*2)*min(1,max(0,tout))
            L=B.resize((max(1,int(B.width*s)),max(1,int(B.height*s))),Image.LANCZOS)
            if a<1: L.putalpha(L.getchannel("A").point(lambda v:int(v*a)))
            dy=int(-30*(1-min(1,max(0,tout))))
            c.alpha_composite(L,(int(W/2-L.width/2),int(top+(B.height-L.height)/2+dy)))
        out(c)
def endcard(dur,bgpath):
    bg=Image.open(bgpath).convert("RGB").resize((W,H)); bg=ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(18))).enhance(0.42).convert("RGBA")
    fk=KA(900,86); l1=wrap("რომელი მითი გჯეროდათ აქამდე?",fk,900)
    for f in range(int(dur*FPS)):
        t=f/FPS; z=1+0.03*t/dur; w,h=int(W*z),int(H*z); c=bg.resize((w,h)).crop(((w-W)//2,(h-H)//2,(w-W)//2+W,(h-H)//2+H))
        d=ImageDraw.Draw(c); y=640
        for k,l in enumerate(l1):
            p=ease((t-0.1-0.12*k)/0.4)
            if p>0:
                o=Image.new("RGBA",(W,H),(0,0,0,0)); ImageDraw.Draw(o).text((W/2,y+40*(1-p)),l,font=fk,fill=(255,255,255,int(255*p)),anchor="mm"); c.alpha_composite(o)
            y+=118
        p=ease((t-0.5)/0.4)
        if p>0:
            o=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(o)
            dd.text((W/2,y+30+20*(1-p)),"დაწერეთ კომენტარში",font=KA(700,52),fill=(255,255,255,int(235*p)),anchor="mm")
            ay=y+100+8*math.sin(t*6); dd.polygon([(W/2-26,ay),(W/2+26,ay),(W/2,ay+30)],fill=(255,255,255,int(235*p)))
            dd.text((W/2,y+185),"COMMENT · FOLLOW FOR MORE",font=EN(700,34),fill=(255,255,255,int(200*p)),anchor="mm")
            c.alpha_composite(o)
        p=(t-0.9)/0.45
        if p>0:
            pressed=t>1.9; s=back(p)*(0.94 if 1.9<t<2.08 else 1); col=(255,255,255) if pressed else (0,149,246)
            bw,bh=int(420*s),int(116*s); by=y+330; o=Image.new("RGBA",(W,H),(0,0,0,0)); dd=ImageDraw.Draw(o)
            dd.rounded_rectangle((W/2-bw/2,by-bh/2,W/2+bw/2,by+bh/2),26,fill=col+(int(255*min(1,p)),))
            dd.text((W/2,by-3),"Following" if pressed else "Follow",font=EN(800,max(8,int(48*s))),fill=(30,30,30) if pressed else (255,255,255),anchor="mm")
            c.alpha_composite(o)
        sys.stdout.buffer.write(c.convert("RGB").tobytes())
k=sys.argv[2]
if k=="q": qoverlay(int(sys.argv[3]),float(sys.argv[4]),sys.argv[5]=="1")
elif k=="end": endcard(float(sys.argv[3]),sys.argv[4])
elif k=="dots": dots(int(sys.argv[3])).save(sys.argv[4])
elif k=="bubble": bubble(int(sys.argv[3])).save(sys.argv[4])
