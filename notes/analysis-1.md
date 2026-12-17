# 문제 1 상품 목록 — 원인 분석 (코드는 고치지 않았다)

근거: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「문제 기록」 · `harness/results/1/measure-repro.json` · 직접 연 코드.

## 1. 원인 — 왜 느린가

요청 주소 → 뷰 → 템플릿 → 모델 순서로 따라갔다.

- `/products/` → `catalog/urls.py:9` → `catalog/views.py:27` `product_list`.
- 뷰는 상품만 가져온다: `Product.objects.filter(is_active=True).order_by(...)` (`views.py:29`). 종류 · 재료 · 재고 · 리뷰는 가져오지 않는다. `select_related` · `prefetch_related` · `annotate`가 없다.
- 템플릿 `templates/catalog/product_list.html`이 상품마다(반복문 18~29줄) 값을 **그때그때 조회**한다.

| 상품 1개당 | 코드 | 쿼리 |
|---|---|---|
| 종류 이름 | `product_list.html:20` `product.category.name` (FK를 지연 로딩) | 1 |
| 주요 재료 | `:23` `product.ingredient_names` → `models.py:52` `self.ingredients.order_by("name")` | 1 |
| 재고 | `:24` `product.stock_total` → `models.py:60` `self.stocks.filter(store__is_open=True).aggregate(...)` | 1 |
| 별점(리뷰 없음 판정) | `:27` `product.rating_summary == '리뷰 없음'` → `models.py:66` `self.reviews.filter(...).aggregate(...)` | 1 |
| 별점(화면 글자) | `:27` `{{ product.rating_summary }}` — 같은 속성을 한 번 더 부른다 | 1 |
| 합계 | | **5** |

- 상품 수와 무관한 쿼리: 상품 목록 1 + 종류 필터 숫자(`category_nav`, `views.py:9`) 1 = 2. 종류를 고르면 `get_object_or_404(Category)`(`views.py:33`)가 1개 더 붙어 3.
- 계산: 전체 = 2 + 600 × 5 = **3,002**, 케이크 = 3 + 20 × 5 = **103**, 식빵·하드빵 = 3 + 120 × 5 = **603**. 측정값(3,002 · 103 · 603)과 셋 다 같다 → 원인으로 채택할 수 있다.
- 쿼리 ÷ 상품이 약 5(5.15 · 5.03 · 5.00)인 것도 이 때문이다. 고정분(2~3개)이 상품 수가 적을수록 크게 보일 뿐이다.
- 별점이 서버 쿼리 패턴에서 40번(케이크 20개 × 2)으로 보이는 것도 `rating_summary`를 템플릿이 두 번 부르기 때문이다(1-5의 화면 숫자와 비교할 것).

왜 이런 코드가 규칙(R3~R5)을 지키는 채로 느린가: 세 속성(`ingredient_names` · `stock_total` · `rating_summary`)이 각자 `self.<관계>.filter(...)`로 DB를 다시 묻는다. `.filter()` · `.order_by()`는 미리 가져온 값(prefetch 캐시)을 쓰지 않고 새 쿼리를 보낸다. 그래서 뷰에서 미리 가져와도 모델을 같이 고치지 않으면 쿼리가 줄지 않는다.

## 2. 고치는 방법 두 가지

공통 조건: 화면 값 R1~R7 그대로, 페이지 나누기 금지(제약 1), 화면 결과 저장(캐시) 금지(제약 2 · R7), 요청마다 DB에서 새로 읽는다.

### 방법 A (추천) — 뷰에서 관련 데이터를 한 번에 가져오고, 모델은 가져온 값으로 계산한다

- `views.py` `product_list`: `select_related("category")` + `prefetch_related`로 재료(이름순) · 재고(영업 매장만, `store` 포함) · 리뷰(숨김 제외)를 한 번씩 가져온다. `Prefetch(..., queryset=..., to_attr=...)`를 쓴다.
- `models.py` 세 속성: 미리 가져온 값이 있으면 그 값으로 계산하고, 없으면(상품 상세처럼 미리 가져오지 않은 곳) 지금처럼 DB에 묻는다. 규칙 계산(3개 + 「외 N개」 · 영업 매장 합 · `ROUND_HALF_UP`)은 그대로다. Python `round()`는 쓰지 않는다.
- 템플릿은 안 고쳐도 된다(`rating_summary`를 두 번 불러도 미리 가져온 값이라 쿼리가 없다). 템플릿을 정리하고 싶으면 `{% with %}`로 한 번만 부르게 할 수 있지만 필수는 아니다.
- 예상 쿼리: 상품 1 + 재료 1 + 재고 1 + 리뷰 1 + 종류 필터 숫자 1 = 5개(종류 선택 시 6개). 상품 수와 무관. G1 통과 조건(5개와 25개가 같음 · 8개 이하)을 채운다.
- 수정 파일 2개: `catalog/views.py` · `catalog/models.py`.
- 장점: 재고와 리뷰를 따로 가져와서 JOIN으로 값이 부풀려지는 일(재고 × 리뷰)이 없다. R4 · R5의 계산 방식이 그대로다.
- 주의: 모델 속성이 두 가지 길(미리 가져온 값 · DB 조회)을 갖게 된다. 상세 화면이 계속 DB 조회 길을 타므로 그 길도 테스트로 지켜야 한다.

