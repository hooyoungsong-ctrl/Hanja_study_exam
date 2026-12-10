"""한문 기말 대비 앱 — 공부 모드 · 모의시험 · 가족 순위."""
from __future__ import annotations

import datetime as dt
import random
import time
import uuid
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import engine as E
import storage as S

KST = ZoneInfo("Asia/Seoul")
LIMIT_MIN = 45
PAGES = ["📖 공부", "📝 모의시험", "🏆 순위", "ℹ️ 안내"]
KIND2CAT = {k: cat for cat, ks in E.CATEGORIES.items() for k in ks}

st.set_page_config(page_title="한문 기말 대비", page_icon="📜", layout="centered")
st.markdown("""
<style>
.big{font-size:1.85rem;text-align:center;font-weight:600;letter-spacing:.06em;padding:.6rem .4rem;
 background:rgba(123,79,191,.10);border-radius:.6rem;margin:.2rem 0 .6rem;line-height:1.5;
 font-family:"Noto Serif KR","Nanum Myeongjo","AppleMyungjo",serif}
.chip{display:inline-block;border:1px solid rgba(128,128,128,.35);border-radius:.5rem;
 padding:.12rem .5rem;margin:.15rem .25rem .15rem 0;font-size:.92rem}
.chip b{font-size:1.3rem;margin-right:.35rem}
.star{color:#d9480f;font-weight:700}
.score{font-size:3rem;font-weight:800;text-align:center;color:#7b4fbf;line-height:1.1}
div[role=radiogroup] label p{font-size:1.04rem}
.block-container{padding-top:2.2rem}
</style>""", unsafe_allow_html=True)
ss = st.session_state
import inspect as _insp
WIDE = ({"width": "stretch"} if "width" in _insp.signature(st.button).parameters
        else {"use_container_width": True})


def esc(s) -> str:
    return str(s).replace("~", "\\~")


def md(s):
    st.markdown(esc(s).replace("\n", "  \n"))


def today() -> str:
    return dt.datetime.now(KST).date().isoformat()


def _secret(k):
    try:
        return st.secrets.get(k)
    except Exception:
        return None


# ───────────────────────── 입장 ─────────────────────────
pin = _secret("APP_PIN")
if pin and not ss.get("pin_ok"):
    st.title("📜 한문 기말 대비")
    v = st.text_input("가족 비밀번호", type="password")
    if v and v == str(pin):
        ss.pin_ok = True
        st.rerun()
    elif v:
        st.error("비밀번호가 다릅니다.")
    st.stop()

store = S.load()
players = store["players"]
if "name" not in ss:
    q = st.query_params.get("u")
    ss.name = q if q in players else None

if not ss.name:
    st.title("📜 한문 기말 대비")
    st.caption("16 주생활과 어휘 · 17 간지 · 18 속담 · 21 날마다 나를 새롭게 · 22 사랑하는 마음으로")
    st.subheader("누가 공부하나요?")
    if players:
        cols = st.columns(min(4, len(players)))
        for i, p in enumerate(players):
            if cols[i % len(cols)].button(p, key=f"pick_{i}", **WIDE):
                ss.name = p
                st.query_params["u"] = p
                st.rerun()
    with st.form("newp"):
        new = st.text_input("새 이름 등록", max_chars=10, placeholder="예: 아빠")
        if st.form_submit_button("등록하고 시작") and new.strip():
            try:
                S.add_player(new.strip())
            except Exception as e:
                st.warning(f"이름 저장에 실패했지만 계속 진행합니다. ({e})")
            ss.name = new.strip()
            st.query_params["u"] = ss.name
            st.rerun()
    st.stop()

st.markdown(f"#### 📜 한문 기말 대비 · 👤 {ss.name}")
page = st.segmented_control("메뉴", PAGES, default=ss.get("page_last", PAGES[0]), key="nav",
                            label_visibility="collapsed") or ss.get("page_last", PAGES[0])
ss.page_last = page


# ───────────────────────── 문제 표시 ─────────────────────────
def show_q(q, key, number=None, pts=None, disabled=False):
    head = f"**{number}.** " if number else ""
    tail = f" ({pts}점)" if pts else ""
    st.markdown(f"{head}{esc(q['stem'])}{tail}")
    if q.get("big"):
        st.markdown(f"<div class='big'>{q['big']}</div>", unsafe_allow_html=True)
    if q.get("box"):
        with st.container(border=True):
            b = q["box"]
            st.markdown(b if b.startswith("|") else esc(b).replace("\n", "  \n"))
    return st.radio("답", range(5), format_func=lambda i: f"{E.CIRC[i]} {esc(q['choices'][i])}", index=None,
                    key=key, label_visibility="collapsed", disabled=disabled)


def show_review(q, picked):
    ok = picked == q["answer"]
    for i, c in enumerate(q["choices"]):
        mark = " ✅ 정답" if i == q["answer"] else (" ❌ 내가 고른 답" if i == picked else "")
        st.markdown(f"{E.CIRC[i]} {esc(c)}{'**' + mark + '**' if mark else ''}")
    if picked is None:
        st.caption("답을 고르지 않음")
    st.info(esc(q["explain"]).replace("\n", "  \n"), icon="💡")
    return ok


# ───────────────────────── 공부: 단원 정리 ─────────────────────────
def chips(items):
    st.markdown("".join(f"<span class='chip'><b>{a}</b>{b}</span>" for a, b in items), unsafe_allow_html=True)


def star(p):
    return " <span class='star'>★</span>" if p and p >= 3 else ""


