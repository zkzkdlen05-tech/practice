"""문제 2 재현 테스트 — 골드 회원 금액이 화면마다 다르다. 고치기 전에는 실패가 정상이다.

맞다고 볼 값은 docs/rules-2.md(업무 규칙)로 계산한 값이다. 지금 화면의 장바구니 단가를 정답으로 옮기지 않았다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report


class MemberPriceProblemTest(TestCase):
    def setUp(self):
        bread = make_category("식빵·하드빵", "bread")
        self.walnut = make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_matches_detail(self):
        # Given: 골드, 호두 깜빠뉴(4,350원) 2개 — 규칙: 4,350 × 90 ÷ 100 = 3,915 → 3,910원, 2개 7,820원
        # When
        seen = screen_prices(self.client, self.walnut.slug, quantity=2, tier="gold")
        # Then
        self.assertEqual(seen["cart_unit"], seen["detail"])
        self.assertEqual(seen["cart_unit"], "3,910원")
        self.assertEqual(seen["cart_total"], seen["order_total"])
        self.assertEqual(seen["cart_total"], "7,820원")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_screens_follow_rate_setting(self):
        # Given: 테스트 안에서만 할인율 15%
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            # When
            report = follow_report(screen_prices(self.client, self.walnut.slug, quantity=2, tier="gold"))
        # Then: 다섯 곳 모두 따른다(5/5)
        not_following = {name: value for name, (ok, value) in report.items() if not ok}
        self.assertEqual(not_following, {}, f"따르지 않는 화면: {not_following}")

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_single_setting_read_no_literals(self):
        # Given: 지금 앱 코드 / When: 설정 참조와 하드코딩을 찾는다
        found = source_report()
        # Then: 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual(len(found["setting_reads"]), 1, found["setting_reads"])
        self.assertEqual(found["literals"], [])
