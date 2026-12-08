"""Run the repository's offline unittest suites and produce a reviewable report (Python 3.12+)."""
import argparse
import ast
from collections import Counter, defaultdict
from datetime import datetime, timezone
import inspect
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from textwrap import dedent
from time import perf_counter
import unittest

from report import write_dashboard

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/source"
MATRIX = DOCS / "subsystems/test_and_verification/requirement_matrix.rst"
SUITES = {
    "Desktop and firmware": ROOT / "PythonGUI/tests",
    "Diagnostic scope": ROOT / "Spectrometer-Scope",
    "Windows updater": ROOT / "tools/windows_release",
}


def requirements():
    """Read the same rows that Sphinx publishes. Check the count per defining page."""
    problems = []
    parts = re.split(r"(?m)^Source: :doc:\x60/([^\x60]+)\x60\.", MATRIX.read_text(encoding="utf-8"))
    rows = {}
    per_page = Counter()
    pattern = r"(?m)^   \* - (R\d{3,}|OPT-R\d+)\n     - (.+)\n     - (.+)\n     - (.+)$"
    for page, section in zip(parts[1::2], parts[2::2]):
        for key, description, cases, evidence in re.findall(pattern, section):
            if key in rows:
                problems.append(f"Duplicate matrix key {key}")
            rows[key] = dict(description=description.split(" (\x60\x60")[0], page=page,
                             cases=re.sub(r":ref:\x60([^<]+) <[^>]+>\x60", r"\1", cases),
                             tests=re.findall(r"\x60\x60(test_\w+)\x60\x60", evidence),
                             note=evidence.partition(" — ")[2])
            per_page[page] += 1
    for path in DOCS.rglob("*.rst"):
        if path == MATRIX.with_name("final_documentation_review.rst"):
            continue
        source = path.read_text(encoding="utf-8")
        fields = re.findall(r"(?m)^\*\*Requirement(?: OPT-R\d+ [^:]+)?:\*\*", source)
        page = path.relative_to(DOCS).with_suffix("").as_posix()
        if len(fields) != per_page[page]:
            problems.append(f"{page}: {len(fields)} requirement blocks and {per_page[page]} matrix rows")
        for match in re.finditer(r"Not\s+In\s+Docs", source, re.IGNORECASE):
            if not re.match(r"`{0,2}\s*\(:ref:`gap-[a-z-]+`\)", source[match.end():]):
                line = source.count("\n", 0, match.start()) + 1
                problems.append(f"{page}:{line}: missing link to the disposition register")
    for page in per_page:
        if not (DOCS / (page + ".rst")).is_file():
            problems.append(f"Unknown matrix source page {page}")
    if not rows:
        problems.append("Empty requirement matrix")
    return rows, problems


def methods(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from methods(item)
        else:
            yield item


def describe(test, area):
    item = dict(id=test.id(), area=area, status="Not run", seconds=0, detail="", source="",
                path="", line=0, assertions=[], reached=[], setup="")
    method = getattr(test, getattr(test, "_testMethodName", ""), None)
    if not method or not inspect.ismethod(method):
        return item
    path = Path(inspect.getfile(method)).resolve()
    if not path.is_relative_to(ROOT):
        return item
    lines, first = inspect.getsourcelines(method)
    source = dedent("".join(lines))
    checks = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assert) or (
            isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr.startswith("assert")
        ):
            checks.add(first + node.lineno - 1)
    item.update(path=path.relative_to(ROOT).as_posix(), source=source, line=first, assertions=sorted(checks))
    fixture = type(test).__dict__.get("setUp")
    if fixture:
        item["setup"] = dedent(inspect.getsource(fixture))
    return item


class RecordedResult(unittest.TestResult):
    """Keep discovered tests visible even when a class setup error prevents execution."""
    def __init__(self, area, items):
        super().__init__()
        self.area = area
        self.items = items
        self.code = None
        self.seen = set()

    def startTest(self, test):
        super().startTest(test)
        self.started = perf_counter()
        self.seen = set()
        item = self.items[test.id()]
        if item["source"]:
            self.code = getattr(test, test._testMethodName).__func__.__code__
            sys.monitoring.set_local_events(TOOL_ID, self.code, sys.monitoring.events.LINE)

    def stopTest(self, test):
        item = self.items[test.id()]
        item["seconds"] = perf_counter() - self.started
        item["reached"] = sorted(self.seen.intersection(item["assertions"]))
        if self.code:
            sys.monitoring.set_local_events(TOOL_ID, self.code, 0)
            self.code = None
        super().stopTest(test)

    def line_event(self, code, line):
        self.seen.add(line)

    def record(self, test, status, detail=""):
        key = test.id()
        if key not in self.items:
            self.items[key] = describe(test, self.area)
        item = self.items[key]
        item["status"] = status
        if detail:
            item["detail"] += detail + "\n"

    def addSuccess(self, test):
        self.record(test, "Passed")

    def addFailure(self, test, err):
        self.record(test, "Failed", self._exc_info_to_string(err, test))
        super().addFailure(test, err)

    def addError(self, test, err):
        self.record(test, "Error", self._exc_info_to_string(err, test))
        super().addError(test, err)

    def addSkip(self, test, reason):
        self.record(test, "Skipped", reason)
        super().addSkip(test, reason)

    def addExpectedFailure(self, test, err):
        self.record(test, "Expected failure", self._exc_info_to_string(err, test))
        super().addExpectedFailure(test, err)

    def addUnexpectedSuccess(self, test):
        self.record(test, "Unexpected success")
        super().addUnexpectedSuccess(test)

    def addSubTest(self, test, subtest, err):
        if err:
            self.record(test, "Failed", str(subtest) + "\n" + self._exc_info_to_string(err, test))
        super().addSubTest(test, subtest, err)


