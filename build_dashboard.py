# -*- coding: utf-8 -*-
"""
data/*.json(수집 결과)을 모아 대시보드용 데이터 파일(dashboard_data.js)을 만든다.
- 여러 날짜 파일을 합치고 라이브러리ID로 중복 제거(가장 최근 수집 우선)
- '대시보드.html' 이 이 js를 읽어 화면을 그림(서버 없이 더블클릭으로 열림)
실행:  python build_dashboard.py
"""
import os, sys, glob, json
from datetime import datetime, date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "dashboard_data.js")


def parse_date(kr):
    """'2026. 4. 16.' → date 객체 (실패 시 None)."""
    import re
    m = re.match(r"\s*(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.", kr or "")
    if not m:
        return None
    y, mo, d = (int(x) for x in m.groups())
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def main():
    files = sorted(glob.glob(os.path.join(DATA_DIR, "*.json")))
    if not files:
        print("data/*.json 이 없습니다. 먼저 collect.py 를 실행하세요.")
        return

    merged = {}          # 라이브러리ID -> 광고(가장 최근 수집일 우선)
    today = date.today()
    for fp in files:
        payload = json.load(open(fp, encoding="utf-8"))
        collect_date = (payload.get("수집일시", "")[:10]) or os.path.splitext(os.path.basename(fp))[0]
        for ad in payload.get("광고목록", []):
            lib = ad.get("라이브러리ID")
            if not lib:
                continue
            d = parse_date(ad.get("게재시작일"))
            row = {
                "라이브러리ID": lib,
                "상태": ad.get("상태") or "활성",
                "광고주": ad.get("광고주") or "(광고주 미상)",
                "게재시작일": d.isoformat() if d else "",
                "게재일수": (today - d).days if d else None,
                "카피": ad.get("카피") or "",
                "이미지": ad.get("이미지") or [],
                "영상유무": bool(ad.get("영상유무")),
                "영상썸네일": ad.get("영상썸네일") or "",
                "상세링크": ad.get("상세링크") or "",
                "과목태그": ad.get("과목태그") or [],
                "매칭키워드": ad.get("매칭키워드") or [],
                "수집일": collect_date,
            }
            merged[lib] = row    # 나중(=더 최근) 파일이 덮어씀

    rows = list(merged.values())
    meta = {
        "생성시각": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "오늘": today.isoformat(),
        "총개수": len(rows),
        "데이터파일수": len(files),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("window.AD_META = " + json.dumps(meta, ensure_ascii=False) + ";\n")
        f.write("window.AD_DATA = " + json.dumps(rows, ensure_ascii=False) + ";\n")

    print(f"[완료] 광고 {len(rows)}개 → {os.path.basename(OUT)}  (날짜파일 {len(files)}개 병합)")
    print("→ '대시보드.html' 을 더블클릭해서 여세요.")


if __name__ == "__main__":
    main()
