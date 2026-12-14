"""기능 · 테스트 ID 검사 — `notes/FEATURE_MAP.md`와 테스트 파일이 서로 맞는지 본다.

DB를 쓰지 않는다. `SimpleTestCase`에서 `IdCheckMixin`을 상속해 쓴다(DOMAINS만 정한다).
검사 도구(`check.py`)는 이 파일을 찾지 않는다. `manage.py test`로만 돈다.

문제 1 테스트(`test_1_*` · `test_smoke`)는 baseline-1 뒤라 주석에 ID를 못 붙인다.
그래서 매핑의 테스트 이름이 파일에 있는지만 보고, 주석 대조(⑤)는 `test_2_*` · `test_3_*`만 한다.
"""

import re
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2]
MAP_PATH = APP_ROOT / "notes" / "FEATURE_MAP.md"

# 도메인 → 그 도메인의 테스트가 있는 폴더
DOMAIN_DIR = {
    "CATALOG": APP_ROOT / "catalog" / "tests",
    "PRICING": APP_ROOT / "catalog" / "tests",
    "COMMON": APP_ROOT / "catalog" / "tests",
    "PICKUP": APP_ROOT / "reservations" / "tests",
}

DOMAINS_RE = "CATALOG|PRICING|PICKUP|COMMON"
F_ID_RE = re.compile(rf"^F-({DOMAINS_RE})-(\d{{3}})$")
T_ID_RE = re.compile(rf"^T-({DOMAINS_RE})-(\d{{3}})-(FUNC|REG|INT|PERF)-(\d{{3}})$")

_T_TOKEN_RE = re.compile(r"(T-[^\s→`<]+)\s*→\s*`?([A-Za-z0-9_]+)`?")
_COMMENT_RE = re.compile(r"^\s*#\s*기능:.*?(F-\S+?)\s*·\s*(T-\S+?)\s*$")
_DEF_RE = re.compile(r"^\s*def\s+(test_\w+)\s*\(")
_ROW_DOMAIN_RE = re.compile(r"^F-([A-Z]+)-")
_T_DOMAIN_RE = re.compile(r"^T-([A-Z]+)-")
_COMMENT_FILE_RE = re.compile(r"^test_[23]_.*\.py$")


