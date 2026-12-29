"""Splitting text into words and sentences, and counting them.

A word is a run of letters, vowel signs and digits, with apostrophes kept inside it
(don't), so languages whose vowel signs are separate characters, such as Bangla, stay whole."""
import re
import unicodedata
import numpy as np
from . import data
from .result import AnalysisError

# English: the Snowball list. Bangla: stopwords-iso, without ordinary words such as কাজ or নতুন.
STOP = {"en": (
    "i me my myself we our ours ourselves you your yours yourself yourselves he him his himself she her hers herself it its itself they them their theirs "
    "themselves what which who whom this that these those am is are was were be been being have has had having do does did doing would should could ought "
    "i'm you're he's she's it's we're they're i've you've we've they've i'd you'd he'd she'd we'd they'd i'll you'll he'll she'll we'll they'll isn't "
    "aren't wasn't weren't hasn't haven't hadn't doesn't don't didn't won't wouldn't shan't shouldn't can't cannot couldn't mustn't let's that's who's "
    "what's here's there's when's where's why's how's a an the and but if or because as until while of at by for with about against between into through "
    "during before after above below to from up down in out on off over under again further then once here there when where why how all any both each few "
    "more most other some such no nor not only own same so than too very will ").split(), "bn": (
    "অতএব অথচ অথবা অনুযায়ী অনেক অনেকে অনেকেই অন্তত অন্য অবধি অবশ্য অর্থাত আই আগামী আগে আগেই আছে আজ আপনার আপনি আবার আমরা আমাকে আমাদের আমার আমি আর আরও ই "
    "ইত্যাদি ইহা উচিত উনি উপর উপরে এ এঁদের এঁরা এই একই একটি একবার একে এক এখন এখনও এখানে এখানেই এটা এটাই এটি এত এতটাই এতে এদের এব এবং এবার এমন এমনকী এমনি এর "
    "এরা এল এস এসে ঐ ও ওঁদের ওঁর ওঁরা ওই ওকে ওখানে ওদের ওর ওরা কখনও কত কবে কমনে কয়েক কয়েকটি করছে করছেন করতে করবে করবেন করলে করলেন করা করাই করায় করার করি "
    "করিতে করিয়া করিয়ে করে করেই করেছিলেন করেছে করেছেন করেন কাউকে কাছ কাছে কারও কি কিংবা কিছু কিছুই কিন্তু কী কে কেউ কেউই কেখা কেন কোন কোনও কোনো ক্ষেত্রে "
    "খুব গিয়ে গিয়েছে গুলি গেছে গেল গেলে গোটা চলে চান চায় চার চেয়ে ছাড়া ছাড়াও ছিল ছিলেন জন জনকে জনের জন্য জন্যওজে জানতে জানায় জানিয়ে জানিয়েছে জে "
    "জ্নজন টি ঠিক তখন তত তথা তবু তবে তা তাঁকে তাঁদের তাঁর তাঁরা তাঁাহারা তাই তাও তাকে তাতে তাদের তার তারপর তারা তারৈ তাহলে তাহা তাহাতে তাহার তিনঐ তিনি "
    "তিনিও তুমি তুলে তেমন তো তোমার থাকবে থাকবেন থাকা থাকায় থাকে থাকেন থেকে থেকেই থেকেও দিকে দিতে দিয়ে দিয়েছে দিয়েছেন দিলেন দু দুই দুটি দুটো দেওয়া "
    "দেওয়ার দেখতে দেখা দেখে দেন দেয় দ্বারা ধরা ধরে নয় না নাই নাকি নাগাদ নানা নিজে নিজেই নিজেদের নিজের নিতে নিয়ে নেই নেওয়া নেওয়ার পর পরে পরেই পরেও "
    "পর্যন্ত পাওয়া পাচ পারি পারে পারেন পি পেয়ে পেয়্র প্রতি প্রথম প্রভৃতি প্রযন্ত প্রায় ফলে ফিরে ফের বদলে বন বরং বলতে বলল বললেন বলা বলে বলেছেন বলেন বসে "
    "বহু বা বাদে বার বি বিনা বেশ বেশি ব্যাপারে ভাবে ভাবেই মতো মতোই মধ্যভাগে মধ্যে মধ্যেই মধ্যেও মনে মাত্র মাধ্যমে মোট মোটেই যখন যত যতটা যথেষ্ট যদি যদিও যা "
    "যাঁর যাঁরা যাওয়া যাওয়ার যাকে যাচ্ছে যাতে যাদের যান যাবে যায় যার যারা যিনি যে যেখানে যেতে যেন যেমন র রকম রয়েছে রাখা রেখে শুধু সঙ্গে সঙ্গেও সব সবার "
    "সমস্ত সম্প্রতি সহ সহিত সামনে সি সুতরাং সে সেই সেখান সেখানে সেটা সেটাই সেটাও সেটি স্বয়ং হইতে হইবে হইয়া হওয়া হওয়ায় হওয়ার হচ্ছে হত হতে হতেই হন হবে "
    "হবেন হয় হয়তো হয়নি হয়ে হয়েই হয়েছিল হয়েছে হয়েছেন হল হলে হলেই হলেও হলো হাজার হিসাবে হৈলে হোক ").split()}
