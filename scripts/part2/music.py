# Original background track (synthesised from scratch -> no third-party copyright). Soft, warm, 92 BPM, A minor.
import sys, numpy as np, wave
SR=44100; BPM=92; beat=60/BPM; bar=4*beat; dur=float(sys.argv[2]); N=int(SR*dur)
rng=np.random.default_rng(7); L=np.zeros(N); R=np.zeros(N)
def midi(n): return 440*2**((n-69)/12)
def onepole(x,fc):
    a=np.exp(-2*np.pi*fc/SR); y=np.empty_like(x); s=0.0
    for i in range(len(x)): s=(1-a)*x[i]+a*s; y[i]=s
    return y
def lp(x,fc,n=2):
    # fast one-pole via scipy-free cumulative trick: use lfilter-like loop on decimated? keep simple but vectorised in blocks
    from numpy import exp
    a=exp(-2*np.pi*fc/SR); y=x.copy()
    for _ in range(n):
        out=np.empty_like(y); s=0.0
        # block-wise python loop is slow; use recursive filter via np.frompyfunc? fallback: ufunc accumulate trick
        out=_iir(y,a); y=out
    return y
def _iir(x,a):
    from scipy.signal import lfilter
    return lfilter([1-a],[1,-a],x)
def add(sig,start,gl=1.0,gr=1.0):
    i=int(start*SR); 
    if i>=N: return
    j=min(N,i+len(sig)); L[i:j]+=sig[:j-i]*gl; R[i:j]+=sig[:j-i]*gr
def env(n,a,r):
    e=np.ones(n); na=int(a*SR); nr=int(r*SR); e[:na]=np.linspace(0,1,na); e[-nr:]*=np.linspace(1,0,nr); return e
chords=[[57,60,64,69],[53,57,60,65],[48,55,60,64],[55,59,62,67]]  # Am F C G
roots=[45,41,48,43]
nbars=int(np.ceil(dur/bar))
for b in range(nbars):
    ch=chords[b%4]; t0=b*bar; n=int(bar*SR*1.15); t=np.arange(n)/SR
    # warm pad: detuned saws, filtered
    for k,m in enumerate(ch):
        f=midi(m)
        for det,pan in [(-0.12,0.3),(0.12,0.7)]:
            ff=f*2**(det/12); ph=rng.random()
            saw=2*((ff*t+ph)%1)-1
            sig=_iir(_iir(saw,np.exp(-2*np.pi*900/SR)),np.exp(-2*np.pi*1400/SR))*env(n,0.6,0.7)*0.05
            add(sig,t0,1-pan,pan)
    # bass (enters bar 2)
    if b>=0:
        f=midi(roots[b%4]); 
        for s8 in [0,1.5,2,3,3.5]:
            n2=int(beat*0.9*SR); tt=np.arange(n2)/SR
            sig=(np.sin(2*np.pi*f*tt)+0.25*np.sin(4*np.pi*f*tt))*np.exp(-tt*3.2)*env(n2,0.01,0.08)*0.16
            add(sig,t0+s8*beat)
    # soft e-piano style arpeggio (karplus-ish sine with decay + echo)
    arp=[ch[0]+12,ch[1]+12,ch[2]+12,ch[3]+12,ch[2]+12,ch[1]+12,ch[2]+12,ch[3]+12]
    for k,m in enumerate(arp):
        n3=int(1.2*SR); tt=np.arange(n3)/SR; f=midi(m)
        sig=(np.sin(2*np.pi*f*tt)+0.3*np.sin(4*np.pi*f*tt)*np.exp(-tt*6))*np.exp(-tt*3.5)*env(n3,0.004,0.1)*0.045
        st=t0+k*beat/2; pan=0.35+0.3*(k%2)
        add(sig,st,1-pan,pan); add(sig*0.35,st+beat*0.75,pan,1-pan)
    # drums from bar 2: soft kick, rim/clap, shaker
    if b>=1:
        for q in range(4):
            if q in (0,2):
                n4=int(0.35*SR); tt=np.arange(n4)/SR; fr=50+70*np.exp(-tt*30)
                k_=np.sin(2*np.pi*np.cumsum(fr)/SR)*np.exp(-tt*9)*0.32; add(k_,t0+q*beat)
            if q in (1,3):
                n5=int(0.18*SR); tt=np.arange(n5)/SR; nz=rng.standard_normal(n5)
                cl=(nz-_iir(nz,np.exp(-2*np.pi*1200/SR)))*np.exp(-tt*28)*0.05; add(cl,t0+q*beat,0.9,1.0)
        for s16 in range(8):
            n6=int(0.06*SR); tt=np.arange(n6)/SR; nz=rng.standard_normal(n6)
            hp=nz-_iir(nz,np.exp(-2*np.pi*6000/SR)); sw=0.03*beat if s16%2 else 0
            add(hp*np.exp(-tt*60)*(0.022 if s16%2 else 0.032),t0+s16*beat/2+sw,0.7,1.0)
# gentle bus: soft clip, fade in/out
fi=int(0.04*SR); fo=int(2.5*SR)
for ch_ in (L,R): ch_[:fi]*=np.linspace(0,1,fi); ch_[-fo:]*=np.linspace(1,0,fo)
st=np.stack([L,R],1); st=np.tanh(st*1.3)/1.3; st/=np.abs(st).max()/0.8
w=wave.open(sys.argv[1],"wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st*32767).astype(np.int16).tobytes()); w.close()
print("ok",dur)
