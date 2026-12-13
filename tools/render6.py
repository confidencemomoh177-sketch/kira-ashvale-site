"""Kira Ashvale week video renderer: cover background + snow + synced excerpt lines + Kokoro voice + soft music.

Usage: python3 render.py w5.json [post_id ...]
Outputs: out/<id>.mp4 and out/pin-<id>.jpg
"""
import sys, json, os, subprocess
import numpy as np, cv2, soundfile as sf
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
SITE = "/home/claude/kira-ashvale-site"
OUT = "/home/claude/kira/out"
TTS = "/home/claude/tts"
MUSIC = "/home/claude/kira/winter_bed.wav"
LORA = "/usr/share/fonts/truetype/google-fonts/Lora-Variable.ttf"
GOLD = (232, 196, 120)
WHITE = (245, 242, 236)
GAP, LEAD, TAIL = 0.45, 0.35, 3.2
SR = 24000
os.makedirs(OUT, exist_ok=True)

BOOKS = {
    "unwanted": dict(cover=f"{SITE}/cover-unwanted.jpg", name="UNWANTED",
                     cta="Book 1 of 5 · All 5 out now", sub="Ebook & audiobook · Google Play · link in bio"),
    "unclaimed": dict(cover=f"{SITE}/cover-unclaimed.jpg", name="UNCLAIMED",
                     cta="Book 2 of 5 · All 5 out now", sub="Ebook & audiobook · Google Play · link in bio"),
    "unburned": dict(cover=f"{SITE}/cover-unburned.jpg", name="UNBURNED",
                     cta="Book 3 of 5 · All 5 out now", sub="Ebook & audiobook · Google Play · link in bio"),
    "unspoken": dict(cover=f"{SITE}/cover-unspoken.jpg", name="UNSPOKEN",
                     cta="Book 4 of 5 · All 5 out now", sub="Ebook & audiobook · Google Play · link in bio"),
    "unforgiven": dict(cover=f"{SITE}/cover-unforgiven.jpg", name="UNFORGIVEN",
                     cta="Book 5 of 5 · The finale · Out now", sub="Ebook & audiobook · Google Play · link in bio"),
    "unlit": dict(cover=f"{SITE}/cover-unlit.jpg", name="UNLIT",
                  cta="Free Christmas novella · link in bio", sub="A Midwinter Packs novella"),
    "series": dict(cover=f"{OUT}/series_bg.jpg", name="THE MIDWINTER PACKS",
                   cta="The complete series · All 5 out now", sub="Ebook & audiobook · Google Play · link in bio"),
}
ORDER = ["unwanted", "unclaimed", "unburned", "unspoken", "unforgiven"]


def series_bg():
    p = BOOKS["series"]["cover"]
    if os.path.exists(p):
        return
    tiles = [Image.open(BOOKS[b]["cover"]).convert("RGB").resize((400, 640)) for b in ORDER]
    im = Image.new("RGB", (1200, 1920))
    for i, t in enumerate(tiles + tiles[:4]):
        im.paste(t, ((i % 3) * 400, (i // 3) * 640))
    im.save(p, quality=90)


def fan(cw=290):
    """five covers fanned, returns RGBA image"""
    covs = [Image.open(BOOKS[b]["cover"]).convert("RGBA").resize((cw, int(cw * 1.6)), Image.LANCZOS) for b in ORDER]
    Wc, Hc = W, int(cw * 1.6) + 260
    im = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0))
    pos = [(-2, -14), (-1, -7), (2, 14), (1, 7), (0, 0)]  # draw outer first, centre last
    order = [0, 4, 1, 3, 2]
    for idx in order:
        k = idx - 2
        c = covs[idx].rotate(-k * 7, resample=Image.BICUBIC, expand=True)
        sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
        sh.putalpha(c.getchannel("A").point(lambda a: int(a * 0.7)).filter(ImageFilter.GaussianBlur(14)))
        x = Wc // 2 + k * 165 - c.width // 2
        y = 60 + abs(k) * 40
        im.alpha_composite(sh, (x, y + 12))
        im.alpha_composite(c, (x, y))
    return im


def font(size, weight=400):
    f = ImageFont.truetype(LORA, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def text_layer(text, size, color, weight, cy, maxw=900, shadow=True):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(size, weight)
    lines = wrap(d, text, f, maxw)
    lh = int(size * 1.38)
    y = cy - len(lines) * lh // 2
    for ln in lines:
        x = (W - d.textlength(ln, font=f)) / 2
        d.text((x, y), ln, font=f, fill=color + (255,))
        y += lh
    if shadow:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(10)).point(lambda a: int(a * 0.85)))
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        base.alpha_composite(sh)
        base.alpha_composite(im)
        im = base
    return np.array(im).astype(np.float32) / 255


