# 기능–코드–테스트 매핑

파일을 고쳤을 때 그 영향 범위의 테스트만 먼저 골라 돌리기 위한 표다. 한 행 = 기능 하나.
규칙은 CLAUDE.md 「공통 규칙」(영향 범위 테스트 선별 · 매핑 유지)과 「이름 규칙」(기능 ID · 테스트 ID)을 따른다.

- 쓰는 법: 바뀐 파일을 「코드」 칸에서 찾아, 그 행들의 「테스트」를 `manage.py test <라벨>`로 먼저 돌린다. 바뀐 파일이 아래 「공용」 목록에 있거나 이 표에 없으면 전부 돌린다. 끝엔 늘 `check.py all`.
- 칸: 기능 ID | 기능 | 코드(파일:함수) | 테스트(테스트 ID → 테스트 이름, 여럿이면 `<br>`) | 검증 기준 번호
- 테스트 칸이 빈 행은 아직 테스트를 만들기 전인 기능이다(ID 검사가 건너뛴다).
- 이 파일은 메인 대화가 적는다. 담당 서브에이전트는 행을 보고로 돌려준다(CLAUDE.md 병렬 처리 규칙 4).

## 공용 — 모든 화면이 실행하는 코드(바뀌면 전부 돌린다)

- `templates/base.html`
- `templates/partials/header_extra.html` (헤더 배너 · 회원 등급 선택)
- `templates/partials/nav_extra.html`
- `catalog/context_processors.py`
- `catalog/templatetags/member.py` (문제 2 수정 뒤 — 헤더 배너가 `discount_rate`를 쓴다)
- `bakery/settings.py`
- `bakery/urls.py`

## 문제 1 — 상품 목록 (CATALOG)

| 기능 ID | 기능 | 코드 | 테스트 | 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list | T-CATALOG-001-FUNC-001 → test_r1_only_active_products | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list | T-CATALOG-002-FUNC-001 → test_r2_order_by_category_then_name<br>T-CATALOG-002-FUNC-002 → test_r2_category_order_is_not_name_order | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names · catalog/views.py:product_list | T-CATALOG-003-FUNC-001 → test_r3_ingredients_three<br>T-CATALOG-003-FUNC-002 → test_r3_ingredients_four<br>T-CATALOG-003-FUNC-003 → test_r3_ingredients_five_unsorted_input | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total · catalog/views.py:product_list | T-CATALOG-004-FUNC-001 → test_r4_stock_sums_open_stores_only<br>T-CATALOG-004-FUNC-002 → test_r4_soldout_and_one_left | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | catalog/models.py:Product.rating_summary · catalog/views.py:product_list | T-CATALOG-005-FUNC-001 → test_r5_average_excludes_hidden_and_rounds_half_up<br>T-CATALOG-005-FUNC-002 → test_r5_single_review_and_no_review | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html · catalog/shop_views.py:product_detail | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list · catalog/models.py:Product | T-CATALOG-007-FUNC-001 → test_r7_stock_change_shows_on_next_request<br>T-CATALOG-007-FUNC-002 → test_r7_review_change_shows_on_next_request | R7 |
| F-CATALOG-008 | 상품 상세의 별점도 목록과 같은 값으로 보인다 | catalog/models.py:Product.rating_summary · catalog/shop_views.py:product_detail · templates/catalog/product_detail.html | T-CATALOG-008-FUNC-001 → test_r8_detail_rating_matches_list | R8 |
| F-CATALOG-009 | 종류를 고르면 그 종류의 상품만 보인다 | catalog/views.py:product_list · catalog/views.py:category_nav | T-CATALOG-009-FUNC-001 → test_r9_category_filter | R9 |
| F-CATALOG-010 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list · catalog/models.py:Product · templates/catalog/product_list.html | T-CATALOG-010-REG-001 → test_g1_query_count_does_not_grow_with_products | G1 |
| F-COMMON-001 | 홈 · 상품 목록 · 종류 선택 · 상품 상세 화면이 열린다 | catalog/views.py · catalog/shop_views.py · catalog/urls.py | T-COMMON-001-FUNC-001 → test_pages_open | (기존 테스트) |

## 문제 2 — 회원가 (PRICING)

- 문제 2 수정 뒤: `catalog/templatetags/member.py`의 `discount_rate` · `member_price`를 목록 · 상세 · 장바구니 · 주문 · 헤더 배너가 함께 쓴다. 이 파일이 바뀌면 문제 2 테스트 전부와 문제 1의 상세 · 목록 테스트를 돌린다. 배너(`header_extra.html`)가 쓰므로 사실상 전부 돌린다.

| 기능 ID | 기능 | 코드 | 테스트 | 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/shop_views.py:order_complete | T-PRICING-001-FUNC-001 → test_p1_basic_tier_sees_list_price_everywhere<br>T-PRICING-001-FUNC-002 → test_p1_same_product_gold_gets_member_price | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/shop_views.py:order_complete | T-PRICING-002-FUNC-001 → test_p2_gold_price_floors_to_10won | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/shop_views.py:order_complete | T-PRICING-003-FUNC-001 → test_p3_order_line_and_total<br>T-PRICING-003-FUNC-002 → test_p3_cart_line_is_unit_times_quantity | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | templates/partials/header_extra.html (공용) · catalog/templatetags/member.py:discount_rate (공용) | T-PRICING-004-FUNC-001 → test_p4_banner_shows_applied_rate | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/shop_views.py:cart_view · catalog/shop_views.py:product_detail · catalog/shop_views.py:order_create | T-PRICING-005-REG-001 → test_c1_cart_unit_matches_detail | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | catalog/templatetags/member.py · catalog/shop_views.py · templates/partials/header_extra.html (공용) · bakery/settings.py (공용) | T-PRICING-006-REG-001 → test_g1_all_screens_follow_rate_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | catalog/templatetags/member.py · catalog/shop_views.py · templates/partials/header_extra.html (공용) | T-PRICING-007-REG-001 → test_g2_single_setting_read_no_literals | G2 |

## 문제 3 — 픽업 예약 (PICKUP)

| 기능 ID | 기능 | 코드 | 테스트 | 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_saves_one_and_notifies | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_hours | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new | T-PICKUP-003-FUNC-001 → test_rp3_two_hours_lead | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new | T-PICKUP-004-FUNC-001 → test_rp4_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_daily_limit | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | reservations/views.py:reservation_new | T-PICKUP-007-FUNC-001 → test_prio_highest_priority_message_only | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new · reservations/models.py:PickupSetting | T-PICKUP-008-REG-001 → test_c1_closed_weekday | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_whole_day | C2 |
| F-COMMON-002 | 픽업 예약 화면이 열린다 | reservations/views.py:reservation_new · reservations/urls.py · templates/reservations/new.html | | (테스트 없음) |
