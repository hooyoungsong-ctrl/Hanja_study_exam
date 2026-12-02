"""문제 생성 엔진: 교과서 데이터(data/hanja_data.json) + 문제 은행(data/bank.json)."""
from __future__ import annotations

import json
import random
from itertools import combinations
from pathlib import Path

BASE = Path(__file__).parent
DATA = json.loads((BASE / "data" / "hanja_data.json").read_text(encoding="utf-8"))
BANK = json.loads((BASE / "data" / "bank.json").read_text(encoding="utf-8"))
UNITS = DATA["units"]
UNIT_NOS = [u["no"] for u in UNITS]
UNIT_TITLE = {u["no"]: u["title"] for u in UNITS}
CIRC = "①②③④⑤"
GIYEOK = "ㄱㄴㄷㄹㅁ"


def hun_eum(c: dict) -> str:
    if "readings" in c:
        return ", ".join(f'{r["hun"]} {r["eum"]}' for r in c["readings"])
    hun = c["hun"] if isinstance(c["hun"], list) else [c["hun"]]
    return ", ".join(hun) + " " + c["eum"]


# ───────────────────────── 재료 풀 ─────────────────────────
CHARS: list[dict] = []
_seen: set[str] = set()


def _add_char(c, hun, eum, unit, readings=None):
    if c in _seen:
        return
    _seen.add(c)
    d = {"c": c, "hun": hun if isinstance(hun, list) else [hun], "eum": eum, "unit": unit}
    if readings:
        d["readings"] = readings
    d["he"] = hun_eum(d)
    d["eums"] = [r["eum"] for r in readings] if readings else [eum]
    CHARS.append(d)


for _u in UNITS:
    for _c in _u["chars"]:
        _add_char(_c["c"], _c["hun"], _c["eum"], _u["no"], _c.get("readings"))
for _u in UNITS:
    for _it in _u.get("radicalGroup", {}).get("items", []):
        _add_char(_it["c"], _it["hun"], _it["eum"], _u["no"])
    for _pair in _u.get("lookalikes", []):
        for _it in _pair:
            _add_char(_it["c"], _it["hun"], _it["eum"], _u["no"])
_add_char("己", "여섯째 천간", "기", 17)
_add_char("辰", "다섯째 지지", "진", 17)
_add_char("未", "여덟째 지지", "미", 17)
CHAR_BY = {c["c"]: c for c in CHARS}

WORDS: list[dict] = []
_wseen: set[str] = set()


def _add_word(h, r, unit, m=None):
    if h in _wseen:
        return
    _wseen.add(h)
    WORDS.append({"h": h, "r": r, "m": m, "unit": unit})


PASSAGES: list[dict] = []
IDIOMS: list[dict] = []
PRINCIPLES: list[dict] = []
RADICALS: list[dict] = []
SOURCE_INFO: dict[str, dict] = {}
for _u in UNITS:
    n = _u["no"]
    for v in _u.get("vocab", []):
        _add_word(v["hanja"], v["reading"], n, v["meaning"])
    for v in _u.get("review", {}).get("vocab", []):
        _add_word(v["hanja"], v["reading"], n, v["meaning"])
    for p in _u.get("passages", []):
        q = dict(p, unit=n, theme=BANK["themes"].get(p["id"]))
        PASSAGES.append(q)
        if " " not in p["hanja"] and len(p["hanja"]) == 4:
            _add_word(p["hanja"], p["reading"], n, p["meaning"])
    if "idiom" in _u:
        i = dict(_u["idiom"], unit=n)
        IDIOMS.append(i)
        _add_word(i["hanja"], i["reading"], n, i["meaning"])
    if "principle" in _u:
        PRINCIPLES.append(dict(_u["principle"], unit=n))
        for h, r in _u["principle"]["words"]:
            _add_word(h, r, n)
    if "radicalGroup" in _u:
        RADICALS.append(dict(_u["radicalGroup"], unit=n))
        for it in _u["radicalGroup"]["items"]:
            _add_word(it["word"], it["reading"], n)
    for s in _u.get("sourceInfo", []):
        SOURCE_INFO.setdefault(s["name"], dict(s, unit=n))
for w in BANK["words"]:
    _add_word(w["h"], w["r"], w["unit"], w.get("m"))
ALL_SOURCES = list(SOURCE_INFO) + ["명심보감", "춘추좌전", "순자"]
U17 = next(u for u in UNITS if u["no"] == 17)
STEMS = U17["ganji"]["stems"]
BRANCHES = U17["ganji"]["branches"]
ANIMAL_EMOJI = {"쥐": "🐭", "소": "🐮", "호랑이": "🐯", "토끼": "🐰", "용": "🐲", "뱀": "🐍", "말": "🐴",
                "양": "🐑", "원숭이": "🐵", "닭": "🐔", "개": "🐶", "돼지": "🐷"}
