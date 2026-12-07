"""Original soft winter music bed: slow minor pad + sparse music-box notes + simple reverb."""
import numpy as np, soundfile as sf

SR = 44100
DUR = 64.0
t = np.arange(int(SR * DUR)) / SR


def note(f):
    return 440.0 * 2 ** ((f - 69) / 12)


# Am - F - C - G, 4 s per chord, looped
chords = [[57, 60, 64], [53, 57, 60], [48, 55, 60], [55, 59, 62]]
pad = np.zeros_like(t)
seg = 4.0
for i in range(int(DUR / seg)):
    ch = chords[i % 4]
    s, e = int(i * seg * SR), int((i + 1) * seg * SR)
    tt = t[s:e] - i * seg
    env = np.minimum(1, tt / 1.2) * np.minimum(1, (seg - tt) / 1.2 + 0.25)
    env = np.clip(env, 0, 1)
    for m in ch:
        f = note(m)
        pad[s:e] += env * (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * 2 * f * tt + 0.3)
                           + 0.15 * np.sin(2 * np.pi * f * 1.003 * tt)) / 3

# music box: pentatonic-ish notes from the chord, sparse
rng = np.random.default_rng(7)
box = np.zeros_like(t)
for i in range(int(DUR / seg)):
    ch = chords[i % 4]
    for k in range(3):
        st = i * seg + k * 1.33 + rng.uniform(0, 0.2)
        m = ch[rng.integers(0, 3)] + 24
        f = note(m)
        n = int(2.5 * SR)
        s = int(st * SR)
        if s + n > len(t):
            continue
        tt = np.arange(n) / SR
        env = np.exp(-tt * 2.2) * np.minimum(1, tt / 0.005)
        box[s:s + n] += env * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 3 * f * tt)) * 0.5

mix = 0.55 * pad + 0.35 * box
# simple reverb: a few feedback delays
out = mix.copy()
for d, g in [(0.071, 0.35), (0.113, 0.3), (0.173, 0.25), (0.251, 0.2)]:
    n = int(d * SR)
    buf = np.zeros_like(out)
    for rep in range(1, 6):
        if n * rep < len(out):
            buf[n * rep:] += out[:-n * rep] * (g ** rep)
    out = out + buf
# low-pass-ish smoothing
k = np.ones(6) / 6
out = np.convolve(out, k, mode="same")
out /= np.max(np.abs(out)) + 1e-9
out *= 0.8
# make loop seamless: crossfade last 2 s into first 2 s
x = int(2 * SR)
fade = np.linspace(0, 1, x)
out[:x] = out[:x] * fade + out[-x:] * (1 - fade)
out = out[:-x]
stereo = np.stack([out, np.roll(out, 300)], axis=1)
sf.write("/home/claude/kira/winter_bed.wav", stereo, SR)
print("ok", len(out) / SR)
