# 한문 기말 대비 앱

중학교 한문 16·17·18·21·22단원 시험 준비용 Streamlit 앱입니다.

- 공부: 단원 정리, 플래시카드, 쓰면서 외우기(따라 쓰기·훈음 입력·순서 맞추기), 유형별 퀴즈(즉시 해설), 오답 다시 풀기
- 모의시험: 5지선다 25문항 100점. 오늘의 공통 시험(가족 모두 같은 문제) / 랜덤 시험
- 순위: 오늘의 공통 시험 순위, 종합 순위(최고점·평균), 점수 추이, 내 유형별 정답률

## 배포 (GitHub → Streamlit Community Cloud)

1. GitHub에 새 저장소를 만들고 이 폴더의 파일을 그대로 올립니다. `app.py`가 최상위에, `data/` 폴더가 그 옆에 있어야 합니다. (`.streamlit/config.toml`은 색상 설정이라 없어도 동작합니다.)
2. share.streamlit.io 에서 새 앱을 만들고 저장소, 브랜치(main), 메인 파일 `app.py`를 지정해 배포합니다.
3. 만들어진 주소를 가족에게 공유합니다. 처음 접속해 이름을 등록하면 다음부터 이름 버튼으로 들어갑니다.

## 순위 기록 영구 저장 (권장)

Streamlit Cloud는 앱이 잠들었다 깨면 앱 안의 파일이 지워집니다. 아래 설정을 하면 점수가 GitHub 저장소의 `scores` 브랜치(`scores.json`)에 저장되어 유지됩니다. 브랜치는 앱이 자동으로 만듭니다.

1. GitHub에서 fine-grained 개인 액세스 토큰을 만듭니다. 대상은 이 저장소 하나, 권한은 Contents: Read and write.
2. Streamlit 앱 설정의 Secrets에 아래를 넣습니다.

```toml
GITHUB_TOKEN = "github_pat_..."
GITHUB_REPO = "내아이디/저장소이름"
# APP_PIN = "1234"   # 선택: 가족 비밀번호
```

설정하지 않으면 임시 저장으로 동작합니다(앱 재시작 시 기록 초기화).

## 로컬 실행

```
pip install -r requirements.txt
streamlit run app.py
```

## 내용 고치기

- `data/hanja_data.json`: 교과서 내용(구절, 단어, 새 한자, 교과서 문제)
- `data/bank.json`: 설명 문장(○/✕), 심화 문항, 바른 말 예문, 구절의 교훈
- `engine.py`의 `BLUEPRINT`: 모의시험 문항 구성과 배점
