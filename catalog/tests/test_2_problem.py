"""문제 2 재현 테스트 — 골드 회원 금액이 화면마다 다르다(harness/CONTRACT-2.md 「재현 테스트」).

기대값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
고치기 전에는 실패하는 것이 맞다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report


class MemberPriceProblemTest(TestCase):
    def setUp(self):
        bread = make_category("깜빠뉴", "campagne", display_order=1)
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_price_equals_detail_member_price(self):
        # P2: 4,350 × 90 ÷ 100 = 3,915 → 10원 미만 버림 → 3,910원 / P3: 3,910 × 2 = 7,820원
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")

        self.assertEqual(seen["detail"], "3,910원", f"상세 회원가: {seen['detail']}")
        self.assertEqual(seen["cart_unit"], "3,910원", f"장바구니 단가: {seen['cart_unit']}")
        self.assertEqual(seen["cart_line"], "7,820원", f"장바구니 줄 금액: {seen['cart_line']}")
        self.assertEqual(seen["cart_total"], "7,820원", f"장바구니 합계: {seen['cart_total']}")
        self.assertEqual(seen["order_total"], seen["cart_total"], "주문 금액이 장바구니 합계와 다르다")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_follow_rate_setting_on_five_screens(self):
        # Given: 테스트 안에서만 할인율을 15%로 덮어쓴다(bakery/settings.py는 그대로)
        # 규칙: 4,350 × 85 ÷ 100 = 3,697.5 → 10원 미만 버림 → 3,690원, 배너 「골드 회원 15% 할인」
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            # When: 골드로 호두 깜빠뉴 2개를 목록 · 상세 · 장바구니 · 주문까지 따라 본다
            report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))
        # Then: 다섯 화면이 모두 15%를 따른다
        for screen, (follows, shown) in report.items():
            with self.subTest(screen=screen):
                self.assertTrue(follows, f"{screen}이 설정(15%)을 따르지 않는다: {shown}")

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_read_from_one_setting_no_hardcode(self):
        # Given/When: 앱 코드(catalog/*.py · templates/*.html)를 훑는다
        found = source_report()
        # Then: 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual(len(found["setting_reads"]), 1, f"설정 참조 {len(found['setting_reads'])}곳: {found['setting_reads']}")
        self.assertEqual(len(found["literals"]), 0, f"하드코딩 {len(found['literals'])}곳: {found['literals']}")