GRAMMAR = next(u for u in UNITS if u["no"] == 18)["grammar"]
LOOKALIKES = U17["lookalikes"]

FIXED: list[dict] = []
for _u in UNITS:
    for q in _u.get("questions", []):
        if "choices" in q and len(q["choices"]) == 5:
            FIXED.append({"id": q["id"], "unit": _u["no"], "stem": q["stem"], "choices": q["choices"],
                          "answer": q["answer"], "src": "교과서 " + q["src"],
                          "explain": BANK["explain_fixed"].get(q["id"], "")})
for q in BANK["questions"]:
    FIXED.append(dict(q, src="심화"))


# ───────────────────────── 공통 도우미 ─────────────────────────
def _others(rng, pool, target, key, n, prefer=None):
    cands = [x for x in pool if key(x) != key(target)]
    rng.shuffle(cands)
    if prefer:
        cands.sort(key=lambda x: 0 if (prefer(x) and rng.random() < 0.75) else 1)
    out, seen = [], {key(target)}
    for x in cands:
        if key(x) in seen:
            continue
        seen.add(key(x))
        out.append(x)
        if len(out) == n:
            break
    return out


def _mix(rng, correct, distractors):
    opts = [correct] + list(distractors)
    rng.shuffle(opts)
    return opts, opts.index(correct)


def _q(kind, unit, stem, choices, answer, explain, box=None, big=None, uses=(), src=None):
    choices = [str(c) for c in choices]
    if len(choices) != 5 or len(set(choices)) != 5:
        return None
    return {"kind": kind, "label": TYPES[kind][0], "unit": unit, "stem": stem, "box": box, "big": big,
            "choices": choices, "answer": answer, "explain": explain, "uses": sorted(set(uses)), "src": src}


def _combo(rng, n, true_idx):
    correct = tuple(sorted(true_idx))
    allc = [c for r in range(2, n) for c in combinations(range(n), r)]
    others = [c for c in allc if c != correct]
    opts = sorted(rng.sample(others, 4) + [correct], key=lambda c: (len(c), c))
    return [", ".join(GIYEOK[i] for i in c) for c in opts], opts.index(correct)


def _in(pool, units):
    return [x for x in pool if x["unit"] in units]


# ───────────────────────── 생성기: 한자 ─────────────────────────
def g_hun_eum(rng, units):
    pool = _in(CHARS, units)
    if not pool:
        return None
    t = rng.choice(pool)
    ds = _others(rng, CHARS, t, lambda x: x["he"], 4, prefer=lambda x: x["unit"] == t["unit"])
    ch, a = _mix(rng, t["he"], [d["he"] for d in ds])
    return _q("hun_eum", t["unit"], "다음 漢字의 훈과 음으로 옳은 것은?", ch, a,
              f"{t['c']} — {t['he']}", big=t["c"], uses=["c:" + t["c"]])


def g_hun_eum_wrong(rng, units):
    pool = _in(CHARS, units)
    if len(pool) < 3:
        return None
    picks = rng.sample(pool, min(5, len(pool)))
    if len(picks) < 5:
        picks += rng.sample([c for c in CHARS if c not in picks], 5 - len(picks))
    rng.shuffle(picks)
    w = rng.randrange(5)
    fake = rng.choice([c for c in CHARS if c not in picks and c["he"] != picks[w]["he"]])
    lines = [f"{c['c']} - {fake['he'] if i == w else c['he']}" for i, c in enumerate(picks)]
    return _q("hun_eum_wrong", picks[w]["unit"], "漢字의 훈과 음이 옳지 않은 것은?", lines, w,
              f"{picks[w]['c']}의 훈과 음은 '{picks[w]['he']}'. ('{fake['he']}'는 {fake['c']})",
              uses=["c:" + picks[w]["c"]])


def g_to_hanja(rng, units):
    pool = _in(CHARS, units)
    if not pool:
        return None
    t = rng.choice(pool)
    look = {b["c"] for pair in LOOKALIKES for a in pair for b in pair if a["c"] == t["c"]}
    ds = _others(rng, CHARS, t, lambda x: x["c"], 4,
                 prefer=lambda x: x["c"] in look or x["eum"] == t["eum"] or x["unit"] == t["unit"])
    ch, a = _mix(rng, t["c"], [d["c"] for d in ds])
    return _q("to_hanja", t["unit"], f"훈과 음이 '{t['he']}'인 漢字는?", ch, a,
              " / ".join(f"{c} {CHAR_BY[c]['he']}" for c in ch), uses=["c:" + t["c"]])


def _eum_groups():
    g: dict[str, list] = {}
    for c in CHARS:
        if len(c["eums"]) == 1:
            g.setdefault(c["eum"], []).append(c)
    return {k: v for k, v in g.items() if len(v) >= 2}


