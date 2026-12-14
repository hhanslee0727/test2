"""문제 1 회귀 테스트 — 상품 목록의 지킬 기능(harness/CONTRACT-1.md 「지킬 기능」 R1~R7).

기대값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
데이터는 notes/keep-1.md 「정답 데이터셋」대로 만든다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

ROW_COUNT = re.compile(r'id="row-count">\s*(.*?)\s*</span>', re.S)
DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)
DETAIL_TITLE = re.compile(r'<h1 id="product-name">(.*?)</h1>', re.S)


def _text(pattern, html):
    found = pattern.search(html.decode("utf-8") if isinstance(html, bytes) else html)
    return " ".join(found.group(1).split()) if found else None


class ProductListFeatureTest(TestCase):
    def rows(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, f"{url} 응답 코드 {response.status_code}")
        return read_rows(response.content), response.content

    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_listed(self):
        cake = make_category("케이크", "cake", display_order=1)
        for i in range(1, 6):
            make_product(f"판매 상품 {i}", cake)
        make_product("판매 중지 상품", cake, is_active=False)

        rows, _ = self.rows()

        self.assertEqual(len(rows), 5, f"판매 중 5개 + 판매 중지 1개 → 5줄이어야 하는데 {len(rows)}줄")
        self.assertNotIn("판매 중지 상품", names(rows))

    # 판매 중인 상품만 목록에 보인다
    def test_r1_row_count_matches_active_products(self):
        """제목 옆 상품 수 「N개」도 판매 중인 상품만 센다(영향 범위의 새 기능)."""
        cake = make_category("케이크", "cake", display_order=1)
        for i in range(1, 6):
            make_product(f"판매 상품 {i}", cake)
        make_product("판매 중지 상품", cake, is_active=False)

        _, html = self.rows()

        self.assertEqual(_text(ROW_COUNT, html), "5개", "판매 중 5개 + 판매 중지 1개 → 제목 옆 「5개」")

    # 판매 중인 상품만 목록에 보인다
    def test_r1_category_filter_shows_only_that_category(self):
        """종류를 고르면(?category=) 그 종류의 판매 중인 상품만 보인다(영향 범위의 새 기능)."""
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("녹차 롤", cake)
        make_product("호두 롤", cake)
        make_product("단종 롤", cake, is_active=False)
        make_product("우유 식빵", bread)

        rows, html = self.rows("/products/?category=cake")

        self.assertEqual(names(rows), ["녹차 롤", "호두 롤"], "케이크 판매 중 2개만, 판매 중지 · 식빵 제외")
        self.assertEqual(_text(ROW_COUNT, html), "2개", "케이크 판매 중 2개 → 제목 옆 「2개」")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_order_by_category_then_name(self):
        """종류 칸에 그 상품의 종류 이름이 보이는 것(영향 범위의 새 기능)도 함께 본다."""
        bread = make_category("식빵", "bread", display_order=2)  # 종류 이름순(식 < 케)과 표시 순서가 반대
        cake = make_category("케이크", "cake", display_order=1)
        make_product("호두 롤", cake)  # 등록 순서도 정답 순서와 다르게
        make_product("가지 식빵", bread)  # 상품명만으로 정렬하면 맨 앞에 온다
        make_product("녹차 롤", cake)

        rows, _ = self.rows()

        self.assertEqual(names(rows), ["녹차 롤", "호두 롤", "가지 식빵"],
                         "종류 순서(케이크 1 → 식빵 2), 같은 종류 안 가나다순(녹 < 호)")
        self.assertEqual([row["category"] for row in rows], ["케이크", "케이크", "식빵"])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_sorted_and_limited(self):
        cake = make_category("케이크", "cake", display_order=1)
        make_product("재료 셋", cake, ingredients=["설탕", "버터", "밀가루"])  # 가나다순과 반대로 넣는다
        make_product("재료 넷", cake, ingredients=["호두", "우유", "달걀", "귤"])

        rows = by_name(self.rows()[0])

        self.assertEqual(rows["재료 셋"]["ingredients"], "밀가루, 버터, 설탕", "재료 3개 → 줄이지 않고 3개 모두")
        self.assertEqual(rows["재료 넷"]["ingredients"], "귤, 달걀, 우유 외 1개", "재료 4개 → 가나다순 3개 + 「외 1개」")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_open_stores_only(self):
        cake = make_category("케이크", "cake", display_order=1)
        main, gangnam = make_store("본점"), make_store("강남점")
        suwon = make_store("수원점", is_open=False)
        make_product("재고 0", cake, stocks=[(main, 0)])
        make_product("재고 1", cake, stocks=[(main, 1)])
        make_product("휴업 섞임", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 5])
        make_product("휴업만", cake, stocks=[(suwon, 5)])

        rows = by_name(self.rows()[0])

        self.assertEqual(rows["재고 0"]["stock"], "품절", "영업 매장 재고 0 → 「품절」")
        self.assertEqual(rows["재고 1"]["stock"], "1개", "영업 매장 재고 1 → 「1개」")
        self.assertEqual(rows["휴업 섞임"]["stock"], "7개", "본점 3 + 강남점 4 (휴업 수원점 10 제외) → 「7개」")
        self.assertEqual(rows["휴업만"]["stock"], "품절", "휴업 매장에만 5 → 영업 매장 합 0 → 「품절」")

    def _rating_products(self):
        cake = make_category("케이크", "cake", display_order=1)
        return {
            "4.3 (4)": make_product("별점 올림", cake, reviews=[4, 4, 5, 4, (1, True)]),  # 17 ÷ 4 = 4.25 → 4.3
            "2.3 (3)": make_product("별점 버림", cake, reviews=[2, 2, 3]),  # 7 ÷ 3 = 2.33 → 2.3
            "리뷰 없음": make_product("리뷰 0개", cake),
            "5.0 (1)": make_product("리뷰 1개", cake, reviews=[5]),
        }, make_product("숨김만", cake, reviews=[(5, True)])

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_in_list(self):
        expected, hidden_only = self._rating_products()

        rows = by_name(self.rows()[0])

        for answer, product in expected.items():
            with self.subTest(product=product.name):
                self.assertEqual(rows[product.name]["rating"], answer)
        self.assertEqual(rows[hidden_only.name]["rating"], "리뷰 없음", "숨김 리뷰만 → 보이는 리뷰 0 → 「리뷰 없음」")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_in_detail(self):
        """상품 상세의 리뷰 머리 별점도 같은 규칙이다(함께 영향받는 화면)."""
        expected, hidden_only = self._rating_products()

        for answer, product in list(expected.items()) + [("리뷰 없음", hidden_only)]:
            with self.subTest(product=product.name):
                response = self.client.get(f"/products/{product.slug}/")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(_text(DETAIL_RATING, response.content), answer)

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake", display_order=1)
        make_product("딸기 케이크", cake, slug="cake-001")
        make_product("초코 케이크", cake, slug="cake-002")

        rows = by_name(self.rows()[0])

        for name, href in [("딸기 케이크", "/products/cake-001/"), ("초코 케이크", "/products/cake-002/")]:
            with self.subTest(product=name):
                self.assertEqual(rows[name]["href"], href)
                response = self.client.get(href)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(_text(DETAIL_TITLE, response.content), name)

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_shows_next_request(self):
        cake = make_category("케이크", "cake", display_order=1)
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("재고 변경", cake, stocks=[(main, 3), (gangnam, 4)])

        self.assertEqual(by_name(self.rows()[0])["재고 변경"]["stock"], "7개", "바꾸기 전 3 + 4 → 「7개」")
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        self.assertEqual(by_name(self.rows()[0])["재고 변경"]["stock"], "12개", "본점 3 → 8로 바꾼 뒤 8 + 4 → 「12개」")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_shows_next_request(self):
        cake = make_category("케이크", "cake", display_order=1)
        product = make_product("리뷰 변경", cake, reviews=[4, 4, 5, 4])

        self.assertEqual(by_name(self.rows()[0])["리뷰 변경"]["rating"], "4.3 (4)", "바꾸기 전 17 ÷ 4 = 4.25 → 「4.3 (4)」")
        Review.objects.create(product=product, rating=1)
        self.assertEqual(by_name(self.rows()[0])["리뷰 변경"]["rating"], "3.6 (5)", "1점 추가 뒤 18 ÷ 5 = 3.6 → 「3.6 (5)」")
