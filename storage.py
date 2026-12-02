"""점수·참가자 저장소.

Streamlit secrets에 GITHUB_TOKEN, GITHUB_REPO 가 있으면 GitHub 저장소의 별도 브랜치(기본 scores)에
scores.json 으로 영구 저장하고, 없으면 앱 폴더의 scores.json 에 임시 저장한다.
(Streamlit Cloud의 로컬 파일은 앱이 재시작되면 사라진다.)
"""
from __future__ import annotations

import base64
import copy
import json
import time
from pathlib import Path

import requests
import streamlit as st

LOCAL = Path(__file__).parent / "scores.json"
EMPTY = {"players": [], "records": []}
API = "https://api.github.com"


def _cfg():
    try:
        s = st.secrets
        tok, repo = s.get("GITHUB_TOKEN"), s.get("GITHUB_REPO")
        if tok and repo:
            return {"token": tok, "repo": repo, "branch": s.get("GITHUB_BRANCH", "scores"),
                    "path": s.get("GITHUB_PATH", "scores.json")}
    except Exception:
        pass
    return None


def backend_name() -> str:
    return "GitHub(영구 저장)" if _cfg() else "임시 저장(앱 재시작 시 초기화)"


def _norm(d):
    d = d if isinstance(d, dict) else {}
    d.setdefault("players", [])
    d.setdefault("records", [])
    return d


# ── GitHub ──
def _hdr(c):
    return {"Authorization": f"Bearer {c['token']}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"}


def _gh_get(c):
    r = requests.get(f"{API}/repos/{c['repo']}/contents/{c['path']}", params={"ref": c["branch"]},
                     headers=_hdr(c), timeout=15)
    if r.status_code == 404:
        return copy.deepcopy(EMPTY), None
    r.raise_for_status()
    j = r.json()
    return _norm(json.loads(base64.b64decode(j["content"]).decode("utf-8"))), j["sha"]


def _gh_ensure_branch(c):
    r = requests.get(f"{API}/repos/{c['repo']}/git/ref/heads/{c['branch']}", headers=_hdr(c), timeout=15)
    if r.status_code == 200:
        return
    repo = requests.get(f"{API}/repos/{c['repo']}", headers=_hdr(c), timeout=15)
    repo.raise_for_status()
    base = requests.get(f"{API}/repos/{c['repo']}/git/ref/heads/{repo.json()['default_branch']}",
                        headers=_hdr(c), timeout=15)
    base.raise_for_status()
    mk = requests.post(f"{API}/repos/{c['repo']}/git/refs", headers=_hdr(c), timeout=15,
                       json={"ref": f"refs/heads/{c['branch']}", "sha": base.json()["object"]["sha"]})
    if mk.status_code not in (201, 422):
        mk.raise_for_status()


def _gh_put(c, data, sha, msg):
    body = {"message": msg, "branch": c["branch"],
            "content": base64.b64encode(json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")).decode()}
    if sha:
        body["sha"] = sha
    return requests.put(f"{API}/repos/{c['repo']}/contents/{c['path']}", headers=_hdr(c), json=body, timeout=15)


def _gh_mutate(c, fn, msg):
    last = None
    for attempt in range(5):
        data, sha = _gh_get(c)
        fn(data)
        r = _gh_put(c, data, sha, msg)
        if r.status_code in (200, 201):
            return data
        last = r
        if r.status_code in (404, 422) and sha is None:
            _gh_ensure_branch(c)
        time.sleep(0.4 * (attempt + 1))
    raise RuntimeError(f"GitHub 저장 실패: {last.status_code} {last.text[:200]}")


# ── 로컬 ──
def _local_get():
    try:
        return _norm(json.loads(LOCAL.read_text(encoding="utf-8")))
    except Exception:
        return copy.deepcopy(EMPTY)


def _local_mutate(fn):
    data = _local_get()
    fn(data)
    LOCAL.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


# ── 공개 함수 ──
@st.cache_data(ttl=20, show_spinner=False)
def load() -> dict:
    c = _cfg()
    if c:
        try:
            return _gh_get(c)[0]
        except Exception as e:  # 네트워크·권한 오류 시 화면은 계속 동작
            return dict(copy.deepcopy(EMPTY), error=str(e))
    return _local_get()


def _mutate(fn, msg):
    c = _cfg()
    data = _gh_mutate(c, fn, msg) if c else _local_mutate(fn)
    load.clear()
    return data


def add_player(name: str):
    name = name.strip()

    def fn(d):
        if name and name not in d["players"]:
            d["players"].append(name)

    return _mutate(fn, f"player: {name}")


def add_record(rec: dict):
    def fn(d):
        if rec["name"] not in d["players"]:
            d["players"].append(rec["name"])
        if not any(r.get("id") == rec["id"] for r in d["records"]):
            d["records"].append(rec)

    return _mutate(fn, f"score: {rec['name']} {rec['score']}")
