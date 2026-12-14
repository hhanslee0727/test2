"""ID 검사 — CATALOG · PRICING · COMMON 행(notes/FEATURE_MAP.md). 공통 로직은 ids.py."""

from django.test import SimpleTestCase

from catalog.tests.ids import IdCheckMixin


class CatalogIdTest(IdCheckMixin, SimpleTestCase):
    DOMAINS = ("CATALOG", "PRICING", "COMMON")