EUM_GROUPS = _eum_groups()


def g_same_eum(rng, units):
    keys = [k for k, v in EUM_GROUPS.items() if any(c["unit"] in units for c in v)]
    if len(keys) < 4:
        return None
    ks = rng.sample(keys, 4)
    pairs = [tuple(rng.sample(EUM_GROUPS[k], 2)) for k in ks]
    used = {c["c"] for p in pairs for c in p}
    singles = [c for c in CHARS if len(c["eums"]) == 1 and c["c"] not in used]
    a = rng.choice(_in(singles, units) or singles)
    b = rng.choice([c for c in singles if c["eum"] != a["eum"]])
    pairs.append((a, b))
    order = list(range(5))
    rng.shuffle(order)
    lines = [f"{pairs[i][0]['c']} - {pairs[i][1]['c']}" for i in order]
    ans = order.index(4)
    ex = " / ".join(f"{pairs[i][0]['c']}({pairs[i][0]['eum']})·{pairs[i][1]['c']}({pairs[i][1]['eum']})" for i in order)
    return _q("same_eum", a["unit"], "漢字의 音이 같은 것끼리 연결한 것으로 옳지 않은 것은?", lines, ans, ex,
              uses=["eum:" + a["c"]])


def g_lookalike(rng, units):
    if 17 not in units:
        return None
    pair = list(rng.choice(LOOKALIKES))
    rng.shuffle(pair)
    a, b = pair
    other = rng.choice([x for p in LOOKALIKES for x in p if x["hun"] not in (a["hun"], b["hun"])])
    box = ("| 形(모양) | 音(음) | 義(뜻) |\n|:-:|:-:|:-:|\n"
           f"| ㉠ | {a['eum']} | {a['hun']} |\n| {b['c']} | {b['eum']} | ㉡ |")
    fmt = lambda c, h: f"㉠ {c} ㉡ {h}"
    correct = fmt(a["c"], b["hun"])
    ds = [fmt(b["c"], b["hun"]), fmt(a["c"], a["hun"]), fmt(b["c"], a["hun"]), fmt(a["c"], other["hun"])]
    ch, ans = _mix(rng, correct, ds)
    return _q("lookalike", 17, "〈보기〉의 ㉠, ㉡에 들어갈 말을 옳게 짝지은 것은?", ch, ans,
              f"{a['c']} {a['hun']} {a['eum']} / {b['c']} {b['hun']} {b['eum']}", box=box, uses=["look:" + a["c"] + b["c"]])


# ───────────────────────── 생성기: 한자어·성어 ─────────────────────────
_SYLL = sorted({s for w in WORDS for s in w["r"]})


def _wrong_reading(rng, w):
    trap = BANK["reading_traps"].get(w["h"])
    if trap:
        return trap
    r = list(w["r"])
    i = rng.randrange(len(r))
    r[i] = rng.choice([s for s in _SYLL if s != r[i]])
    return "".join(r)


def g_word_reading(rng, units):
    pool = _in(WORDS, units)
    if len(pool) < 3:
        return None
    picks = rng.sample(pool, min(5, len(pool)))
    if len(picks) < 5:
        picks += rng.sample([w for w in WORDS if w not in picks], 5 - len(picks))
    traps = [i for i, w in enumerate(picks) if w["h"] in BANK["reading_traps"]]
    wi = rng.choice(traps) if traps and rng.random() < 0.7 else rng.randrange(5)
    bad = _wrong_reading(rng, picks[wi])
    lines = [f"{w['h']} - {bad if i == wi else w['r']}" for i, w in enumerate(picks)]
    return _q("word_reading", picks[wi]["unit"], "漢字語의 독음이 옳지 않은 것은?", lines, wi,
              f"{picks[wi]['h']}의 독음은 '{picks[wi]['r']}'.", uses=["w:" + picks[wi]["h"]])


def _short(m):
    return m.split(". ")[0].rstrip(".") + "."


def g_word_meaning(rng, units):
    allm = [w for w in WORDS if w["m"]]
    pool = _in(allm, units)
    if not pool:
        return None
    t = rng.choice(pool)
    ds = _others(rng, allm, t, lambda x: x["h"], 4, prefer=lambda x: x["unit"] == t["unit"] and len(x["h"]) == len(t["h"]))
    ch, a = _mix(rng, t["h"], [d["h"] for d in ds])
    return _q("word_meaning", t["unit"], "다음 뜻풀이에 해당하는 漢字語는?", ch, a,
              f"{t['h']}({t['r']}): {t['m']}", box=_short(t["m"]), uses=["w:" + t["h"]])