def unit_summary(u):
    st.subheader(f"{u['no']}. {u['title']}")
    st.caption(f"{u['part']} · {u['pages']}쪽")
    if u.get("passages"):
        with st.expander("본문과 풀이", expanded=True):
            for p in u["passages"]:
                st.markdown(f"<div class='big'>{p.get('hyeonto', p['hanja'])}</div>", unsafe_allow_html=True)
                src = f" — 『{p['source']}』" if p.get("source") else ""
                md(f"**{p['reading']}**{src}\n{p['meaning']}" + (f"\n→ {p['implication']}" if p.get("implication") else ""))
                if p.get("parse"):
                    ps = p["parse"]
                    rows = ["| " + " | ".join(x[k] if k != "order" else str(x[k]) for x in ps) + " |"
                            for k in ("c", "eum", "gloss", "order")]
                    st.markdown(rows[0] + "\n|" + ":-:|" * len(ps) + "\n" + "\n".join(esc(r) for r in rows[1:]))
                    st.caption("넷째 줄은 풀이 순서")
            for s in u.get("sourceInfo", []):
                st.caption(f"『{s['name']}({s['hanja']})』: {s['desc']}")
    if u.get("vocab"):
        with st.expander("단어와 풀이", expanded=True):
            for v in u["vocab"]:
                ex = f" 예) {v['example']}" if v.get("example") else ""
                st.markdown(f"**{v['hanja']}** ({v['reading']}){star(v.get('priority'))} — {v['meaning']}{ex}",
                            unsafe_allow_html=True)
    if u.get("ganji"):
        with st.expander("십간·십이지 표", expanded=True):
            g = u["ganji"]
            st.markdown("**천간** " + " ".join(f"{s['c']}({s['eum']})" for s in g["stems"]))
            st.dataframe(pd.DataFrame([{"지지": b["c"], "음": b["eum"], "띠": b["animal"], "시간": b["time"]}
                                       for b in g["branches"]]), hide_index=True, **WIDE)
    if u.get("grammar"):
        with st.expander("문장의 구조", expanded=True):
            for g in u["grammar"]:
                md(f"**{g['name']}** — {g['def']}\n" + " ".join(f"{s}({r})" for s, r in g["parse"]) + f" : {g['meaning']}")
    with st.expander("새 한자"):
        chips([(c["c"], E.hun_eum(c)) for c in u["chars"]])
    if u.get("notes"):
        with st.expander("생각 더하기"):
            for n in u["notes"]:
                st.markdown(f"- **{n['topic']}**{star(n.get('priority'))}: {esc(n['content'])}", unsafe_allow_html=True)
    with st.expander("한자력 어휘력 (원리 한자 · 관련 한자 · 바른 말)"):
        if u.get("principle"):
            p = u["principle"]
            md(f"**원리 한자 {p['c']}** — {p['origin']}\n" + ", ".join(f"{h}({r})" for h, r in p["words"]))
        if u.get("radicalGroup"):
            r = u["radicalGroup"]
            md(f"**{r['label']}**\n" + ", ".join(f"{i['c']}({i['hun']} {i['eum']}) {i['word']}({i['reading']})" for i in r["items"]))
        for pair in u.get("lookalikes", []):
            md("**모양이 비슷한 한자** " + " ↔ ".join(f"{i['c']}({i['hun']} {i['eum']})" for i in pair))
        if u.get("usage"):
            g = u["usage"]
            md(f"**바른 말: {g['title']}** — {g['rule']}")
            for o in g["ox"]:
                md("· " + o["sentence"].replace("___", f"{o['right']}(O) / {o['wrong']}(X)"))
    with st.expander("네 글자 인문학 · 단어의 유래"):
        i = u["idiom"]
        md(f"**{i['hanja']}** ({i['reading']}) — {i['meaning']}\n{i['quote']} —『{i['source']}』")
        if u.get("etymology"):
            e = u["etymology"]
            hj = f"({e['hanja']})" if e.get("hanja") else ""
            st.markdown(f"**{e['word']}{hj}**{star(e.get('priority'))} — {esc(e['content'])}", unsafe_allow_html=True)
    if u.get("review"):
        with st.expander("대단원 마무리"):
            for v in u["review"]["vocab"]:
                st.markdown(f"- [{v['cat']}] **{v['hanja']}** ({v['reading']}){star(v.get('priority'))} — {v['meaning']}",
                            unsafe_allow_html=True)
            for c in u["review"]["culture"]:
                st.markdown(f"- [{c['cat']}]{star(c.get('priority'))} {c['content']}", unsafe_allow_html=True)


# ───────────────────────── 공부: 플래시카드 ─────────────────────────
def build_deck(kind, units):
    if kind == "새 한자":
        return [(c["c"], c["he"], "") for c in E.CHARS if c["unit"] in units]
    if kind == "한자어·성어":
        return [(w["h"], w["r"], w["m"] or "") for w in E.WORDS if w["unit"] in units]
    return [(p["hanja"], p["reading"], p["meaning"] + (f" → {p['implication']}" if p.get("implication") else ""))
            for p in E.PASSAGES if p["unit"] in units]


def flashcards(units):
    kind = st.radio("카드 종류", ["새 한자", "한자어·성어", "구절"], horizontal=True, key="fc_kind")
    sig = (kind, tuple(sorted(units)))
    deck = build_deck(kind, units)
    if not deck:
        st.info("선택한 단원에 해당 카드가 없습니다.")
        return
    if ss.get("fc", {}).get("sig") != sig:
        order = list(range(len(deck)))
        random.shuffle(order)
        ss.fc = {"sig": sig, "queue": order, "flip": False, "known": 0, "total": len(deck)}
    fc = ss.fc
    st.progress(fc["known"] / fc["total"], text=f"외운 카드 {fc['known']} / {fc['total']}")
    if not fc["queue"]:
        st.success("모든 카드를 외웠습니다! 🎉")
        if st.button("처음부터 다시", key="fc_reset"):
            ss.pop("fc")
            st.rerun()
        return
    front, back, sub = deck[fc["queue"][0]]
    with st.container(border=True):
        st.markdown(f"<div class='big'>{front}</div>", unsafe_allow_html=True)
        if fc["flip"]:
            st.markdown(f"### {back}")
            if sub:
                md(sub)
    c1, c2, c3 = st.columns(3)
    if c1.button("뒤집기", key="fc_flip", **WIDE):
        fc["flip"] = not fc["flip"]
        st.rerun()
    if c2.button("다시 볼래요", key="fc_again", **WIDE):
        fc["queue"].append(fc["queue"].pop(0))
        fc["flip"] = False
        st.rerun()
    if c3.button("외웠어요", key="fc_known", **WIDE, type="primary"):
        fc["queue"].pop(0)
        fc["known"] += 1
        fc["flip"] = False
        st.rerun()


