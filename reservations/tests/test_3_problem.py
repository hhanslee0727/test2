"""문제 3 재현 테스트 — 받으면 안 되는 픽업 예약이 들어온다(harness/CONTRACT-3.md 「재현 테스트」).

기대값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다. 지금 화면 값을 베끼지 않았다.
고치기 전에는 실패하는 것이 맞다.
공통 조건: 본점 08:00~20:00 월요일 휴무, 호두 깜빠뉴(본점 하루 한도 12개), 지금 = 2026-12-01(화) 14:00 서울 시각.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, product, reserve, saved_counts

NOW = "2026-12-01 14:00"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_OVER_2 = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class PickupProblemTest(TestCase):
    def setUp(self):
        bread = make_category("깜빠뉴", "campagne", display_order=1)
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        DailyCapacity.objects.create(store=self.store, product=product("walnut-campagne"), daily_limit=12)

    def _reserve(self, quantity, date, time):
        with frozen_now(NOW):
            return reserve(self.client, self.store, "walnut-campagne", quantity, date, time)

    def _prior(self, when, quantity):
        Reservation.objects.create(
            store=self.store, product=product("walnut-campagne"), quantity=quantity, pickup_at=at(when), created_at=at(NOW)
        )

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_rejected_and_other_days_accepted(self):
        # (날짜, 요일, 받나) — 본점 휴무는 월요일
        rows = [
            ("2026-12-07", "월", False),  # E2
            ("2026-12-06", "일", True),  # E3
        ]
        for date, weekday, accepted in rows:
            with self.subTest(date=date, weekday=weekday):
                Reservation.objects.all().delete()
                # Given: 예약 0건 / When: 그 날짜 11:00에 2개
                result = self._reserve(2, date, "11:00")
                # Then: 휴무(월)는 휴무 안내로 거절하고 저장 0건, 휴무가 아닌 날(일)은 예약 완료
                if accepted:
                    self.assertTrue(result["message"].startswith("예약 완료"), f"{weekday}요일 화면: {result['message']}")
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
                else:
                    self.assertEqual(result["message"], MSG_CLOSED, f"{weekday}요일 화면: {result['message']}")
                    self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_all_times_of_the_day(self):
        # (먼저 있던 예약 일시, 이번 예약 날짜, 이번 수량, 받나)
        rows = [
            ("2026-12-02 11:00", "2026-12-02", 3, False),  # E8: 10 + 3 = 13 > 12
            ("2026-12-02 11:00", "2026-12-02", 2, True),  # E9: 10 + 2 = 12
            ("2026-12-03 11:00", "2026-12-02", 10, True),  # 다른 날은 세지 않는다: 0 + 10 ≤ 12
        ]
        for prior_at, date, quantity, accepted in rows:
            with self.subTest(prior=prior_at, quantity=quantity):
                Reservation.objects.all().delete()
                # Given: 한도 12개, 먼저 10개 / When: 12-02(수) 12:00에 quantity개
                self._prior(prior_at, 10)
                result = self._reserve(quantity, date, "12:00")
                # Then: 넘으면 남은 수량 2개 안내로 거절(저장은 먼저 있던 1건뿐), 아니면 예약 완료
                if accepted:
                    self.assertTrue(result["message"].startswith("예약 완료"), f"화면: {result['message']}")
                    self.assertEqual(saved_counts(), {"reservations": 2, "notifications": 1})
                else:
                    self.assertEqual(result["message"], MSG_OVER_2, f"화면: {result['message']}")
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 0})
