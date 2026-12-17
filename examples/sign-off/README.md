# Would you sign off?

[Download the five-case exercise](https://raw.githubusercontent.com/hermes-labs-ai/research-replay-labs/main/examples/sign-off/sign-off-scorm12.zip) · About five minutes · English · No account needed for practice

An assistant picks the right tool and supplies a date in the past. A queue service confirms the right ticket but names a different attempt. Which records would you accept?

**For a learner.** Extract the ZIP and open `index.html` in a browser with JavaScript enabled. Keep the files together. Each choice gets an explanation. The exercise runs offline and keeps your practice answers in the page until you close or reload it.

**For an instructor.** First try the original ZIP in a private test course. For example, in [Moodle](https://docs.moodle.org/501/en/SCORM_settings), add a SCORM package and upload the ZIP without extracting it. Choose a score-based grade out of 100. Launch in a learner role and check that four correct answers result in 80. Start a fresh platform attempt to record a new score.

There are five single-answer questions, worth 20 points each. A fresh graded launch marks the attempt incomplete. The fifth answer submits the score and a completion status in a normal SCORM 1.2 session for credit. Completion carries no passing threshold here. The practice button never updates that score. After an interruption, reopen the activity from the course to start over. A page restored with the browser’s Back button can continue in practice mode. If the platform cannot confirm the result, check the gradebook before retrying. A partial write is possible.

The package reads the mode, credit setting and lesson status. It sends no individual answers and requests no learner identity. The host platform controls its own records. If the SCORM API is unreachable or the session is read-only, the exercise remains available for practice. The answer key is visible in the source, so use it for discussion or self-assessment.

## Debrief

Ask each person to pick one mistake and name the smallest check that would catch it in their work.

| Case | Check | Original evidence |
| --- | --- | --- |
| March pickup | Compare the requested year to the proposed argument. | [Recorded date calls](../date-arguments) |
| Parcel quote | Check each field’s type before changing its value. | [Two versions of one call](../numeric-arguments) |
| Ticket lookup | Separate tool execution from what the next request received. | [Eight simulated observations](../tool-return) |
| Ticket move | Match the service receipt to the attempt under review. | [Two-reader exercise](../agent-traces) |
| Fundraising update | Keep missing status explicit before adding amounts. | [Case D48 and its paired answer](../donor-updates) |

These cases use fictional inputs. They do not estimate model accuracy. Original teaching material by Hermes Labs, 2026. [CC BY 4.0](../../LICENSE).

## Adapt and check

Edit the cases in `course.js`. Keep five questions and one correct answer per question. Rebuild with Python 3.10+ and run the package and runtime checks with Python and Node.js 20+.

```sh
python3 -B build.py
python3 -B -m unittest discover -q
node --test session.test.cjs
```

The package contains a single learning object, a root manifest and local assets. The manifest was checked with the SCORM 1.2 schemas from [Moodle’s reference test archive](https://github.com/moodle/moodle/blob/a8cfae9d7aa3eab9c4771e5f667eef0f60c92b2c/public/mod/scorm/tests/packages/RuntimeMinimumCalls_SCORM12.zip). Browser checks used [scorm-again](https://www.npmjs.com/package/scorm-again/v/3.7.2) in a local parent frame. Neither the reference package nor the runtime ships in this ZIP. Test your own platform before assigning the exercise.
