# Who wrote the achievement?

**Hermes Labs · 14 December 2026 · Xbox / GTA VI**

Imagine two reports with the same screenshot. In one, the game supplied the words. In the other, the player typed them. Can your enforcement service tell which is which after the report has been through a queue?

[Run the optional exercise in Colab](https://colab.research.google.com/github/hermes-labs-ai/research-replay-labs/blob/main/notebooks/canary.ipynb#scrollTo=attribution) or run these commands from this directory with Python 3.10 or later. No packages, accounts or network access required locally.

```sh
python3 attribution.py
python3 -m unittest -v
```

### What happened

On December 14, [Xbox Support](https://x.com/XBOXSupport/status/2132340890689585367) said some accounts received incorrect suspensions after achievements containing profanity were shared automatically and other players reported them. Xbox said it had issued a fix and started removing those suspensions. [VGC reproduces the statement](https://www.videogameschronicle.com/news/xbox-says-players-are-being-incorrectly-suspended-after-earning-gta-6-achievement-with-swearing-in-its-title/) and ties player reports to GTA VI’s Chapter 2 achievement. The statement itself names no game. [Microsoft documents achievement names as configurable game data](https://learn.microsoft.com/en-us/gaming/gdk/docs/services/fundamentals/portal-config/live-config-xbl-setup?view=gdk-2610).

The public account leaves the enforcement logic, use of AI, scale and final reversal count open. We can reproduce the outcome with a perfectly accurate text match and a single mistaken inference.

### The smallest failure

Our fictional policy covers writing a flagged phrase. A report requests inspection. The toy detector matches the literal marker `[flag]` in each field. The faulty rule charges the feed owner for each match. The replacement checks authorship before a simulated penalty write. Each write below names the field used as evidence against Ada.

| What Ada’s feed shows | Owner rule | Authorship check |
| --- | --- | --- |
| Automatic achievement | title | none |
| Ada types the same words | caption | caption |
| Automatic achievement plus a friendly reply | title | none |
| Both fields flagged | title and caption | caption only |
| Quote written by Bo | quote | none |
| Missing source | body | none pending review |

These are six synthetic cases. The counts measure writes in one replay, with no estimate of real-world error rates. Even the right account can have the wrong strike on its record.

### Try to break it

Change only the source of a title. The tests swap the authorship of titles and captions independently. That defeats a rule that trusts field names. A seven-probe check rejects missing, duplicate and unexpected observations. It catches six deliberately broken rules, including blocking every penalty and exempting every post with a catalog title.

The 72 combinations in `test_only_origin_changes` vary field name, feed owner, exact text and origin. Try an imported ticket subject beside an agent reply, or a calendar invitation beside an attendee note. The test checks the same contract under different labels and scripts. It does not exercise those products or test language detection.

### How to apply the check

1. At ingestion, keep each text field with its server-recorded source and author. Issue a new immutable revision when the text, locale rendering or attribution changes. Keep account and item IDs unique across tenants. Drop client claims about authorship.
2. Bind the internal policy finding to the item, revision, field, exact text and rule. A report can point to an item. Its count supplies no evidence of authorship. If a detector only sees flattened text and cannot identify the responsible field, send the case to review.
3. Call `assess(snapshot, finding, target)` at the last reversible step before a strike or suspension. Read the current canonical snapshot and check its revision within the write transaction. Deduplicate retries by decision identity. The example models neither persistence nor concurrency. A forged trusted snapshot or mistaken finding defeats its assumptions.
4. Treat `eligible` as one prerequisite. Apply the rest of the policy separately. `exclude` rules out this finding against this target. `review` withholds automatic action. Content visibility, deliberate redistribution and harassment need their own rules. Keeping the title out of a feed can still be appropriate.

### Which control belongs where?

| Control | What it can establish | Where it fails alone |
| --- | --- | --- |
| Static analysis | Locate penalty calls that bypass a required check | A correctly typed owner ID can still be the wrong actor |
| Runtime schema validation | Reject malformed records and duplicate keys | Two complete records can disagree about who wrote the text |
| Field attribution | Check this finding against this target at decision time | A producer can mislabel a field upstream |
| Behavioral canaries | Send paired reports through serialization, queues and a powerless substitute for the write service | Untested routes can still fail |
| Human review and rollback | Resolve ambiguous cases and repair prior penalties | First harm may already have occurred |

This applies the evidence distinction in [Precise Records, Unstable Meanings](../../notebooks/telemetry.ipynb) and the coverage discipline of [Behavioral Canarying](../../notebooks/canary.ipynb). LintLang examines agent inputs and Little Canary screens for prompt injection. Neither can supply a missing author. The guard needs no model.

For a first deployment, shadow one automatic feed and one editable field. Compare decisions by producer and locale. Count missing evidence, wrongful candidate writes and lost legitimate actions against labeled controls. Require all probes and exact effects before rollout. Stop automatic penalties on the affected route if the positive control disappears or a protected case receives a write. For recovery, trace past findings to their original revisions and review downstream strikes and restrictions individually. Preserve independently justified actions.