### 방법 B — DB에서 합계 · 평균까지 계산해 오기(`annotate`)

- `views.py`에서 재고 합 · 리뷰 합 · 리뷰 수를 `annotate(Sum/Count(filter=...))`로 계산하고 재료는 `prefetch_related`, 템플릿 · 모델도 그 값을 쓰게 바꾼다.
- 쿼리는 더 적다(3~4개). 하지만 재고와 리뷰를 같은 쿼리에서 JOIN하면 행이 곱해져 합계가 부풀려진다(예: 재고 합 7 × 리뷰 5행 = 35). `Subquery`로 나눠야 해서 코드가 어렵다.
- 수정 파일 3개: `views.py` · `models.py` · `product_list.html`(칸이 새 값을 읽게 바꿔야 한다).
- 상세 화면의 `rating_summary`도 함께 영향을 받는다.

### 견줌

| 기준 | A | B |
|---|---|---|
| 수정 파일 | 2개 | 3개 |
| 화면 값이 바뀔 위험 | 낮다(규칙 계산이 그대로) | 높다(JOIN 곱 · 반올림) |
| 쿼리 수 | 약 5 | 약 3~4 |
| 제약(페이지 나누기 · 캐시 금지) | 지킨다 | 지킨다 |

추천: **A** — 수정 파일이 적고, 화면 값을 계산하는 방식이 바뀌지 않는다. (채택은 사람이 정한다.)

## 3. 영향 범위 — 바꿀 코드를 쓰는 곳

검색한 결과(앱 코드 `catalog/` · `templates/` · `reservations/` 전체):

| 바꿀 코드 | 쓰는 곳 |
|---|---|
| `Product.ingredient_names` (`models.py:52`) | `templates/catalog/product_list.html:23` 한 곳 |
| `Product.stock_total` (`models.py:60`) | `templates/catalog/product_list.html:24` 한 곳 |
| `Product.rating_summary` (`models.py:66`) | `templates/catalog/product_list.html:27`(2번) · `templates/catalog/product_detail.html:21` |
| `views.product_list` (`views.py:27`) | `catalog/urls.py:9` → 상품 목록. 홈의 종류 링크(`home.html:13`) · 상품 상세의 「목록으로」 링크(`product_detail.html:5`) · 머리글(`base.html:54`)이 이 화면으로 온다(링크만, 코드는 공유하지 않는다) |

- 상품 상세 화면(`shop_views.py:14` `product_detail`)은 `product.rating_summary`를 **미리 가져오지 않은 상품**에 부른다. 그래서 모델 속성은 미리 가져온 값이 없을 때도 지금과 같은 값을 내야 한다 → 함께 영향받는 화면 1곳.
- `catalog/views.py`의 `category_nav` · `home`은 건드리지 않는다. 홈과 목록이 `category_nav`를 함께 쓰므로 그 함수를 바꾸면 홈 화면이 영향을 받는다 → 수정 대상에서 뺀다.
- 목록의 회원가 칸(`product_list.html:21` · `member_price` 필터, 문제 2)과 픽업 예약(문제 3)은 코드가 겹치지 않는다. 건드리지 않는다.

### 체크리스트(`notes/keep-1.md`)에 없어서 더해야 할 기능

현재 `keep-1.md`에는 예시 한 줄(재고 「품절」)만 있다. 아래 기능을 모두 ★로 적어야 한다.

- 판매 중인 상품만 목록에 보인다 (R1)
- 종류 순서대로, 같은 종류 안에서 상품명 가나다순 (R2) — `views.py:29` 정렬. 방법 A에서 같은 줄을 건드리므로 영향 범위에 둔다.
- 주요 재료는 가나다순 3개까지, 더 있으면 「외 N개」 (R3)
- 재고는 영업 중인 매장만 더하고 0이면 「품절」 (R4)
- 별점은 숨김 리뷰를 뺀 평균과 리뷰 수, 없으면 「리뷰 없음」 (R5)
- **상품 상세 화면의 별점도 목록과 같은 값** (R5) — 화면만 봐서는 목록 수정과 상관없어 보이지만 같은 코드(`rating_summary`)를 쓴다.
- 상품명을 누르면 그 상품 상세로 (R6)
- 재고 · 리뷰를 바꾸면 새로 고침에 바로 보인다 (R7) — 캐시를 쓰면 깨지는 기능이다.
- 종류 선택(`?category=`)의 목록과 「케이크 (20)」 숫자 — `product_list`를 바꾸면 이 경로도 같이 돈다.

## 4. 추천안 요약

- 원인: 템플릿 반복문이 상품마다 종류 · 재료 · 재고 · 별점(2번)을 따로 조회한다. 상품 1개에 쿼리 5개.
- 추천: 방법 A.
- 수정 파일: `catalog/views.py` · `catalog/models.py`
- 건드리지 않을 파일: `templates/catalog/product_list.html`(선택 사항) · `catalog/shop_views.py` · `catalog/context_processors.py` · `catalog/templatetags/` · `reservations/` · 테스트와 `harness/` · seed
- 함께 영향받는 화면: 상품 상세(별점)
