# 1.27.34: the added drum models, fitted on the host (own designs after the owner's sketches)

The kit's models SD BRT / HRD, CP CLS / SNP and BD SKT (`app.c` `DX_MOD`, `dr_xr`) were fitted here against the
listening sketches in `../proposals` (`clap_snare.py`, `clap_snare_techno.py`, `kick_tail.py`: re-seedable copies in
`dev.py`). Nothing of a third party; no WAV is committed.

    python3 step1.py            # the device structure (half / full rate) against the sketches: third-octave bands,
                                # envelope, pitch, length (12 noise seeds each)
    python3 fit1.py             # the noise level and the drive per model (Nelder-Mead on those measures) -> fit1.npy
    python3 fitk.py             # the soft clip's drive matching tanh(d x) / tanh(d), its harmonics
    HOSTSIM=.../cleaner-mble_host python3 fwcmp.py    # the firmware (host simulator, drwav) against the sketches,
                                # 48 hits; the levels (RMS of the first 100 ms) beside SD 808, CP STD, BD 909
    HOSTSIM=... python3 fwtest.py    # knobs, accents, the eight lengths, retrigger, bus drive, COMP, SEND
    HOSTSIM=... python3 mklisten.py  # the listening files (out/, 16-bit mono)

Measures (as `build/clap-fit` used them): seed-averaged third-octave band levels 200 Hz - 16 kHz of the whole hit and
of its first 12 ms, each set normalised to the RMS of its first 150 ms; the envelope as RMS in 2 ms windows to 60 ms
and 10 ms windows to 500 ms (where the sketch is above -40 dB of its peak); windows at fixed times from the hit.
Results and the choices: `cleaner/docs/v1.27.34.md`.
