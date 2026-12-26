"""Distribute independent unittest suites to spawned processes, retaining per-test diagnostics."""

import argparse
import io
import multiprocessing
import sys
import time
import unittest
from concurrent.futures import ProcessPoolExecutor, as_completed
from typing import cast

# These slow modules use per-test temporary directories and no shared fixtures.
INDEPENDENT = {"test_project_protection", "test_render_work_documents"}
# Windows on ARM can fall back from WMI to the emulated process architecture
# under load. All real scanner checks select pinned hashes by architecture.
WINDOWS_SERIAL = {
    "test_project_protection.ProtectionTests." + name
    for name in (
        "test_provisions_verified_scanner_without_ambient_scanner_and_retries_after_bad_archive",
        "test_real_scanner_staged_dummy_and_push_history",
        "test_global_dispatch_real_scanner_staged_dummy_and_push_history",
    )
}
type Group = tuple[str, ...]


def cases(suite: unittest.TestSuite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def independent(items: list[unittest.TestCase]) -> bool:
    module = type(items[0]).__module__
    if module not in INDEPENDENT or any(
        hasattr(sys.modules[module], hook) for hook in ("setUpModule", "tearDownModule", "load_tests")
    ):
        return False
    for test in items:
        if type(test).__module__ != module:
            return False
        for cls in type(test).__mro__:
            if cls is not unittest.TestCase and ("setUpClass" in vars(cls) or "tearDownClass" in vars(cls)):
                return False
    return True


def discover() -> dict[Group, unittest.TestSuite]:
    groups: dict[Group, unittest.TestSuite] = {}
    seen: set[str] = set()
    for suite in unittest.TestLoader().discover("tests"):
        items = list(cases(suite)) if isinstance(suite, unittest.TestSuite) else [suite]
        if not items:
            continue
        ids = tuple(test.id() for test in items)
        if seen.intersection(ids) or len(set(ids)) != len(ids):
            raise ValueError(f"Duplicate test IDs: {ids}")
        seen.update(ids)
        if independent(items):
            for test in items:
                groups[(test.id(),)] = unittest.TestSuite([test])
        else:
            groups[ids] = unittest.TestSuite([suite])
    if not groups:
        raise ValueError("No tests discovered")
    return groups


class RecordingResult(unittest.TextTestResult):
    def __init__(self, stream, descriptions, verbosity, **kwargs):
        super().__init__(stream, descriptions, verbosity, **kwargs)
        self.started: list[str] = []

    def startTest(self, test):
        self.started.append(test.id())
        super().startTest(test)


suites: dict[Group, unittest.TestSuite]


def initialize():
    global suites
    suites = discover()


def run_group(ids: Group) -> tuple[bool, int, str, list[tuple[str, float]]]:
    output = io.StringIO()
    runner = unittest.TextTestRunner(stream=output, verbosity=2, resultclass=RecordingResult)
    result = cast(RecordingResult, runner.run(suites.pop(ids)))
    log = output.getvalue()
    if not result.wasSuccessful() or tuple(result.started) != ids:
        if tuple(result.started) != ids:
            log += f"Expected {ids}, ran {result.started}\n"
        return False, len(result.skipped), log, []
    return True, len(result.skipped), log.rsplit("-" * 70, 1)[0], result.collectedDurations


def run_groups(pool: ProcessPoolExecutor, order: list[Group]):
    if sys.platform == "win32":
        for ids in order.copy():
            if WINDOWS_SERIAL.intersection(ids):
                order.remove(ids)
                yield pool.submit(run_group, ids).result()
    futures = [pool.submit(run_group, ids) for ids in order]
    for future in as_completed(futures):
        yield future.result()


def main(jobs: int) -> int:
    start = time.perf_counter()
    groups = discover()
    # Start slow integrations early. The next free worker takes the next group.
    order = sorted(groups, key=lambda ids: (ids[0].split(".")[0] not in INDEPENDENT, -len(ids)))
    timings: list[tuple[str, float]] = []
    skipped = 0
    failed = 0
    expected = sum(map(len, groups))
    print(f"Discovered {expected} tests, {jobs} workers", flush=True)
    with ProcessPoolExecutor(
        max_workers=jobs, mp_context=multiprocessing.get_context("spawn"), initializer=initialize
    ) as pool:
        for ok, skips, log, durations in run_groups(pool, order):
            print(log, end="", file=sys.stderr, flush=True)
            failed += not ok
            skipped += skips
            timings.extend(durations)
    if failed:
        print(f"FAILED ({failed} test groups)", file=sys.stderr)
        return 1
    print("Slowest test durations")
    for name, elapsed in sorted(timings, key=lambda item: item[1], reverse=True):
        print(f"{elapsed:.3f}s {name}")
    print(f"Ran {expected} tests in {time.perf_counter() - start:.3f}s")
    print(f"OK (skipped={skipped})" if skipped else "OK")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, choices=(2, 4), required=True)
    sys.exit(main(parser.parse_args().jobs))
