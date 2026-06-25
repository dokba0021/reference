# -*- coding: utf-8 -*-
"""
수집한 광고(data/날짜.json)를 노션 DB에 업로드.
- 노션설정.txt 에서 토큰 / 부모페이지 읽음 (메모장으로 편집)
- DB가 없으면 부모페이지 안에 표(컬럼 포함)를 자동 생성 → DB ID를 notion_db_id.txt 에 저장
- 라이브러리ID로 중복 체크: 이미 올라간 광고는 건너뜀(매일 돌려도 누적만 됨)
- 실패 시 바탕화면 '광고수집_알림.txt' 에 기록
실행:  python notion_push.py            (오늘 날짜 파일 업로드)
       python notion_push.py 2026-06-24 (특정 날짜 파일 업로드)
"""
import os, sys, re, glob, json
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")   # 윈도우 콘솔(cp949) 한글/기호 출력 보호
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
SETTINGS = os.path.join(HERE, "노션설정.txt")
DBID_FILE = os.path.join(HERE, "notion_db_id.txt")
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop")
ALERT_FILE = os.path.join(DESKTOP, "광고수집_알림.txt")

def alert(msg):
    with open(ALERT_FILE, "a", encoding="utf-8-sig") as f:
        f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    print("ALERT:", msg)

def load_settings():
    if not os.path.exists(SETTINGS):
        return None, None
    token, page = "", ""
    with open(SETTINGS, encoding="utf-8-sig") as f:
        for line in f:
            s = line.strip()
            if s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if k in ("토큰", "token"):
                token = v
            elif k in ("페이지", "page", "부모페이지"):
                page = v
    return token, page

def extract_page_id(s):
    """노션 페이지 URL 또는 ID에서 32자리 ID 추출 → 대시 형식 UUID."""
    m = re.findall(r"[0-9a-fA-F]{32}", s.replace("-", ""))
    if not m:
        return None
    h = m[-1].lower()
    return f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"

def parse_date(kr):
    """'2026. 4. 16.' → '2026-04-16' (실패 시 None)."""
    m = re.match(r"\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.", kr or "")
    if not m:
        return None
    y, mo, d = m.groups()
    return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"

def latest_data_file(arg=None):
    if arg:
        p = os.path.join(DATA_DIR, f"{arg}.json")
        return p if os.path.exists(p) else None
    files = sorted(glob.glob(os.path.join(DATA_DIR, "*.json")))
    return files[-1] if files else None

# 노션 DB 컬럼 정의 — 데이터소스의 기본 제목('Name')을 '광고주'로 바꾸고 나머지 컬럼 추가
SCHEMA_UPDATE = {
    "Name":        {"name": "광고주"},   # 기본 title 컬럼 이름 변경
    "라이브러리ID": {"rich_text": {}},
    "진료과목":     {"multi_select": {}},
    "키워드":       {"multi_select": {}},
    "게재시작일":   {"date": {}},
    "영상":         {"checkbox": {}},
    "이미지수":     {"number": {}},
    "상세링크":     {"url": {}},
    "이미지링크":   {"url": {}},
    "카피":         {"rich_text": {}},
    "수집일":       {"date": {}},
}

def get_data_source(client, parent_page_id):
    """DB(없으면 생성)의 데이터소스 ID를 돌려주고, 컬럼이 없으면 구성한다."""
    db = None
    if os.path.exists(DBID_FILE):
        dbid = open(DBID_FILE, encoding="utf-8").read().strip()
        if dbid:
            try:
                db = client.databases.retrieve(dbid)
            except Exception:
                db = None  # 저장된 DB가 사라졌으면 새로 생성
    if db is None:
        db = client.databases.create(
            parent={"type": "page_id", "page_id": parent_page_id},
            title=[{"type": "text", "text": {"content": "메타 광고 레퍼런스 수집"}}],
        )
        with open(DBID_FILE, "w", encoding="utf-8") as f:
            f.write(db["id"])
        print("새 노션 DB 생성됨:", db["id"])
    dsid = db["data_sources"][0]["id"]
    src = client.data_sources.retrieve(dsid)
    if "라이브러리ID" not in src.get("properties", {}):
        client.data_sources.update(data_source_id=dsid, properties=SCHEMA_UPDATE)
        print("DB 컬럼 구성 완료")
    return dsid

