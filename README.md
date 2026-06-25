# 광고 레퍼런스 수집기

메타(페이스북) 광고 라이브러리에서 경쟁사 **활성 광고**를 키워드로 수집하고,
노션 DB에 적재하거나 웹 대시보드(`대시보드.html`)로 한눈에 보는 도구.

수집 항목: 이미지/영상 링크 · 광고 카피 · 게재시작일 · 진료과목 태그 · 라이브러리ID · 상세링크

## 구성

| 파일 | 역할 |
|---|---|
| `collect.py` | 메타 광고 라이브러리에서 광고 수집 → `data/날짜.json` 저장 (Selenium) |
| `notion_push.py` | 수집 결과를 노션 DB에 업로드 (중복 자동 제거) |
| `build_dashboard.py` | `data/*.json` 을 합쳐 화면용 `dashboard_data.js` 생성 |
| `대시보드.html` | 통계 + 이미지 갤러리 + 핀 + 데이터 테이블 화면 (더블클릭으로 열림) |
| `키워드목록.txt` | 수집할 진료과목·키워드 (`진료과목 = 키워드`, `#` 은 주석) |

## 준비물

```
pip install selenium notion-client
```
- Python 3.x, 크롬 브라우저 (Selenium 4.x가 드라이버 자동 설치)

## 사용법

```bash
python collect.py            # 1) 광고 수집
python build_dashboard.py    # 2) 대시보드 데이터 생성
# 3) 대시보드.html 더블클릭해서 확인

python notion_push.py        # (선택) 노션 DB로 업로드
```

## 노션 연동 설정

`노션설정.예시.txt` 를 복사해 **`노션설정.txt`** 로 저장하고 토큰/페이지를 채웁니다.
> `노션설정.txt`, `data/`, `dashboard_data.js` 는 `.gitignore` 로 깃허브에 올라가지 않습니다.
