"""The Ukrainian guides must give the same commands as the English ones."""
import re
import unittest

import stack

GUIDES = ("README", "UPGRADE", "ROLLBACK", "TESTPLAN", "USAGE",
          "RISKS")
FENCE = re.compile(r"^```.*?^```$", re.M | re.S)


def anchor(heading):
    """GitHub's anchor of a heading."""
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return text.replace(" ", "-")


class TranslationTest(unittest.TestCase):
    def guides(self):
        return [[(stack.ROOT / f"{name}{language}.md").read_text()
                 for language in ("", ".uk")] for name in GUIDES]

    def test_same_command_blocks(self):
        # RISKS has no commands
        self.assertEqual([name for name, (english, _) in zip(
            GUIDES, self.guides()) if not FENCE.findall(english)], ["RISKS"])
        for english, ukrainian in self.guides():
            self.assertEqual(FENCE.findall(english), FENCE.findall(ukrainian))

    def test_same_structure(self):
        for english, ukrainian in self.guides():
            for what in (r"^## \d*", r"^- ", r"^\d+\. ", r"^\|"):
                self.assertEqual(
                    re.findall(what, FENCE.sub("", english), re.M),
                    re.findall(what, FENCE.sub("", ukrainian), re.M))

    def test_same_inline_code(self):
        # per section, because the word order differs between the languages
        for english, ukrainian in self.guides():
            sections = [
                [sorted(re.findall(r"`[^`\n]+`", part))
                 for part in FENCE.sub("", text).split("\n## ")]
                for text in (english, ukrainian)]
            self.assertEqual(*sections)

    def test_links_lead_somewhere(self):
        for texts in self.guides():
            for text in texts:
                for target in re.findall(r"\]\(([^)\s]+)\)", text):
                    if target.startswith("https://"):
                        continue
                    path, _, fragment = target.partition("#")
                    self.assertTrue((stack.ROOT / path).exists(), target)
                    if fragment:
                        page = (stack.ROOT / path).read_text() if path else text
                        headings = re.findall(r"^#+ (.+)$", page, re.M)
                        self.assertIn(fragment, map(anchor, headings))


if __name__ == "__main__":
    unittest.main()
