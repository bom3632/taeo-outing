#!/usr/bin/env python3
"""기상청 날씨누리 동네예보(키 불필요)에서 고양시 삼송동 시간별 강수·적설을 뽑아 kma.json으로 저장한다.

소스(2026-12-26 확인): 날씨누리 메인 페이지가 쓰는 동네예보 조각
  GET https://www.weather.go.kr/w/wnuri-fct2021/main/digital-forecast.do
      ?code=4128157600(삼송1동)&unit=m/s&hr1=Y&lat=37.649&lon=126.893
응답 HTML 안에 `const rawDailyItems = [...]` JSON이 들어 있고,
날짜별 items에 시간별 pty(강수형태)·pop(강수확률)·pcp(1시간 강수량 mm)·
sno(1시간 신적설 cm)가 있다. pcp/sno는 구간 문자열이다:
  '-' 없음, '~0.5' 0.5 미만, '0.5~1.0', '1.0~' 이상 등.
실패하면 기존 kma.json을 건드리지 않고 종료 코드 1을 반환한다.
내용이 같아도 fetchedAt이 2시간 이상 오래됐으면 fetchedAt만 갱신한다.
"""
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

DONG_CODE = "4128157600"  # 고양시 덕양구 삼송1동 (격자 58,129)
URL = "https://www.weather.go.kr/w/wnuri-fct2021/main/digital-forecast.do?" + urllib.parse.urlencode(
    {"code": DONG_CODE, "unit": "m/s", "hr1": "Y", "lat": 37.649, "lon": 126.893})
OUT = "kma.json"
KST = timezone(timedelta(hours=9))
REFRESH_AFTER = timedelta(hours=2)


def fetch_html() -> str:
    req = urllib.request.Request(URL, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
        "Referer": "https://www.weather.go.kr/w/index.do",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


def parse_range(v) -> tuple[float, float]:
    """'~0.5' -> (0, 0.5), '0.5~1.0' -> (0.5, 1.0), '-' -> (0, 0), '2' -> (2, 2)"""
    if v is None:
        return (0.0, 0.0)
    s = str(v).strip()
    if s in ("", "-"):
        return (0.0, 0.0)
    if "~" in s:
        lo, hi = s.split("~", 1)
        lo_f = float(lo) if lo.strip() else 0.0
        hi_f = float(hi) if hi.strip() else lo_f  # '30.0~'는 하한만 확정
        return (lo_f, hi_f)
    f = float(s)
    return (f, f)


def parse(html: str) -> dict:
    marker = "const rawDailyItems = "
    i = html.find(marker)
    if i < 0:
        raise ValueError("rawDailyItems를 찾지 못함")
    raw, _ = json.JSONDecoder().raw_decode(html[i + len(marker):])
    days = {}
    for day in raw[:3]:  # 오늘·내일·모레까지만
        date = day.get("date")
        if not date:
            continue
        hours = []
        for it in day.get("items", []):
            m = re.match(r"(\d+)시", str(it.get("time", "")))
            if not m:
                continue
            pcp_min, pcp_max = parse_range(it.get("pcp"))
            sno_min, sno_max = parse_range(it.get("sno"))
            try:
                pop = float(it.get("pop"))
            except (TypeError, ValueError):
                pop = None
            hours.append({
                "hour": int(m.group(1)),
                "pty": it.get("pty") or 0,
                "pop": pop,
                "pcpMin": pcp_min, "pcpMax": pcp_max,
                "snoMin": sno_min, "snoMax": sno_max,
                "weather": it.get("weatherText"),
            })
        if hours:
            days[date] = {"hours": hours}
    if not days:
        raise ValueError("날짜별 예보가 비어 있음")
    return {
        "region": "고양시 삼송동",
        "dongCode": DONG_CODE,
        "fetchedAt": datetime.now(KST).isoformat(timespec="seconds"),
        "source": "기상청 날씨누리 동네예보",
        "days": days,
    }


def content_of(data: dict) -> dict:
    return {k: v for k, v in data.items() if k != "fetchedAt"}


def load_existing() -> dict | None:
    try:
        with open(OUT, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def should_write(existing: dict | None, data: dict, now: datetime) -> bool:
    if existing is None:
        return True
    if content_of(existing) != content_of(data):
        return True
    try:
        fetched = datetime.fromisoformat(existing["fetchedAt"])
    except Exception:
        return True
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=KST)
    return now - fetched >= REFRESH_AFTER


def main() -> int:
    try:
        data = parse(fetch_html())
    except Exception as e:  # 실패 시 기존 파일 유지
        print(f"기상청 동네예보 조회/파싱 실패, 기존 파일 유지: {e}", file=sys.stderr)
        return 1
    if not should_write(load_existing(), data, datetime.now(KST)):
        print("기상청 예보 변경 없고 fetchedAt도 최근이라 기존 파일 유지")
        return 0
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({k: data[k] for k in ("region", "fetchedAt", "source")}, ensure_ascii=False),
          "날짜:", ", ".join(data["days"].keys()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