def existing_lib_ids(client, dsid):
    """이미 DB에 올라간 라이브러리ID 집합(중복 방지)."""
    ids, cursor = set(), None
    while True:
        kw = {"data_source_id": dsid, "page_size": 100}
        if cursor:
            kw["start_cursor"] = cursor
        resp = client.data_sources.query(**kw)
        for row in resp["results"]:
            rt = row["properties"].get("라이브러리ID", {}).get("rich_text", [])
            if rt:
                ids.add(rt[0]["plain_text"])
        if resp.get("has_more"):
            cursor = resp["next_cursor"]
        else:
            break
    return ids

def rt(text):
    return [{"type": "text", "text": {"content": (text or "")[:1900]}}]

def ad_to_props(ad, collect_date):
    props = {
        "광고주":      {"title": rt(ad.get("광고주") or "(광고주 미상)")},
        "라이브러리ID": {"rich_text": rt(ad["라이브러리ID"])},
        "진료과목":     {"multi_select": [{"name": t} for t in ad.get("과목태그", [])]},
        "키워드":       {"multi_select": [{"name": k} for k in ad.get("매칭키워드", [])]},
        "영상":         {"checkbox": bool(ad.get("영상유무"))},
        "이미지수":     {"number": len(ad.get("이미지", []))},
        "상세링크":     {"url": ad.get("상세링크") or None},
        "카피":         {"rich_text": rt(ad.get("카피"))},
        "수집일":       {"date": {"start": collect_date}},
    }
    d = parse_date(ad.get("게재시작일"))
    if d:
        props["게재시작일"] = {"date": {"start": d}}
    imgs = ad.get("이미지") or []
    if imgs:
        props["이미지링크"] = {"url": imgs[0]}
    return props

def main():
    token, page = load_settings()
    if not token or not page:
        alert("노션설정.txt 에 토큰/페이지가 비어있습니다. 설정 후 다시 실행하세요.")
        print("→ 노션설정.txt 를 메모장으로 열어 토큰과 페이지를 채워주세요.")
        return
    parent_id = extract_page_id(page)
    if not parent_id:
        alert("노션설정.txt 의 페이지 주소에서 ID를 못 찾음.")
        return

    arg = sys.argv[1] if len(sys.argv) > 1 else None
    data_path = latest_data_file(arg)
    if not data_path:
        alert("업로드할 data/*.json 파일이 없습니다. 먼저 collect.py 실행.")
        return

    payload = json.load(open(data_path, encoding="utf-8"))
    ads = payload.get("광고목록", [])
    collect_date = (payload.get("수집일시", "")[:10]) or f"{datetime.now():%Y-%m-%d}"
    print(f"업로드 대상: {os.path.basename(data_path)} — 광고 {len(ads)}개")

    from notion_client import Client
    client = Client(auth=token)

    try:
        dsid = get_data_source(client, parent_id)
    except Exception as e:
        alert(f"노션 DB 생성/확인 실패: {e}  (통합이 페이지에 연결됐는지 확인)")
        return

    have = existing_lib_ids(client, dsid)
    added, skipped, failed = 0, 0, 0
    for ad in ads:
        if ad["라이브러리ID"] in have:
            skipped += 1
            continue
        try:
            client.pages.create(parent={"type": "data_source_id", "data_source_id": dsid},
                                properties=ad_to_props(ad, collect_date))
            added += 1
        except Exception as e:
            failed += 1
            if failed <= 3:
                print("  업로드 실패:", ad["라이브러리ID"], str(e)[:120])

    print(f"\n[노션 완료] 추가 {added} / 중복건너뜀 {skipped} / 실패 {failed}")
    if failed:
        alert(f"노션 업로드 중 {failed}건 실패 (data {os.path.basename(data_path)})")

if __name__ == "__main__":
    main()
