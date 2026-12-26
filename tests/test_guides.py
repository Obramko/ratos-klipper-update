"""Run the git commands of UPGRADE.md and ROLLBACK.md on small stand-ins."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import stack

VERSIONS = dict(re.findall(r"^(\w+)=(.*)$", (stack.ROOT / "fork.conf")
                           .read_text(), re.M))
FORK = VERSIONS["CONFIGURATOR_FORK_BRANCH"]
STOCK = VERSIONS["CONFIGURATOR_BRANCH"]


def blocks(guide, language):
    text = (stack.ROOT / guide).read_text()
    return re.findall(r"^```%s\n(.*?)^```$" % language, text, re.M | re.S)


def switch_command(guide):
    found = [b for b in blocks(guide, "bash") if "git remote set-url" in b]
    assert len(found) == 1, found
    return found[0]


class SwitchConfiguratorTest(unittest.TestCase):
    """~/ratos-configurator goes to the fork and back, updates keep working."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.env = dict(
            os.environ, HOME=temp.name, GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
            GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        self.env.pop("GIT_CONFIG_GLOBAL", None)
        self.sh("git config --global protocol.file.allow always")
        for owner in ("Rat-OS", "Obramko"):
            self.sh("git config --global url.%s/%s.insteadOf "
                    "https://github.com/%s/RatOS-configurator.git"
                    % (temp.name, owner, owner))
        self.sh("git init -q -b %s Rat-OS && cd Rat-OS && echo stock > file "
                "&& git add . && git commit -qm stock && git branch v2.1.x"
                % STOCK)
        # The fork has only the branch we push
        self.sh("git clone -q --single-branch Rat-OS Obramko && cd Obramko "
                "&& git checkout -qb %s && git branch -qD %s "
                "&& echo port > file && git commit -qam port" % (FORK, STOCK))

    def sh(self, command):
        done = subprocess.run(["bash", "-ec", command], cwd=self.home,
                              env=self.env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, command + "\n" + done.stderr)
        return done.stdout.strip()

    def update(self):
        """What Moonraker does for an update"""
        self.sh("cd ratos-configurator && git fetch && git pull --ff-only")
        return self.sh("cd ratos-configurator && git branch --show-current "
                       "&& git rev-parse --abbrev-ref @{u} && cat file")

    def switch(self, clone_options):
        self.sh("git clone -q %s https://github.com/Rat-OS/"
                "RatOS-configurator.git ratos-configurator" % clone_options)
        self.sh(switch_command("UPGRADE.md"))
        self.sh("cd Obramko && echo newer > file && git commit -qam newer")
        self.assertEqual(self.update(), "%s\norigin/%s\nnewer" % (FORK, FORK))
        self.sh(switch_command("ROLLBACK.md"))
        self.sh("cd Rat-OS && echo newer stock > file "
                "&& git commit -qam newer")
        self.assertEqual(self.update(),
                         "%s\norigin/%s\nnewer stock" % (STOCK, STOCK))

    def test_full_clone(self):
        self.switch("")

    def test_single_branch_clone(self):
        self.switch("--single-branch")


if __name__ == "__main__":
    unittest.main()
