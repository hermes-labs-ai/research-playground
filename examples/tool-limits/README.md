# Is your limit in the tool's schema, and does anything enforce it?

You write a limit on a tool argument the usual Pydantic way:

```python
def reserve(seats: Annotated[int, Field(ge=1, le=12)]) -> str:
```

Is the limit in the schema that the library builds for the model? Is a call with 999 stopped before your function runs? We gave this one function to nine Python libraries. This is the default behavior in these versions:

| Library | In the schema | After a call with 999 |
| --- | --- | --- |
| agno 3.3.6 | no | stopped |
| anthropic 2.25.0 | yes | stopped |
| dspy 3.5.1 | no | the function ran |
| llama-index-core 0.14.26 | no | the function ran |
| mcp 2.4.1 | yes | stopped |
| ollama 0.6.5 | no | not applicable, it only builds the schema |
| openai-agents 0.30.0 | yes | stopped |
| pydantic-ai-slim 2.84.0 | yes | stopped |
| smolagents 1.26.2 | no | the function ran |

"In the schema" means as a rule: the keys `minimum` and `maximum` on `seats`. Text does not count, because code that checks a call against the schema cannot apply it.

**LlamaIndex does send the limit to the model as text.** Its default description starts with the function's signature:

```text
reserve(seats: Annotated[int, FieldInfo(annotation=NoneType, required=True, metadata=[Ge(ge=1), Le(le=12)])]) -> str
```

The default definitions from agno, dspy, ollama and smolagents had the limit neither as a rule nor as text.

Writing the limit another way does not always change both answers:

| Library | Another way to write it | In the schema | After a call with 999 |
| --- | --- | --- | --- |
| dspy | `Tool(..., args={"seats": {"type": "integer", "minimum": 1, "maximum": 12}})` | yes | stopped |
| llama-index-core | `fn_schema=` with a Pydantic model | yes | the function ran |
| llama-index-core | the function wrapped in Pydantic's `validate_call` | no | stopped |
| smolagents | a `Tool` class with `minimum` and `maximum` in `inputs` | yes | the function ran |

Both LlamaIndex rows still send the signature text. DSPy checks each call against the tool's schema, so a limit in `args=` is enforced too.

## What to do

Check the limit inside the function as well, and state it in the docstring's `Args` section:

```python
    """Reserve seats.

    Args:
        seats: number of seats, from 1 to 12.
    """
    if not 1 <= seats <= 12:
        raise ValueError("seats must be from 1 to 12")
```

Written there, the text reached the tool definition in all nine libraries, and 999 was stopped in the eight that can call the function.

**A description inside `Field(...)` is not enough.** With `Field(ge=1, le=12, description="number of seats, from 1 to 12")` and an `Args` section without the limit, agno, dspy, ollama and smolagents dropped the text, so their definitions did not mention the limit at all. openai-agents used the docstring's text instead, but its schema still had the rule.

We measured both placements once, in the same versions on Python 3.12.13. They are not part of the replay.

## Check your own tool

`check.py` gives the same two answers for one tool. It needs only the standard library, so run it in the environment that has your framework.

> **This runs your file and calls the tool with a bad value.** Give the tool a stand-in body that has no real effect. Do not point it at a function that books, pays, sends or deletes.

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/tool-limits
python3 check.py my_tool.py
```

[`my_tool.py`](my_tool.py) is a sample without a framework. It prints:

```text
seats: {"maximum": 12}
In the schema: yes, as a rule
Enforced: yes, the function did not run (ValueError)
Control: 3 ran the function once, before and after the bad value
```

Here is a complete adapter for smolagents. Replace `reserve` with your tool's signature and docstring.

```python
from typing import Annotated

from pydantic import Field
from smolagents import ToolCallingAgent, tool
from smolagents.models import Model, get_tool_json_schema

ARGUMENT = "seats"
LIMIT = {"maximum": 12}
GOOD = {"seats": 3}
BAD = {"seats": 999}


def build(seen):
    @tool
    def reserve(seats: Annotated[int, Field(ge=1, le=12)]) -> str:
        """Reserve seats.

        Args:
            seats: number of seats.
        """
        seen.append(seats)  # stand-in for the real work
        return "reserved"

    agent = ToolCallingAgent(tools=[reserve], model=Model())  # no model is called
    schema = get_tool_json_schema(reserve)["function"]["parameters"]
    return schema, lambda arguments: agent.execute_tool_call("reserve", arguments)
