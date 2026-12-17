"""문제 3 · ID 검사 — 픽업 예약(PICKUP) 기능의 ID 형식 · 중복 · 매핑과 테스트 주석의 참조."""

from django.test import SimpleTestCase

from catalog.tests import ids

DOMAINS = ("PICKUP",)


class PickupIdTest(SimpleTestCase):
    def setUp(self):
        self.all_rows = ids.map_rows()
        self.rows = ids.select(self.all_rows, DOMAINS)

    def test_ids_format(self):
        self.assertEqual(ids.format_problems(self.rows), [])

    def test_ids_unique(self):
        self.assertEqual(ids.duplicate_problems(self.all_rows), [])

    def test_ids_references(self):
        self.assertEqual(ids.reference_problems(self.rows, self.all_rows, ids.test_comments()), [])