def over(frame, layer, a=1.0):
    al = layer[..., 3:4] * a
    frame[:] = frame * (1 - al) + layer[..., :3] * 255 * al


def background(cover):
    im = Image.open(cover).convert("RGB")
    s = max(W / im.width, H / im.height) * 1.12
    im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    series = cover.endswith("series_bg.jpg")
    im = im.filter(ImageFilter.GaussianBlur(14 if series else 1.6))
    a = np.array(im).astype(np.float32) * (0.36 if series else 0.42)
    # vignette
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    cx, cy = a.shape[1] / 2, a.shape[0] / 2
    r = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2)
    a *= np.clip(1.15 - 0.45 * r, 0.45, 1)[..., None]
    return a


def bg_frame(bg, p):
    """slow push-in, p in 0..1"""
    z = 1.0 + 0.07 * p
    h, w = bg.shape[:2]
    M = np.float32([[z, 0, (W - w * z) / 2], [0, z, (H - h * z) / 2]])
    return cv2.warpAffine(bg, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


class Snow:
    def __init__(self, n=150, seed=1):
        r = np.random.default_rng(seed)
        self.x = r.uniform(0, W, n); self.y = r.uniform(0, H, n)
        self.v = r.uniform(40, 140, n); self.s = r.uniform(1.5, 4.5, n)
        self.ph = r.uniform(0, 6.28, n); self.a = r.uniform(0.45, 0.95, n)

    def draw(self, frame, t):
        y = (self.y + self.v * t) % H
        x = (self.x + 22 * np.sin(t * 0.8 + self.ph)) % W
        lay = np.zeros((H, W), np.float32)
        for xi, yi, si, ai in zip(x, y, self.s, self.a):
            cv2.circle(lay, (int(xi), int(yi)), int(si), float(ai), -1, lineType=cv2.LINE_AA)
        lay = cv2.GaussianBlur(lay, (0, 0), 0.8)[..., None]
        frame[:] = frame * (1 - lay) + 255 * lay


def end_card(book):
    b = BOOKS[book]
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if book == "series":
        f_ = fan()
        im.alpha_composite(f_, (0, 260))
        top_text = 260 + f_.height + 20
        d = ImageDraw.Draw(im)
        y = top_text
        for txt, size, col, wt in [(b["name"], 64, WHITE, 700), (b["cta"], 42, GOLD, 500), (b["sub"], 34, WHITE, 400)]:
            f = font(size, wt)
            d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=col + (255,))
            y += int(size * 1.6)
        f = font(34, 600)
        t = "K I R A   A S H V A L E"
        d.text(((W - d.textlength(t, font=f)) / 2, H - 230), t, font=f, fill=GOLD + (255,))
        return np.array(im).astype(np.float32) / 255
    cov = Image.open(b["cover"]).convert("RGB")
    cw = 560
    cov = cov.resize((cw, int(cov.height * cw / cov.width)), Image.LANCZOS)
    sh = Image.new("RGBA", (cw + 80, cov.height + 80), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle((40, 40, cw + 40, cov.height + 40), fill=(0, 0, 0, 200))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    top = 300
    im.alpha_composite(sh, ((W - cw) // 2 - 40, top - 40 + 14))
    im.paste(cov, ((W - cw) // 2, top))
    d = ImageDraw.Draw(im)
    y = top + cov.height + 70
    for txt, size, col, wt in [(b["name"], 66, WHITE, 700), (b["cta"], 42, GOLD, 500), (b["sub"], 36, WHITE, 400)]:
        f = font(size, wt)
        d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=col + (255,))
        y += int(size * 1.6)
    f = font(34, 600)
    t = "K I R A   A S H V A L E"
    d.text(((W - d.textlength(t, font=f)) / 2, H - 230), t, font=f, fill=GOLD + (255,))
    return np.array(im).astype(np.float32) / 255


def voice(lines, v):
    from kokoro_onnx import Kokoro
    k = Kokoro(f"{TTS}/kokoro-v1.0.onnx", f"{TTS}/voices-v1.0.bin")
    out = []
    for ln in lines:
        spoken = ln.replace("DON'T", "don't")
        s, sr = k.create(spoken, voice=v, speed=0.95, lang="en-us")
        assert sr == SR
        out.append(np.asarray(s, np.float32))
    return out


def render(post):
    pid, book = post["id"], post["book"]
    clips = voice(post["lines"], post["voice"])
    starts, t = [], LEAD
    for c in clips:
        starts.append(t)
        t += len(c) / SR + GAP
    vo_end = t - GAP
    total = vo_end + TAIL
    vo = np.zeros(int(total * SR) + SR, np.float32)
    for st, c in zip(starts, clips):
        i = int(st * SR)
        vo[i:i + len(c)] += c
    vo_path = f"{OUT}/{pid}_vo.wav"
    sf.write(vo_path, vo[:int(total * SR)], SR)

    bg = background(BOOKS[book]["cover"])
    snow = Snow(seed=hash(pid) % 1000)
    label = text_layer(post["label"], 34, GOLD, 600, 380, shadow=True)
    layers = []
    for i, ln in enumerate(post["lines"]):
        hook = i == 0
        size = 70 if hook else 62
        layers.append(text_layer(ln, size, GOLD if hook else WHITE, 650 if hook else 450, 880, maxw=920))
    card = end_card(book)
    thumbs = {}
    lb = post.get("line_books")
    if lb:
        for i, bk in enumerate(lb):
            if bk:
                im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                c = Image.open(BOOKS[bk]["cover"]).convert("RGBA")
                cw = 440
                c = c.resize((cw, int(c.height * cw / c.width)), Image.LANCZOS)
                sh = Image.new("RGBA", (cw + 80, c.height + 80), (0, 0, 0, 0))
                ImageDraw.Draw(sh).rectangle((40, 40, cw + 40, c.height + 40), fill=(0, 0, 0, 210))
                sh = sh.filter(ImageFilter.GaussianBlur(18))
                im.alpha_composite(sh, ((W - cw) // 2 - 40, 470 - 40 + 12))
                im.alpha_composite(c, ((W - cw) // 2, 470))
                thumbs[i] = np.array(im).astype(np.float32) / 255
        layers = [text_layer(ln, 70 if i == 0 else 56, GOLD if i == 0 else WHITE, 650 if i == 0 else 500,
                             880 if i not in thumbs else 1400, maxw=920) for i, ln in enumerate(post["lines"])]

    nfr = int(total * FPS)
    tmp = f"{OUT}/{pid}_v.mp4"
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "21", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    ends = starts[1:] + [vo_end + 0.4]
    for fi in range(nfr):
        tt = fi / FPS
        fr = bg_frame(bg, tt / total)
        if tt < vo_end + 0.4:
            over(fr, label, min(1, 0.4 + tt / 0.4))
            for i, (s, e) in enumerate(zip(starts, ends)):
                if s - 0.15 <= tt < e:
                    a = min(1, (tt - s + 0.15) / 0.35) * min(1, (e - tt) / 0.25)
                    if i in thumbs:
                        over(fr, thumbs[i], max(0, a))
                    over(fr, layers[i], max(0, a))
        else:
            k = min(1, (tt - vo_end - 0.4) / 0.6)
            fr *= (1 - 0.55 * k)
            over(fr, card, k)
        snow.draw(fr, tt)
        proc.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
        if fi == int((vo_end + TAIL - 1.0) * FPS):
            Image.fromarray(np.clip(fr, 0, 255).astype(np.uint8)).save(f"{OUT}/pin-{pid}_end.jpg", quality=88)
        if fi == int((starts[0] + 1.2) * FPS):
            Image.fromarray(np.clip(fr, 0, 255).astype(np.uint8)).save(f"{OUT}/pin-{pid}.jpg", quality=88)
    proc.stdin.close()
    proc.wait()

    final = f"{OUT}/{pid}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", vo_path, "-stream_loop", "-1", "-i", MUSIC,
                    "-filter_complex",
                    f"[1:a]aresample=44100,volume=1.7,asplit=2[v][sc];"
                    f"[2:a]aresample=44100,atrim=0:{total:.2f},volume=0.16,"
                    f"afade=t=in:d=1.0,afade=t=out:st={total - 1.5:.2f}:d=1.5[m];"
                    f"[m][sc]sidechaincompress=threshold=0.03:ratio=3:attack=30:release=500[md];"
                    f"[v][md]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95,aformat=channel_layouts=stereo[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                    "-t", f"{total:.2f}", "-movflags", "+faststart", final], check=True)
    os.remove(tmp)
    print(pid, f"{total:.1f}s")


if __name__ == "__main__":
    series_bg()
    data = json.load(open(sys.argv[1]))
    only = set(sys.argv[2:])
    for p in data["posts"]:
        if not only or p["id"] in only:
            render(p)