def g_word_combo(rng, units):
    allm = [w for w in WORDS if w["m"]]
    pool = _in(allm, units)
    if len(pool) < 4:
        return None
    picks = rng.sample(pool, 4)
    k_false = rng.choice([1, 2])
    false_idx = set(rng.sample(range(4), k_false))
    lines, ex = [], []
    for i, w in enumerate(picks):
        if i in false_idx:
            o = rng.choice([x for x in allm if x["h"] not in {p["h"] for p in picks}])
            lines.append(f"{GIYEOK[i]}. {w['h']} - {_short(o['m'])}")
            ex.append(f"{GIYEOK[i]} ✕ {w['h']}({w['r']}): {_short(w['m'])}")
        else:
            lines.append(f"{GIYEOK[i]}. {w['h']} - {_short(w['m'])}")
            ex.append(f"{GIYEOK[i]} ○")
    ch, a = _combo(rng, 4, [i for i in range(4) if i not in false_idx])
    return _q("word_combo", picks[0]["unit"], "〈보기〉에서 漢字語의 뜻풀이로 옳은 것만을 있는 대로 고른 것은?", ch, a,
              "\n".join(ex), box="\n".join(lines), uses=["w:" + w["h"] for w in picks])


def g_idiom(rng, units):
    four = [w for w in WORDS if len(w["h"]) == 4 and w["m"]]
    v = rng.choice(["meaning", "meaning", "source"])
    if v == "source":
        pool = _in(IDIOMS, units)
        if pool:
            t = rng.choice(pool)
            ds = rng.sample([s for s in ALL_SOURCES if s != t["source"]], 4)
            ch, a = _mix(rng, t["source"], ds)
            return _q("idiom", t["unit"], f"'{t['hanja']}({t['reading']})'과 관련된 글이 실린 책은?",
                      [f"『{c}』" for c in ch], a, f"{t['hanja']}: {t['meaning']} — 『{t['source']}』",
                      uses=["w:" + t["hanja"]])
    pool = _in(four, units)
    if not pool:
        return None
    t = rng.choice(pool)
    ds = _others(rng, four, t, lambda x: x["h"], 4)
    ch, a = _mix(rng, t["h"], [d["h"] for d in ds])
    return _q("idiom", t["unit"], "다음 뜻에 해당하는 네 글자 말은?", ch, a,
              f"{t['h']}({t['r']}): {t['m']}", box=_short(t["m"]), uses=["w:" + t["h"]])


# ───────────────────────── 생성기: 구절 ─────────────────────────
def g_passage_meaning(rng, units):
    pool = _in(PASSAGES, units)
    if not pool:
        return None
    t = rng.choice(pool)
    ds = _others(rng, PASSAGES, t, lambda x: x["meaning"], 4, prefer=lambda x: x["unit"] == t["unit"])
    ch, a = _mix(rng, t["meaning"], [d["meaning"] for d in ds])
    return _q("passage_meaning", t["unit"], "다음 구절의 풀이로 옳은 것은?", ch, a,
              f"{t['hanja']} ({t['reading']})", big=t["hanja"], uses=["p:" + t["id"]])


def g_passage_rev(rng, units):
    pool = _in(PASSAGES, units)
    if not pool:
        return None
    t = rng.choice(pool)
    ds = _others(rng, PASSAGES, t, lambda x: x["hanja"], 4, prefer=lambda x: x["unit"] == t["unit"])
    ch, a = _mix(rng, t["hanja"], [d["hanja"] for d in ds])
    return _q("passage_rev", t["unit"], "다음 풀이에 해당하는 구절은?", ch, a,
              f"{t['hanja']} ({t['reading']})", box=t["meaning"], uses=["p:" + t["id"]])


def g_passage_theme(rng, units):
    allt = [p for p in PASSAGES if p["theme"]]
    pool = _in(allt, units)
    if not pool:
        return None
    t = rng.choice(pool)
    ds = _others(rng, allt, t, lambda x: x["theme"], 4)
    ch, a = _mix(rng, t["theme"], [d["theme"] for d in ds])
    return _q("passage_theme", t["unit"], "다음 구절이 전하는 뜻(교훈)으로 가장 알맞은 것은?", ch, a,
              f"{t['hanja']}: {t['meaning']}", big=t["hanja"], uses=["p:" + t["id"]])


def g_source(rng, units):
    withsrc = [p for p in _in(PASSAGES, units) if p.get("source")]
    infos = [s for s in SOURCE_INFO.values() if s["unit"] in units]
    if withsrc and (not infos or rng.random() < 0.6):
        t = rng.choice(withsrc)
        ds = rng.sample([s for s in ALL_SOURCES if s != t["source"]], 4)
        ch, a = _mix(rng, t["source"], ds)
        return _q("source", t["unit"], "다음 구절의 출전은?", [f"『{c}』" for c in ch], a,
                  f"{t['hanja']} — 『{t['source']}』", big=t["hanja"], uses=["p:" + t["id"]])
    if not infos:
        return None
    t = rng.choice(infos)
    ds = rng.sample([s for s in SOURCE_INFO if s != t["name"]], 4)
    ch, a = _mix(rng, t["name"], ds)
    return _q("source", t["unit"], "다음 설명에 해당하는 책은?", [f"『{c}』" for c in ch], a,
              f"『{t['name']}({t['hanja']})』: {t['desc']}", box=t["desc"], uses=["src:" + t["name"]])


