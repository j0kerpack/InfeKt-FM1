import numpy as np
s=np.linspace(0,1.2,2000)
def cub(x): x=np.clip(x,-1.5,1.5); return x-x**3/6.75
for d in (1.5,2.2,2.4,2.5,4.5):
    t=np.tanh(d*s)/np.tanh(d)
    best=min(((np.mean((cub(k*s)-t)**2*(1+0*s)),k) for k in np.linspace(.5,6,1101)))
    # harmonic levels of a unit sine at amplitude .5 and 1
    ph=np.linspace(0,2*np.pi,4096,endpoint=False)
    def h(f,a): X=np.abs(np.fft.rfft(f(a*np.sin(ph))))/2048; return 20*np.log10(X[3]/X[1]+1e-12),20*np.log10(X[5]/X[1]+1e-12)
    k=best[1]
    print(d,'k=%.3f'%k, 'tanh H3/H5 at .5: %.1f %.1f at 1: %.1f %.1f'%(*h(lambda x:np.tanh(d*x),.5),*h(lambda x:np.tanh(d*x),1)),
          ' cubic: %.1f %.1f / %.1f %.1f'%(*h(lambda x:cub(k*x),.5),*h(lambda x:cub(k*x),1)))
