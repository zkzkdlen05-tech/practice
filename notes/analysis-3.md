# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

- 요청 주소: `/reservations/new/` (POST) → `bakery/urls.py:5` → `reservations/urls.py:8` → `reservations/views.py:reservation_new`(18~84줄)
- 측정: `harness/results/3/measure-repro.json` (5건 중 규칙과 같은 경우 2건: 휴무 요일 0/2, 하루 한도 2/3)
- 조건: 본점 08:00~20:00, 휴무 요일 `closed_weekday = 0`(월요일), 호두 깜빠뉴 본점 한도 12, 지금 2026-12-01(화) 14:00, TIME_ZONE=Asia/Seoul, USE_TZ=True(bakery/settings.py:59,61)

## 따라간 코드
| 파일:줄 | 하는 일 |
|---|---|
| reservations/views.py:30-39 | 입력 해석(매장 · 상품 · 수량 · 날짜 · 시각) |
| reservations/views.py:42 | `pickup_at` = 픽업 날짜 + 시각(서울 시각) |
| reservations/views.py:47-70 | 규칙 판단. 순서 RP5 → RP4 → RP1 → RP2 → RP3 → RP6(제약 1의 우선순위) |
| reservations/views.py:51-52 | RP1 휴무 요일 판단과 안내 |
| reservations/views.py:63-70 | RP6 하루 한도 판단과 안내 |
| reservations/views.py:78-84 | 예약 1건 · 알림 1건 저장, 완료 화면 |
| reservations/models.py:11-14 | `PickupSetting.closed_weekday` — 0=월 … 6=일 |
| reservations/status.py:15-40 | 「예약 현황」 표. 서울 날짜로 묶어 하루 합계(판단에는 안 씀) |

## 원인 1 — 휴무 요일의 요일 번호 방식이 다르다 (RP1)
`reservations/views.py:51` — `int(pickup_date.strftime("%w")) == setting.closed_weekday`
- `%w`는 0=일요일, `closed_weekday`는 0=월요일(models.py:14). 본점은 0.
- 12-07(월): %w=1 ≠ 0 → 통과 → 「예약 완료: 확인 번호 P00001」. 잰 값과 같다.
- 12-06(일): %w=0 == 0 → 휴무로 거절. 안내(52줄)는 `WEEKDAYS[0]`=「월」 → 「선택한 날(월요일)은 본점 휴무일입니다.」. 잰 값과 같다.

## 원인 2 — 하루 한도에 같은 시각의 예약만 더한다 (RP6)
`reservations/views.py:65-68` — `Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)`
- 픽업 일시가 정확히 같은 예약만 더한다. RP6은 그날 하루 합계다.
- 11:00 10개 후 12:00 3개: already=0 → 받음(규칙은 10+3=13>12 → 「남은 수량 2개」). 잰 값과 같다.
- 12:00 2개, 다른 날 10개: 규칙으로도 받음 → 같다.

## 두 증상은 같은 원인인가 — 다르다
원인 1은 요일 번호(51줄, RP1), 원인 2는 한도를 세는 범위(66줄, RP6). 다른 줄 · 다른 규칙이라 하나를 고쳐도 다른 하나는 남는다. 재현 테스트도 C1 · C2로 나뉜다.

## 고칠 방법 비교
| | 안 A: views.py 두 줄만 고친다 | 안 B: 판단을 모델로 옮긴다 |
|---|---|---|
| 내용 | 51줄 `pickup_date.weekday()`로 비교. 66줄 그날(서울 날짜) 하루 범위로 거른다 | `PickupSetting.is_closed_on(date)` · 하루 합계 함수를 models.py에 두고 views.py가 부른다 |
| 수정 파일 수 | 1 | 2 |
| 위험 | 낮음. 안내 문구 · 확인 순서 그대로 | 중간. 라벨 · 현황 표가 같은 파일을 쓴다 |

주의: 하루 경계는 서울 날짜다. 저장은 UTC라 UTC 날짜로 거르면 이른 아침 예약이 전날로 셈해진다. 테스트 값에 맞춘 분기(월요일 · 12개 상수)를 넣지 않는다.

## 추천안
안 A. 파일 1개로 두 원인을 고치고 제약 1~3(순서 · 문구 · 숫자 · 저장)은 건드리지 않는다.

## 범위
- 수정 파일: `reservations/views.py`
- 건드리지 않을 파일: reservations/models.py · status.py · seeding.py · urls.py · templates/ 전체 · bakery/settings.py · catalog/ 전체 · bakery/diagnostics.py · harness/ · reservations/tests/flow.py
- 함께 영향받는 화면: 없음(`reservation_new`는 픽업 예약 화면에서만 쓴다). 같은 화면 아래 「예약 현황」 표에 쌓이는 예약이 달라진다.
- 실행 경로 공유: 예약 화면도 `templates/base.html` → `partials/header_extra.html`(문제 2의 헤더 배너) · `catalog/context_processors.py`를 실행한다. 문제 2가 공용 코드를 바꾸면 예약 화면도 영향을 받는다.
- 체크리스트(`notes/keep-3.md`)에 없는 기능: OK · RP3~RP6 · PRIO · 화면 열림 — 3단계에서 더한다.
