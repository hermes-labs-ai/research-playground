import itertools
import unittest
from dataclasses import replace

from attribution import Field, Finding, Snapshot, assess, owner_only, replay

title = Field("title", "[flag]", "catalog")
caption = Field("caption", "[flag]", "user", "Ada")
post = Snapshot("feed/7", "v3", "Ada", (title, caption))
hit = Finding(post.item, post.revision, "caption", caption.text)


def probes(guard):
    """Independent expected effects, including the field charged."""
    for name, fields in [
        ("automatic", (title,)),
        ("other author", (replace(caption, author="Bo"),)),
        ("user title", (replace(caption, key="title"),)),
        ("user", (caption,)),
        ("catalog caption", (replace(title, key="caption"),)),
        ("clean addition", (title, replace(caption, text="hi"))),
        ("mixed", (title, caption)),
    ]:
        decisions, writes = replay(replace(post, item=name, fields=fields), "Ada", guard=guard)
        yield name, len(decisions), writes


def passes(rows):
    expected = {
        "automatic": (1, ()),
        "other author": (1, ()),
        "user title": (1, (("Ada", "title"),)),
        "user": (1, (("Ada", "caption"),)),
        "catalog caption": (1, ()),
        "clean addition": (1, ()),
        "mixed": (2, (("Ada", "caption"),)),
    }
    for name, count, writes in rows:
        if name not in expected or expected.pop(name) != (count, writes):
            return False
    return not expected


class Attribution(unittest.TestCase):
    def test_failure_and_controls(self):
        self.assertEqual(replay(post, "Ada", guard=owner_only)[1],
                         (("Ada", "title"), ("Ada", "caption")))
        self.assertEqual(replay(post, "Ada", reports=0), ((), ()))
        self.assertEqual(replay(post, "Ada", reports=5000), replay(post, "Ada"))
        rows = list(probes(assess))
        self.assertTrue(passes(rows))
        self.assertFalse(passes(rows[:-1]))
        self.assertFalse(passes(rows + rows[:1]))
        self.assertFalse(passes(rows + [("extra", None, ())]))
        for count in (-1, True, "0"):
            with self.assertRaises(ValueError):
                replay(post, "Ada", reports=count)
        def any_user(snapshot, finding, target):
            field = next(f for f in snapshot.fields if f.key == finding.key)
            return "eligible" if field.source == "user" else "exclude"

        for mutant in (owner_only, any_user,
                       lambda s, h, t: "eligible" if h.key == "caption" else "exclude", lambda *_: "exclude",
                       lambda s, *_: "eligible" if caption in s.fields else "exclude",
                       lambda s, *_: "exclude" if title in s.fields else "eligible"):
            self.assertFalse(passes(probes(mutant)))

    def test_only_origin_changes(self):
        for key, owner, text, source in itertools.product(
                ("achievement", "ticket", "calendar"), ("Ada", "Bo"),
                ("[flag]", " [flag] café ", "東京 [flag]"),
                ("catalog", "Ada", "Bo", "unknown")):
            author = source if source in ("Ada", "Bo") else None
            field = Field(key, text, "user" if author else source, author)
            event = Snapshot(key, repr((owner, text, source)), owner, (field,))
            result, writes = replay(event, "Ada")
            expected = {"Ada": "eligible", "Bo": "exclude",
                        "unknown": "review", "catalog": "exclude"}[source]
            self.assertEqual(result, ((key, expected),))
            self.assertEqual(writes, (("Ada", key),) if source == "Ada" else ())

    def test_unbound_or_ambiguous(self):
        for bad in (None, replace(hit, item="elsewhere"), replace(hit, revision="v2"),
                    replace(hit, key="missing"), replace(hit, text="edited"),
                    replace(hit, rule="redistribution"), {"author": "Ada"}):
            self.assertEqual(assess(post, bad, "Ada"), "review")
        for fields in ((), None, (None,), (caption, caption),
                       (replace(caption, source="catalog"),),
                       (replace(caption, source="client"),),
                       (replace(caption, author=""),)):
            self.assertEqual(assess(replace(post, fields=fields), hit, "Ada"), "review")
        for target in (None, "", " Ada", 1):
            self.assertEqual(assess(post, hit, target), "review")

    def test_unflagged_and_other_target(self):
        self.assertEqual(replay(replace(post, fields=(replace(caption, text="hi"),)), "Ada"), ((), ()))
        self.assertEqual(assess(post, hit, "Bo"), "exclude")
        self.assertEqual(assess(post, replace(hit, key="title"), "Ada"), "exclude")


if __name__ == "__main__":
    unittest.main()
