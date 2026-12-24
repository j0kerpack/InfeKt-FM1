# Drum sound proposals (listening sketches, not firmware code)

Own synthesis sketches made on 2026-12-18 for the owner to listen to: six claps, six snares and the simple kick used
as their context. Nothing here is in the firmware; no third-party samples or data.

    python3 clap_snare.py          # clap-1..4, snare-1..4 (WAV files into the current directory)
    python3 clap_snare_techno.py   # clap-5..6, snare-5..6

Each WAV plays the sound three times alone, then two bars with the kick at 138 BPM (numpy, scipy; a fixed random
seed, so the files are reproducible). The recipes are in the scripts: noise bursts through a band pass with a tail
(claps), a sine body with a pitch drop plus band-passed noise and a click (snares), a soft saturation last.

The kick (`kick()` in `clap_snare.py`): a sine falling from 220 Hz to 48 Hz with a 28 ms time constant, decay
0.16 s, a 2 ms noise click above 2 kHz at 0.3, tanh saturation with drive 2.5. The owner likes it: a candidate for an
alternative kick model later (see `cleaner/docs/later-ideas.md`).

`kick_rate.py` writes the sketch kick twice: at the full rate (A) and in the device's drum structure (B: the body
at a quarter of the rate, the click and the saturation at half the rate, the linear upsampler). In the first 12 ms,
relative to 20-200 Hz, B has 9.8 dB less at 10-16 kHz and 20.5 dB less at 16-22 kHz; below 10 kHz the two agree within
2 dB (the noise differs by its rate). Listening files only; nothing listened to by the author.

`kick_tail.py`: the first sketches (and `kick_rate.py`) cut the kick hard after 0.35 s, where it is still at -11 dB
after the saturation; the owner heard the click. It writes the kick as it was, with the last 60 ms faded, and not cut
(ringing out). The earlier files stay as they are (the owner asked to keep that version).
The owner chose the faded end (2: `kick-2-faded-60ms`) on 2026-12-19: the kick for all later sketches.
