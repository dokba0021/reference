# -*- coding: utf-8 -*-
"""
메타 광고 라이브러리 수집기 (1차 버전)
- 키워드목록.txt 를 읽어 키워드마다 메타 광고 라이브러리 검색
- 각 광고 카드에서 라이브러리ID/게재시작일/광고주/카피/이미지/영상유무 추출
- 라이브러리ID로 중복 제거(같은 광고가 여러 키워드에 잡히면 과목태그 합침)
- data/날짜.json 으로 저장
- 실패 시 바탕화면 '광고수집_알림.txt' 에 기록
실행:  python collect.py
"""
import time, random, urllib.parse, json, os, sys, traceback
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")   # 윈도우 콘솔(cp949) 한글/기호 출력 보호
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
KW_FILE = os.path.join(HERE, "키워드목록.txt")
DATA_DIR = os.path.join(HERE, "data")
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop")
ALERT_FILE = os.path.join(DESKTOP, "광고수집_알림.txt")

def alert(msg):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n"
    with open(ALERT_FILE, "a", encoding="utf-8-sig") as f:
        f.write(line)
    print("ALERT:", msg)

def load_keywords(path):
    """진료과목 = 키워드 형식 파싱. (과목, 키워드) 목록 반환."""
    out = []
    with open(path, encoding="utf-8-sig") as f:
        for raw in f:
            s = raw.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            cat, kw = s.split("=", 1)
            cat, kw = cat.strip(), kw.strip()
            if cat and kw:
                out.append((cat, kw))
    return out

# 카드 추출 JS (브라우저 안에서 실행)
EXTRACT_JS = r"""
function extractCards(){
  let spans=[], w=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n; while(n=w.nextNode()){ if(/라이브러리 ID/.test(n.textContent)) spans.push(n.parentElement); }
  let cards=[], seen=new Set();
  for(let sp of spans){
    let cur=sp;
    while(cur && cur.querySelectorAll('img,video').length===0) cur=cur.parentElement;
    if(!cur) continue;
    let idMatches=cur.innerText.match(/라이브러리 ID:\s*\d+/g)||[];
    if(idMatches.length!==1) continue;              // 카드 경계 못 잡음 → skip
    let id=(cur.innerText.match(/라이브러리 ID:\s*(\d+)/)||[])[1];
    if(!id || seen.has(id)) continue; seen.add(id);
    let dt=(cur.innerText.match(/(\d{4}\.\s*\d+\.\s*\d+\.)\s*에 게재 시작/)||[])[1]||'';
    let status=/활성/.test(cur.innerText)?'활성':'';
    let lines=cur.innerText.split('\n').map(s=>s.replace(/​/g,'').trim()).filter(s=>s.length);
    let advertiser='', copy='';
    let mi=lines.findIndex(l=>/상세 정보 보기|세부 사항 보기/.test(l));
    if(mi>=0){
      advertiser=lines[mi+1]||'';
      let ci=lines.indexOf('광고', mi+1);
      copy=(ci>=0?lines.slice(ci+1):lines.slice(mi+2)).join('\n');
    }
    let imgs=[...new Set([...cur.querySelectorAll('img')]
              .filter(im=>im.naturalWidth>=200).map(im=>im.src))];
    let vid=cur.querySelector('video');
    cards.push({id, status, start_date:dt, advertiser, copy,
                images:imgs, has_video:!!vid, video_poster: vid?(vid.poster||''):''});
  }
  return cards;
}
return JSON.stringify(extractCards());
"""

def build_url(keyword):
    q = urllib.parse.quote(keyword)
    return ("https://www.facebook.com/ads/library/?active_status=active&ad_type=all"
            f"&country=KR&q={q}&search_type=keyword_unordered&media_type=all")

def detail_url(lib_id):
    return f"https://www.facebook.com/ads/library/?id={lib_id}"

def scroll_and_extract(driver, max_scrolls=8):
    """천천히 스크롤하며 카드가 더 안 늘어날 때까지 로드 후 추출."""
    last = -1
    for i in range(max_scrolls):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(random.uniform(2.0, 3.5))   # 차단 회피용 랜덤 딜레이
        cnt = driver.execute_script(
            "return (document.body.innerText.match(/라이브러리 ID/g)||[]).length;")
        if cnt == last:        # 더 안 늘어나면 종료
            break
        last = cnt
    raw = driver.execute_script(EXTRACT_JS)
    return json.loads(raw)

def main():
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options

    targets = load_keywords(KW_FILE)
    if not targets:
        alert("키워드목록.txt 에서 읽을 키워드가 없습니다.")
        return
    print(f"[키워드 {len(targets)}개] " + ", ".join(k for _, k in targets))

    opts = Options()
    opts.add_argument("--window-size=1280,1100")
    opts.add_argument("--lang=ko-KR")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)

    driver = webdriver.Chrome(options=opts)
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument",
        {"source": "Object.defineProperty(navigator,'webdriver',{get:()=>undefined})"})

    by_id = {}     # lib_id -> 광고 dict (중복 제거 누적)
    try:
        for cat, kw in targets:
            try:
                driver.get(build_url(kw))
                time.sleep(random.uniform(7, 9))   # 첫 렌더 대기
                cards = scroll_and_extract(driver)
                print(f"  - '{kw}' ({cat}): {len(cards)}장")
                for c in cards:
                    lid = c["id"]
                    if lid in by_id:
                        rec = by_id[lid]
                        if cat not in rec["과목태그"]:
                            rec["과목태그"].append(cat)
                        if kw not in rec["매칭키워드"]:
                            rec["매칭키워드"].append(kw)
                    else:
                        by_id[lid] = {
                            "라이브러리ID": lid,
                            "상태": c["status"],
                            "게재시작일": c["start_date"],
                            "광고주": c["advertiser"],
                            "카피": c["copy"],
                            "이미지": c["images"],
                            "영상유무": c["has_video"],
                            "영상썸네일": c["video_poster"],
                            "상세링크": detail_url(lid),
                            "과목태그": [cat],
                            "매칭키워드": [kw],
                        }
                time.sleep(random.uniform(3, 6))   # 키워드 간 간격
            except Exception as e:
                alert(f"키워드 '{kw}' 수집 중 오류: {e}")
    except Exception as e:
        alert(f"수집 전체 실패: {e}\n{traceback.format_exc()}")
    finally:
        driver.quit()

    ads = list(by_id.values())
    os.makedirs(DATA_DIR, exist_ok=True)
    today = f"{datetime.now():%Y-%m-%d}"
    out_path = os.path.join(DATA_DIR, f"{today}.json")
    payload = {
        "수집일시": f"{datetime.now():%Y-%m-%d %H:%M:%S}",
        "키워드수": len(targets),
        "광고수": len(ads),
        "광고목록": ads,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"\n[완료] 광고 {len(ads)}개 저장 → {out_path}")
    if not ads:
        alert("수집된 광고가 0개입니다. 차단/구조변경 의심.")

if __name__ == "__main__":
    main()
