# What gets skipped when a handoff note says “Done”?

You ask an AI agent to get an event page ready to announce. It corrects the start time and checks the page. It never tests the sign-up link. Then it leaves a one-word note for the next agent: “Done.”

An agent that starts in a new session may know only what the last one wrote down. If the note doesn’t mention the untested link, nothing tells the next agent to test it, and the event can go out with a broken sign-up.

This short Python script hands over the same half-finished work twice. The first note says “Done”. The second says what was checked, what the page showed and what’s still open. A fixed rule plays the next agent. It takes each note at its word, marks every item as skip or check, and picks the next step. The event is made up and no AI model runs, so this shows how a vague note can hide a check. It doesn’t measure how often real agents miss one.

## Run it

Download or clone this repository, open a terminal in this folder and run the script with Python 3. It needs no packages, account or internet connection.

```sh
python3 replay.py
```

| | Note 1: “Done” | Note 2: one checked item, one open check |
| --- | --- | --- |
| Fix the start time | Skip. The note says “Done”. | Skip. The note says the page now reads 7:00 PM. |
| Test the sign-up link | **Skip. The note says “Done”.** | **Check. The note lists it as unchecked.** |
| Next step | Announce the event | Finish the check, then announce |

## Take this with you

When you hand off work, write down what you checked, what you saw and what’s still open.

---

Hermes Labs researches AI reliability and publishes free tools and exercises. We made this one with AI assistance. [Try another](../../README.md#experiments) or [reuse it with attribution under CC BY 4.0](../../LICENSE).