LANGUAGES = {"en": "English", "bn": "Bangla"}
_code = [i for i in range(0x300, 0x10000) if unicodedata.category(chr(i))[0] == "M"] + [0x200C, 0x200D]
MARK = "".join(f"\\u{i:04x}" for i in _code)
_one = f"(?:[^\\W_]|[{MARK}])"
WORD = re.compile(f"{_one}+(?:'{_one}+)*")
UNSPACED = re.compile("[\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff]")
RTL = re.compile("[\u0590-\u08ff]")
TITLES = re.compile(r"\b(Mr|Mrs|Ms|Dr|Prof|St|vs|etc|e\.g|i\.e|Fig)\.", re.I)


def tidy(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s)).replace("\u2019", "'").replace("\u02bc", "'")).strip()


def words(s, spans=False):
    """The words of a tidy text in small letters; numbers without any letter are left out."""
    m = [m for m in WORD.finditer(s) if not m.group().isdecimal()]
    return ([x.group().lower() for x in m], [x.span() for x in m]) if spans else [x.group().lower() for x in m]


def sentences(s):
    s = TITLES.sub(r"\1", s)
    return [x for x in re.split(r"(?<=[.!?\u0964\u0965\u2026])[\"'\u201d)\]]*\s+", s) if words(x)]


class Doc:
    def __init__(self, row, group, raw):
        self.row, self.group, self.raw = row, group, raw
        self.words, self.spans = words(raw, True)


def read(df, p, res, group=None):
    """One Doc for every row that contains words."""
    c = p.get("text")
    data.need(df, c)
    if df[c].dtype.kind in "iufb":
        raise AnalysisError("not_text", f"'{c}' holds numbers, not text. Please choose the column with the texts.")
    d = data.complete(df, [c] + ([group] if group else []), res)
    out = [Doc(i + 1, str(g) if group else "", tidy(s)) for i, s, g in zip(d.index, d[c], d[group] if group else [None] * len(d))]
    kept = [x for x in out if x.words]
    if not kept:
        raise AnalysisError("no_words", f"'{c}' contains no words.")
    if len(kept) < len(out):
        res.step(f"Left out {len(out) - len(kept)} texts without any word.")
    total = sum(len(x.words) for x in kept)
    if sum(bool(UNSPACED.search(w)) for x in kept for w in x.words) > 0.3 * total:
        raise AnalysisError("no_spaces", "This language is written without spaces between words, so the words cannot be separated here.")
    res.step("Words: small letters, split at spaces, punctuation and hyphens; apostrophes inside a word are kept; numbers are left out.")
    return kept


def stops(p, res):
    lang = p.get("stop", "none")
    out = {tidy(w) for w in STOP.get(lang, [])}
    extra = set(words(tidy(p.get("extra") or "")))
    if lang in LANGUAGES:
        res.step(f"Left out {len(out)} common {LANGUAGES[lang]} words such as '{sorted(out, key=lambda w: (len(w), w))[len(out) // 3]}'.")
    if extra:
        res.step(f"Also left out: {', '.join(sorted(extra))}.")
    return out | extra


def units(docs, group):
    """Texts to be described one by one: the groups if there are any, else the rows."""
    if not group:
        return {f"Row {x.row}": [x] for x in docs}
    out = {}
    for x in docs:
        out.setdefault(x.group, []).append(x)
    return dict(sorted(out.items()))


def count(lists):
    n = {}
    for l in lists:
        for w in l:
            n[w] = n.get(w, 0) + 1
    return n


def g2(a, b, c, d):
    """Signed log-likelihood ratio of 2 x 2 tables [[a, b], [c, d]]: above 0 when a is higher than expected."""
    o = np.array([a, b, c, d], float)
    n, r, k = o.sum(0), o[0] + o[1], o[0] + o[2]
    e = np.array([r * k, r * (n - k), (n - r) * k, (n - r) * (n - k)]) / n
    with np.errstate(divide="ignore", invalid="ignore"):
        g = 2 * np.where(o > 0, o * np.log(o / e), 0).sum(0)
    return np.where(o[0] >= e[0], 1, -1) * np.maximum(g, 0), e[0]


