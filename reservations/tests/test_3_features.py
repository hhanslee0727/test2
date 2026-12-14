"""문제 3 회귀 테스트 — 픽업 예약에서 고친 뒤에도 그대로여야 하는 기능(harness/CONTRACT-3.md 「지킬 기능」).

기대값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
공통 조건: 본점 08:00~20:00 월요일 휴무, 호두 깜빠뉴, 지금 = 2026-12-01(화) 14:00 서울 시각.
날짜는 화~토요일로 잡는다(월 · 일요일은 재현 테스트 C1이 맡는다).
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, product, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료"
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_RANGE = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_OVER_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class PickupFeatureTest(TestCase):
    def setUp(self):
        bread = make_category("깜빠뉴", "campagne", display_order=1)
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")
        self.category = bread
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)

    # --- 테스트 안에서 쓰는 작은 보조(제공 도구를 감싸기만 한다) ---

    def _reserve(self, quantity, date, time, store=None, slug="walnut-campagne"):
        with frozen_now(NOW):
            return reserve(self.client, store or self.store, slug, quantity, date, time)

    def _prior(self, when, quantity, slug="walnut-campagne", store=None):
        """먼저 있던 예약(알림 없이 저장)."""
        Reservation.objects.create(
            store=store or self.store, product=product(slug), quantity=quantity, pickup_at=at(when), created_at=at(NOW)
        )

    def _clear(self):
        Reservation.objects.all().delete()  # 알림도 함께 지워진다

    def _assert_done(self, result, saved):
        self.assertTrue(result["ok"], f"예약이 받아져야 하는데 화면: {result['message']}")
        self.assertTrue(result["message"].startswith(DONE), result["message"])
        self.assertEqual(saved_counts(), saved)

    def _assert_rejected(self, result, message, saved):
        self.assertFalse(result["ok"], f"거절돼야 하는데 화면: {result['message']}")
        self.assertEqual(result["message"], message)
        self.assertEqual(saved_counts(), saved)

    # --- F-PICKUP-001 ---

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_saved_with_notification(self):
        # Given: 한도 20(기본), 그날 이미 예약 0
        # When: 12-02(수) 11:00에 2개 예약 (E1)
        result = self._reserve(2, "2026-12-02", "11:00")
        # Then: 확인 번호가 보이고 예약 1건 · 알림 1건이 저장된다
        self.assertEqual(result["message"], "예약 완료: 확인 번호 P00001")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-002
    def test_ok_rejected_reservation_saves_nothing(self):
        # Given: 같은 조건
        # When: 12-02(수) 11:00에 11개 예약 (E7)
        result = self._reserve(11, "2026-12-02", "11:00")
        # Then: 수량 안내로 거절되고 예약 0건 · 알림 0건
        self._assert_rejected(result, MSG_QUANTITY, {"reservations": 0, "notifications": 0})

    # --- F-PICKUP-002 ---

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_business_hours(self):
        # Given: 본점 08:00~20:00 → 마지막 픽업 19:30
        rows = [
            ("19:30", None),
            ("19:31", MSG_HOURS),
            ("08:00", None),
            ("07:59", MSG_HOURS),
        ]
        for time, message in rows:
            with self.subTest(time=time):
                self._clear()
                # When: 12-02(수) 그 시각에 2개
                result = self._reserve(2, "2026-12-02", time)
                # Then: 받거나 영업시간 안내로 거절
                if message is None:
                    self._assert_done(result, {"reservations": 1, "notifications": 1})
                else:
                    self._assert_rejected(result, message, {"reservations": 0, "notifications": 0})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-002
    def test_rp2_other_store_uses_its_own_hours(self):
        # Given: 영업시간이 09:00~18:00인 분점 → 마지막 픽업 17:30
        branch = make_pickup_store("분점", opens=9, closes=18, closed_weekday=0)
        msg = "픽업 시각은 09:00~17:30 사이여야 합니다."
        rows = [
            ("17:30", None),
            ("17:31", msg),
            ("08:30", msg),  # 본점은 08:00부터라 받는 시각이지만 분점은 09:00부터
        ]
        for time, message in rows:
            with self.subTest(time=time):
                self._clear()
                # When: 분점에 12-02(수) 그 시각 2개
                result = self._reserve(2, "2026-12-02", time, store=branch)
                # Then: 분점 영업시간으로 판단하고 안내 문구의 시각도 분점 것이다
                if message is None:
                    self._assert_done(result, {"reservations": 1, "notifications": 1})
                else:
                    self._assert_rejected(result, message, {"reservations": 0, "notifications": 0})

    # --- F-PICKUP-003 ---

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_later(self):
        # Given: 지금 12-01(화) 14:00 → 16:00부터
        rows = [
            ("16:00", None),
            ("15:59", MSG_LEAD),
            ("15:30", MSG_LEAD),  # E5
        ]
        for time, message in rows:
            with self.subTest(time=time):
                self._clear()
                # When: 오늘 12-01(화) 그 시각에 2개
                result = self._reserve(2, "2026-12-01", time)
                # Then: 정확히 2시간 뒤는 받고 그보다 이르면 2시간 안내
                if message is None:
                    self._assert_done(result, {"reservations": 1, "notifications": 1})
                else:
                    self._assert_rejected(result, message, {"reservations": 0, "notifications": 0})

    # --- F-PICKUP-004 ---

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        # Given: 오늘 12-01 → 12-08(화)이 7일째
        rows = [
            ("2026-12-08", None),
            ("2026-12-09", MSG_RANGE),  # E6
        ]
        for date, message in rows:
            with self.subTest(date=date):
                self._clear()
                # When: 그 날짜 11:00에 2개
                result = self._reserve(2, date, "11:00")
                # Then: 7일째는 받고 8일째는 날짜 안내
                if message is None:
                    self._assert_done(result, {"reservations": 1, "notifications": 1})
                else:
                    self._assert_rejected(result, message, {"reservations": 0, "notifications": 0})

    # --- F-PICKUP-005 ---

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        # Given: 12-02(수) 11:00
        rows = [
            (1, None),
            (10, None),
            (11, MSG_QUANTITY),  # E7
            (0, MSG_QUANTITY),
        ]
        for quantity, message in rows:
            with self.subTest(quantity=quantity):
                self._clear()
                # When: 그 수량으로 예약
                result = self._reserve(quantity, "2026-12-02", "11:00")
                # Then: 1~10개는 받고 그 밖은 수량 안내
                if message is None:
                    self._assert_done(result, {"reservations": 1, "notifications": 1})
                else:
                    self._assert_rejected(result, message, {"reservations": 0, "notifications": 0})

    # --- F-PICKUP-006 ---

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_limit_rejected_with_remaining(self):
        # Given: 한도 12개, 12-02(수) 11:00에 이미 10개
        store = self.store
        DailyCapacity.objects.create(store=store, product=product("walnut-campagne"), daily_limit=12)
        # (예약 날짜, 시각, 수량, 받나)
        rows = [
            ("2026-12-02", "11:00", 3, False),  # 10 + 3 = 13 > 12
            ("2026-12-02", "11:00", 2, True),  # 10 + 2 = 12, 딱 채운다
            ("2026-12-03", "11:00", 10, True),  # 다른 날은 세지 않는다
        ]
        for date, time, quantity, accepted in rows:
            with self.subTest(date=date, time=time, quantity=quantity):
                self._clear()
                self._prior("2026-12-02 11:00", 10)
                # When: 그 날짜 · 시각에 quantity개
                result = self._reserve(quantity, date, time)
                # Then: 넘으면 남은 수량 2개 안내, 딱 채우거나 다른 날이면 받는다(먼저 있던 예약 1건 + 이번 1건)
                if accepted:
                    self._assert_done(result, {"reservations": 2, "notifications": 1})
                else:
                    self._assert_rejected(result, MSG_OVER_2, {"reservations": 1, "notifications": 0})

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-002
    def test_rp6_default_limit_twenty_when_no_setting(self):
        # Given: 한도 설정이 없는 상품(기본 한도 20개), 12-02(수) 11:00에 이미 18개
        rows = [
            (3, False),  # 18 + 3 = 21 > 20
            (2, True),  # 18 + 2 = 20
        ]
        for quantity, accepted in rows:
            with self.subTest(quantity=quantity):
                self._clear()
                self._prior("2026-12-02 11:00", 18)
                # When: 같은 11:00에 quantity개
                result = self._reserve(quantity, "2026-12-02", "11:00")
                # Then: 넘으면 남은 수량 2개 안내, 딱 채우면 받는다
                if accepted:
                    self._assert_done(result, {"reservations": 2, "notifications": 1})
                else:
                    self._assert_rejected(result, MSG_OVER_2, {"reservations": 1, "notifications": 0})

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-003
    def test_rp6_only_same_store_and_product_counted(self):
        # Given: 호두 깜빠뉴 한도 12개, 12-02(수) 11:00에 다른 상품이 10개 예약돼 있다
        make_product("쑥 식빵", self.category, price=5000, slug="mugwort-loaf")
        DailyCapacity.objects.create(store=self.store, product=product("walnut-campagne"), daily_limit=12)
        self._prior("2026-12-02 11:00", 10, slug="mugwort-loaf")
        # When: 같은 시각에 호두 깜빠뉴 3개
        result = self._reserve(3, "2026-12-02", "11:00")
        # Then: 다른 상품은 더하지 않아 예약 완료(0 + 3 ≤ 12)
        self._assert_done(result, {"reservations": 2, "notifications": 1})

    # --- F-PICKUP-007 ---

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_highest_priority_message_only(self):
        # 우선순위: 수량 → 날짜 범위 → 휴무 → 영업시간 → 2시간 → 한도
        rows = [
            ("수량 + 날짜", 11, "2026-12-09", "11:00", MSG_QUANTITY),
            ("날짜 + 영업시간", 2, "2026-12-09", "19:45", MSG_RANGE),
            ("영업시간 + 2시간", 2, "2026-12-01", "07:00", MSG_HOURS),
        ]
        for label, quantity, date, time, message in rows:
            with self.subTest(label=label):
                self._clear()
                # When: 규칙 둘을 함께 어기는 예약
                result = self._reserve(quantity, date, time)
                # Then: 우선순위가 높은 규칙의 안내 하나만 보이고 저장 0건
                self._assert_rejected(result, message, {"reservations": 0, "notifications": 0})

    # --- F-PICKUP-010 ---

    def _status_rows(self):
        html = self.client.get("/reservations/new/").content.decode("utf-8")
        table = re.search(r'id="reservation-status".*?</table>', html, flags=re.S).group(0)
        rows = []
        for tr in re.findall(r"<tr>(.*?)</tr>", table, flags=re.S):
            cells = {k: " ".join(re.sub(r"<[^>]+>", "", v).split()) for k, v in re.findall(r'data-col="(\w+)"[^>]*>(.*?)</td>', tr, flags=re.S)}
            if cells:
                rows.append(cells)
        return rows, table

    # 기능: 「예약 현황」 표는 예약한 날짜 · 매장 · 상품별로 합계와 하루 한도를 보여 주고, 한도를 넘으면 「한도 초과」로 보인다 (새 기능) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_status_table_shows_totals_limit_and_over(self):
        # Given: 한도 12개
        DailyCapacity.objects.create(store=self.store, product=product("walnut-campagne"), daily_limit=12)
        # (12-02 11:00 기존 수량, 12:00 이번 수량 또는 None, 표의 합계, 표의 상태)
        rows = [
            (10, 2, "12개", "정상"),  # 10 + 2 = 12, 한도와 같으면 정상
            (13, None, "13개", "한도 초과"),  # 13 > 12
        ]
        for prior, extra, total, state in rows:
            with self.subTest(prior=prior, extra=extra):
                self._clear()
                self._prior("2026-12-02 11:00", prior)
                if extra:
                    # When: 12:00에 이어서 예약(받아져야 한다)
                    self._assert_done(self._reserve(extra, "2026-12-02", "12:00"), {"reservations": 2, "notifications": 1})
                # Then: 예약 현황 표에 날짜 · 매장 · 상품별 한 줄과 합계 · 한도 · 상태
                status_rows, _ = self._status_rows()
                self.assertEqual(len(status_rows), 1)
                row = status_rows[0]
                self.assertEqual(row["date"], "12-02(수)")
                self.assertIn("본점", row["store"])
                self.assertEqual(row["product"], "호두 깜빠뉴")
                self.assertEqual(row["total"], total)
                self.assertEqual(row["limit"], "12개")
                self.assertEqual(row["state"], state)

    # 기능: 「예약 현황」 표는 예약한 날짜 · 매장 · 상품별로 합계와 하루 한도를 보여 주고, 한도를 넘으면 「한도 초과」로 보인다 (새 기능) · F-PICKUP-010 · T-PICKUP-010-FUNC-002
    def test_status_table_empty_message(self):
        # Given: 예약이 하나도 없다
        # When: 예약 화면을 연다
        rows, table = self._status_rows()
        # Then: 행이 없고 「아직 예약이 없습니다.」가 보인다
        self.assertEqual(rows, [])
        self.assertIn("아직 예약이 없습니다.", table)
