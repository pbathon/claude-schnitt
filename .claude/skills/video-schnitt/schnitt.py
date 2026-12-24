# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["numpy", "pillow", "opencv-python-headless>=4.8", "faster-whisper", "imageio-ffmpeg"]
# ///
"""Schneidet Sprechvideos lokal: pausen, untertitel, zoom, farbe, ton.

Jeder Befehl wird in .schnitt/<name>.json gemerkt. Gerendert wird immer neu vom
Original, in fester Reihenfolge. Das Original wird nie verändert.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ENDUNGEN = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
SCHRITTE = ["pausen", "untertitel", "zoom", "farbe", "ton"]
SR = 48000
HOP = SR // 100  # 10 ms


def ffmpeg():
    f = shutil.which("ffmpeg")
    if f:
        return f
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


FF = ffmpeg()


def lauf(args, **kw):
    r = subprocess.run([FF, "-hide_banner", *map(str, args)], capture_output=True, **kw)
    if r.returncode:
        sys.exit("ffmpeg-Fehler:\n" + r.stderr.decode(errors="replace")[-1500:])
    return r


def finde_video(pfad):
    if pfad:
        p = Path(pfad)
        if not p.is_file():
            sys.exit(f"Datei nicht gefunden: {p}")
        if p.stem.endswith("-fertig"):
            for e in ENDUNGEN | {x.upper() for x in ENDUNGEN}:
                o = p.with_name(p.stem[:-7] + e)
                if o.exists():
                    return o
        return p
    alle = [p for p in Path.cwd().iterdir()
            if p.suffix.lower() in ENDUNGEN and not p.stem.endswith("-fertig")]
    if not alle:
        sys.exit("In diesem Ordner liegt kein Video (mp4, mov, m4v, mkv, webm).")
    if len(alle) > 1:
        sys.exit("Mehrere Videos im Ordner, bitte eins angeben:\n" + "\n".join(f"  {p.name}" for p in sorted(alle)))
    return alle[0]


def info(video):
    t = subprocess.run([FF, "-hide_banner", "-i", str(video)], capture_output=True).stderr.decode(errors="replace")
    v = next((z for z in t.splitlines() if "Video:" in z and "attached pic" not in z), None)
    if not v:
        sys.exit("Die Datei enthält kein Bild.")
    if "Audio:" not in t:
        sys.exit("Das Video hat keine Tonspur. Ohne Sprache gibt es hier nichts zu schneiden.")
    m = re.search(r"([\d.]+) fps", v)
    fps = float(m.group(1)) if m else 30.0
    fps = 30.0 if fps > 31 and fps < 45 else min(fps, 60.0)
    return {"fps": fps, "hlg": "arib-std-b67" in v, "pq": "smpte2084" in v}


def lade_ton(video):
    r = lauf(["-v", "error", "-i", video, "-map", "0:a:0", "-ac", "1", "-ar", SR, "-af", "aresample=async=1:first_pts=0", "-f", "f32le", "-"])
    return np.frombuffer(r.stdout, np.float32).copy()


# ---------- Pegel und Pausen ----------
def pegel(ton):
    n = len(ton) // HOP
    x = ton[:n * HOP].reshape(n, HOP)
    db = 20 * np.log10(np.sqrt((x ** 2).mean(1)) + 1e-6)
    return np.convolve(np.pad(db, 2, mode="edge"), np.ones(5) / 5, "valid")


def sprache(ton):
    """Maske je 10 ms: wird gesprochen? Schwelle passt sich Rauschen und Lautstärke an."""
    b = lauf(["-v", "error", "-f", "f32le", "-ar", SR, "-ac", "1", "-i", "-", "-af", "highpass=f=120", "-f", "f32le", "-"], input=ton.tobytes())
    db = pegel(np.frombuffer(b.stdout, np.float32))
    leise, laut = np.percentile(db, 8), np.percentile(db, 92)
    leise = max(leise, laut - 60)
    if laut - leise < 8:
        return np.ones(len(db), bool)
    # "laut" je Umgebung (8 s) messen, damit leise gesprochene Stellen nicht wegfallen
    mitten = np.arange(0, len(db) + 100, 100)
    ort = np.array([np.percentile(db[max(0, m - 400):m + 400], 92) if len(db[max(0, m - 400):m + 400]) else laut for m in mitten])
    ort = np.interp(np.arange(len(db)), mitten, np.clip(ort, leise + 8, laut))
    # Handys drehen Stille fast ganz weg. Dann zählt der Abstand zur Stimme, sonst gilt jedes Rascheln als Sprache
    return db > np.maximum(leise + np.maximum(3.5, 0.2 * (ort - leise)), ort - 27)


STIMME = """
import sys, json, numpy as np
from faster_whisper.vad import VadOptions, get_speech_timestamps
ton = np.frombuffer(sys.stdin.buffer.read(), np.float32).copy()
ton *= min(100, .5 / max(1e-4, float(np.percentile(np.abs(ton), 99.5))))
o = VadOptions(threshold=.5, min_speech_duration_ms=130, min_silence_duration_ms=200, speech_pad_ms=0)
print(json.dumps([[t['start'] / 16000, t['end'] / 16000] for t in get_speech_timestamps(ton, o)]))
"""


def stimme(ton):
    """Wo ist eine menschliche Stimme? Sortiert lautes Rascheln aus, etwa den Griff zum Handy."""
    b = lauf(["-v", "error", "-f", "f32le", "-ar", SR, "-ac", "1", "-i", "-", "-ar", 16000, "-f", "f32le", "-"], input=ton.tobytes())
    h = subprocess.run([sys.executable, "-c", STIMME], input=b.stdout, capture_output=True)
    if h.returncode:
        print("Hinweis: Stimmerkennung nicht verfügbar, geschnitten wird nur nach Lautstärke.")
        return []
    return json.loads(h.stdout.decode("utf-8").splitlines()[-1])


def bereiche(maske):
    d = np.diff(np.concatenate([[0], maske.astype(int), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def pausen_schnitt(ton, luecke):
    dauer = len(ton) / SR
    st = [(a / 100, b / 100) for a, b in bereiche(sprache(ton)) if b - a >= 5]
    da = stimme(ton)
    st = [x for x in st if any(x[0] < e + .3 and x[1] > a - .3 for a, e in da)] or st
    if not st:
        return [[0, dauer]]
    gruppen = [list(st[0])]
    for a, b in st[1:]:
        if a - gruppen[-1][1] < luecke:
            gruppen[-1][1] = b
        else:
            gruppen.append([a, b])
    # einzelne Klicks und Rascheln sind keine Sprache
    gruppen = [g for g in gruppen if g[1] - g[0] >= 0.12] or gruppen
    return [[max(0, a - 0.12), min(dauer, b + 0.20)] for a, b in gruppen]


def abbilden(t, stuecke):
    neu = 0.0
    for a, b in stuecke:
        if t < a:
            return neu
        if t <= b:
            return neu + t - a
        neu += b - a
    return neu


# ---------- Transkript ----------
HOEREN = """
import sys, json, numpy as np
from faster_whisper import WhisperModel
ton = np.frombuffer(sys.stdin.buffer.read(), np.float32).copy()
seg, inf = WhisperModel(sys.argv[1], device='cpu', compute_type='int8').transcribe(
    ton, word_timestamps=True, vad_filter=True, condition_on_previous_text=False)
