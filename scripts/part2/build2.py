import sys, json, subprocess, os
S=sys.argv[1]; sys.path.insert(0,S+"/scripts"); from content import Q
WK=S+"/work/"; V=S+"/v2/"; os.makedirs(V+"seg",exist_ok=True); CAP=json.load(open(WK+"captions.json"))
PY=["python3","-I"]; G2=" ".join(PY+[S+"/scripts/gfx2.py",S]); G1=" ".join(PY+[S+"/scripts/gfx.py",S])
ENC="-c:v libx264 -preset medium -crf 17 -pix_fmt yuv420p -r 30"
AUD="-c:a aac -b:a 192k -ar 48000 -ac 2"
def sh(c): subprocess.run(c,shell=True,check=True,executable="/bin/bash")
def lufs(path,ss,dur):
    r=subprocess.run(f"ffmpeg -ss {ss} -t {dur} -i {path} -af ebur128=framelog=quiet -f null -",shell=True,capture_output=True,text=True).stderr
    import re; return float(re.findall(r"I:\s+(-?[0-9.]+) LUFS",r)[-1])
def ts(t): return f"{int(t//3600)}:{int(t%3600//60):02d}:{t%60:05.2f}"
QD=3.0; segs=[]
for i,q in enumerate(Q):
    t0,t1=q["trim"]; D=t1-t0; base=f"{WK}base{q['clip']}.mp4"
    # --- question: real silent pre-roll for the first clip, otherwise a still of the answer's first frame
    qf=V+f"seg/{i}a_q.mp4"; ov=f"{G2} q {i} {QD} {1 if i==0 else 0} 2>/dev/null"
    if i==0 and t0>=QD: src=f"-ss {t0-QD:.3f} -t {QD} -i {base}"
    else:
        sh(f"ffmpeg -v error -y -ss {t0:.3f} -i {base} -frames:v 1 {V}seg/{i}_still.png"); src=f"-loop 1 -t {QD} -i {V}seg/{i}_still.png"
    sh(f"{ov} | ffmpeg -v error -y {src} -f rawvideo -pix_fmt rgba -s 1080x1920 -r 30 -i - -f lavfi -t {QD} -i anullsrc=r=48000:cl=stereo "
       f"-filter_complex \"[0:v]fps=30,format=yuv420p[b];[b][1:v]overlay=0:0:shortest=1,format=yuv420p[v]\" -map [v] -map 2:a -t {QD} {ENC} {AUD} {qf}")
    segs.append((qf,QD))
    # --- answer
    caps=CAP[i]; tin=max(0.05,caps[0]["start"]-t0)
    st=V+f"seg/{i}b_stamp.mov"
    sh(f"{G1} stamp {q['verdict']} {D:.2f} {tin:.2f} 2>/dev/null | ffmpeg -v error -y -f rawvideo -pix_fmt rgba -s 1080x560 -r 30 -i - -c:v qtrle {st}")
    dp=V+f"seg/{i}_dots.png"; sh(f"{G2} dots {i} {dp}")
    ass=V+f"seg/{i}b.ass"
    with open(ass,"w") as f:
        f.write("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n")
        f.write("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n")
        f.write("Style: Cap,Noto Sans Georgian ExtraBold,64,&H00FFFFFF,&H00FFFFFF,&H50101012,&H00000000,0,0,0,0,100,100,0,0,3,14,0,8,100,100,1150,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
        for k,c in enumerate(caps):
            a=max(0,c["start"]-t0-0.05); b=(caps[k+1]["start"]-t0-0.05) if k+1<len(caps) else min(D,c["end"]-t0+0.5); b=max(b,a+0.6)
            txt=c["ka"]+r"\N{\fnMontserrat SemiBold\fs44\c&H00BFE9FF&}"+c["en"]
            f.write(f"Dialogue: 0,{ts(a)},{ts(b)},Cap,,0,0,0,,{{\\fad(80,50)}}{txt}\n")
    af=V+f"seg/{i}b_ans.mp4"
    vf=(f"[0:v]scale=w='2*trunc(540*(1+0.035*t/{D:.2f}))':h=-2:eval=frame:flags=bicubic,crop=1080:1920,ass={ass}:fontsdir={S}/fonts[v1];"
        f"[v1][1:v]overlay=0:110:eof_action=pass[v2];[v2][2:v]overlay=0:0,format=yuv420p[vo]")
    sh(f"ffmpeg -v error -y -ss {t0} -t {D:.2f} -i {base} -i {st} -loop 1 -t {D:.2f} -i {dp} -filter_complex \"{vf}\" -map [vo] -map 0:a {ENC} "
       f"-af 'volume={-16.0-lufs(base,t0,D):.2f}dB,alimiter=limit=0.9:level=disabled,afade=t=in:d=0.06,afade=t=out:st={D-0.2:.2f}:d=0.2' {AUD} -t {D:.2f} {af}")
    segs.append((af,D))
# --- end card
last=Q[-1]; lb=f"{WK}base{last['clip']}.mp4"; sh(f"ffmpeg -v error -y -ss {last['trim'][1]-0.2:.2f} -i {lb} -frames:v 1 {V}seg/end_bg.png")
ef=V+"seg/99_end.mp4"
sh(f"{G2} end 3.2 {V}seg/end_bg.png 2>/dev/null | ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 30 -i - -f lavfi -t 3.2 -i anullsrc=r=48000:cl=stereo -map 0 -map 1 -t 3.2 {ENC} {AUD} {ef}")
segs.append((ef,3.2))
with open(V+"list.txt","w") as f: f.write("".join(f"file '{p}'\n" for p,_ in segs))
sh(f"ffmpeg -v error -y -f concat -safe 0 -i {V}list.txt -c copy {V}voice_cut.mp4")
total=sum(d for _,d in segs); json.dump(dict(segs=segs,total=total),open(V+"timeline.json","w"),indent=1)
# --- music: original track; full level on question/end cards, -10.5 dB under speech (0.3 s ramps)
sh(f"python3 -I {S}/scripts/music.py {V}music.wav {total+0.5:.2f}")
t=0; duck=[]
for p_,d_ in segs:
    if p_.endswith("_ans.mp4"): duck.append(f"clip((t-{t:.3f})/0.3,0,1)*clip(({t+d_:.3f}-t)/0.3,0,1)")
    t+=d_
gexpr="1-0.70*("+"+".join(duck)+")"
open(V+"gain_expr.txt","w").write(gexpr)
sh(f"ffmpeg -v error -y -i {V}voice_cut.mp4 -i {V}music.wav -filter_complex "
   f"\"[1:a]aresample=48000,volume=-4.5dB,volume='{gexpr}':eval=frame,atrim=0:{total:.3f}[m];"
   f"[0:a][m]amix=inputs=2:normalize=0,alimiter=limit=0.89:level=disabled[a]\" -map 0:v -map [a] -c:v copy -c:a aac -b:a 192k -movflags +faststart {V}final_music.mp4")
sh(f"ffmpeg -v error -y -i {V}voice_cut.mp4 -c copy -movflags +faststart {V}final_nomusic.mp4")
print("total",total)
