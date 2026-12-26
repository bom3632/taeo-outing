# 태오 외출 판단 (정적 버전)

오늘·내일 시간별 기온·체감온도·바람·강수확률·미세먼지로 아이 외출
(실내 추천 / 짧은 실외 가능 / 짧은 이동 주의)을 판단하는 모바일 웹페이지입니다.

## 동작 방식

- `index.html` 단일 파일(인라인 CSS/JS, 외부 CDN 없음)을 GitHub Pages로 배포합니다.
- 날씨·미세먼지는 브라우저가 [Open-Meteo](https://open-meteo.com) API를 직접 호출합니다
  (CORS 허용). 서버가 없어도 항상 최신 데이터를 봅니다.
- 위치 프리셋(삼송·여의도·일산·운정)과 Open-Meteo 지오코딩 위치 검색을 제공합니다.
- 판정 기준·준비물 체크·선택 위치는 각 기기의 `localStorage`에만 저장됩니다.

## 기상특보

- 기상청 날씨누리 특보 페이지는 브라우저 직접 호출이 막혀 있어,
  `.github/workflows/warnings.yml`이 30분마다 실행돼 고양시 해당 특보만
  `warnings.json`으로 커밋하고 Pages를 재배포합니다.
- 조회에 실패하면 기존 `warnings.json`을 유지합니다.
- 페이지에서는 특보 파일이 6시간 넘게 오래됐거나 없으면 예보 수치 자체 판정
  "특보 수준" 표시로 대체하고 그 사실을 작게 알립니다.

## 배포

- `main` 브랜치 push 시 `.github/workflows/pages.yml`이 GitHub Pages에 배포합니다.
- 저장소 Settings → Pages → Source를 "GitHub Actions"로 설정해야 합니다
  (워크플로의 `configure-pages` enablement가 자동 활성화를 시도합니다).

## 개인정보

- 정확한 집 주소·단지명 등 개인정보를 포함하지 않습니다. 기본 위치는 동 단위 좌표입니다.
- 수집하는 데이터가 없고, 설정은 기기 안에만 남습니다.
