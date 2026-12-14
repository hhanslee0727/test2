"""ID 검사 — PICKUP 행(notes/FEATURE_MAP.md). 공통 로직은 catalog/tests/ids.py."""

from django.test import SimpleTestCase

from catalog.tests.ids import IdCheckMixin


class PickupIdTest(IdCheckMixin, SimpleTestCase):
    DOMAINS = ("PICKUP",)
