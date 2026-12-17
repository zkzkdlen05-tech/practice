"""문제 3 재현 테스트 — 고치기 전에는 실패가 정상, 고친 뒤 통과. 정답은 docs/rules-3.md로 정한 결과다."""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"


class PickupProblemTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday(self):
        rows = [
            ("2026-12-07", "선택한 날(월요일)은 본점 휴무일입니다."),  # 월요일 = 휴무
            ("2026-12-06", None),  # 일요일 = 휴무 아님
        ]
        for date, expected in rows:  # Given: 본점(월요일 휴무)
            with self.subTest(date=date):
                Reservation.objects.all().delete()
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, 2, date, "11:00")  # When
                # Then
                if expected is None:
                    self.assertTrue(result["ok"], result["message"])
                    self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
                else:
                    self.assertEqual(result["message"], expected)
                    self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_whole_day(self):
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        for quantity, ok in [(3, False), (2, True)]:  # Given: 한도 12, 같은 날 11:00에 10개
            with self.subTest(quantity=quantity):
                Reservation.objects.all().delete()
                Reservation.objects.create(store=self.store, product=self.product, quantity=10,
                                           pickup_at=at("2026-12-02 11:00"), created_at=at(NOW))
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "12:00")  # When: 12:00
                # Then
                if ok:
                    self.assertTrue(result["ok"], result["message"])
                    self.assertEqual(Reservation.objects.count(), 2)
                else:
                    self.assertEqual(result["message"], "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).")
                    self.assertEqual(Reservation.objects.count(), 1)