def g_order(rng, units):
    pool = [p for p in _in(PASSAGES, units) if p.get("parse")]
    if not pool:
        return None
    t = rng.choice(pool)
    ps = t["parse"]
    order_txt = " → ".join(x["c"] for x in sorted(ps, key=lambda x: x["order"]))
    if rng.random() < 0.6:
        tgt = rng.choice(ps)
        ds = rng.sample([x["c"] for x in ps if x["c"] != tgt["c"]], 4)
        ch, a = _mix(rng, tgt["c"], ds)
        return _q("order", t["unit"], f"다음 구절을 우리말로 풀이할 때 {tgt['order']}번째로 풀이하는 글자는?", ch, a,
                  f"풀이 순서: {order_txt}\n{t['meaning']}", big=t["hanja"], uses=["order"])
    tgt = rng.choice(ps)
    gl = list({x["gloss"] for x in ps if x["gloss"] != tgt["gloss"]})
    ds = rng.sample(gl, 4)
    ch, a = _mix(rng, tgt["gloss"], ds)
    return _q("order", t["unit"], f"다음 구절에서 '{tgt['c']}'의 풀이로 알맞은 것은?", ch, a,
              " / ".join(f"{x['c']}({x['eum']}) {x['gloss']}" for x in ps), big=t["hanja"],
              uses=["order"])


def g_structure(rng, units):
    if 18 not in units:
        return None
    g = rng.choice(GRAMMAR)
    parse_txt = " ".join(f"{s}({r})" for s, r in g["parse"])
    if rng.random() < 0.55:
        seg, role = rng.choice(g["parse"])
        marked = " ".join(f"【{s}】" if s == seg else s for s, _ in g["parse"])
        ch = ["주어", "서술어", "목적어", "보어", "관형어"]
        return _q("structure", 18, "다음 문장에서 【 】 부분의 문장 성분은?", ch, ch.index(role),
                  f"{g['name']}: {parse_txt} — {g['meaning']}", big=marked, uses=["g:" + g["id"]])
    ch = ["주술 구조", "주술목 구조", "주술보 구조", "주술목보 구조", "수식 구조"]
    return _q("structure", 18, "다음 문장의 구조로 알맞은 것은?", ch, ch.index(g["name"]),
              f"{parse_txt} — {g['def']}", big=g["example"], box=g["meaning"], uses=["g:" + g["id"]])


# ───────────────────────── 생성기: 간지 ─────────────────────────
_HOUR = {0: "밤 12시", 2: "새벽 2시", 4: "새벽 4시", 6: "오전 6시", 8: "오전 8시", 10: "오전 10시",
         12: "낮 12시", 14: "오후 2시", 16: "오후 4시", 18: "오후 6시", 20: "오후 8시", 22: "밤 10시"}
_ORD = ["첫째", "둘째", "셋째", "넷째", "다섯째", "여섯째", "일곱째", "여덟째", "아홉째", "열째", "열한째", "열둘째"]


