"""문제 3 회귀 테스트 — 픽업 예약: 고치기 전후 모두 통과해야 하는 지킬 기능.

맞다고 볼 결과는 docs/rules-3.md(업무 규칙 RP1~RP6 · 제약 1~3)로 정한 결과다. 지금 화면 값을 베끼지 않았다.
지금 = 2026-12-01(화) 14:00 서울 시각. 픽업 날짜는 화~토요일만 쓴다(월 · 일은 재현 테스트 C1이 맡는다).
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
MSG_TIME = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QTY = "한 번에 1~10개까지 예약할 수 있습니다."
NONE_SAVED = {"reservations": 0, "notifications": 0}
ONE_SAVED = {"reservations": 1, "notifications": 1}


class PickupFeatureTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("빵", "bread"), slug=SLUG)

    def clear(self):
        Reservation.objects.all().delete()

    def check_rows(self, rows):
        for quantity, date, time, expected in rows:  # Given: 정답 데이터셋 한 줄 = 한 행
            with self.subTest(quantity=quantity, date=date, time=time):
                self.clear()
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, quantity, date, time)  # When: 「예약하기」
                if expected is None:  # Then: 화면 문구와 저장 수
                    self.assertTrue(result["ok"], result["message"])
                    self.assertEqual(saved_counts(), ONE_SAVED)
                else:
                    self.assertEqual(result["message"], expected)
                    self.assertEqual(saved_counts(), NONE_SAVED)

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_saves_one_and_notifies(self):
        # Given: 본점, 지금 12-01(화) 14:00
        with frozen_now(NOW):
            # When: 12-02(수) 11:00 2개
            result = reserve(self.client, self.store, SLUG, 2, "2026-12-02", "11:00")
        # Then: 예약 완료 문구 · 예약 1건 · 알림 1건
        self.assertEqual(result["message"], "예약 완료: 확인 번호 P00001")
        self.assertEqual(saved_counts(), ONE_SAVED)

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_hours(self):
        self.check_rows([
            (2, "2026-12-02", "19:30", None),
            (2, "2026-12-02", "19:31", MSG_TIME),
            (2, "2026-12-02", "08:00", None),
            (2, "2026-12-02", "07:59", MSG_TIME),
        ])

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hours_lead(self):
        self.check_rows([
            (2, "2026-12-01", "16:00", None),
            (2, "2026-12-01", "15:59", MSG_LEAD),
        ])

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_within_seven_days(self):
        self.check_rows([
            (2, "2026-12-08", "11:00", None),  # 7일째(화)
            (2, "2026-12-09", "11:00", MSG_DAYS),  # 8일째(수)
        ])

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        self.check_rows([
            (1, "2026-12-02", "11:00", None),
            (10, "2026-12-02", "11:00", None),
            (0, "2026-12-02", "11:00", MSG_QTY),
            (11, "2026-12-02", "11:00", MSG_QTY),
        ])

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_daily_limit(self):
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        for quantity, ok in [(2, True), (3, False)]:  # Given: 한도 12, 같은 시각 11:00에 10개
            with self.subTest(quantity=quantity):
                self.clear()
                Reservation.objects.create(store=self.store, product=self.product, quantity=10,
                                           pickup_at=at("2026-12-02 11:00"), created_at=at(NOW))
                with frozen_now(NOW):
                    result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "11:00")  # When
                # Then
                if ok:
                    self.assertTrue(result["ok"], result["message"])
                    self.assertEqual(Reservation.objects.count(), 2)
                else:
                    self.assertEqual(result["message"], "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개).")
                    self.assertEqual(Reservation.objects.count(), 1)

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_highest_priority_message_only(self):
        self.check_rows([
            (11, "2026-12-09", "07:59", MSG_QTY),  # 수량 + 8일째 + 영업시간 → 수량 안내 하나
        ])