# ───────────────────────── 공부: 쓰면서 외우기 ─────────────────────────
WRITE_HTML = r"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--fg:#31333f;--mut:#6b6f7b;--line:rgba(128,128,128,.4);--pri:#7b4fbf;--soft:rgba(123,79,191,.10);--out:#d3d3dc}
body.dark{--fg:#fafafa;--mut:#a9aebc;--out:#4d4f5c}
*{box-sizing:border-box}
body{margin:0;padding:2px;font-family:"Source Sans Pro","Noto Sans KR","Malgun Gothic",sans-serif;color:var(--fg);
 -webkit-user-select:none;user-select:none}
#top{display:flex;justify-content:space-between;align-items:center;font-size:.88rem;color:var(--mut)}
#stage{background:var(--soft);color:var(--pri);font-weight:700;border-radius:1rem;padding:.1rem .7rem}
#label{font-size:1.35rem;font-weight:700;text-align:center;margin-top:.35rem}
#sub{font-size:.92rem;color:var(--mut);text-align:center;min-height:1.2rem;margin:.1rem 0 .4rem}
#slots{display:flex;flex-wrap:wrap;justify-content:center;gap:4px;margin-bottom:.5rem}
.slot{width:30px;height:30px;border:1px solid var(--line);border-radius:6px;display:flex;align-items:center;
 justify-content:center;font-size:1.15rem;font-family:"Noto Serif KR","Nanum Myeongjo","Batang",serif;color:var(--mut)}
.slot.cur{border:2px solid var(--pri);color:var(--pri)}
.slot.ok{background:var(--soft);color:var(--fg)}
#pad{display:flex;flex-direction:column;align-items:center}
.box{position:relative;border:2px solid var(--line);border-radius:10px;touch-action:none;background:rgba(128,128,128,.04)}
.box>*{position:absolute;left:0;top:0}
.box .glyph{width:100%;height:100%;display:flex;align-items:center;justify-content:center;color:var(--out);
 font-family:"Noto Serif KR","Nanum Myeongjo","Batang",serif;line-height:1}
#msg{text-align:center;min-height:1.4rem;font-size:.92rem;color:var(--mut);margin:.35rem 0}
#btns{display:flex;gap:6px;justify-content:center;flex-wrap:wrap}
button{font:inherit;font-size:.95rem;padding:.4rem .85rem;border-radius:.5rem;border:1px solid var(--line);
 background:transparent;color:var(--fg);cursor:pointer}
button.pri{background:var(--pri);border-color:var(--pri);color:#fff}
button:disabled{opacity:.4;cursor:default}
.fin{text-align:center;padding:2.2rem 0;font-size:1.05rem;line-height:1.8}
</style></head><body>
<div id="top"><span id="prog"></span><span id="stage"></span></div>
<div id="label"></div><div id="sub"></div><div id="slots"></div>
<div id="pad"></div><div id="msg"></div>
<div id="btns"><button id="bAnim">필순 보기</button><button id="bRedo">다시 쓰기</button><button id="bSkip">건너뛰기</button></div>
<script src="https://cdn.jsdelivr.net/npm/hanzi-writer@3.7/dist/hanzi-writer.min.js"></script>
<script>
const DECK=__DECK__, MODE="__MODE__", THEME="__THEME__";
const dark=THEME?THEME==="dark":matchMedia("(prefers-color-scheme: dark)").matches;
if(dark)document.body.classList.add("dark");
const css=n=>getComputedStyle(document.body).getPropertyValue(n).trim();
const $=id=>document.getElementById(id), isHan=c=>/[㐀-鿿]/.test(c);
const HINT_AFTER=3, cache={};
let queue,done,item,chars,phases,pi,ci,writer,hard,again,token=0;

function loader(ch,ok,err){
  if(cache[ch])return ok(cache[ch]);
  fetch("https://cdn.jsdelivr.net/npm/hanzi-writer-data@2.0/"+encodeURIComponent(ch)+".json")
   .then(r=>{if(!r.ok)throw 0;return r.json()}).then(d=>{cache[ch]=d;ok(d)}).catch(()=>err())}
function reset(){
  queue=DECK.map((_,i)=>i);
  for(let i=queue.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[queue[i],queue[j]]=[queue[j],queue[i]]}
  done=0;again=new Set();$("btns").style.display="";startItem()}
function startItem(){
  if(!queue.length)return finish();
  item=DECK[queue[0]];chars=[...item.h].filter(isHan);
  phases=MODE==="both"?["trace","recall"]:[MODE];pi=0;ci=0;hard=false;render()}
function render(){
  const ph=phases[pi];
  $("prog").textContent="외운 것 "+done+" / "+DECK.length;
  $("stage").textContent=ph==="trace"?"① 따라 쓰기":"② 안 보고 쓰기";
  $("label").textContent=item.label;$("label").style.fontSize=item.label.length>10?"1.05rem":"";
  $("sub").textContent=item.sub||"";
  $("slots").innerHTML=chars.map((c,i)=>'<div class="slot '+(i<ci?"ok":i===ci?"cur":"")+'">'+
    ((ph==="trace"||i<ci)?c:"?")+"</div>").join("");
  mount()}
function mount(){
  const my=++token,ch=chars[ci],ph=phases[pi],pad=$("pad");
  const size=Math.max(200,Math.min(300,document.body.clientWidth-8));
  pad.innerHTML="";$("msg").textContent="";writer=null;$("bAnim").disabled=false;
  const box=document.createElement("div");box.className="box";box.style.width=box.style.height=size+"px";
  const ln=css("--line");
  box.innerHTML='<svg width="'+size+'" height="'+size+'"><g stroke="'+ln+'" stroke-dasharray="4 5">'+
   '<line x1="'+size/2+'" y1="0" x2="'+size/2+'" y2="'+size+'"/><line x1="0" y1="'+size/2+'" x2="'+size+'" y2="'+size/2+'"/></g></svg>'+
   '<div id="tgt" style="width:'+size+'px;height:'+size+'px"></div>';
  pad.appendChild(box);
  if(!window.HanziWriter)return freeDraw(box,size,ch,ph);
  writer=HanziWriter.create("tgt",ch,{width:size,height:size,padding:14,showCharacter:false,showOutline:ph==="trace",
    strokeColor:css("--fg"),outlineColor:css("--out"),drawingColor:css("--pri"),highlightColor:css("--pri"),
    drawingWidth:7,charDataLoader:loader,onLoadCharDataError:()=>{if(my===token)freeDraw(box,size,ch,ph)}});
  writer.quiz({showHintAfterMisses:ph==="trace"?1:HINT_AFTER,highlightOnComplete:true,
    onMistake:s=>{if(my!==token)return;
      $("msg").textContent=ph==="trace"?"획의 방향과 순서를 확인해요":
        (s.mistakesOnStroke>=HINT_AFTER?"힌트를 따라 써 보세요":"다시 떠올려 보세요 ("+s.mistakesOnStroke+"/"+HINT_AFTER+")")},
    onComplete:s=>{if(my!==token)return;
      if(ph==="recall"&&s.totalMistakes>=HINT_AFTER)hard=true;
      $("msg").textContent=s.totalMistakes?"완성! (틀린 획 "+s.totalMistakes+"번)":"완성! 한 번에 썼어요 👏";
      setTimeout(()=>{if(my===token)nextChar()},800)}})}
function freeDraw(box,size,ch,ph){
  writer=null;$("bAnim").disabled=true;
  $("msg").textContent="이 글자는 필순 자료가 없어 자유롭게 써요";
  $("tgt").remove();
  const g=document.createElement("div");g.className="glyph";g.style.fontSize=size*.78+"px";g.textContent=ch;
  g.style.visibility=ph==="trace"?"visible":"hidden";box.appendChild(g);
  const cv=document.createElement("canvas");cv.width=cv.height=size;box.appendChild(cv);
  const x=cv.getContext("2d");x.lineWidth=7;x.lineCap=x.lineJoin="round";x.strokeStyle=css("--pri");
  let on=false;const p=e=>{const r=cv.getBoundingClientRect();return[e.clientX-r.left,e.clientY-r.top]};
  cv.onpointerdown=e=>{on=true;cv.setPointerCapture(e.pointerId);x.beginPath();x.moveTo(...p(e))};
  cv.onpointermove=e=>{if(on){x.lineTo(...p(e));x.stroke()}};
  cv.onpointerup=cv.onpointercancel=()=>{on=false};
  const row=document.createElement("div");row.style.cssText="display:flex;gap:6px;margin-top:.5rem";
  if(ph==="recall"){const s=document.createElement("button");s.textContent="정답 보기";
    s.onclick=()=>{g.style.visibility="visible";hard=true};row.appendChild(s)}
  const d=document.createElement("button");d.className="pri";d.textContent="썼어요";d.onclick=nextChar;row.appendChild(d);
  $("pad").appendChild(row)}
function nextChar(){
  ci++;
  if(ci>=chars.length){pi++;ci=0}
  if(pi<phases.length)return render();
  const idx=queue.shift();
  if(hard){queue.splice(Math.min(3,queue.length),0,idx);again.add(idx)}else done++;
  startItem()}
function finish(){
  token++;$("stage").textContent="";$("label").textContent="";$("sub").textContent="";$("slots").innerHTML="";
  $("msg").textContent="";$("btns").style.display="none";$("prog").textContent="외운 것 "+done+" / "+DECK.length;
  const re=[...again].map(i=>DECK[i].h).join(" · ");
  $("pad").innerHTML='<div class="fin">🎉 모두 썼습니다!<br>'+(re?"다시 쓴 것: "+re+"<br>":"")+
    '<button class="pri" id="bAll">처음부터 다시</button></div>';
  $("bAll").onclick=reset}
$("bAnim").onclick=()=>{
  if(!writer)return;
  const my=++token;if(phases[pi]==="recall")hard=true;
  writer.cancelQuiz();$("msg").textContent="필순을 잘 보세요";
  writer.animateCharacter({onComplete:()=>setTimeout(()=>{if(my===token)mount()},700)})};
$("bRedo").onclick=()=>mount();
$("bSkip").onclick=()=>{token++;queue.shift();done++;startItem()};
if(DECK.length)reset();
</script></body></html>"""


def embed(html, height):
    """HTML 조각을 iframe으로 넣는다. components.v1.html은 최신 Streamlit에서 제거 예정."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:
        import streamlit.components.v1 as components
        components.html(html, height=height)


def tracing(units):
    import json
    c1, c2 = st.columns(2)
    kind = c1.selectbox("쓸 내용", ["새 한자", "한자어·성어", "구절"], key="wr_kind")
    how = c2.selectbox("단계", ["따라 쓰기 → 안 보고 쓰기", "따라 쓰기만", "안 보고 쓰기만"], key="wr_how")
    deck = [{"h": f, "label": b, "sub": s} for f, b, s in build_deck(kind, units)]
    if not deck:
        st.info("선택한 단원에 해당 내용이 없습니다.")
        return
    try:
        theme = st.context.theme.type or ""
    except Exception:
        theme = ""
    mode = {"따라 쓰기 → 안 보고 쓰기": "both", "따라 쓰기만": "trace", "안 보고 쓰기만": "recall"}[how]
    html = (WRITE_HTML.replace("__DECK__", json.dumps(deck, ensure_ascii=False).replace("</", "<\\/"))
            .replace("__MODE__", mode).replace("__THEME__", theme))
    embed(html, 640)
    st.caption("안 보고 쓰기에서 한 글자에 3번 넘게 틀리거나 필순을 보면 조금 뒤에 다시 나옵니다. "
               "필순은 중국 표준 자료라 교과서와 다른 글자가 있을 수 있습니다. 기록은 저장되지 않습니다.")


def _later(queue):
    """틀린 카드를 맨 뒤가 아니라 몇 장 뒤에 다시 넣는다."""
    queue.insert(min(4, len(queue) - 1), queue.pop(0))


def he_pairs(c):
    if c.get("readings"):
        return [(r["hun"], r["eum"]) for r in c["readings"]]
    return [(h, e) for h in c["hun"] for e in c["eum"].split("/")]


def check_he(c, text):
    """(정답 여부, 음만 맞았는지). '뜰 정', '뜰정' 모두 받는다."""
    t = text.replace(",", " ").split()
    if not t:
        return False, False
    hun, eum = "".join(t[:-1]), t[-1]
    if not hun and len(eum) > 1:
        hun, eum = eum[:-1], eum[-1]
    pairs = he_pairs(c)
    return (any(h.replace(" ", "") == hun and e == eum for h, e in pairs),
            any(e == eum for _, e in pairs))


def typing(units):
    deck = [c for c in E.CHARS if c["unit"] in units]
    sig = tuple(sorted(units))
    if ss.get("he", {}).get("sig") != sig:
        order = list(range(len(deck)))
        random.shuffle(order)
        ss.he = {"sig": sig, "queue": order, "id": 0, "checked": False, "known": 0, "total": len(deck)}
    h = ss.he
    st.progress(h["known"] / h["total"], text=f"외운 한자 {h['known']} / {h['total']}")
    if not h["queue"]:
        st.success("모든 한자의 훈음을 썼습니다! 🎉")
        if st.button("처음부터 다시", key="he_reset"):
            ss.pop("he")
            st.rerun()
        return
    c = deck[h["queue"][0]]
    st.markdown(f"<div class='big' style='font-size:3.2rem'>{c['c']}</div>", unsafe_allow_html=True)
    if not h["checked"]:
        with st.form(f"he_form_{h['id']}", border=False):
            ans = st.text_input("훈과 음을 쓰세요", placeholder="예: 뜰 정", key=f"he_in_{h['id']}")
            if st.form_submit_button("확인", type="primary") and ans.strip():
                h["ok"], h["eum_ok"] = check_he(c, ans)
                h["ans"], h["checked"] = ans.strip(), True
                st.rerun()
        return
    if h["ok"]:
        st.success(f"정답입니다! **{c['he']}**")
    else:
        st.error(f"내 답: {esc(h['ans'])} → 정답: **{c['he']}**" + (" (음은 맞았어요)" if h["eum_ok"] else ""))
    c1, c2 = st.columns(2)
    nxt = c1.button("다음", key=f"he_next_{h['id']}", type="primary", **WIDE)
    accept = not h["ok"] and c2.button("맞게 쓴 것으로 인정", key=f"he_acc_{h['id']}", **WIDE)
    if nxt or accept:
        if h["ok"] or accept:
            h["queue"].pop(0)
            h["known"] += 1
        else:
            _later(h["queue"])
        h["id"] += 1
        h["checked"] = False
        st.rerun()


def _han(s):
    return [ch for ch in s if "㐀" <= ch <= "鿿"]


def ordering(units):
    deck = [(p["hanja"], p["reading"], p["meaning"] + (f" → {p['implication']}" if p.get("implication") else ""))
            for p in E.PASSAGES if p["unit"] in units]
    deck += [(w["h"], w["r"], w["m"] or "") for w in E.WORDS if w["unit"] in units and len(w["h"]) == 4]
    if not deck:
        st.info("선택한 단원에 구절·성어가 없습니다.")
        return
    sig = tuple(sorted(units))
    if ss.get("od", {}).get("sig") != sig:
        order = list(range(len(deck)))
        random.shuffle(order)
        ss.od = {"sig": sig, "queue": order, "known": 0, "total": len(deck), "cur": None, "tap": 0}
    o = ss.od
    st.progress(o["known"] / o["total"], text=f"외운 구절·성어 {o['known']} / {o['total']}")
    if not o["queue"]:
        st.success("모든 구절·성어를 맞췄습니다! 🎉")
        if st.button("처음부터 다시", key="od_reset"):
            ss.pop("od")
            st.rerun()
        return
    hanja, reading, meaning = deck[o["queue"][0]]
    chars = _han(hanja)
    if o["cur"] != o["queue"][0]:
        pool = list(range(len(chars)))
        random.shuffle(pool)
        o.update(cur=o["queue"][0], pool=pool, n=0, miss=0, shown=False, flash=False)
    done = o["n"] >= len(chars)
    with st.container(border=True):
        if not meaning:
            md(reading)
        else:
            md(meaning)
            if done or st.toggle("독음 힌트", key=f"od_hint_{o['cur']}"):
                st.caption(reading)
    built = hanja if done else "".join(chars[:o["n"]]) + " ＿" * (len(chars) - o["n"])
    st.markdown(f"<div class='big'>{built}</div>", unsafe_allow_html=True)
    if not done:
        if o["flash"]:
            st.warning("다음 글자가 아니에요. 다시 골라 보세요.")
            o["flash"] = False
        pick = st.pills("다음 글자를 차례로 고르세요", o["pool"], format_func=lambda i: chars[i],
                        key=f"od_p_{o['cur']}_{o['tap']}")
        if pick is not None:
            o["tap"] += 1
            if chars[pick] == chars[o["n"]]:
                o["pool"].remove(pick)
                o["n"] += 1
            else:
                o["miss"] += 1
                o["flash"] = True
            st.rerun()
        if st.button("정답 보기", key=f"od_show_{o['cur']}_{o['tap']}"):
            o.update(n=len(chars), shown=True)
            st.rerun()
        return
    clean = not o["shown"] and o["miss"] == 0
    if clean:
        st.success("한 번에 맞췄습니다!")
    else:
        st.info("정답을 봤으니 조금 뒤에 다시 나옵니다." if o["shown"] else f"{o['miss']}번 틀렸어요. 조금 뒤에 다시 나옵니다.")
    if st.button("다음", key=f"od_next_{o['cur']}_{o['tap']}", type="primary"):
        if clean:
            o["queue"].pop(0)
            o["known"] += 1
        else:
            _later(o["queue"])
        o["cur"] = None
        o["tap"] += 1
        st.rerun()


def memorize(units):
    how = st.radio("연습 방식", ["따라 쓰기", "훈음 입력", "순서 맞추기"], horizontal=True, key="mem_how",
                   label_visibility="collapsed")
    {"따라 쓰기": tracing, "훈음 입력": typing, "순서 맞추기": ordering}[how](units)


# ───────────────────────── 공부: 퀴즈 ─────────────────────────
def drill(next_q, state_key, on_wrong=None, on_right=None):
    """한 문제씩 풀고 바로 해설을 보는 연습. next_q()는 다음 문제(없으면 None)."""
    stt = ss.setdefault(state_key, {"q": None, "id": 0, "checked": False, "n": 0, "ok": 0})
    if stt["q"] is None:
        stt["q"] = next_q()
        stt["id"] += 1
        stt["checked"] = False
    q = stt["q"]
    if q is None:
        st.info("풀 문제가 없습니다.")
        return
    if stt["n"]:
        st.caption(f"지금까지 {stt['n']}문제 중 {stt['ok']}문제 정답 ({stt['ok'] * 100 // stt['n']}%)")
    st.caption(f"{q['unit']}단원 · {q['label']}" + (f" · {q['src']}" if q.get("src") else ""))
    key = f"{state_key}_{stt['id']}"
    if not stt["checked"]:
        picked = show_q(q, key)
        if st.button("정답 확인", key=key + "_chk", type="primary", disabled=picked is None):
            stt["checked"] = True
            stt["picked"] = picked
            stt["n"] += 1
            if picked == q["answer"]:
                stt["ok"] += 1
                if on_right:
                    on_right(q)
            elif on_wrong:
                on_wrong(q)
            st.rerun()
    else:
        st.markdown(esc(q["stem"]))
        if q.get("big"):
            st.markdown(f"<div class='big'>{q['big']}</div>", unsafe_allow_html=True)
        if q.get("box"):
            with st.container(border=True):
                b = q["box"]
                st.markdown(b if b.startswith("|") else esc(b).replace("\n", "  \n"))
        ok = show_review(q, stt["picked"])
        (st.success if ok else st.error)("정답입니다!" if ok else "틀렸습니다.")
        if st.button("다음 문제", key=key + "_next", type="primary"):
            stt["q"] = None
            st.rerun()


def add_wrong(q):
    w = ss.setdefault("wrong", [])
    if not any(x["stem"] == q["stem"] and x["choices"] == q["choices"] for x in w):
        w.append(q)


def study():
    mode = st.radio("공부 방법", ["단원 정리", "플래시카드", "쓰면서 외우기", "유형별 퀴즈", "오답 다시 풀기"], horizontal=True,
                    key="study_mode", label_visibility="collapsed")
    if mode == "단원 정리":
        no = st.selectbox("단원", E.UNIT_NOS, format_func=lambda n: f"{n}. {E.UNIT_TITLE[n]}", key="sum_unit")
        unit_summary(next(u for u in E.UNITS if u["no"] == no))
        return
    if mode == "오답 다시 풀기":
        wrong = ss.setdefault("wrong", [])
        st.caption(f"오답 노트에 {len(wrong)}문제 (이번 접속 동안만 보관)")

        def nxt():
            return wrong[0] if wrong else None

        def right(q):
            if q in wrong:
                wrong.remove(q)

        def again(q):
            if q in wrong:
                wrong.append(wrong.pop(wrong.index(q)))

        drill(nxt, "redo", on_wrong=again, on_right=right)
        return
    with st.expander("범위·유형 고르기 (기본: 전체)"):
        units = st.multiselect("단원", E.UNIT_NOS, default=E.UNIT_NOS, format_func=lambda n: f"{n}. {E.UNIT_TITLE[n]}",
                               key="st_units") or E.UNIT_NOS
        cats = E.CATEGORIES
        if mode == "유형별 퀴즈":
            cats = st.multiselect("문제 유형", list(E.CATEGORIES), default=list(E.CATEGORIES),
                                  key="st_cats") or list(E.CATEGORIES)
    if mode == "플래시카드":
        flashcards(set(units))
        return
    if mode == "쓰면서 외우기":
        memorize(set(units))
        return
    kinds = [k for c in cats for k in E.CATEGORIES[c]]
    sig = (tuple(units), tuple(cats))
    if ss.get("quiz_sig") != sig:
        ss.quiz_sig = sig
        ss.pop("quiz", None)
    drill(lambda: E.make_question(random.Random(), kinds, units), "quiz", on_wrong=add_wrong)


# ───────────────────────── 모의시험 ─────────────────────────
def my_records():
    return [r for r in S.load()["records"] if r["name"] == ss.name]


def timer(t0):
    try:
        embed(f"""<div id="t" style="font:600 15px sans-serif;color:#7b4fbf;text-align:right"></div>
<script>const t0={int(t0 * 1000)},lim={LIMIT_MIN * 60};function f(){{const r=lim-Math.floor((Date.now()-t0)/1000),
a=Math.abs(r),m=String(Math.floor(a/60)).padStart(2,'0'),c=String(a%60).padStart(2,'0');
document.getElementById('t').textContent=(r>=0?'⏱ 남은 시간 ':'⏰ 시간 초과 +')+m+':'+c;}}f();setInterval(f,1000);</script>""", 26)
    except Exception:
        st.caption(f"제한 시간 {LIMIT_MIN}분")


def start_exam(mode):
    day = today()
    seed = f"daily-{day}" if mode == "daily" else f"rand-{uuid.uuid4().hex[:8]}"
    retry = mode == "daily" and any(r["mode"] == "daily" and r["day"] == day for r in my_records())
    ss.exam = {"id": uuid.uuid4().hex[:12], "mode": mode, "seed": seed, "day": day, "retry": retry,
               "qs": E.make_exam(seed), "t0": time.time(), "result": None}


def grade(ex, answers):
    qs = ex["qs"]
    secs = int(time.time() - ex["t0"])
    by: dict[str, list[int]] = {}
    score = correct = 0
    for q, a in zip(qs, answers):
        c = by.setdefault(KIND2CAT[q["kind"]], [0, 0])
        c[1] += 1
        if a == q["answer"]:
            c[0] += 1
            correct += 1
            score += q["pts"]
        else:
            add_wrong(q)
    rec = {"id": ex["id"], "name": ss.name, "mode": ex["mode"], "day": ex["day"],
           "ts": dt.datetime.now(KST).isoformat(timespec="seconds"), "score": score, "correct": correct,
           "n": len(qs), "secs": secs, "over": secs > LIMIT_MIN * 60, "retry": ex["retry"], "by_cat": by}
    err = None
    try:
        S.add_record(rec)
    except Exception as e:
        err = str(e)
    ex["result"] = {"rec": rec, "answers": answers, "err": err}


def exam():
    ex = ss.get("exam")
    if ex is None:
        st.subheader("모의시험")
        md(f"실제 시험처럼 **5지선다 25문항 · 100점**(문항당 3~5점) · 권장 시간 {LIMIT_MIN}분입니다.\n"
           "제출하면 점수가 가족 순위표에 기록됩니다.")
        done = any(r["mode"] == "daily" and r["day"] == today() for r in my_records())
        c1, c2 = st.columns(2)
        with c1, st.container(border=True):
            st.markdown("**🗓 오늘의 공통 시험**")
            st.caption("오늘은 가족 모두 같은 문제. 첫 응시 점수만 오늘 순위에 반영됩니다.")
            if done:
                st.caption("✅ 오늘 이미 응시함 (다시 보면 연습 기록)")
            if st.button("다시 풀기" if done else "시작", key="start_daily", type="secondary" if done else "primary",
                         **WIDE):
                start_exam("daily")
                st.rerun()
        with c2, st.container(border=True):
            st.markdown("**🎲 랜덤 시험**")
            st.caption("볼 때마다 새 문제. 최고점·평균 순위에 반영됩니다.")
            if st.button("시작", key="start_rand", **WIDE):
                start_exam("random")
                st.rerun()
        return
    if ex["result"] is None:
        st.subheader("🗓 오늘의 공통 시험" if ex["mode"] == "daily" else "🎲 랜덤 시험")
        timer(ex["t0"])
        with st.form("exam_form"):
            for q in ex["qs"]:
                show_q(q, f"ex_{ex['id']}_{q['no']}", number=q["no"], pts=q["pts"])
                st.divider()
            force = st.checkbox("안 푼 문항이 있어도 제출", key=f"force_{ex['id']}")
            sub = st.form_submit_button("제출하고 채점", type="primary", **WIDE)
        if sub:
            answers = [ss.get(f"ex_{ex['id']}_{q['no']}") for q in ex["qs"]]
            blank = [q["no"] for q, a in zip(ex["qs"], answers) if a is None]
            if blank and not force:
                st.warning(f"안 푼 문항: {', '.join(map(str, blank))}번. 풀고 다시 제출하거나 위 체크 후 제출하세요.")
            else:
                grade(ex, answers)
                st.rerun()
        if st.button("시험 그만두기 (기록 안 함)", key="quit_exam"):
            ss.pop("exam")
            st.rerun()
        return
    res = ex["result"]
    rec = res["rec"]
    st.markdown(f"<div class='score'>{rec['score']}점</div>", unsafe_allow_html=True)
    m, s = divmod(rec["secs"], 60)
    st.caption(f"{rec['n']}문항 중 {rec['correct']}문항 정답 · 걸린 시간 {m}분 {s}초"
               + (" · 권장 시간 초과" if rec["over"] else "") + (" · 재응시(연습 기록)" if rec["retry"] else ""))
    if res["err"]:
        st.error(f"점수 저장에 실패했습니다: {res['err']}")
    else:
        st.success("점수가 순위표에 기록되었습니다. 틀린 문제는 '공부 → 오답 다시 풀기'에 담았습니다.")
    st.dataframe(pd.DataFrame([{"유형": k, "정답": v[0], "문항": v[1], "정답률(%)": round(v[0] * 100 / v[1])}
                               for k, v in rec["by_cat"].items()]), hide_index=True, **WIDE)
    st.markdown("#### 문항별 해설")
    for q, a in zip(ex["qs"], res["answers"]):
        ok = a == q["answer"]
        with st.expander(f"{q['no']}번 {'✅' if ok else '❌'} · {q['label']} · {q['pts']}점", expanded=not ok):
            st.markdown(esc(q["stem"]))
            if q.get("big"):
                st.markdown(f"<div class='big'>{q['big']}</div>", unsafe_allow_html=True)
            if q.get("box"):
                b = q["box"]
                st.markdown(b if b.startswith("|") else esc(b).replace("\n", "  \n"))
            show_review(q, a)
    if st.button("새 시험 보기", key="new_exam", type="primary"):
        ss.pop("exam")
        st.rerun()


# ───────────────────────── 순위 ─────────────────────────
MEDAL = {1: "🥇", 2: "🥈", 3: "🥉"}


def ranked(df, cols, asc):
    df = df.sort_values(cols, ascending=asc).reset_index(drop=True)
    df.insert(0, "순위", [MEDAL.get(i + 1, str(i + 1)) for i in range(len(df))])
    return df


def leaderboard():
    c1, c2 = st.columns([4, 1])
    c1.subheader("가족 순위")
    if c2.button("새로고침", key="refresh"):
        S.load.clear()
        st.rerun()
    data = S.load()
    if data.get("error"):
        st.error(f"기록을 불러오지 못했습니다: {data['error']}")
    recs = data["records"]
    if not recs:
        st.info("아직 응시 기록이 없습니다. 첫 모의시험의 주인공이 되어 보세요!")
        return
    df = pd.DataFrame(recs)
    df["retry"] = df.get("retry", False)
    df["retry"] = df["retry"].fillna(False).astype(bool)
    valid = df[~df["retry"]].sort_values("ts")

    st.markdown(f"##### 🗓 오늘의 공통 시험 ({today()})")
    td = valid[(valid["mode"] == "daily") & (valid["day"] == today())]
    if td.empty:
        st.caption("오늘은 아직 아무도 응시하지 않았습니다.")
    else:
        t = ranked(td[["name", "score", "correct", "secs"]], ["score", "secs"], [False, True])
        t["secs"] = t["secs"].map(lambda s: f"{s // 60}분 {s % 60}초")
        st.dataframe(t.rename(columns={"name": "이름", "score": "점수", "correct": "정답 수", "secs": "시간"}),
                     hide_index=True, **WIDE)

    st.markdown("##### 🏆 종합 순위")
    wins: dict[str, int] = {}
    for day, g in valid[valid["mode"] == "daily"].groupby("day"):
        if day == today() or g["name"].nunique() < 2:
            continue
        top = g.sort_values(["score", "secs"], ascending=[False, True]).iloc[0]["name"]
        wins[top] = wins.get(top, 0) + 1
    rows = []
    for name in data["players"]:
        g = valid[valid["name"] == name]
        if g.empty:
            rows.append({"이름": name, "최고점": 0, "평균": 0.0, "응시": 0, "최근": "-", "공통시험 1위": wins.get(name, 0)})
            continue
        rows.append({"이름": name, "최고점": int(g["score"].max()), "평균": round(float(g["score"].mean()), 1),
                     "응시": len(g), "최근": int(g.iloc[-1]["score"]), "공통시험 1위": wins.get(name, 0)})
    st.dataframe(ranked(pd.DataFrame(rows), ["최고점", "평균"], [False, False]), hide_index=True,
                 **WIDE)
    st.caption("최고점이 같으면 평균이 높은 순. 공통 시험 재응시는 순위에서 제외. '공통시험 1위'는 2명 이상 응시한 지난 날짜 기준.")

    st.markdown("##### 📈 점수 추이")
    v = valid.copy()
    v["회차"] = v.groupby("name").cumcount() + 1
    st.line_chart(v.pivot(index="회차", columns="name", values="score"))

    mine = valid[valid["name"] == ss.name]
    if not mine.empty and "by_cat" in mine:
        st.markdown(f"##### 🔍 {ss.name}의 유형별 정답률")
        agg: dict[str, list[int]] = {}
        for bc in mine["by_cat"].dropna():
            for k, (a, b) in bc.items():
                x = agg.setdefault(k, [0, 0])
                x[0] += a
                x[1] += b
        t = pd.DataFrame([{"유형": k, "정답률(%)": round(a * 100 / b), "푼 문항": b} for k, (a, b) in agg.items()])
        st.dataframe(t.sort_values("정답률(%)"), hide_index=True, **WIDE)


def about():
    st.subheader("안내")
    md(f"""**범위** 16 주생활과 어휘(대단원 마무리 포함) · 17 간지 · 18 속담 · 21 날마다 나를 새롭게 · 22 사랑하는 마음으로

**문제** 교과서 내용으로 만든 자동 출제 문항 + 교과서 익힘 문제 + 심화 문항. 형식은 지난 중간고사(5지선다, 〈보기〉 조합형, ㉠㉡ 짝짓기, 옳지 않은 것 고르기)를 따랐습니다.

**순위** 모의시험을 제출하면 기록됩니다. '오늘의 공통 시험'은 날짜마다 가족 모두 같은 문제이고 첫 응시만 인정합니다.

**저장** 현재 저장 방식: {S.backend_name()}

**참고**
- 21단원 익힘 1번('三'의 의미)은 교과서 111쪽 풀이대로 '세 가지'가 정답입니다.
- 87쪽 2번(한자가 아닌 것)은 15단원 내용이라 일반 지식으로 푼 답(대게)입니다.
- 구절의 교훈·심화 문항의 일부 선택지는 교과서 풀이를 바탕으로 새로 만든 문장입니다.""")
    if st.button("응시자 바꾸기", key="switch"):
        for k in ("name", "exam", "quiz", "fc", "he", "od", "redo", "wrong"):
            ss.pop(k, None)
        st.query_params.clear()
        st.rerun()
    st.caption(f"문항 재료: 한자 {len(E.CHARS)}자 · 한자어/성어 {len(E.WORDS)}개 · 구절 {len(E.PASSAGES)}개 · "
               f"설명 문장 {sum(len(g['items']) for g in E.BANK['tf'])}개 · 고정 문항 {len(E.FIXED)}개")


if page == PAGES[0]:
    study()
elif page == PAGES[1]:
    exam()
elif page == PAGES[2]:
    leaderboard()
else:
    about()
