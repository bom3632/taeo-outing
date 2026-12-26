#!/usr/bin/env python3
"""기상청 날씨누리 특보 페이지에서 고양시에 발효 중인 기상특보를 뽑아 warnings.json으로 저장한다.

페이지 구조(2026-12-26 확인):
  <p class="txt"><span><strong>발표시각 </strong>: 2026년 12월 26일(토) 10:00</span></p>
  <p class="txt"><span><strong>발효시각 </strong>: 2026년 12월 26일(토) 12:00 이후</span></p>
  ... <div class="paragraph"><p class="tit">o 한파주의보 : 경기도(광명, ..., 고양, ...), 서울, ...<br />o ...</p>
예비특보 탭이 뒤에 이어지므로 첫 번째 '특보 내용' 블록만 파싱한다.
실패하면 기존 warnings.json을 건드리지 않고 종료 코드 1을 반환한다.
내용이 같아도 기존 fetchedAt이 2시간 이상 오래됐으면 fetchedAt만 갱신해
저장한다(페이지가 6시간 지난 특보를 오래된 것으로 버리지 않도록).
내용이 같고 fetchedAt이 최근이면 파일을 건드리지 않는다(불필요한 커밋 방지).
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://www.weather.go.kr/w/wnuri-fct2021/main/warning.do"
REGION = "고양"          # 특보 지역 목록에 쓰이는 이름
PROVINCE = "경기도"      # 도 전체 발효 시 고양시도 포함
OUT = "warnings.json"
KST = timezone(timedelta(hours=9))
REFRESH_AFTER = timedelta(hours=2)  # 내용이 같아도 이만큼 지나면 fetchedAt 갱신


def fetch_html() -> str:
    req = urllib.request.Request(URL, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


def applies(region_list: str) -> bool:
    # '고양'이 독립 지역 토큰으로 등장하는지 (앞뒤가 한글이면 다른 지명)
    if re.search(r"(?<![가-힣])" + REGION + r"(?![가-힣])", region_list):
        return True
    # '경기도' 전체 발효(괄호로 세부 지역을 한정하지 않은 경우)
    if re.search(PROVINCE + r"(?!\()", region_list):
        return True
    return False


def parse(html: str) -> dict:
    issued = re.search(r"발표시각\s*</strong>\s*:\s*([^<]+)", html)
    effective = re.search(r"발효시각\s*</strong>\s*:\s*([^<]+)", html)
    # 첫 번째 특보 내용 블록만 (뒤쪽은 예비특보)
    block = re.search(r"특보 내용</h3>(.*?)</div>\s*</div>", html, re.S)
    if not block:
        raise ValueError("특보 내용 블록을 찾지 못함")
    text = re.sub(r"<br\s*/?>", "\n", block.group(1))
    text = re.sub(r"<[^>]+>", "", text)
    warnings = []
    for line in text.splitlines():
        m = re.match(r"\s*o\s+([가-힣]+?)(주의보|경보)\s*:\s*(.+)", line)
        if not m:
            continue
        wtype, level, regions = m.group(1), m.group(2), m.group(3)
        if applies(regions):
            warnings.append({"type": wtype, "level": level})
    return {
        "region": "고양시",
        "issuedAt": issued.group(1).strip() if issued else None,
        "effectiveAt": effective.group(1).strip() if effective else None,
        "fetchedAt": datetime.now(KST).isoformat(timespec="seconds"),
        "source": "기상청 날씨누리",
        "warnings": warnings,
    }


def content_of(data: dict) -> dict:
    """fetchedAt을 뺀 내용 부분만 추린다."""
    return {k: v for k, v in data.items() if k != "fetchedAt"}


def load_existing() -> dict | None:
    try:
        with open(OUT, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def fetched_age(existing: dict, now: datetime) -> timedelta | None:
    """기존 fetchedAt이 now 기준 얼마나 오래됐는지. 읽을 수 없으면 None."""
    try:
        fetched = datetime.fromisoformat(existing["fetchedAt"])
    except Exception:
        return None
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=KST)
    return now - fetched


def should_write(existing: dict | None, data: dict, now: datetime) -> bool:
    if existing is None:
        return True
    if content_of(existing) != content_of(data):
        return True
    age = fetched_age(existing, now)
    return age is None or age >= REFRESH_AFTER


def main() -> int:
    try:
        data = parse(fetch_html())
    except Exception as e:  # 실패 시 기존 파일 유지
        print(f"특보 조회/파싱 실패, 기존 파일 유지: {e}", file=sys.stderr)
        return 1
    if not should_write(load_existing(), data, datetime.now(KST)):
        print("특보 내용 변경 없고 fetchedAt도 최근이라 기존 파일 유지")
        return 0
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
