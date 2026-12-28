"""RatOS bug 1 on the ported stack: a client that connects during startup.

The same tests run against RatOS's own Klipper in ratos_bugs/test_bug1.py.
"""
import unittest

from ratos_bugs import test_bug1


class PortedStatusBeforeConnectTest(test_bug1.StatusBeforeConnectTest):
    stack = "new"


if __name__ == "__main__":
    unittest.main()
