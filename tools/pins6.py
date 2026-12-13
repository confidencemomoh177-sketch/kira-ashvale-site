import sys, os
sys.argv = ['x']
exec(open('render6.py').read().split('if __name__')[0])
PW, PH = 1000, 1500
OUTP = "/home/claude/kira/pins6"
PINS = [
 ("pin6-mon", "series", "THE COMPLETE SERIES", "The Midwinter Packs: Reading Order", ["1 Unwanted · 2 Unclaimed · 3 Unburned", "4 Unspoken · 5 Unforgiven"]),
 ("pin6-tue", "unclaimed", "BOOK 2 · GRUMPY X SUNSHINE", "The scarred beta and the chestnut girl", ["Werewolf romance · All 5 books out now"]),
 ("pin6-wed", "unforgiven", "BOOK 5 · THE FINALE", "Lanterns that light for fated mates", ["Werewolf romance · All 5 books out now"]),
 ("pin6-thu", "unburned", "BOOK 3 · GRUMPY HERMIT", "The hermit and the hot chocolate girl", ["Werewolf romance · All 5 books out now"]),
 ("pin6-fri", "unspoken", "BOOK 4 · FORBIDDEN LOVE", "The villain's daughter and the judge who let her go", ["Werewolf romance · All 5 books out now"]),
 ("pin6-sat", "series", "5 BOOKS · 1 WEEKEND", "Binge a complete werewolf romance series", ["No cheating · Happy ending in every book"]),
 ("pin6-sun", "unwanted", "START HERE · BOOK 1", "Rejected on the longest night", ["Rejected mate romance · All 5 books out now"]),
]
series_bg()
for pid, bk, kicker, head, subs in PINS:
    b = BOOKS[bk]
    bg = Image.open(b["cover"]).convert("RGB")
    s = max(PW / bg.width, PH / bg.height) * 1.1
    bg = bg.resize((int(bg.width * s), int(bg.height * s))).filter(ImageFilter.GaussianBlur(16))
    bg = bg.crop(((bg.width - PW) // 2, (bg.height - PH) // 2, (bg.width - PW) // 2 + PW, (bg.height - PH) // 2 + PH))
    bg = Image.eval(bg, lambda v: int(v * 0.4)).convert("RGBA")
    d = ImageDraw.Draw(bg)
    def ctext(t, y, size, col, wt, maxw=880):
        f = font(size, wt)
        for ln in wrap(d, t, f, maxw):
            d.text(((PW - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=col + (255,))
            y += int(size * 1.25)
        return y
    y = ctext(kicker, 70, 34, GOLD, 600)
    y = ctext(head, y + 20, 58, WHITE, 700)
    if bk == "series":
        f_ = fan(250)
        f_ = f_.crop((0, 0, f_.width, f_.height))
        bg.alpha_composite(f_, ((PW - f_.width) // 2, y + 10))
        y = y + f_.height + 20
    else:
        c = Image.open(b["cover"]).convert("RGBA")
        cw = 520
        c = c.resize((cw, int(c.height * cw / c.width)), Image.LANCZOS)
        sh = Image.new("RGBA", (cw + 80, c.height + 80), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rectangle((40, 40, cw + 40, c.height + 40), fill=(0, 0, 0, 210))
        sh = sh.filter(ImageFilter.GaussianBlur(18))
        top = y + 40
        bg.alpha_composite(sh, ((PW - cw) // 2 - 40, top - 28))
        bg.alpha_composite(c, ((PW - cw) // 2, top))
        y = top + c.height + 40
    for sline in subs:
        y = ctext(sline, y, 36, WHITE, 500)
    ctext("Ebook & audiobook on Google Play", y + 8, 34, GOLD, 600)
    f = font(30, 600)
    t = "K I R A   A S H V A L E"
    d.text(((PW - d.textlength(t, font=f)) / 2, PH - 80), t, font=f, fill=GOLD + (255,))
    bg.convert("RGB").save(f"{OUTP}/{pid}.jpg", quality=90)
    print(pid, y)
