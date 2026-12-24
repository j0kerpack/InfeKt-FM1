# SPDX-License-Identifier: GPL-3.0-only
"""nc_sweep.py ENGINE TAG [SEC [COLOUR ...]]: the noise alone at noise volume 127, every colour 0-127 (default), key 60
held SEC (60) seconds; the power spectra (Welch, 16384) into OUT/psd_TAG.npz, the two halves' as well (the scatter)."""
from common import *

if __name__ == '__main__':
    eng, tag = sys.argv[1:3]
    sec = float(sys.argv[3]) if len(sys.argv) > 3 else 60.0
    cols = [int(c) for c in sys.argv[4:]] or list(range(128))

    def one(c):
        x = held(eng, patch(col=c), sec * (3 if c == 64 else 1))[:, 0]
        h = len(x) // 2
        return psd(x)[1], psd(x[:h])[1], psd(x[h:])[1], np.mean(x ** 2)
    r = pmap(one, cols)
    np.savez(os.path.join(OUT, 'psd_%s.npz' % tag), cols=cols, P=np.array([a[0] for a in r], np.float32),
             H1=np.array([a[1] for a in r], np.float32), H2=np.array([a[2] for a in r], np.float32), ms=[a[3] for a in r])
