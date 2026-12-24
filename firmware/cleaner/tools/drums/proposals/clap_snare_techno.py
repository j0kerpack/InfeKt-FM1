import numpy as np, wave
exec(open(__import__('os').path.join(__import__('os').path.dirname(__file__),'clap_snare.py')).read().split("for k,x in S.items()")[0])
S2={}
# techno clap: dry, short, driven hard, few bursts close together, mid-forward
S2['clap-5-techno-trocken']=norm(sat(clap(N,1000,1.4,[0,.007,.015],.0035,.045,.35,500),4.0))
# techno clap: FM-noise (noise ring-modulated by a 1.7 kHz tone) for a hollow, metallic colour
x=t(N); c=clap(N,1700,2.2,[0,.009,.019,.030],.004,.110,.6,700)*(0.6+0.4*np.sin(2*np.pi*1700*x))
S2['clap-6-techno-metallisch']=norm(sat(c,2.5))
# techno snare: short body, noise dominated, hard clipped, band 700 Hz - 6 kHz
S2['snare-5-techno-hart']=snare(280,170,.045,.085,700,6000,1.5,0.6,4.5)
# techno snare / rim: two inharmonic tones (FM pair) and a very short noise tick
n=N; fm=np.sin(2*np.pi*470*x+2.2*np.sin(2*np.pi*1130*x)*np.exp(-x/.02))*np.exp(-x/.035)
tick=hp(noise(n)*np.exp(-x/.004),2500); S2['snare-6-techno-rim-fm']=norm(sat(fm+0.6*tick/np.abs(tick).max(),2.5))
# techno kick for the context: longer, driven
for k,xx in S2.items():
    y=(demo(xx)*32767).astype('<i2'); w=wave.open(k+'.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS); w.writeframes(y.tobytes()); w.close(); print(k)