def drawable(names, res):
    """Names for a figure. The picture font cannot write every script, so those words get their rank instead."""
    from matplotlib import font_manager as fm
    font = fm.get_font(fm.findfont("DejaVu Sans"))
    ok = lambda s: not RTL.search(s) and not re.search(f"[{MARK}]", s) and all(font.get_char_index(ord(c)) for c in s)
    if all(ok(str(s)) for s in names):
        return [str(s) for s in names]
    note = "The figures cannot write every letter of this language, so words appear there as #1, #2 and so on: the row of the first table that lists them. You can type other names under Edit figure."
    if note not in res.notes:
        res.note(note)
    return [str(s) if ok(str(s)) else f"#{i + 1}" for i, s in enumerate(names)]


def cloud(names, counts):
    """A word cloud: letter height grows with the square root of the count, placed from the middle outwards."""
    from matplotlib.patches import PathPatch
    from matplotlib.textpath import TextPath
    from matplotlib.transforms import Affine2D
    from . import theme
    fig, ax = theme.new(6, 4)
    boxes, turn = np.empty((0, 4)), np.arange(0, 400, 0.12)
    for i, (w, c) in enumerate(zip(names, counts)):
        path = TextPath((0, 0), w, size=100 * (c / counts[0]) ** 0.5, usetex=False)
        b = path.get_extents()
        wd, ht = b.width + 6, b.height + 6
        X, Y = 3.3 * turn * np.cos(turn) - wd / 2, 2.2 * turn * np.sin(turn) - ht / 2
        free = np.ones(len(turn), bool)
        for l, d, r, u in boxes:
            free &= (X >= r) | (X + wd <= l) | (Y >= u) | (Y + ht <= d)
        k = free.argmax()  # the free place nearest to the middle
        x, y = X[k], Y[k]
        boxes = np.vstack([boxes, [x, y, x + wd, y + ht]])
        path = path.transformed(Affine2D().translate(x + 3 - b.x0, y + 3 - b.y0))
        ax.add_patch(PathPatch(path, facecolor=theme.COLORS[i % 7], linewidth=0))
    ax.set_xlim(boxes[:, 0].min(), boxes[:, 2].max())
    ax.set_ylim(boxes[:, 1].min(), boxes[:, 3].max())
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_xticks([])
    ax.set_yticks([])
    return fig


def bars(names, values, xlabel, color=0):
    """Horizontal bars, the first name on top."""
    from . import theme
    fig, ax = theme.new(4.6, max(2.2, 0.21 * len(names) + 0.9))
    ax.barh(range(len(names)), values, color=theme.COLORS[color], alpha=0.6)
    ax.set_yticks(range(len(names)), names)
    ax.set_ylim(len(names) - 0.4, -0.6)
    ax.set_xlabel(xlabel)
    if all(float(v).is_integer() for v in values):
        ax.xaxis.get_major_locator().set_params(integer=True)
    return fig


KNOWN = {"people": 2, "business": 2, "every": 2, "everyone": 3, "everything": 3, "evening": 2, "laboratory": 4}
SILENT = re.compile("(?<=[a-z]{2}[^aeiouyl])e(?=(?:ly|ments?|ness|less|ful|fully)$)|(?<=^som)e(?=[a-z]{3})")
ENDING = re.compile("(?:(?:(?<=[^aeiouycgsxzhl])|(?<=[^cs]h)|(?<=[aeiouy]l))es|(?:(?<=[^aeiouydtl])|(?<=[aeiouyl]l)|(?<=[aeiouy]))ed|(?:(?<=[^aeiouyl])|(?<=[aeiouyl]l))e)$")
APART = re.compile("ia(?!l$|n$|ge|lly$)|io(?!n|us)|iu|(?<![tcsg])ia(?:[ln]$|lly$)|(?<![tcsxg])ious|[^qg]ua(?!r)|eo(?!u|n$)|[aeiouy]ing|(?:[^tc]|sc)ien|iet|creat[eio]|(?:id|ar)eas?$|ism$")


def syllables(w):
    """Syllables of an English word, estimated from its spelling: groups of vowels, less silent
    endings, plus vowels spoken apart. Right for 92% of the CMU Pronouncing Dictionary."""
    w = re.sub("[^a-z]", "", w.lower())
    if w in KNOWN or len(w) <= 2:
        return KNOWN.get(w, 1)
    v = ENDING.sub("", SILENT.sub("", re.sub("^y", "", w)))
    return max(1, len(re.findall("[aeiouy]+", v)) + len(APART.findall(v)))
