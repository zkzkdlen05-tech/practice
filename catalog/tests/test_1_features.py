"""문제 1 회귀 테스트 — 상품 목록: 고치기 전후 모두 통과해야 하는 지킬 기능.

맞다고 볼 값은 docs/rules-1.md(업무 규칙)로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
각 테스트 바로 위 주석은 harness/CONTRACT-1.md 「지킬 기능」 표의 기능 이름이다.
"""

import re

from django.test import TestCase

from catalog.models import Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


class ListFeatureTest(TestCase):
    def rows(self, url="/products/"):
        return read_rows(self.client.get(url).content)

    def detail_rating(self, product):
        html = self.client.get(f"/products/{product.slug}/").content.decode("utf-8")
        return " ".join(DETAIL_RATING.search(html).group(1).split())

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products(self):
        cake = make_category("케이크", "cake")
        for i in range(5):
            make_product(f"판매 상품 {i}", cake)
        make_product("중지 상품", cake, is_active=False)
        shown = names(self.rows())
        self.assertEqual(len(shown), 5, f"판매 중 5개 + 판매 중지 1개 → 목록 {len(shown)}줄(정답 5줄)")
        self.assertNotIn("중지 상품", shown)

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_order_by_category_then_name(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("호두 롤", cake)
        make_product("우유 식빵", bread)
        make_product("녹차 롤", cake)
        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "우유 식빵"])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_is_not_name_order(self):
        # 종류 이름순(가나다)과 표시 순서가 반대인 경우: 종류 정렬을 빠뜨리면 순서가 달라진다
        late = make_category("가 종류", "late", display_order=2)
        first = make_category("나 종류", "first", display_order=1)
        make_product("가 상품", late)
        make_product("나 상품", first)
        self.assertEqual(names(self.rows()), ["나 상품", "가 상품"])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_three(self):
        cake = make_category("케이크", "cake")
        make_product("재료 3개", cake, ingredients=["버터", "달걀", "밀가루"])
        self.assertEqual(by_name(self.rows())["재료 3개"]["ingredients"], "달걀, 밀가루, 버터")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_four(self):
        cake = make_category("케이크", "cake")
        make_product("재료 4개", cake, ingredients=["호두", "버터", "밀가루", "달걀"])
        self.assertEqual(by_name(self.rows())["재료 4개"]["ingredients"], "달걀, 밀가루, 버터 외 1개")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_five_unsorted_input(self):
        cake = make_category("케이크", "cake")
        make_product("재료 5개", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        self.assertEqual(by_name(self.rows())["재료 5개"]["ingredients"], "달걀, 밀가루, 버터 외 2개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_sums_open_stores_only(self):
        cake = make_category("케이크", "cake")
        main, gangnam, suwon = make_store("본점"), make_store("강남점"), make_store("수원점", is_open=False)
        # 리뷰를 여럿 달아 둔다: 재고와 리뷰를 함께 합치면 합계가 부풀려지는 실수를 잡기 위해서다
        make_product("재고 상품", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 5, 3])
        self.assertEqual(by_name(self.rows())["재고 상품"]["stock"], "7개", "3 + 4 = 7(휴업 매장 10개는 뺀다)")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_soldout_and_one_left(self):
        cake = make_category("케이크", "cake")
        main, closed = make_store("본점"), make_store("수원점", is_open=False)
        make_product("재고 0", cake, stocks=[(main, 0)])
        make_product("재고 1", cake, stocks=[(main, 1)])
        make_product("휴업에만", cake, stocks=[(closed, 5)])
        make_product("재고 행 없음", cake)
        rows = by_name(self.rows())
        self.assertEqual(rows["재고 0"]["stock"], "품절")
        self.assertEqual(rows["재고 1"]["stock"], "1개")
        self.assertEqual(rows["휴업에만"]["stock"], "품절", "휴업 매장 재고 5개만 있으면 영업 재고 0개 → 품절")
        self.assertEqual(rows["재고 행 없음"]["stock"], "품절")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_average_excludes_hidden_and_rounds_half_up(self):
        cake = make_category("케이크", "cake")
        make_product("별점 상품", cake, reviews=[4, 4, 5, 4, (1, True)])
        self.assertEqual(by_name(self.rows())["별점 상품"]["rating"], "4.3 (4)", "(4+4+5+4)/4 = 4.25 → 4.3, 리뷰 4개(숨김 제외)")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review_and_no_review(self):
        cake = make_category("케이크", "cake")
        make_product("리뷰 1개", cake, reviews=[5])
        make_product("리뷰 0개", cake)
        make_product("숨김만", cake, reviews=[(1, True)])
        rows = by_name(self.rows())
        self.assertEqual(rows["리뷰 1개"]["rating"], "5.0 (1)")
        self.assertEqual(rows["리뷰 0개"]["rating"], "리뷰 없음")
        self.assertEqual(rows["숨김만"]["rating"], "리뷰 없음", "보이는 리뷰가 없으면 숨김 리뷰가 있어도 리뷰 없음")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake")
        make_product("링크 상품", cake, slug="cake-001")
        row = by_name(self.rows())["링크 상품"]
        self.assertEqual(row["href"], "/products/cake-001/")
        self.assertEqual(self.client.get(row["href"]).status_code, 200)

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_shows_on_next_request(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        make_product("변경 상품", cake, stocks=[(main, 3), (gangnam, 4)])
        self.assertEqual(by_name(self.rows())["변경 상품"]["stock"], "7개")
        Stock.objects.filter(store=main).update(quantity=8)
        self.assertEqual(by_name(self.rows())["변경 상품"]["stock"], "12개", "본점 3 → 8로 바꾼 뒤: 8 + 4 = 12")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_shows_on_next_request(self):
        cake = make_category("케이크", "cake")
        product = make_product("리뷰 변경", cake, reviews=[4])
        self.assertEqual(by_name(self.rows())["리뷰 변경"]["rating"], "4.0 (1)")
        product.reviews.create(rating=2)
        self.assertEqual(by_name(self.rows())["리뷰 변경"]["rating"], "3.0 (2)", "(4+2)/2 = 3.0, 리뷰 2개")

    # 상품 상세의 별점도 목록과 같은 값으로 보인다
    def test_r8_detail_rating_matches_list(self):
        cake = make_category("케이크", "cake")
        rated = make_product("상세 별점", cake, reviews=[4, 4, 5, 4, (1, True)])
        empty = make_product("상세 리뷰 없음", cake)
        self.assertEqual(self.detail_rating(rated), "4.3 (4)")
        self.assertEqual(self.detail_rating(empty), "리뷰 없음")
        rows = by_name(self.rows())
        self.assertEqual(rows["상세 별점"]["rating"], self.detail_rating(rated))

    # 종류를 고르면 그 종류의 상품만 보인다
    def test_r9_category_filter(self):
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("케이크 A", cake)
        make_product("케이크 B", cake)
        make_product("식빵 A", bread)
        response = self.client.get("/products/?category=cake")
        self.assertEqual(names(read_rows(response.content)), ["케이크 A", "케이크 B"])
        self.assertContains(response, "케이크 (2)")
        self.assertContains(response, "식빵 (1)")
