import numpy as np, wave
from scipy.signal import butter, sosfilt
FS=44100
rng=np.random.default_rng(7)
def t(n): return np.arange(n)/FS
def env(n,dec,att=0.0005): 
    x=t(n); return (1-np.exp(-x/att))*np.exp(-x/dec)
def bp(x,lo,hi,o=2): return sosfilt(butter(o,[lo,hi],'bandpass',fs=FS,output='sos'),x)
def hp(x,f,o=2): return sosfilt(butter(o,f,'highpass',fs=FS,output='sos'),x)
def lp(x,f,o=2): return sosfilt(butter(o,f,'lowpass',fs=FS,output='sos'),x)
def sat(x,d): return np.tanh(x*d)/np.tanh(d)
def norm(x,pk=0.89): return x/np.abs(x).max()*pk
def noise(n): return rng.standard_normal(n)
def tone(n,f0,f1,tdrop,dec):
    x=t(n); f=f1+(f0-f1)*np.exp(-x/tdrop); ph=2*np.pi*np.cumsum(f)/FS
    return np.sin(ph)*env(n,dec)
def clap(n,centre,width,gaps,burst,tail,taillvl,hpf=600):
    y=np.zeros(n)
    for g in gaps:
        i=int(g*FS); m=n-i; y[i:]+=noise(m)*np.exp(-t(m)/burst)*(1.0 if g==gaps[-1] else 0.8)
    i=int(gaps[-1]*FS); m=n-i; y[i:]+=noise(m)*np.exp(-t(m)/tail)*taillvl
    return hp(bp(y,centre/width,centre*width),hpf)
N=int(0.6*FS)
S={}
# claps
S['clap-1-klassisch']=norm(sat(clap(N,1400,1.6,[0,.010,.021,.031],.004,.090,.55),1.5))
S['clap-2-trance-gross']=norm(sat(clap(N,1150,1.9,[0,.011,.023,.036],.005,.180,.75,450)+0.25*hp(noise(N)*np.exp(-t(N)/.22),5000),1.8))
S['clap-3-knackig-hell']=norm(sat(clap(N,2300,1.5,[0,.008,.017],.003,.060,.45,1100),2.2))
b=tone(N,260,185,.012,.085)
S['clap-4-mit-koerper']=norm(sat(clap(N,1500,1.7,[0,.010,.022],.004,.120,.6)+0.55*b/np.abs(b).max()*np.abs(clap(N,1500,1.7,[0],.004,.1,.5)).max(),2.0))
# snares
def snare(f0,f1,bdec,ndec,nlo,nhi,nl,click=0.5,drive=2.0,f2=None):
    y=tone(N,f0,f1,.010,bdec)
    if f2: y+=0.5*tone(N,f2*1.25,f2,.008,bdec*0.7)
    nz=bp(noise(N),nlo,nhi)*env(N,ndec); nz/=np.abs(nz).max()
    ck=hp(noise(N)*np.exp(-t(N)/.0015),3000); ck/=np.abs(ck).max()
    return norm(sat(y/np.abs(y).max()+nl*nz+click*ck,drive))
S['snare-1-punch']=snare(330,185,.090,.130,1500,9000,0.9)
S['snare-2-trance-hell']=snare(360,210,.055,.110,3000,12000,1.3,0.7,2.4)
S['snare-3-fett']=snare(300,165,.120,.160,900,8000,0.85,0.4,3.0,f2=330)
g=snare(330,190,.100,.400,1200,10000,1.1,0.5,2.2); gate=np.where(t(N)<.17,1.0,np.exp(-(t(N)-.17)/.006)); S['snare-4-gated']=norm(g*gate)
# context: kick + pattern at 138 BPM
def kick():
    n=int(.35*FS); return norm(sat(tone(n,220,48,.028,.16)+0.3*hp(noise(n)*np.exp(-t(n)/.002),2000),2.5),0.95)
K=kick(); beat=60/138
def demo(x):
    solo=np.concatenate([np.pad(x,(0,int(.55*FS)-len(x)+int(.05*FS))) for _ in range(3)])
    L=int(beat*8*FS)+FS; bar=np.zeros(L)
    for k in range(8):
        i=int(k*beat*FS); bar[i:i+len(K)]+=K*0.9
        if k%2==1: bar[i:i+len(x)]+=x*0.8
    return np.concatenate([solo,np.zeros(int(.3*FS)),np.clip(bar,-1,1)])
for k,x in S.items():
    y=(demo(x)*32767).astype('<i2'); w=wave.open(k+'.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS); w.writeframes(y.tobytes()); w.close()
    print(k,'peak %.2f rms %.1f dB dur %.2fs'%(np.abs(x).max(),20*np.log10(np.sqrt((x[:int(.2*FS)]**2).mean())),len(y)/FS))
