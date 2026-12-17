"""선사 공식 API → docs/data.json (Claude 사용 없음, 코드만)
키는 환경변수(GitHub Secrets)로 받는다. 키가 없는 선사는 건너뛴다."""
import json, os, datetime, urllib.request, concurrent.futures as cf

ALLIANCE = {"HMM":"THE","ONE":"THE","YML":"THE","HAPAG":"THE",
            "COSCO":"OCEAN","EVERGREEN":"OCEAN","OOCL":"OCEAN","CMA":"OCEAN",
            "MSC":"GEMINI","MAERSK":"GEMINI"}
# 2026 기준 얼라이언스 편성은 변동이 있으니 개편 때 이 표만 고치면 됨
ORIGIN = "KRPUS"
US_PORTS = {"USLAX","USLGB","USOAK","USSEA","USTIW","USNYC","USSAV","USCHS",
            "USHOU","USORF","USBAL","USMIA","USMOB","USNOL"}

def http_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def norm_time(s):
    """ISO 문자열 → 'YYYY-MM-DD HH:MM' (없으면 None)"""
    if not s: return None
    return s.replace("T"," ")[:16]

# ---- 선사별 수집기: 키 발급 후 엔드포인트/필드명 확인해 채움 ----
MAERSK_BASE = "https://api.maersk.com"

def maersk_token(consumer_key, secret):
    """OAuth2 client credentials (토큰 유효 2시간, 실행마다 새로 발급)"""
    import urllib.parse
    body = urllib.parse.urlencode({"grant_type":"client_credentials",
        "client_id":consumer_key,"client_secret":secret}).encode()
    req = urllib.request.Request(MAERSK_BASE+"/customer-identity/oauth/v2/access_token",
        data=body, method="POST", headers={"Consumer-Key":consumer_key,
        "Content-Type":"application/x-www-form-urlencoded","Cache-Control":"no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]

def fetch_maersk(consumer_key):
    secret = os.environ.get("MAERSK_CLIENT_SECRET")
    if not secret:
        print("[SKIP] MAERSK: MAERSK_CLIENT_SECRET 없음"); return []
    token = maersk_token(consumer_key, secret)
    headers = {"Authorization":"Bearer "+token, "Consumer-Key":consumer_key}
    # TODO: Ocean Schedules 조회 엔드포인트/응답 필드 문서 확인 후 구현
    #   (KRPUS 출발, US_PORTS 도착 필터 → etd, vessel, voyage, doc_cutoff, cy_cutoff, ports)
    raise NotImplementedError("Maersk 스케줄 엔드포인트 문서 필요")

REGISTRY = {"MAERSK": ("MAERSK_CONSUMER_KEY", fetch_maersk)}

def run_one(name):
    envname, fn = REGISTRY[name]
    key = os.environ.get(envname)
    if not key:
        print(f"[SKIP] {name}: {envname} 없음"); return []
    return fn(key)

def main():
    voyages = []
    with cf.ThreadPoolExecutor(8) as ex:
        futs = {ex.submit(run_one, n): n for n in REGISTRY}
        for fu in cf.as_completed(futs):
            n = futs[fu]
            try:
                for v in fu.result():
                    v["carrier"], v["alliance"] = n, ALLIANCE[n]
                    voyages.append(v)
            except Exception as e:
                print(f"[WARN] {n} 실패: {e}")
    voyages.sort(key=lambda v: v["etd"])
    if not voyages:
        print("수집 0건: 기존 data.json 유지"); return
    out = {"updated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
           "voyages": voyages}
    json.dump(out, open("docs/data.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(voyages)}건 저장")

if __name__ == "__main__":
    main()
