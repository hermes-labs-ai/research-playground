"""Check that the front page links to every example that has a README."""

import re
import unittest
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

REPOSITORY = Path(__file__).resolve().parents[2]
FULL_URLS = {
    "github.com": re.compile(r"/hermes-labs-ai/research-playground/(?:blob|tree)/main/(.+)"),
    "molab.marimo.io": re.compile(r"/github/hermes-labs-ai/research-playground/blob/main/(.+)"),
}
# Code and comments are not links on the rendered page.
NOT_RENDERED = re.compile(r"<!--.*?-->|^```.*?^```|(?<!`)`[^`\n]+`(?!`)", re.DOTALL | re.MULTILINE)
INLINE = re.compile(r"(?<!!)\[[^\]]*\]\(\s*<?([^)\s>]+)")
REFERENCE = re.compile(r"(?<!!)\[([^\]]+)\](?:\[([^\]]*)\])?(?![(:])")
DEFINITION = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*<?([^\s>]+)", re.MULTILINE)


def targets(markdown):
    """Return the targets of inline links and of reference links that are used."""
    text = NOT_RENDERED.sub("code", markdown)
    defined = {name.lower(): target for name, target in DEFINITION.findall(text)}
    used = [(name or label).lower() for label, name in REFERENCE.findall(text)]
    return INLINE.findall(text) + [defined[name] for name in used if name in defined]


def linked_example(target):
    """Return the folder under examples/ that a link target opens, or None."""
    url = urlsplit(target)
    path = url.path
    if url.scheme or url.netloc:
        match = url.scheme == "https" and url.netloc in FULL_URLS and FULL_URLS[url.netloc].fullmatch(path)
        if not match:
            return None
        path = match[1]
    parts = PurePosixPath(unquote(path)).parts
    if len(parts) < 2 or parts[0] != "examples" or ".." in parts:
        return None
    return parts[1]


def unlinked(markdown, folders):
    linked = {linked_example(target) for target in targets(markdown)}
    return sorted(set(folders) - linked)


class ExampleLinkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.readme = (REPOSITORY / "README.md").read_text("utf-8")
        cls.folders = sorted(path.parent.name for path in REPOSITORY.glob("examples/*/README.md"))

    def test_front_page_links_every_example(self):
        self.assertTrue(self.folders)
        self.assertEqual(unlinked(self.readme, self.folders), [], "examples with no link in README.md")

    def test_removing_a_row_names_its_folder(self):
        rows = self.readme.splitlines(keepends=True)
        kept = [row for row in rows if "examples/numeric-match" not in row]
        self.assertLess(len(kept), len(rows))
        self.assertEqual(unlinked("".join(kept), ["numeric-match", "numeric-arguments"]), ["numeric-match"])

    def test_a_mention_is_not_a_link(self):
        for text in (
            "See examples/tool-limits.",
            "Run `examples/tool-limits`.",
            "Write `[a](examples/tool-limits)`.",
            "```\n[a](examples/tool-limits)\n```",
            "<!-- [a](examples/tool-limits) -->",
            "[examples/tool-limits](https://example.com)",
            "[a]: examples/tool-limits",
        ):
            with self.subTest(text):
                self.assertEqual(unlinked(text, ["tool-limits"]), ["tool-limits"])

    def test_similar_names_do_not_match(self):
        names = ["numeric", "numeric-arguments", "numeric-match"]
        self.assertEqual(unlinked("[a](examples/numeric-match)", names), ["numeric", "numeric-arguments"])
        self.assertEqual(unlinked("[a](examples/numeric-arguments)", names), ["numeric", "numeric-match"])

    def test_accepted_targets(self):
        github = "https://github.com/hermes-labs-ai/research-playground"
        molab = "https://molab.marimo.io/github/hermes-labs-ai/research-playground"
        for text in (
            "[a](examples/x)",
            "[a](examples/x/)",
            "[a](./examples/x#part)",
            "[a](examples/x/README.md)",
            "[`a`](examples/x)",
            "[a][b]\n\n[b]: examples/x",
            f"[a]({github}/tree/main/examples/x)",
            f"[a]({github}/blob/main/examples/x/README.md#part)",
            f"[a]({molab}/blob/main/examples/x/replay.py/wasm)",
        ):
            with self.subTest(text):
                self.assertEqual(unlinked(text, ["x"]), [])

    def test_rejected_targets(self):
        for target in (
            "https://github.com/hermes-labs-ai/research-playground/tree/other/examples/x",
            "https://github.com/hermes-labs-ai/eval-coverage-check/tree/main/examples/x",
            "https://example.com/hermes-labs-ai/research-playground/tree/main/examples/x",
            "examples",
            "examples/../x",
            "other/examples/x",
            "#x",
        ):
            with self.subTest(target):
                self.assertEqual(unlinked(f"[a]({target})", ["x"]), ["x"])


if __name__ == "__main__":
    unittest.main()