def load_map(domains=None):
    """매핑의 `| F-…` 행을 읽는다. 테스트 칸이 비어 있으면 tests가 빈 목록이다.

    domains가 있으면 그 도메인의 행만 돌려준다(F-ID 형식이 틀려 도메인을 못 읽는 행은 항상 돌려줘 걸리게 한다).
    """
    rows = []
    for number, line in enumerate(MAP_PATH.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.startswith("| F-"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        f_id = cells[0]
        match = _ROW_DOMAIN_RE.match(f_id)
        domain = match.group(1) if match else None
        if domains is not None and domain is not None and domain not in domains:
            continue
        test_cell = cells[3] if len(cells) > 3 else ""
        tests = [(t, n) for t, n in _T_TOKEN_RE.findall(test_cell)]
        # `→` 없이 적은 T-ID도 형식 검사에 걸리도록 T- 로 시작하는 토큰을 따로 모은다
        stray = [tok for tok in re.findall(r"T-[^\s→`<]+", test_cell) if tok not in {t for t, _ in tests}]
        rows.append({"line": number, "f_id": f_id, "tests": tests, "stray": stray, "cells": len(cells)})
    return rows


def _test_names(folder):
    """폴더의 test_*.py에 있는 테스트 함수 이름 → 파일 이름."""
    names = {}
    for path in sorted(folder.glob("test_*.py")):
        for text in path.read_text(encoding="utf-8").splitlines():
            m = _DEF_RE.match(text)
            if m:
                names[m.group(1)] = path.name
    return names


def check_format(domains):
    """① F/T ID 형식."""
    problems = []
    for row in load_map(domains):
        where = f"FEATURE_MAP.md:{row['line']}"
        if row["cells"] != 5:
            problems.append(f"{where} 칸이 5개가 아니다({row['cells']}개)")
        if not F_ID_RE.match(row["f_id"]):
            problems.append(f"{where} 기능 ID 형식이 틀렸다: {row['f_id']}")
        for t_id, _ in row["tests"]:
            if not T_ID_RE.match(t_id):
                problems.append(f"{where} 테스트 ID 형식이 틀렸다: {t_id}")
        for token in row["stray"]:
            problems.append(f"{where} 테스트 칸에 `T-ID → 이름` 꼴이 아닌 토큰이 있다: {token}")
    return problems


def check_duplicates(domains):
    """② F-ID · T-ID 중복."""
    problems = []
    seen_f, seen_t = {}, {}
    for row in load_map(domains):
        if row["f_id"] in seen_f:
            problems.append(
                f"기능 ID가 겹친다: {row['f_id']} (FEATURE_MAP.md:{seen_f[row['f_id']]} · {row['line']})"
            )
        seen_f.setdefault(row["f_id"], row["line"])
        for t_id, _ in row["tests"]:
            if t_id in seen_t:
                problems.append(f"테스트 ID가 겹친다: {t_id} (FEATURE_MAP.md:{seen_t[t_id]} · {row['line']})")
            seen_t.setdefault(t_id, row["line"])
    return problems


def check_t_matches_f(domains):
    """③ T-ID의 DOMAIN · 앞 NNN이 그 행의 F-ID와 같은가."""
    problems = []
    for row in load_map(domains):
        f = F_ID_RE.match(row["f_id"])
        if not f:
            continue
        for t_id, name in row["tests"]:
            t = T_ID_RE.match(t_id)
            if t and (t.group(1), t.group(2)) != (f.group(1), f.group(2)):
                problems.append(
                    f"FEATURE_MAP.md:{row['line']} {t_id}({name})의 도메인 · 번호가 기능 {row['f_id']}와 다르다"
                )
    return problems


def check_names_exist(domains):
    """④ 매핑의 테스트 이름이 해당 테스트 파일에 실제로 있는가."""
    problems = []
    cache = {}
    for row in load_map(domains):
        for t_id, name in row["tests"]:
            m = _T_DOMAIN_RE.match(t_id)
            domain = m.group(1) if m else None
            folder = DOMAIN_DIR.get(domain)
            if folder is None:
                continue  # 도메인을 못 읽는 경우는 ①이 알린다
            if folder not in cache:
                cache[folder] = _test_names(folder)
            if name not in cache[folder]:
                problems.append(
                    f"FEATURE_MAP.md:{row['line']} {t_id}의 테스트 `{name}`이 {folder.relative_to(APP_ROOT)}/에 없다"
                )
    return problems


def check_comments(domains):
    """⑤ 문제 2 · 3 테스트 파일의 `# 기능: … · F-… · T-…` 주석이 매핑과 같은가."""
    problems = []
    mapped = {}  # 테스트 이름 → (F-ID, T-ID)
    for row in load_map(None):
        for t_id, name in row["tests"]:
            mapped[name] = (row["f_id"], t_id)

    folders = {DOMAIN_DIR[d] for d in domains}
    for folder in sorted(folders):
        for path in sorted(folder.glob("test_*.py")):
            if not _COMMENT_FILE_RE.match(path.name):
                continue
            rel = f"{path.relative_to(APP_ROOT)}"
            lines = path.read_text(encoding="utf-8").splitlines()
            commented = set()
            for i, text in enumerate(lines):
                m = _COMMENT_RE.match(text)
                if not m:
                    continue
                f_id, t_id = m.groups()
                domain = (_T_DOMAIN_RE.match(t_id) or _ROW_DOMAIN_RE.match(f_id) or [None, None])[1]
                if domain is not None and domain not in domains:
                    continue
                # 주석 다음의 첫 def가 이 주석이 달린 테스트다
                name = next((mm.group(1) for mm in map(_DEF_RE.match, lines[i + 1:]) if mm), None)
                where = f"{rel}:{i + 1}"
                if name is None:
                    problems.append(f"{where} 주석 아래에 테스트 함수가 없다")
                    continue
                commented.add(name)
                if name not in mapped:
                    problems.append(f"{where} 주석 ID({f_id} · {t_id})의 테스트 `{name}`이 매핑에 없다")
                elif mapped[name] != (f_id, t_id):
                    problems.append(
                        f"{where} `{name}`의 주석 ID({f_id} · {t_id})가 매핑({mapped[name][0]} · {mapped[name][1]})과 다르다"
                    )
            # 반대로: 이 파일에 있는 테스트가 매핑에 올라 있는데 주석이 없는 경우
            for text in lines:
                m = _DEF_RE.match(text)
                if m and m.group(1) in mapped and m.group(1) not in commented:
                    dom = _T_DOMAIN_RE.match(mapped[m.group(1)][1])
                    if dom is None or dom.group(1) in domains:
                        problems.append(f"{rel} `{m.group(1)}`은 매핑에 있는데 `# 기능: … · F-… · T-…` 주석이 없다")
    return problems


class IdCheckMixin:
    """SimpleTestCase와 함께 상속한다. DOMAINS(튜플)에 이 파일이 맡을 도메인을 적는다."""

    DOMAINS = ()

    def _assert_clean(self, problems):
        self.assertEqual(problems, [], "\n" + "\n".join(problems))

    def test_ids_format(self):
        self._assert_clean(check_format(self.DOMAINS))

    def test_ids_not_duplicated(self):
        self._assert_clean(check_duplicates(self.DOMAINS))

    def test_ids_test_belongs_to_feature(self):
        self._assert_clean(check_t_matches_f(self.DOMAINS))

    def test_ids_mapped_tests_exist(self):
        self._assert_clean(check_names_exist(self.DOMAINS))

    def test_ids_comments_match_map(self):
        self._assert_clean(check_comments(self.DOMAINS))