def g_ganji_basic(rng, units):
    if 17 not in units:
        return None
    v = rng.choice(["animal", "animal_rev", "time", "order", "next"])
    if v == "animal":
        t = rng.choice(BRANCHES)
        ds = rng.sample([b for b in BRANCHES if b is not t], 4)
        ch, a = _mix(rng, t["c"], [d["c"] for d in ds])
        return _q("ganji_basic", 17, "〈보기〉의 동물과 관련 있는 지지(地支)는?", ch, a,
                  " / ".join(f"{b['c']}({b['eum']})-{b['animal']}" for b in BRANCHES),
                  big=f"{ANIMAL_EMOJI[t['animal']]} {t['animal']}", uses=["ganji:" + t["c"]])
    if v == "animal_rev":
        t = rng.choice(BRANCHES)
        ds = rng.sample([b for b in BRANCHES if b is not t], 4)
        ch, a = _mix(rng, t["animal"], [d["animal"] for d in ds])
        return _q("ganji_basic", 17, f"'{t['c']}'에 해당하는 띠 동물은?", ch, a,
                  f"{t['c']}({t['eum']}) — {t['animal']}", uses=["ganji:" + t["c"]])
    if v == "time":
        t = rng.choice(BRANCHES)
        hour = (t["n"] - 1) * 2
        ds = rng.sample([b for b in BRANCHES if b is not t], 4)
        f = lambda b: f"{b['c']}時({b['eum']}시)"
        ch, a = _mix(rng, f(t), [f(d) for d in ds])
        return _q("ganji_basic", 17, f"{_HOUR[hour]}는 십이시(十二時) 중 언제에 해당하는가?", ch, a,
                  f"{t['c']}時: {t['time']}시", uses=["ganji:" + t["c"]])
    if v == "order":
        seq, name = (STEMS, "천간") if rng.random() < 0.5 else (BRANCHES, "지지")
        t = rng.choice(seq)
        ds = rng.sample([x for x in seq if x is not t], 4)
        ch, a = _mix(rng, t["c"], [d["c"] for d in ds])
        return _q("ganji_basic", 17, f"{_ORD[t['n'] - 1]} {name}에 해당하는 漢字는?", ch, a,
                  "".join(x["c"] for x in seq) + " (" + "".join(x["eum"] for x in seq) + ")", uses=["ganji:" + t["c"]])
    i = rng.randrange(59)
    g = lambda k: STEMS[k % 10]["c"] + BRANCHES[k % 12]["c"]
    gr = lambda k: STEMS[k % 10]["eum"] + BRANCHES[k % 12]["eum"]
    correct = g(i + 1)
    ds = {STEMS[(i + 1) % 10]["c"] + BRANCHES[i % 12]["c"], STEMS[i % 10]["c"] + BRANCHES[(i + 1) % 12]["c"],
          g(i + 2), STEMS[(i + 2) % 10]["c"] + BRANCHES[(i + 1) % 12]["c"],
          STEMS[(i + 1) % 10]["c"] + BRANCHES[(i + 2) % 12]["c"]} - {correct}
    ch, a = _mix(rng, correct, rng.sample(sorted(ds), 4))
    return _q("ganji_basic", 17, f"십간과 십이지를 차례대로 결합할 때 '{g(i)}({gr(i)})' 바로 다음에 오는 간지는?", ch, a,
              f"천간과 지지를 하나씩 다음 것으로: {g(i)}({gr(i)}) → {correct}({gr(i + 1)})", uses=["ganji:next"])


def g_ganji_combo(rng, units):
    if 17 not in units:
        return None
    want_stem = rng.random() < 0.5
    k = rng.choice([2, 3])
    traps_s, traps_b = ["戊", "己", "甲", "辛", "壬"], ["戌", "巳", "申", "未", "午"]
    ss = rng.sample([s["c"] for s in STEMS], 5)
    bs = rng.sample([b["c"] for b in BRANCHES], 5)
    ss.sort(key=lambda c: 0 if c in traps_s and rng.random() < 0.7 else 1)
    bs.sort(key=lambda c: 0 if c in traps_b and rng.random() < 0.7 else 1)
    stems, branches = (ss[:k], bs[:5 - k]) if want_stem else (ss[:5 - k], bs[:k])
    items = [(c, "s") for c in stems] + [(c, "b") for c in branches]
    rng.shuffle(items)
    target = "s" if want_stem else "b"
    ch, a = _combo(rng, 5, [i for i, (_, t) in enumerate(items) if t == target])
    box = "   ".join(f"{GIYEOK[i]}. {c}" for i, (c, _) in enumerate(items))
    ex = " / ".join(f"{GIYEOK[i]} {c}({CHAR_BY[c]['he']})" for i, (c, _) in enumerate(items))
    name = "천간(天干)" if want_stem else "지지(地支)"
    return _q("ganji_combo", 17, f"〈보기〉에서 {name}에 해당하는 것만을 있는 대로 고른 것은?", ch, a, ex, box=box,
              uses=["ganji:combo"])


# ───────────────────────── 생성기: 원리 한자·부수 ─────────────────────────
def g_principle(rng, units):
    pool = _in(PRINCIPLES, units)
    if not pool:
        return None
    t = rng.choice(pool)
    v = rng.choice(["origin", "rev", "blank"])
    ex = f"{t['c']}: {t['origin']} 예) " + ", ".join(f"{h}({r})" for h, r in t["words"])
    if v == "rev":
        ch, a = _mix(rng, t["c"], [p["c"] for p in PRINCIPLES if p is not t])
        return _q("principle", t["unit"], "다음 설명에 해당하는 漢字는?", ch, a, ex, box=t["origin"],
                  uses=["pr:" + t["c"]])
    ch, a = _mix(rng, _short(t["origin"]), [_short(p["origin"]) for p in PRINCIPLES if p is not t])
    if v == "origin":
        return _q("principle", t["unit"], f"'{t['c']}'에 대한 설명으로 옳은 것은?", ch, a, ex, uses=["pr:" + t["c"]])
    box = "   ".join(h.replace(t["c"], "□") for h, _ in t["words"])
    return _q("principle", t["unit"], "〈보기〉의 빈칸 □에 공통으로 들어갈 漢字에 대한 설명으로 옳은 것은?", ch, a, ex,
              box=box, uses=["pr:" + t["c"]])


