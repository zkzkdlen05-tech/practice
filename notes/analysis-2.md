# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

자료: `docs/request-2.md` · `docs/rules-2.md` · `notes/problems.md` 「요청 2」 · `harness/CONTRACT-2.md` 「문제 기록」 · `harness/results/2/measure-repro.json`
측정 조건: 골드, 호두 깜빠뉴(정가 4,350원) 2개. 잰 값: 목록 3,910 · 상세 3,910 · 장바구니 단가 3,920 / 합계 7,840 · 주문 단가 3,910 / 합계 7,820 · 배너 「골드 회원 10% 할인」.

## 코드 따라가기

| 화면 | 주소 → 코드 | 회원가 계산 (파일:줄) | 할인율을 어디서 읽나 | 끝자리 처리 |
|---|---|---|---|---|
| 목록 | `/products/` → `templates/catalog/product_list.html:22` `member_price` 필터 | `catalog/templatetags/member.py:16-18` | 설정 `MEMBER_DISCOUNT_RATES` | 10원 미만 버림 |
| 상세 | `/products/<slug>/` → `shop_views.product_detail` | `catalog/shop_views.py:17-19` | 설정 | 10원 미만 버림 |
| 장바구니 | `/cart/` → `shop_views.cart_view` | `catalog/shop_views.py:68-70` | **숫자 `0.9` 직접** | **10원 단위 반올림** |
| 주문 | `/order/` → `shop_views.order_create` → `order_complete` | `catalog/shop_views.py:91-92` | **숫자 `0.9` 직접** | 10원 미만 버림 |
| 헤더 배너 | 모든 화면 `templates/base.html:57` → `templates/partials/header_extra.html:11` | 계산 없음 | **문구 「10%」 직접** | — |

설정: `bakery/settings.py:69` `MEMBER_DISCOUNT_RATES = {"basic": 0, "gold": 10}`

## 원인 — 숫자 검산

- 상세: 4,350 × 90 // 100 = 3,915 → 10원 미만 버림 → **3,910원** (잰 값 3,910)
- 장바구니: `Decimal(4350 * 0.9)` = 3915 → `quantize(Decimal("1E1"), ROUND_HALF_UP)` → **3,920원**, × 2 = **7,840원** (잰 값과 같다)
- 주문: `int(4350 * 0.9)` = 3915 → `// 10 * 10` → **3,910원**, × 2 = **7,820원** (잰 값과 같다)
- 부동소수 오차는 원인이 아니다(4350*0.9 = 3915.0, 주문은 같은 0.9로 3,910).
- 구조 문제(G1 · G2): 회원가 계산이 여러 곳에 따로 있고 장바구니 · 주문 · 배너는 설정을 읽지 않는다. 15%로 덮어쓰면 목록 · 상세 2/5만 따라간다.

## 할인율을 15%로 바꾸려면 지금 코드로 → 4곳

1. `bakery/settings.py:69` (설정)
2. `catalog/shop_views.py:70` 장바구니 `0.9`
3. `catalog/shop_views.py:92` 주문 `0.9`
4. `templates/partials/header_extra.html:11` 배너 「10%」

## 고칠 방법 비교 (화면에 보이는 값 · 형식은 그대로)

| | A. 기존 필터 모듈에 모으기 (추천) | B. 새 공용 모듈 `catalog/pricing.py` |
|---|---|---|
| 내용 | `member.py`에 할인율 함수(설정 참조 한 곳)와 회원가 함수. `shop_views.py`의 상세 · 장바구니 · 주문이 이를 부르고, 배너는 할인율 필터로 출력 | 새 파일에 함수를 두고 shop_views · member · context_processors · header_extra가 사용 |
| 수정 파일 수 | 3 | 5 |
| 위험 | 낮음. 규칙대로 맞는 목록 계산을 기준으로 삼아 장바구니 단가만 3,920 → 3,910 | 낮음. 공용 context_processors까지 바뀜 |

## 추천안
A. 바꾸는 파일이 적고, 이미 맞게 동작하는 목록 계산을 기준으로 맞춘다. 테스트 값에 맞춘 분기 · 상수를 넣지 않는다.

## 범위와 영향
- 수정 파일: `catalog/shop_views.py` · `catalog/templatetags/member.py` · `templates/partials/header_extra.html`
- 건드리지 않을 파일: bakery/settings.py(제약 3) · catalog/context_processors.py · catalog/models.py · catalog/views.py · catalog/templatetags/bakery_format.py · templates/base.html · templates/catalog/*.html · reservations/ 전체 · seed · diagnostics · harness/ · 제공 테스트 도구
- 함께 영향받는 화면: `header_extra.html`은 공용 — 홈 · 목록 · 상세 · 장바구니 · 주문 완료 · 픽업 예약 화면의 배너와 회원 등급 선택. `member.py`는 목록 회원가 칸. `shop_views.py`는 상세(문제 1의 상세 별점 포함) · 등급 선택 · 장바구니 · 주문.
- 체크리스트(`notes/keep-2.md`)에 없는 기능: P2~P4, 모든 화면의 회원 등급 선택(새 기능) — 3단계에서 더한다.
