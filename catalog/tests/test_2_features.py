"""문제 2 회귀 테스트 — 회원가: 고치기 전후 모두 통과해야 하는 지킬 기능.

맞다고 볼 값은 docs/rules-2.md(업무 규칙)로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
각 테스트 바로 위 주석은 harness/CONTRACT-2.md 「지킬 기능」 표의 기능 이름이다.
장바구니의 골드 단가(지금 틀림)는 재현 테스트 C1이 맡으므로, 골드 금액은 목록 · 상세 · 주문에서 본다.
"""

from django.conf import settings
from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier


def won(amount):
    return f"{amount:,}원"


def gold_price(price):
    """P2: 정가 × (100 − 할인율) ÷ 100, 10원 미만 버림."""
    discounted = price * (100 - settings.MEMBER_DISCOUNT_RATES["gold"]) // 100
    return discounted - discounted % 10


class PriceTest(TestCase):
    def setUp(self):
        self.bread = make_category("식빵·하드빵", "bread")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price_everywhere(self):
        for price, quantity in [(4350, 2), (2995, 3)]:  # Given: 정답 데이터셋 한 줄 = 한 행
            with self.subTest(price=price, quantity=quantity):
                product = make_product(f"일반 상품 {price}", self.bread, price=price)
                seen = screen_prices(self.client, product.slug, quantity=quantity, tier="basic")  # When
                # Then: 다섯 곳 모두 정가, 줄 금액 = 정가 × 수량, 배너 없음
                for key in ("list", "detail", "cart_unit", "order_unit"):
                    self.assertEqual(seen[key], won(price), key)
                self.assertEqual(seen["cart_line"], won(price * quantity))
                self.assertEqual(seen["cart_total"], won(price * quantity))
                self.assertEqual(seen["order_total"], won(price * quantity))
                self.assertEqual(seen["banner"], "")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-002
    def test_p1_same_product_gold_gets_member_price(self):
        for price in [4350]:  # Given: 정답 데이터셋 「같은 상품을 골드 등급으로」
            with self.subTest(price=price):
                product = make_product(f"골드 비교 {price}", self.bread, price=price)
                seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")  # When
                self.assertEqual(seen["list"], won(gold_price(price)))  # Then
                self.assertEqual(seen["detail"], won(gold_price(price)))

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_to_10won(self):
        for price in [4350, 5000]:  # Given: 버릴 끝자리가 있는 정가 / 없는 정가
            with self.subTest(price=price):
                product = make_product(f"상품 {price}", self.bread, price=price)
                seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")  # When
                for key in ("list", "detail", "order_unit"):  # Then
                    self.assertEqual(seen[key], won(gold_price(price)), key)

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_order_line_and_total(self):
        cases = [
            ([(4350, 2)], [gold_price(4350) * 2]),
            ([(4350, 2), (5000, 1)], [gold_price(4350) * 2, gold_price(5000) * 1]),
        ]
        for i, (items, line_totals) in enumerate(cases):  # Given: 정답 데이터셋 한 줄 = 한 행
            with self.subTest(items=items):
                products = [make_product(f"주문 {i}-{p}", self.bread, price=p) for p, _ in items]
                # When: 골드로 담아 주문한다
                set_tier(self.client, "gold")
                self.client.post("/cart/clear/")
                for product, (_, quantity) in zip(products, items):
                    self.client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
                page = self.client.post("/order/", follow=True).content.decode("utf-8")
                rows = {r["slug"]: r for r in _rows(page, "data-line")}
                # Then: 줄 금액 = 단가 × 수량, 주문 금액 = 줄 금액의 합
                for product, expected in zip(products, line_totals):
                    self.assertEqual(rows[product.slug]["line_total"], won(expected))
                self.assertEqual(_text(page, "order-total"), won(sum(line_totals)))

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_cart_line_is_unit_times_quantity(self):
        for price, quantity in [(2995, 3)]:  # Given: 일반 등급 장바구니
            with self.subTest(price=price, quantity=quantity):
                product = make_product(f"장바구니 {price}", self.bread, price=price)
                seen = screen_prices(self.client, product.slug, quantity=quantity, tier="basic")  # When
                self.assertEqual(seen["cart_line"], won(price * quantity))  # Then
                self.assertEqual(seen["cart_total"], won(price * quantity))

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_shows_applied_rate(self):
        for rate in [settings.MEMBER_DISCOUNT_RATES["gold"]]:  # Given: 지금 설정의 골드 할인율(10%)
            with self.subTest(rate=rate):
                product = make_product("배너 상품", self.bread, price=4350)
                seen = screen_prices(self.client, product.slug, quantity=1, tier="gold")  # When
                self.assertEqual(seen["banner"], f"골드 회원 {rate}% 할인")  # Then