worte = [{'start': round(float(w.start), 2), 'ende': round(float(w.end), 2), 'wort': w.word.strip()}
         for s in seg for w in (s.words or []) if w.word.strip()]
print(json.dumps({'sprache': inf.language, 'worte': worte}))
"""


def ohne_erfundenes(worte):
    """Das Sprachmodell erfindet manchmal Text und quetscht ihn in einen Augenblick: solche Häufungen fallen weg."""
    weg = set()
    for i in range(len(worte) - 4):
        if worte[i + 4]["ende"] - worte[i]["start"] < .3:
            weg.update(range(i, i + 5))
    return [w for i, w in enumerate(worte) if i not in weg]


def transkript(video, ablage, modell):
    if ablage.exists():
        return json.loads(ablage.read_text("utf-8"))
    print(f"Höre das Video ab (Modell {modell}, beim ersten Mal wird es geladen) …", flush=True)
    r = lauf(["-v", "error", "-i", video, "-map", "0:a:0", "-ac", "1", "-ar", 16000, "-af", "aresample=async=1:first_pts=0", "-f", "f32le", "-"])
    # eigener Prozess: OpenCV und das Abhören bringen sonst doppelte Video-Bibliotheken mit
    h = subprocess.run([sys.executable, "-c", HOEREN, modell], input=r.stdout, capture_output=True)
    if h.returncode:
        sys.exit("Abhören fehlgeschlagen:\n" + h.stderr.decode(errors="replace")[-1500:])
    d = json.loads(h.stdout.decode("utf-8").splitlines()[-1])
    worte = d["worte"] = ohne_erfundenes(d["worte"])
    ablage.parent.mkdir(exist_ok=True)
    ablage.write_text("{\"sprache\": " + json.dumps(d["sprache"]) + ", \"worte\": [\n" +
                      ",\n".join(json.dumps(w, ensure_ascii=False) for w in worte) + "\n]}\n", "utf-8")
    return d


# ---------- Ton ----------
def ton_bearbeiten(ton):
    maske = sprache(ton)
    db = pegel(ton)
    still = db[:len(maske)][~maske[:len(db)]]
    boden = float(np.clip(np.median(still) if len(still) > 20 else -60, -75, -28))
    r = lauf(["-v", "error", "-f", "f32le", "-ar", SR, "-ac", "1", "-i", "-", "-af",
              f"highpass=f=75,afftdn=nr=16:nf={boden + 3:.0f}:tn=1", "-f", "f32le", "-"], input=ton.tobytes())
    y = np.frombuffer(r.stdout, np.float32).copy()
    y = np.pad(y, (0, max(0, len(ton) - len(y))))[:len(ton)]
    db = pegel(y)
    n = min(len(db), len(maske))
    db, maske = db[:n], maske[:n]
    if maske.any():
        ziel = float(np.median(db[maske]))
        # Lautstärke je Sprechstelle über 1,2 s glätten, in Pausen den Wert halten
        g, w = np.where(maske, 10 ** (db / 10), 0), maske.astype(float)
        k = np.hanning(121)
        mitte = 10 * np.log10(np.convolve(g, k, "same") / np.maximum(np.convolve(w, k, "same"), 1e-3) + 1e-9)
        idx = np.where(maske)[0]
        kurve = np.interp(np.arange(n), idx, np.clip(ziel - mitte[idx], -12, 14))
        kurve = np.convolve(np.pad(kurve, 20, mode="edge"), np.ones(41) / 41, "valid")
        y *= 10 ** (np.interp(np.arange(len(y)), np.arange(n) * HOP + HOP / 2, kurve) / 20).astype(np.float32)
    return y


def lautheit(ton):
    r = subprocess.run([FF, "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", "ebur128", "-f", "null", "-"],
                       input=ton.astype(np.float32).tobytes(), capture_output=True).stderr.decode()
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r)
    return float(m[-1]) if m else -70.0


# ---------- Farbe ----------
def hlg_lut(ziel):
    """Handy-HDR (HLG, BT.2020) in normales Video umrechnen."""
    n = 33
    b, g, r = np.meshgrid(*[np.linspace(0, 1, n)] * 3, indexing="ij")
    x = np.stack([r, g, b], -1).reshape(-1, 3)
    a_, b_, c_ = 0.17883277, 0.28466892, 0.55991073
    lin = np.where(x <= .5, x * x / 3, (np.exp((x - c_) / a_) + b_) / 12)
    y = lin @ [0.2627, 0.6780, 0.0593]
    lin = lin * np.maximum(y, 1e-6)[:, None] ** 0.2 * 4.93  # Referenzweiß (75 % HLG) auf 1
    M = np.array([[1.6605, -.5876, -.0728], [-.1246, 1.1329, -.0083], [-.0182, -.1006, 1.1187]])
    lin = np.maximum(lin @ M.T, 0)
    s = lin.max(1, keepdims=True)
    lin *= np.where(s > .7, (.7 + .3 * (1 - np.exp(-(s - .7) / .3))) / np.maximum(s, 1e-6), 1)
    out = np.clip(lin, 0, 1) ** (1 / 2.2)
    ziel.write_text(f"LUT_3D_SIZE {n}\n" + "\n".join("%.5f %.5f %.5f" % tuple(z) for z in out))


LOOKS = {
    # licht: Zielhelligkeit fürs Gesicht, kontrast, farbe: Sättigung ohne Haut, haut: Sättigung der Haut, matt: angehobenes Schwarz
    "film": dict(licht=.57, kontrast=.22, farbe=.92, haut=.96, matt=.035, ton=1),
    "kraeftig": dict(licht=.61, kontrast=.26, farbe=1.25, haut=1.04, matt=0, ton=0),
}


def gesichtslicht(proben):
    """Wie hell ist das Gesicht? Danach richtet sich der Look, nicht nach der Wand dahinter."""
    werte = []
    for f in proben:
        k = gesicht_kasten(f)
        if k is not None:
            x, y, w, h = (max(0, int(v)) for v in k)
            t = f[y + h // 5:y + h * 4 // 5, x + w // 5:x + w * 4 // 5, ::-1]
            if t.size:
                werte.append(float(np.median(t @ np.array([.2126, .7152, .0722]))) / 255)
    return float(np.median(werte)) if len(werte) >= max(2, len(proben) // 4) else None


def look_lut(ziel, licht, name):
    """Der Look als Farbtabelle. Ohne Gesicht bleibt die Helligkeit, wie sie ist."""
    L, Y, n = LOOKS[name], np.array([.2126, .7152, .0722]), 33
    b, g, r = np.meshgrid(*[np.linspace(0, 1, n)] * 3, indexing="ij")
    x = np.stack([r, g, b], -1).reshape(-1, 3)
    hell = lambda q: (q @ Y)[:, None]
    # Grenzen, damit dunkle Haut dunkel bleibt und helle nicht grau wird
    gamma = float(np.clip(np.log(L["licht"]) / np.log(np.clip(licht, .05, .95)), .72, 1.08)) if licht else 1.0
    m = float(np.clip((licht or .5) ** gamma, .25, .75))
    y = np.clip(hell(x), 1e-4, 1)
    tief = np.clip(1 - y / .30, 0, 1) ** 1.2
    h = y ** gamma * (1 - tief) + y * 1.08 * tief  # Schwarz bleibt schwarz
    k = 1 + L["kontrast"]
    c = np.where(h < m, m * (np.minimum(h, m) / m) ** k, 1 - (1 - m) * (np.minimum(1 - h, 1 - m) / (1 - m)) ** k)
    v = c / y
    a = x * v
    ya = hell(a)
    gr, kl = a.max(1, keepdims=True), a.min(1, keepdims=True)
    satt = (gr - kl) / np.maximum(gr, 1e-3)
    winkel = np.degrees(np.arctan2(np.sqrt(3) * (a[:, 1:2] - a[:, 2:3]), 2 * a[:, 0:1] - a[:, 1:2] - a[:, 2:3]))
    haut = np.clip(1 - np.abs(winkel - 22) / 28, 0, 1) ** .5
    s = L["farbe"] * (1 - haut) + L["haut"] * haut
    s = 1 + (s - 1) * np.where(s > 1, 1 - satt * .6, 1)
    s = s * (1 - .65 * np.clip(1 - ya / .28, 0, 1) * (1 - haut))  # kein Farbstich in dunklem Stoff
    a = ya + (a - ya) * s / np.maximum(1, v ** .35)
    if L["ton"]:
        w = np.clip(ya, 0, 1)
        a = a + (1 - w) ** 2 * np.array([-.006, .003, .010]) + w ** 2 * np.array([.02, .006, -.022])
    a = L["matt"] + a * (1 - L["matt"] * 1.3)
    a = np.where(a > .88, .88 + .12 * np.tanh((a - .88) / .12), a)
    ziel.write_text(f"LUT_3D_SIZE {n}\n" + "\n".join("%.5f %.5f %.5f" % tuple(q) for q in np.clip(a, 0, 1)))


# ---------- Untertitel ----------
def schrift(px):
    hier = Path(__file__).parent
    for p in [*hier.glob("*.ttf"), "/System/Library/Fonts/Supplemental/Arial Black.ttf", "C:/Windows/Fonts/ariblk.ttf",
              "C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if Path(p).exists():
            f = ImageFont.truetype(str(p), px)
            try:
                f.set_variation_by_axes([900])
            except Exception:
                pass
            return f
    return ImageFont.load_default(px)


def untertitel_gruppen(worte):
    gr, akt = [], []
    for w in worte:
        if akt and (len(akt) >= 3 or len(" ".join(x["wort"] for x in akt) + w["wort"]) > 17
                    or w["start"] - akt[-1]["ende"] > .5 or akt[-1]["wort"][-1] in ".!?:,"):
            gr.append(akt); akt = []
        akt.append(w)
    return gr + ([akt] if akt else [])


class Untertitel:
    def __init__(self, worte, b, h, farbe_hex):
        self.gr, self.b, self.h = untertitel_gruppen(worte), b, h
        self.px = int(min(b, h) * .092)
        self.f, self.farbe, self.cache = schrift(self.px), farbe_hex, {}

    def bild(self, gi, wi, stufe):
        key = (gi, wi, stufe)
        if key in self.cache:
            return self.cache[key]
        worte = [w["wort"].strip(",.;:").upper() or w["wort"] for w in self.gr[gi]]
        f = self.f
        leer = f.getlength(" ") * 1.15
        if sum(f.getlength(w) for w in worte) + leer * (len(worte) - 1) > self.b * .86:
            f = schrift(int(self.px * self.b * .86 / (sum(f.getlength(w) for w in worte) + leer * (len(worte) - 1))))
            leer = f.getlength(" ") * 1.15
        breite = sum(f.getlength(w) for w in worte) + leer * (len(worte) - 1)
        H = int(self.px * 2.2)
        im = Image.new("RGBA", (self.b, H))
        x = (self.b - breite) / 2
        for i, w in enumerate(worte[:wi + 1]):
            l = f.getlength(w)
            ebene = Image.new("RGBA", (self.b, H))
            ImageDraw.Draw(ebene).text((x + l / 2, H / 2), w, font=f, anchor="mm", fill=self.farbe if i == wi else "white",
                                       stroke_width=max(2, int(self.px * .09)), stroke_fill=(10, 14, 26, 255))
            if i == wi and stufe != 1:
                cx, cy = x + l / 2, H / 2
                ebene = ebene.transform(ebene.size, Image.AFFINE, (1 / stufe, 0, cx - cx / stufe, 0, 1 / stufe, cy - cy / stufe), Image.BICUBIC)
            im.alpha_composite(ebene)
            x += l + leer
        a = np.asarray(im).astype(np.float32)
        self.cache[key] = (a[..., 2::-1], a[..., 3:] / 255)
        if len(self.cache) > 40:
            self.cache.pop(next(iter(self.cache)))
        return self.cache[key]

    def zeichne(self, frame, t):
        for gi, g in enumerate(self.gr):
            ende = g[-1]["ende"] + .25
            if gi + 1 < len(self.gr):
                ende = min(ende, self.gr[gi + 1][0]["start"])
            if g[0]["start"] <= t < ende:
                wi = max(i for i, w in enumerate(g) if w["start"] <= t)
                alter = t - g[wi]["start"]
                stufe = .8 if alter < .034 else 1.1 if alter < .1 else 1
                farb, al = self.bild(gi, wi, stufe)
                y = int(self.h * (.68 if self.h > self.b else .8)) - farb.shape[0] // 2
                roi = frame[y:y + farb.shape[0]].astype(np.float32)
                frame[y:y + farb.shape[0]] = (roi * (1 - al) + farb * al).astype(np.uint8)
                return frame
        return frame


# ---------- Zoom ----------
def gesicht_kasten(f):
    k = 640 / max(f.shape[:2])
    g = cv2.resize(f, None, fx=k, fy=k)
    d = cv2.FaceDetectorYN.create(str(Path(__file__).parent / "gesicht-yunet.onnx"), "", (g.shape[1], g.shape[0]), 0.7)
    r = d.detect(g)[1]
    return None if r is None else max(r, key=lambda q: q[2])[:4] / k


def gesicht(proben):
    try:
        tr = []
        for f in proben:
            h, b = f.shape[:2]
            kasten = gesicht_kasten(f)
            if kasten is not None:
                x, y, w, hh = kasten
                tr.append(((x + w / 2) / b, (y + hh / 2) / h))
        if len(tr) >= max(2, len(proben) // 4):
            return tuple(float(v) for v in np.median(tr, 0)), True
    except Exception as e:
        print(f"Gesichtserkennung nicht möglich: {e}")
    return (.5, .4), False


def zoom(f, k, mitte):
    if k <= 1.001:
        return f
    h, b = f.shape[:2]
    cb, ch = b / k, h / k
    x = np.clip(mitte[0] * b - cb / 2, 0, b - cb)
    y = np.clip(mitte[1] * h - ch * .42, 0, h - ch)
    return cv2.warpAffine(f, np.float32([[k, 0, -x * k], [0, k, -y * k]]), (b, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def zoom_stellen(text):
    out = []
    for t in filter(None, re.split(r"[,;\s]+", text)):
        m = re.fullmatch(r"([\d.]+)-([\d.]+)", t)
        if not m or float(m[2]) <= float(m[1]):
            sys.exit(f"Zoom-Stelle nicht lesbar: {t} (erwartet: 3.2-5.0)")
        out.append([float(m[1]), float(m[2])])
    return out


# ---------- Rendern ----------
def rendern(video, st, ablage, modell):
    inf = info(video)
    if inf["pq"]:
        print("Hinweis: HDR10-Video, die Farben können vom Original abweichen.")
    fps, S = inf["fps"], st["schritte"]
    ton = lade_ton(video)
    dauer = len(ton) / SR
    stuecke = pausen_schnitt(ton, S["pausen"]["luecke"]) if "pausen" in S else [[0, dauer]]
    # auf ganze Bilder legen, damit Bild und Ton nie auseinanderlaufen
    bilder = []
    for a, b in stuecke:
        a, b = int(a * fps), int(np.ceil(b * fps))
        if bilder and a <= bilder[-1][1]:
            bilder[-1][1] = b
        else:
            bilder.append([a, b])
    stuecke = [[a / fps, b / fps] for a, b in bilder]
    if "ton" in S:
        ton = ton_bearbeiten(ton)
    teile = []
    for a, b in stuecke:
        i, j = round(a * SR), round(b * SR)
        s = np.pad(ton[i:j], (0, max(0, j - max(i, len(ton))) if j > len(ton) else 0))[:j - i].copy()
        s = np.pad(s, (0, j - i - len(s)))
        r = np.linspace(0, 1, min(384, len(s) // 2))
        if len(stuecke) > 1:
            s[:len(r)] *= r; s[len(s) - len(r):] *= r[::-1]
        teile.append(s)
    neu = np.concatenate(teile)
    if "ton" in S:
        neu = neu * 10 ** ((-15 - lautheit(neu)) / 20)
    vf = [f"fps={fps}"]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if inf["hlg"]:
            hlg_lut(tmp / "hlg.cube")
            vf += ["format=gbrp10le", "lut3d=file=hlg.cube"]
        eins = lauf(["-v", "error", "-i", video.resolve(), "-frames:v", 1, "-f", "image2pipe", "-c:v", "png", "-"]).stdout
        h, b = cv2.imdecode(np.frombuffer(eins, np.uint8), cv2.IMREAD_COLOR).shape[:2]
        k = min(1, 1920 / max(b, h))
        b, h = int(b * k) // 2 * 2, int(h * k) // 2 * 2
        vf += [f"scale={b}:{h}:flags=lanczos"]
        proben = []
        # nur Stellen ansehen, die im fertigen Video bleiben
        laengen = np.cumsum([0] + [b_ - a_ for a_, b_ in stuecke])
        for z in np.linspace(.05, .95, 12) * laengen[-1]:
            i = min(int(np.searchsorted(laengen, z, "right")) - 1, len(stuecke) - 1)
            t = stuecke[i][0] + z - laengen[i]
            d = lauf(["-v", "error", "-ss", f"{t:.2f}", "-i", video.resolve(), "-frames:v", 1, "-vf", ",".join(vf[1:]), "-pix_fmt", "bgr24", "-f", "rawvideo", "-"], cwd=tmp).stdout
            if len(d) == b * h * 3:
                proben.append(np.frombuffer(d, np.uint8).reshape(h, b, 3))
        if "farbe" in S:
            try:
                licht = gesichtslicht(proben)
            except Exception:
                licht = None
            if licht is None:
                print("Kein Gesicht erkannt, der Look lässt die Helligkeit, wie sie ist.")
            look_lut(tmp / "look.cube", licht, S["farbe"].get("look", "film"))
            vf += ["format=gbrp10le", "lut3d=file=look.cube"]
        ut = None
        if "untertitel" in S:
            w = [dict(x) for x in transkript(video, ablage, modell)["worte"] if x["wort"].strip()]
            for x in w:
                x["start"], x["ende"] = abbilden(x["start"], stuecke), abbilden(x["ende"], stuecke)
            for p, x in zip(w, w[1:]):
                x["start"] = max(x["start"], p["start"] + .07)
            for x in w:
                x["ende"] = max(x["ende"], x["start"] + .1)
            ut = Untertitel(w, b, h, S["untertitel"]["farbe"])
        zo, mitte = [], (.5, .4)
        if "zoom" in S:
            zo = [[abbilden(a, stuecke), abbilden(e, stuecke)] for a, e in S["zoom"]["stellen"]]
            zo = [z for z in zo if z[1] - z[0] > .2]
            mitte, da = gesicht(proben)
            if not da:
                print("Kein Gesicht erkannt, der Zoom geht auf die obere Bildmitte.")
        wav = tmp / "t.f32"
        wav.write_bytes(neu.astype(np.float32).tobytes())
        ziel = video.with_name(video.stem + "-fertig.mp4")
        roh = tmp / "neu.mp4"
        lese = subprocess.Popen([FF, "-v", "error", "-i", str(video.resolve()), "-map", "0:v:0", "-vf", ",".join(vf), "-pix_fmt", "bgr24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, cwd=tmp)
        fehler = open(tmp / "fehler.txt", "w+b")
        schreib = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{b}x{h}", "-r", str(fps), "-i", "-",
                                    "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", str(wav), "-map", "0:v", "-map", "1:a",
                                    "-af", f"aresample={SR * 4},alimiter=limit=0.8:level=disabled,aresample={SR}", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(roh)], stdin=subprocess.PIPE, stderr=fehler)
        gesamt = sum(e - a for a, e in bilder)
        n_ein, n_aus, letzt, gr = 0, 0, None, b * h * 3
        try:
            for a, e in bilder:
                while n_ein < e:
                    d = lese.stdout.read(gr)
                    if len(d) == gr:
                        letzt = np.frombuffer(d, np.uint8).reshape(h, b, 3)
                    elif letzt is None:
                        sys.exit("Keine Bilder lesbar.")
                    n_ein += 1
                    if n_ein <= a:
                        continue
                    t = n_aus / fps
                    f = letzt.copy()
                    for za, ze in zo:
                        if za <= t < ze:
                            f = zoom(f, 1 + .18 * min(1, (t - za + 1 / fps) / .1), mitte)
                    if ut:
                        f = ut.zeichne(np.ascontiguousarray(f), t)
                    schreib.stdin.write(f.tobytes())
                    n_aus += 1
                    if n_aus % int(fps * 10) == 0:
                        print(f"  {100 * n_aus // gesamt} %", flush=True)
            schreib.stdin.close()
        except BrokenPipeError:
            pass
        lese.kill(); lese.wait()
        if schreib.wait():
            fehler.seek(0)
            sys.exit("Rendern fehlgeschlagen:\n" + fehler.read().decode(errors="replace")[-1500:])
        fehler.close()
        shutil.move(roh, ziel)
    print(f"\nFertig: {ziel}")
    print(f"Aktive Befehle: {', '.join(s for s in SCHRITTE if s in S) or 'keine'}")
    print(f"Länge: {dauer:.1f} s -> {gesamt / fps:.1f} s" + (f", {len(bilder) - 1} Schnitte" if "pausen" in S else ""))
    if zo:
        print(f"Zooms: {len(zo)}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("befehl", choices=SCHRITTE + ["transkript", "neu"])
    p.add_argument("video", nargs="?")
    p.add_argument("--luecke", type=float, default=.4, help="Pausen ab dieser Länge in Sekunden rausschneiden")
    p.add_argument("--farbe", default="#FFD60A", help="Farbe des aktiven Worts")
    p.add_argument("--look", choices=list(LOOKS), default="film", help="Look für den Befehl farbe")
    p.add_argument("--stellen", help="Zoom-Stellen im Original, z. B. 3.2-5.0,9.1-10.4")
    p.add_argument("--modell", default="small", help="Whisper-Modell: small, medium, large-v3-turbo")
    p.add_argument("--weg", action="store_true", help="diesen Schritt wieder entfernen")
    a = p.parse_args()
    video = finde_video(a.video)
    ordner = video.parent / ".schnitt"
    ordner.mkdir(exist_ok=True)
    stand, ablage = ordner / f"{video.name}.json", ordner / f"{video.name}.transkript.json"
    st = json.loads(stand.read_text("utf-8")) if stand.exists() else {"schritte": {}}
    if a.befehl == "transkript":
        d, zeile, start = transkript(video, ablage, a.modell), [], None
        d["worte"] = [w for w in d["worte"] if w["wort"].strip()]
        for i, w in enumerate(d["worte"]):
            start = w["start"] if start is None else start
            zeile.append(w["wort"])
            if w["wort"][-1] in ".!?" or len(zeile) >= 14 or i == len(d["worte"]) - 1:
                print(f"[{start:.1f}-{w['ende']:.1f}] {' '.join(zeile)}")
                zeile, start = [], None
        print(f"\nWörter zum Korrigieren: {ablage}")
        return
    if a.befehl != "neu":
        if a.weg:
            st["schritte"].pop(a.befehl, None)
        else:
            if a.befehl == "zoom" and not a.stellen:
                sys.exit("Für den Zoom fehlen die Stellen: --stellen 3.2-5.0,9.1-10.4 (Zeiten aus dem Befehl transkript)")
            st["schritte"][a.befehl] = {"pausen": {"luecke": a.luecke}, "untertitel": {"farbe": a.farbe},
                                        "zoom": {"stellen": zoom_stellen(a.stellen or "")}, "farbe": {"look": a.look}, "ton": {}}[a.befehl]
    rendern(video, st, ablage, a.modell)
    stand.write_text(json.dumps(st, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main()