_RAD_OPTS = ["人(사람)", "禾(벼)", "辶(걸음)", "木(나무)", "貝(조개)", "目(눈)", "彳(길)", "刀(칼)"]


def g_radical(rng, units):
    pool = _in(RADICALS, units)
    if not pool:
        return None
    t = rng.choice(pool)
    name = next(o for o in _RAD_OPTS if o.startswith(t["radical"]))
    ex = t["label"] + ": " + ", ".join(f"{i['c']}({i['hun']} {i['eum']}) {i['word']}({i['reading']})" for i in t["items"])
    if rng.random() < 0.5:
        ch, a = _mix(rng, name, rng.sample([o for o in _RAD_OPTS if o != name], 4))
        return _q("radical", t["unit"], "〈보기〉의 漢字에 공통으로 들어 있는 글자와 그 뜻으로 옳은 것은?", ch, a, ex,
                  box="   ".join(i["c"] for i in t["items"]), uses=["rad:" + t["radical"]])
    odd = rng.choice([i for g in RADICALS if g is not t for i in g["items"]])
    ch, a = _mix(rng, odd["c"], [i["c"] for i in t["items"]])
    return _q("radical", t["unit"], f"'{name}'이 들어 있는 漢字가 아닌 것은?", ch, a,
              ex + f" / {odd['c']}({odd['hun']} {odd['eum']})", uses=["rad:" + t["radical"]])


# ───────────────────────── 생성기: 바른 말·설명 ─────────────────────────
def g_usage(rng, units):
    pool = _in(BANK["usage"], units)
    if not pool:
        return None
    w = rng.choice(pool)
    rest = [s for s in BANK["usage"] if s["k"] != w["k"]]
    rng.shuffle(rest)
    rights, seen = [], set()
    for s in rest:
        if s["k"] in seen:
            continue
        seen.add(s["k"])
        rights.append(s)
        if len(rights) == 4:
            break
    f = lambda s, word: s["s"].replace("___", f"‘{word}’")
    ch, a = _mix(rng, f(w, w["wrong"]), [f(s, s["right"]) for s in rights])
    return _q("usage", w["unit"], "‘ ’ 안의 말의 쓰임이 옳지 않은 것은?", ch, a,
              f"'{w['wrong']}' → '{w['right']}'", uses=["usage:" + w["k"]])


def _tf_pick(rng, g, n_true, n_false):
    T = [i for i in g["items"] if i[1]]
    F = [i for i in g["items"] if not i[1]]
    rng.shuffle(T)
    rng.shuffle(F)
    out, keys = [], set()
    for src, n in ((F, n_false), (T, n_true)):
        k = 0
        for it in src:
            if k == n:
                break
            if it[0] in keys:
                continue
            keys.add(it[0])
            out.append(it)
            k += 1
        if k < n:
            return None
    rng.shuffle(out)
    return out


def _tf_fix(g, it):
    if len(it) > 3:
        return it[3]
    twin = [x for x in g["items"] if x[0] == it[0] and x[1]]
    return twin[0][2] if twin else "교과서 내용과 다른 설명."


def g_tf_combo(rng, units):
    groups = _in(BANK["tf"], units)
    if not groups:
        return None
    g = rng.choice(groups)
    nt = rng.choice([2, 3])
    picks = _tf_pick(rng, g, nt, 4 - nt)
    if not picks:
        return None
    lines = [f"{GIYEOK[i]}. {it[2]}" for i, it in enumerate(picks)]
    ex = [f"{GIYEOK[i]} ○" if it[1] else f"{GIYEOK[i]} ✕ → {_tf_fix(g, it)}" for i, it in enumerate(picks)]
    ch, a = _combo(rng, 4, [i for i, it in enumerate(picks) if it[1]])
    return _q("tf_combo", g["unit"], "〈보기〉에서 설명으로 옳은 것만을 있는 대로 고른 것은?", ch, a, "\n".join(ex),
              box="\n".join(lines), uses=["tf:" + g["id"]])


def g_tf_wrong(rng, units):
    groups = _in(BANK["tf"], units)
    if not groups:
        return None
    g = rng.choice(groups)
    picks = _tf_pick(rng, g, 4, 1)
    if not picks:
        return None
    a = next(i for i, it in enumerate(picks) if not it[1])
    return _q("tf_wrong", g["unit"], "설명으로 옳지 않은 것은?", [it[2] for it in picks], a,
              "바른 내용: " + _tf_fix(g, picks[a]), uses=["tf:" + g["id"]])


