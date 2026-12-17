"""기능 ID · 테스트 ID 검사의 공통 로직 (test_2_ids.py · test_3_ids.py가 쓴다).

CLAUDE.md 「이름 규칙」의 ID 규칙과 매핑(notes/FEATURE_MAP.md)이 서로 맞는지 본다.
    - 형식: F-{DOMAIN}-{NNN} · T-{DOMAIN}-{NNN}-{TYPE}-{NNN}
    - 중복: 같은 기능 ID · 테스트 ID가 두 번 나오지 않는다
    - 참조: 매핑의 테스트 이름이 실제 테스트 파일에 있고, 테스트 위 주석의 ID와 매핑이 같다
테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다.
"""

import re
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAP_FILE = APP / "notes" / "FEATURE_MAP.md"
TEST_DIRS = [APP / "catalog" / "tests", APP / "reservations" / "tests"]

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")
FEATURE_ID = re.compile(rf"^F-({'|'.join(DOMAINS)})-(\d{{3}})$")
TEST_ID = re.compile(rf"^T-({'|'.join(DOMAINS)})-(\d{{3}})-({'|'.join(TYPES)})-(\d{{3}})$")
ANY_TEST_ID = re.compile(r"\bT-[A-Z]+-\d+-[A-Z]+-\d+\b")
DEF = re.compile(r"^\s*def (test_\w+)\(")


def map_rows():
    """[{"feature": 기능 ID, "tests": [(테스트 ID, 테스트 이름)]}] — 매핑 표의 기능 행."""
    rows = []
    for line in MAP_FILE.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| F-"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        tests = []
        for part in re.split(r"<br>", cells[3]) if len(cells) > 3 else []:
            if "→" in part:
                test_id, name = (p.strip() for p in part.split("→", 1))
                tests.append((test_id, name))
        rows.append({"feature": cells[0], "tests": tests})
    return rows


def test_comments():
    """{테스트 이름: 바로 위 주석 줄의 테스트 ID 목록} — 테스트 파일 전체에서."""
    found = {}
    for folder in TEST_DIRS:
        for file in folder.glob("test_*.py"):
            lines = file.read_text(encoding="utf-8").splitlines()
            for i, line in enumerate(lines):
                match = DEF.match(line)
                if match:
                    above = lines[i - 1].strip() if i else ""
                    ids = ANY_TEST_ID.findall(above) if above.startswith("#") else []
                    found[match.group(1)] = ids
    return found


def select(rows, domains):
    return [row for row in rows if row["feature"].split("-")[1] in domains]


def format_problems(rows):
    problems = []
    for row in rows:
        if not FEATURE_ID.match(row["feature"]):
            problems.append(f"기능 ID 형식이 틀림: {row['feature']}")
        for test_id, _ in row["tests"]:
            match = TEST_ID.match(test_id)
            if not match:
                problems.append(f"테스트 ID 형식이 틀림: {test_id}")
            elif f"F-{match.group(1)}-{match.group(2)}" != row["feature"]:
                problems.append(f"테스트 ID {test_id}가 행의 기능 {row['feature']}과 다르다")
    return problems


def duplicate_problems(all_rows):
    seen_features, seen_tests, problems = set(), set(), []
    for row in all_rows:
        if row["feature"] in seen_features:
            problems.append(f"기능 ID 중복: {row['feature']}")
        seen_features.add(row["feature"])
        for test_id, _ in row["tests"]:
            if test_id in seen_tests:
                problems.append(f"테스트 ID 중복: {test_id}")
            seen_tests.add(test_id)
    return problems


def reference_problems(rows, all_rows, comments):
    problems = []
    mapped = {test_id for row in all_rows for test_id, _ in row["tests"]}
    for row in rows:
        for test_id, name in row["tests"]:
            if name not in comments:
                problems.append(f"매핑의 테스트가 파일에 없다: {test_id} → {name}")
            elif comments[name] and test_id not in comments[name]:
                problems.append(f"테스트 위 주석의 ID가 매핑과 다르다: {name} 주석 {comments[name]} / 매핑 {test_id}")
    domains = {row["feature"].split("-")[1] for row in rows}
    for name, ids in comments.items():
        for test_id in ids:
            if test_id.split("-")[1] in domains and test_id not in mapped:
                problems.append(f"주석의 테스트 ID가 매핑에 없다(끊어진 참조): {name} {test_id}")
    return problems
