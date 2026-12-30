"""Rerun the reviewed WW-09A source test with immutable installed application IDs."""
import subprocess
import sys
from types import ModuleType
from unittest.mock import patch

from season import REPO, RESEARCH, q
from transition import BASE, CURRENT, ROLLBACK

if __name__ == "__main__":
    assert __debug__
    data = subprocess.check_output(["git", "--no-replace-objects", "show",
                                    RESEARCH+":research/ww-09a-archive/test_qualification.py"], cwd=REPO)
    # The original test hardcodes expected version literals in addition to SHA constants.
    src = data.decode()
    assert src.count('(RELEASE, "0.7.0")') == src.count('(MONTHLY, "0.5.3")') == 1
    for pin, version in [(CURRENT, "0.7.1"), (ROLLBACK, "0.7.0")]:
        body = src.replace('(RELEASE, "0.7.0")', f'(RELEASE, "{version}")')
        body = body.replace('(MONTHLY, "0.5.3")', '(MONTHLY, "0.7.1")')
        test = ModuleType("original")
        with patch.dict(sys.modules, qualify=q):
            exec(compile(body, "test_qualification.py", "exec"), vars(test))
        test.RELEASE, test.MONTHLY = pin, BASE
        test.Qualification("test_pinned_interoperability").test_pinned_interoperability()
        print(pin, "PASS")