def g_fixed(rng, units):
    pool = _in(FIXED, units)
    if not pool:
        return None
    f = rng.choice(pool)
    correct = f["choices"][f["answer"] - 1]
    if f.get("noshuffle"):
        ch, a = list(f["choices"]), f["answer"] - 1
    else:
        ch, a = _mix(rng, correct, [c for c in f["choices"] if c != correct])
    return _q("fixed", f["unit"], f["stem"], ch, a, f.get("explain") or f"정답: {correct}", box=f.get("box"),
              uses=["fx:" + f["id"]], src=f["src"])


# ───────────────────────── 유형 등록 ─────────────────────────
TYPES = {
    "hun_eum": ("한자의 훈음", g_hun_eum),
    "hun_eum_wrong": ("훈음 옳지 않은 것", g_hun_eum_wrong),
    "to_hanja": ("훈음에 맞는 한자", g_to_hanja),
    "same_eum": ("음이 같은 한자", g_same_eum),
    "lookalike": ("모양 비슷한 한자", g_lookalike),
    "word_reading": ("한자어 독음", g_word_reading),
    "word_meaning": ("한자어 뜻풀이", g_word_meaning),
    "word_combo": ("뜻풀이 〈보기〉형", g_word_combo),
    "idiom": ("네 글자 말", g_idiom),
    "passage_meaning": ("구절 풀이", g_passage_meaning),
    "passage_rev": ("풀이에 맞는 구절", g_passage_rev),
    "passage_theme": ("구절의 교훈", g_passage_theme),
    "source": ("출전", g_source),
    "order": ("풀이 순서·글자 뜻", g_order),
    "structure": ("문장 구조·성분", g_structure),
    "ganji_basic": ("간지(띠·시간·순서)", g_ganji_basic),
    "ganji_combo": ("천간·지지 구분", g_ganji_combo),
    "principle": ("원리 한자", g_principle),
    "radical": ("부수 관련 한자", g_radical),
    "usage": ("바른 말 고운 말", g_usage),
    "tf_combo": ("설명 〈보기〉형", g_tf_combo),
    "tf_wrong": ("옳지 않은 설명", g_tf_wrong),
    "fixed": ("교과서·심화 문제", g_fixed),
}
CATEGORIES = {
    "한자 (훈음·음·모양)": ["hun_eum", "hun_eum_wrong", "to_hanja", "same_eum", "lookalike"],
    "한자어·성어": ["word_reading", "word_meaning", "word_combo", "idiom"],
    "구절 (풀이·교훈·출전)": ["passage_meaning", "passage_rev", "passage_theme", "source"],
    "문법 (순서·구조)": ["order", "structure"],
    "간지": ["ganji_basic", "ganji_combo"],
    "원리 한자·부수": ["principle", "radical"],
    "바른 말·유래·문화": ["usage", "tf_combo", "tf_wrong"],
    "교과서·심화 문제": ["fixed"],
}
BLUEPRINT = [
    ("hun_eum", 3), ("hun_eum_wrong", 3), ("to_hanja", 3), ("word_reading", 3),
    ("ganji_basic", 3), ("source", 3), ("idiom", 3), ("lookalike", 3),
    ("same_eum", 4), ("word_meaning", 4), ("passage_meaning", 4), ("passage_rev", 4), ("passage_theme", 4),
    ("principle", 4), ("radical", 4), ("usage", 4), ("structure", 4),
    ("tf_combo", 5), ("tf_combo", 5), ("tf_wrong", 5), ("word_combo", 5), ("ganji_combo", 5),
    ("order", 5), ("fixed", 5), ("fixed", 5),
]
EXAM_TOTAL = sum(p for _, p in BLUEPRINT)


def make_question(rng, kinds=None, units=None, avoid=()):
    units = set(units or UNIT_NOS)
    kinds = list(kinds or TYPES)
    avoid = set(avoid)
    for _ in range(60):
        k = rng.choice(kinds)
        q = TYPES[k][1](rng, units)
        if q and not (set(q["uses"]) & avoid):
            return q
    for _ in range(60):
        q = TYPES[rng.choice(kinds)][1](rng, units)
        if q:
            return q
    return None


def make_exam(seed):
    rng = random.Random(str(seed))
    used: set[str] = set()
    qs = []
    for kind, pts in BLUEPRINT:
        q = None
        for _ in range(80):
            c = TYPES[kind][1](rng, set(UNIT_NOS))
            if c and not (set(c["uses"]) & used):
                q = c
                break
        if q is None:
            q = make_question(rng, [kind])
        used |= set(q["uses"])
        q["pts"] = pts
        qs.append(q)
    rng.shuffle(qs)
    for i, q in enumerate(qs, 1):
        q["no"] = i
    return qs
