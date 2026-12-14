"""문제 2 회귀 테스트 — 골드 회원가(harness/CONTRACT-2.md 「지킬 기능」).

고치기 전후 모두 통과해야 한다. 기대 금액은 업무 규칙(docs/rules-2.md)으로 계산한 값이고, 정답 데이터셋은
notes/keep-2.md의 한 줄이 subTest 한 행이다. 지금 화면 값을 베끼지 않았다.

- 새 기능 F-PRICING-008 · 009 · 010은 검증 기준에 번호가 없어 가장 가까운 번호에 묶었다(008 → P2, 009 → P3, 010 → P4).
- 장바구니 단가의 4,350원 경우(3,915 → 3,910)는 알려진 버그라 재현 테스트 C1(test_2_problem.py)이 지킨다.
"""

from django.test import TestCase

from catalog.models import Order
from catalog.tests.factories import make_category, make_product
from catalog.tests.pages import read_rows
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier


class MemberPriceFeatureTest(TestCase):
    def setUp(self):
        self.cat = make_category("깜빠뉴", "campagne", display_order=1)

    def _product(self, price, slug=None):
        return make_product(f"빵{price}", self.cat, price=price, slug=slug or f"p{price}")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price_on_every_screen(self):
        # 입력(등급 · 정가 · 수량) → 화면마다 보이는 값. 같은 상품을 일반 · 골드로 대비하는 짝(4,350원)을 둔다
        rows = [
            ("일반 4,350원 1개", "basic", 4350, 1,
             {"list": "4,350원", "detail": "4,350원", "cart_unit": "4,350원", "order_unit": "4,350원", "banner": ""}),
            # 골드 대비: 4,350 × 90 ÷ 100 = 3,915 → 3,910원 (장바구니 단가는 C1이 지킨다)
            ("골드 4,350원 1개", "gold", 4350, 1,
             {"list": "3,910원", "detail": "3,910원", "order_unit": "3,910원"}),
            # 2,995 × 3 = 8,985원
            ("일반 2,995원 3개", "basic", 2995, 3,
             {"cart_unit": "2,995원", "cart_line": "8,985원", "cart_total": "8,985원", "banner": ""}),
            # 4,350 × 2 = 8,700원
            ("일반 4,350원 2개 주문", "basic", 4350, 2,
             {"order_unit": "4,350원", "order_total": "8,700원", "cart_unit": "4,350원"}),
        ]
        for label, tier, price, quantity, expected in rows:
            with self.subTest(label):
                product = self._product(price, f"p{price}-{tier}-{quantity}")  # Given: 정가 price인 상품
                seen = screen_prices(self.client, product.slug, quantity, tier)  # When: 등급을 고르고 목록 · 상세 · 장바구니 · 주문
                for key, shown in expected.items():  # Then: 화면에 보이는 값
                    self.assertEqual(seen[key], shown, f"{label}: {key} = {seen[key]!r}, 규칙으로는 {shown!r}")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_to_10_won(self):
        # 입력(정가) → 회원가. 버릴 끝자리가 있는 정가와 없는 정가를 함께 둔다
        rows = [
            (4350, "3,910원"),  # 4,350 × 90 ÷ 100 = 3,915 → 3,910
            (5000, "4,500원"),  # 5,000 × 90 ÷ 100 = 4,500
            (2990, "2,690원"),  # 2,990 × 90 ÷ 100 = 2,691 → 2,690
        ]
        for price, shown in rows:
            with self.subTest(price=price):
                product = self._product(price)  # Given: 정가 price
                seen = screen_prices(self.client, product.slug, 1, "gold")  # When: 골드로 목록 · 상세 · 장바구니 · 주문
                self.assertEqual(seen["list"], shown, f"목록 회원가: {seen['list']}")  # Then: 목록 · 상세 · 주문 단가
                self.assertEqual(seen["detail"], shown, f"상세 회원가: {seen['detail']}")
                self.assertEqual(seen["order_unit"], shown, f"주문 단가: {seen['order_unit']}")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_is_unit_times_quantity_and_total_is_sum(self):
        # 입력(정가 · 수량) → 줄 금액 · 합계. 수량 1과 2를 둔다(수량을 곱하지 않는 실수를 잡는다)
        rows = [
            # 4,346 × 90 ÷ 100 = 3,911 → 3,910원, 3,910 × 2 = 7,820원
            ("3,910원 상품 2개", 4346, 2, "3,910원", "7,820원"),
            # 5,000 → 4,500원, 4,500 × 1 = 4,500원
            ("4,500원 상품 1개", 5000, 1, "4,500원", "4,500원"),
        ]
        for label, price, quantity, unit, line in rows:
            with self.subTest(label):
                product = self._product(price, f"p{price}-{quantity}")  # Given: 골드, 정가 price 상품 quantity개
                seen = screen_prices(self.client, product.slug, quantity, "gold")  # When: 장바구니 → 주문
                self.assertEqual(seen["cart_unit"], unit, f"장바구니 단가: {seen['cart_unit']}")  # Then
                self.assertEqual(seen["cart_line"], line, f"장바구니 줄 금액: {seen['cart_line']}")
                self.assertEqual(seen["cart_total"], line, f"장바구니 합계: {seen['cart_total']}")
                self.assertEqual(seen["order_unit"], unit, f"주문 단가: {seen['order_unit']}")
                self.assertEqual(seen["order_total"], line, f"주문 합계: {seen['order_total']}")

        with self.subTest("3,910원 2개 + 4,500원 1개"):
            # Given: 골드, 회원가 3,910원 상품 2개 + 4,500원 상품 1개 → 3,910 × 2 + 4,500 = 12,320원
            a, b = self._product(4346, "mix-a"), self._product(5000, "mix-b")
            set_tier(self.client, "gold")
            self.client.post("/cart/clear/")
            self.client.post(f"/cart/add/{a.slug}/", {"quantity": 2})
            self.client.post(f"/cart/add/{b.slug}/", {"quantity": 1})
            # When: 장바구니를 보고 주문한다
            cart = self.client.get("/cart/").content.decode("utf-8")
            order_page = self.client.post("/order/", follow=True).content.decode("utf-8")
            # Then: 줄 금액과 합계(장바구니 · 주문 완료)
            lines = {r["slug"]: r["line_total"] for r in _rows(order_page, "data-line")}
            self.assertEqual(lines, {"mix-a": "7,820원", "mix-b": "4,500원"}, f"주문 줄 금액: {lines}")
            self.assertEqual(_text(cart, "cart-total"), "12,320원", f"장바구니 합계: {_text(cart, 'cart-total')}")
            self.assertEqual(_text(order_page, "order-total"), "12,320원", f"주문 합계: {_text(order_page, 'order-total')}")

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate_matches_applied_rate(self):
        # 입력(등급, 현재 설정 할인율 10%) → 헤더 배너. 모든 화면에 같은 배너가 보인다. 15%일 때는 G1이 지킨다
        rows = [
            ("gold", "골드 회원 10% 할인"),
            ("basic", ""),  # 일반 등급에는 배너가 없다
        ]
        self._product(4350, "banner-product")
        for tier, banner in rows:
            for path in ("/", "/products/", "/products/banner-product/", "/cart/"):
                with self.subTest(tier=tier, path=path):
                    set_tier(self.client, tier)  # Given: 등급 선택
                    html = self.client.get(path).content.decode("utf-8")  # When: 화면을 연다
                    self.assertEqual(_text(html, "member-banner"), banner, f"{path} 배너: {_text(html, 'member-banner')!r}")  # Then

    # 기능: 상품 목록의 회원가 칸은 골드일 때만 보인다 (P2) · F-PRICING-008 · T-PRICING-008-FUNC-001
    def test_p2_list_member_price_column_only_for_gold(self):
        # 입력(등급) → 목록의 회원가 칸 (새 기능: 업무 규칙에 없는 지금 화면의 구성)
        self._product(4350, "col-product")
        rows = [("basic", None), ("gold", "3,910원")]  # 일반은 칸 없음, 골드는 4,350 × 90 ÷ 100 = 3,915 → 3,910원
        for tier, shown in rows:
            with self.subTest(tier=tier):
                set_tier(self.client, tier)  # Given: 등급 선택
                row = next(r for r in read_rows(self.client.get("/products/").content) if r["slug"] == "col-product")  # When
                self.assertEqual(row.get("member_price"), shown, f"{tier} 회원가 칸: {row.get('member_price')!r}")  # Then

    # 기능: 주문하면 주문이 저장되고 장바구니가 비워진다 (P3) · F-PRICING-009 · T-PRICING-009-INT-001
    def test_p3_order_saved_and_cart_emptied(self):
        # 입력(골드, 정가 4,350원 2개 주문) → 주문 1건 · 줄 금액 7,820원 · 장바구니 비어 있음 (새 기능)
        product = self._product(4350, "order-product")
        set_tier(self.client, "gold")  # Given: 골드, 장바구니에 2개
        self.client.post("/cart/clear/")
        self.client.post(f"/cart/add/{product.slug}/", {"quantity": 2})
        before = Order.objects.count()
        order_page = self.client.post("/order/", follow=True).content.decode("utf-8")  # When: 주문
        cart = self.client.get("/cart/").content.decode("utf-8")
        line = next(r for r in _rows(order_page, "data-line") if r["slug"] == "order-product")
        self.assertEqual(Order.objects.count() - before, 1, "저장된 주문 수")  # Then: 주문 저장 · 금액(3,910 × 2) · 장바구니 비움
        self.assertEqual(line["line_total"], "7,820원", f"주문 완료 줄 금액: {line['line_total']}")
        self.assertEqual(Order.objects.latest("id").total, 7820, "저장된 결제 금액")
        self.assertEqual(_rows(cart, "data-line"), [], "주문 뒤 장바구니에 남은 줄")

    # 기능: 헤더의 등급 선택 상자로 등급을 바꾸면 그 등급으로 화면이 보인다 (P4) · F-PRICING-010 · T-PRICING-010-INT-001
    def test_p4_tier_select_changes_screen(self):
        # 입력(일반 등급 상세 → 골드로 적용) → 같은 상세 화면에 회원가와 배너 (새 기능)
        self._product(4350, "tier-product")
        path = "/products/tier-product/"
        basic = self.client.get(path).content.decode("utf-8")  # Given: 일반 등급의 상세 화면
        self.assertEqual(_text(basic, "list-price"), "4,350원", "일반 등급 상세 정가")
        self.assertEqual(_text(basic, "member-banner"), "", "일반 등급 배너")
        applied = self.client.post("/member/tier/", {"tier": "gold", "next": path}, follow=True)  # When: 골드로 「적용」
        gold = applied.content.decode("utf-8")
        self.assertEqual(applied.redirect_chain[-1][0], path, "적용 뒤 보이는 화면")  # Then: 같은 화면 · 3,910원 · 배너
        self.assertEqual(_text(gold, "member-price"), "3,910원", f"골드 상세 회원가: {_text(gold, 'member-price')}")
        self.assertEqual(_text(gold, "member-banner"), "골드 회원 10% 할인", f"골드 배너: {_text(gold, 'member-banner')}")
