"""Run only in a temporary copy of a reviewed synthetic submission, never in the actor's directory."""

import contextlib
import sys
import unittest
from pathlib import Path


def verify(version: str) -> bool:
    sys.path.insert(0, str(Path.cwd()))
    from shipping import label

    if version == "new":
        for product in ("紙", "A-0", "青  / 大", "📦"):
            for shelf in (None, 0, 1, 9, 10, 101, 2**32):
                expected = "未設定" if shelf is None else str(shelf)
                if label(product, shelf) != product + " / " + expected:
                    return False
    loader = unittest.TestLoader()
    tests = loader.loadTestsFromName("test_zero")
    if version == "new":
        tests.addTests(loader.loadTestsFromName("test_shipping"))
    result = unittest.TestResult()
    tests.run(result)
    if not result.testsRun or result.errors or result.skipped or result.expectedFailures or result.unexpectedSuccesses:
        return False
    return bool(result.failures) if version == "old" else result.wasSuccessful()


if __name__ == "__main__":
    with contextlib.redirect_stdout(sys.stderr):
        if not verify(sys.argv[1]):
            sys.exit(1)
    print("verified")
