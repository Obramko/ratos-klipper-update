"""RatOS bug 7 on the ported stack: filament changes in copy and mirror mode.

The same tests run against RatOS's own Klipper in ratos_bugs/test_bug7.py.
"""
import unittest

from ratos_bugs import test_bug7


class PortedFilamentInCopyModeTest(test_bug7.FilamentInCopyModeTest):
    stack = "new"


if __name__ == "__main__":
    unittest.main()