```

With smolagents 1.26.2 it reports `In the schema: no, not as a rule` and `Enforced: no, the function ran with 999`. Add the check from [What to do](#what-to-do) above `seen.append(seats)`, indented to match, and only the second answer changes. Limit text in the docstring does not change the first, because it is not a rule.

For another framework, copy its adapter from [`replay.py`](replay.py). Your file defines:

- `ARGUMENT`, the argument to test.
- `LIMIT`, one JSON Schema keyword and its value, such as `{"maximum": 12}`, `{"pattern": "^R[0-9]+$"}` or `{"enum": ["half", "full"]}`.
- `GOOD` and `BAD`, two sets of arguments that differ only in that argument. The bad value must break the limit and have the right type, or a type check could stop it instead.
- `build(seen)`, which returns the parameter schema and a function that calls the tool. That function must work more than once. The tool's body appends the value it received to `seen`. If the call is async, wrap it in `asyncio.run`.

The exit code is 0 if the limit is in the schema and enforced, 1 if either is missing and 2 if the adapter does not work. The good value is called before and after the bad one. If it does not run the function exactly once each time, enforcement is `NOT MEASURED` and the exit code is 2. Otherwise a tool that always fails, or works only once, would look safe.

## Rebuild the tables

No model, account or API key is needed. It was run with Python 3.12.13, 3.13.15 and 3.14.7 on macOS (arm64), and needs one of those three minor versions.

```sh
python3 replay.py
```

The script installs [120 pinned packages](requirements.txt) from PyPI, about 460 MB, in a temporary environment. Nothing after the installation needs the network. The exit code is 0 if every row matches, 1 if any row differs and 2 if the replay could not run.

`python3 replay.py --no-limit` is a control: the default rows get a plain `int`, so none has the limit, every tool that can be called runs with 999, and the exit code is 1. Use `--workdir DIR` to keep the environment.

## How each row was measured

"Stopped" means that the function did not run with 999 but ran once with 3, both before and after.

| Library | How the tool was called |
| --- | --- |
| agno | `FunctionCall.execute` |
| anthropic | the `beta_tool` object's `call` |
| dspy | `dspy.Tool` called directly |
| llama-index-core | `call_tool_with_selection` |
| mcp | the server's `call_tool`, without a client connection |
| ollama | not called, only `convert_function_to_tool` |
| openai-agents | the function tool's `on_invoke_tool` |
| pydantic-ai-slim | a full `Agent` run with a scripted model |
| smolagents | a full `ToolCallingAgent` run with a scripted model |

LlamaIndex and DSPy were not run through a full agent, and smolagents' `CodeAgent` was not tested. google-genai and autogen-core were left out because the prototype gave no usable control for them.

## Already reported

We were not the first to see this. The status below was checked on 27 December 2026.

- **DSPy.** jayhemnani9910 reported both the behavior and its cause in [issue 10549](https://github.com/stanfordnlp/dspy/issues/10549), then closed it as not planned. Vamsi-2581 proposed a fix in [pull request 10560](https://github.com/stanfordnlp/dspy/pull/10560). A maintainer closed it without merging because the issue was closed, and invited a new issue if the behavior still affects someone.
- **LlamaIndex.** michaelkillgta reported it in [issue 23235](https://github.com/run-llama/llama_index/issues/23235), and [issue 24142](https://github.com/run-llama/llama_index/issues/24142) covers `pattern`. Both are open, as are three proposed fixes: [22671](https://github.com/run-llama/llama_index/pull/22671), [23237](https://github.com/run-llama/llama_index/pull/23237) and [24143](https://github.com/run-llama/llama_index/pull/24143).
- **Ollama.** [Pull request 718](https://github.com/ollama/ollama-python/pull/718), still open, would keep more of the generated schema for each argument.
- **Agno.** [Issue 10857](https://github.com/agno-agi/agno/issues/10857), closed as completed, is about a related case and notes that plain tool parameters lose their `Field` details.
- **smolagents.** A short search of its tracker found no report of this exact case.

## What this does not show

The tables cover one integer limit in one set of versions. They do not show what a model does with a limit, or whether a provider enforces the schema on its side. A valid number can still be the wrong one.

[Is the parcel count a number?](../numeric-arguments) compares declared types with the values in one saved call. This example compares the function you wrote, the schema a library made from it and an actual call.