TOOL_ID = sys.monitoring.COVERAGE_ID


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".scratch/verification")
    parser.add_argument("--headless", action="store_true", help="Leave tests requiring a Kivy window for the local pre-push run.")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(ROOT / "PythonGUI"))
    rows, problems = requirements()
    all_tests = []
    sys.monitoring.use_tool_id(TOOL_ID, "test assertion lines")
    try:
        for area, path in SUITES.items():
            suite = unittest.TestLoader().discover(str(path), pattern="test_*.py")
            items = {test.id(): describe(test, area) for test in methods(suite)}
            if not items:
                problems.append(f"No tests discovered in {area}")
            result = RecordedResult(area, items)
            if args.headless:
                runnable = unittest.TestSuite()
                for test in methods(suite):
                    if getattr(test, "requires_kivy_window", False):
                        result.record(test, "Local only", "Requires desktop startup. Run locally before pushing.")
                    else:
                        runnable.addTest(test)
                suite = runnable
                if not suite.countTestCases() and items:
                    problems.append(f"No headless tests in {area}")
            sys.monitoring.register_callback(TOOL_ID, sys.monitoring.events.LINE, result.line_event)
            suite.run(result)
            all_tests.extend(items.values())
    finally:
        sys.monitoring.register_callback(TOOL_ID, sys.monitoring.events.LINE, None)
        sys.monitoring.free_tool_id(TOOL_ID)

    by_method = defaultdict(list)
    for test in all_tests:
        test["requirements"] = []
        by_method[test["id"].split(".")[-1]].append(test)
    for key, row in rows.items():
        for name in row["tests"]:
            matches = by_method[name]
            if len(matches) != 1:
                problems.append(f"{key}: {name} resolved to {len(matches)} tests")
            else:
                matches[0]["requirements"].append(key)

    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()

    metadata = dict(revision=git("rev-parse", "HEAD"), modified=bool(git("status", "--porcelain")),
                    utc=datetime.now(timezone.utc).isoformat(timespec="seconds"), python=platform.python_version(),
                    system=platform.platform(), run=os.getenv("GITHUB_RUN_ID"), attempt=os.getenv("GITHUB_RUN_ATTEMPT"))
    counts = Counter(test["status"] for test in all_tests)
    passed = not problems and counts["Passed"] > 0 and all(status in {"Passed", "Local only"} for status in counts)
    data = dict(metadata=metadata, tests=all_tests, requirements=rows, problems=problems, passed=passed)
    (args.output / "results.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    write_dashboard(data, args.output / "index.html")
    summary = ["## Verification results", "", " | ".join(f"{n} {s.lower()}" for s, n in counts.items()),
               "", f"Tested revision: {metadata['revision']}", ""]
    for t in all_tests:
        if t["status"] != "Passed":
            summary.append(f"- {t['status']}: {t['id']}")
    summary.extend(problems)
    summary.extend(["", "Open the verification-dashboard artifact and select index.html to review test code, assertion lines and requirement mappings."])
    print("\n".join(summary))
    if target := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(target, "a", encoding="utf-8") as out:
            out.write("\n".join(summary) + "\n")
            repo = os.environ["GITHUB_SERVER_URL"] + "/" + os.environ["GITHUB_REPOSITORY"]
            for area in SUITES:
                out.write(f"\n<details><summary>{area}</summary>\n\n")
                out.write("| Test | Outcome | Assertion lines reached | Requirements |\n|---|---|---|---|\n")
                for t in all_tests:
                    if t["area"] != area:
                        continue
                    label = t["id"].split(".")[-1].removeprefix("test_").replace("_", " ")
                    link = f"{repo}/blob/{metadata['revision']}/{t['path']}#L{t['line']}"
                    title = f"[{label}]({link})" if t["path"] else label
                    reached = f"{len(t['reached'])}/{len(t['assertions'])}"
                    out.write(f"| {title} | {t['status']} | {reached} | {', '.join(t['requirements']) or '—'} |\n")
                out.write("\n</details>\n")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
