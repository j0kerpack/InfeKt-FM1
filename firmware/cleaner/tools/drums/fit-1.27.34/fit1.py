import numpy as np, sys
from step1 import *
from scipy.optimize import minimize
def fit(name, P, keys):
    T = sketch_set(name); a = stats(T); a12 = stats(T, int(.012 * FS))
    seeds = list(range(5000, 5000 + NS))
    W = [np.random.default_rng(s) for s in seeds]
    def cost(x):
        Q = dict(P)
        for kname, v in zip(keys, x):
            if kname == 'bursts': Q['bursts'] = [(t, l * np.exp(v)) for t, l in P['bursts']]
            else: Q[kname] = P[kname] * np.exp(v)
        D = np.array([dev(Q, np.random.default_rng(s)) for s in seeds]); b = stats(D)
        sm, sw, ee, _ = dist(b, a); s12 = dist(stats(D, int(.012 * FS)), a12)[0]
        return sm + 0.15 * sw + ee + 0.5 * s12, Q
    n_ = len(keys); r = minimize(lambda x: cost(x)[0], np.zeros(n_), method='Nelder-Mead', options=dict(xatol=0.01, fatol=0.005, maxiter=150, initial_simplex=np.vstack([np.zeros(n_), 0.25 * np.eye(n_)])))
    Q = cost(r.x)[1]
    print(name, 'fit', dict(zip(keys, np.round(np.exp(r.x), 3))))
    return Q
if __name__ == '__main__':
    out = {}
    P = snare('sd-brt', 360, 210, .055, .110, 3000, 12000, 1.3, 0.7, 2.4, True); report('sd-brt', P, 'full raw')
    out['brt'] = Q = fit('sd-brt', P, ['B0', 'k']); report('sd-brt', Q, 'full fitted')
    P = snare('sd-hrd', 280, 170, .045, .085, 700, 6000, 1.5, 0.6, 4.5, True); report('sd-hrd', P, 'full raw')
    out['hrd'] = Q = fit('sd-hrd', P, ['B0', 'k']); report('sd-hrd', Q, 'full fitted')
    report('sd-hrd', dict(Q, full=False), 'half with full fit')
    P = clap('cp-cl1', 1400, 1.6, [0, .010, .021, .031], .004, .090, .55, 600, 1.5, True, hpm='hp1'); report('cp-cl1', P, 'full raw')
    out['cl1'] = Q = fit('cp-cl1', P, ['B0', 'bursts', 'k']); report('cp-cl1', Q, 'full fitted')
    P = clap('cp-cl3', 2300, 1.5, [0, .008, .017], .003, .060, .45, 1100, 2.2, True, hpm='hp1'); report('cp-cl3', P, 'full raw')
    out['cl3'] = Q = fit('cp-cl3', P, ['B0', 'bursts', 'k']); report('cp-cl3', Q, 'full fitted')
    P = kick(False); report('bd-kik', P, 'half raw')
    out['kik'] = Q = fit('bd-kik', P, ['C0', 'k']); report('bd-kik', Q, 'half fitted')
    report('bd-kik', dict(Q, full=True), 'full with half fit')
    np.save('fit1.npy', out, allow_pickle=True)   # (the fitted figures; DX_MOD in app.c)
    for k, v in out.items(): print(k, v)
