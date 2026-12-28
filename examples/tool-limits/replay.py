"""Give one Python limit to nine tool libraries. Run: python3 replay.py

Installs the pinned releases in their own virtual environment, reads the schema
each library builds and calls each tool with 3 and with 999. A scripted stand-in
replaces the model. No API key is read.
"""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

from check import enforcement, measure

HERE = Path(__file__).resolve().parent
LIMIT = {"minimum": 1, "maximum": 12}
NOT_CALLED = "not applicable"  # the library only builds a schema

# (library, how the limit is written): (in the schema as a rule, what happened to 999)
EXPECTED = {
    ("agno", "default"): (False, "stopped"),
    ("anthropic", "default"): (True, "stopped"),
    ("dspy", "default"): (False, "ran with 999"),
    ("llama-index-core", "default"): (False, "ran with 999"),
    ("mcp", "default"): (True, "stopped"),
    ("ollama", "default"): (False, NOT_CALLED),
    ("openai-agents", "default"): (True, "stopped"),
    ("pydantic-ai-slim", "default"): (True, "stopped"),
    ("smolagents", "default"): (False, "ran with 999"),
    ("dspy", "args= with a schema"): (True, "stopped"),
    ("llama-index-core", "fn_schema= with a model"): (True, "ran with 999"),
    ("llama-index-core", "validate_call wrapper"): (False, "stopped"),
    ("smolagents", "Tool class inputs"): (True, "ran with 999"),
}
# With --no-limit, the default rows get a plain int. No schema has the limit and nothing is stopped.
CONTROL = {
    key: (False, outcome if outcome == NOT_CALLED else "ran with 999") if key[1] == "default" else (in_schema, outcome)
    for key, (in_schema, outcome) in EXPECTED.items()
}


# --- The probe. Everything down to probe() runs inside the new environment. ---

def make_reserve(seen, limited=True):
    """Return the tool function. Its body only records the value it received."""
    from typing import Annotated
    from pydantic import Field

    def reserve(seats: Annotated[int, Field(ge=1, le=12)] if limited else int) -> str:
        """Reserve seats.

        Args:
            seats: number of seats.
        """
        seen.append(seats)
        return "reserved"

    return reserve


def agno(reserve):
    from agno.tools.function import Function, FunctionCall
    function = Function.from_callable(reserve)
    function.process_entrypoint()
    return function.to_dict()["parameters"], lambda args: FunctionCall(function=function, arguments=args).execute()


def anthropic(reserve):
    from anthropic import beta_tool
    tool = beta_tool(reserve)
    return tool.to_dict()["input_schema"], tool.call


def dspy(reserve, **options):
    import dspy
    tool = dspy.Tool(reserve, **options)
    return tool.as_function_tool().parameters, lambda args: tool(**args)


def llama_index(reserve, **options):
    from llama_index.core.llms.llm import ToolSelection
    from llama_index.core.tools import FunctionTool
    from llama_index.core.tools.calling import call_tool_with_selection
    tool = FunctionTool.from_defaults(reserve, **options)
    return tool.metadata.get_parameters_dict(), lambda args: call_tool_with_selection(
        ToolSelection(tool_id="1", tool_name="reserve", tool_kwargs=args), [tool])


def mcp(reserve):
    from mcp.server import MCPServer
    server = MCPServer("local")
    server.tool()(reserve)
    listed = asyncio.run(server.list_tools())[0].model_dump(mode="json", by_alias=True)
    return listed["inputSchema"], lambda args: asyncio.run(server.call_tool("reserve", args))


def ollama(reserve):
    from ollama._utils import convert_function_to_tool
    tool = convert_function_to_tool(reserve).model_dump(mode="json", exclude_none=True)
    return tool["function"]["parameters"], None


def openai_agents(reserve):
    from agents import function_tool
    from agents.tool_context import ToolContext
    tool = function_tool(reserve)

    def call(args):
        text = json.dumps(args)
        context = ToolContext(context=None, tool_name="reserve", tool_call_id="1", tool_arguments=text)
        return asyncio.run(tool.on_invoke_tool(context, text))

    return tool.params_json_schema, call


def pydantic_ai(reserve):
    from pydantic_ai import Agent
    from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
    from pydantic_ai.models.function import FunctionModel
    from pydantic_ai.models.test import TestModel

    def call(args):
        replies = iter([ToolCallPart("reserve", args), TextPart("done")])
        agent = Agent(FunctionModel(lambda messages, info: ModelResponse(parts=[next(replies)])))
        agent.tool_plain(reserve)
        return agent.run_sync("Reserve seats.")

    model = TestModel(call_tools=[])  # records the tools it was offered
    agent = Agent(model)
    agent.tool_plain(reserve)
    agent.run_sync("Reserve seats.")
    return model.last_model_request_parameters.function_tools[0].parameters_json_schema, call


def smolagents_run(tool):
    """Run a whole ToolCallingAgent. The scripted model asks for the tool, then finishes."""
    from smolagents import ToolCallingAgent
    from smolagents.models import (ChatMessage, ChatMessageToolCall, ChatMessageToolCallFunction, MessageRole,
                                   Model, get_tool_json_schema)

    def call(args):
        steps = iter([("reserve", args), ("final_answer", {"answer": "done"})])

        class Scripted(Model):
            def generate(self, messages, **options):
                name, arguments = next(steps)
                function = ChatMessageToolCallFunction(name=name, arguments=arguments)
                return ChatMessage(role=MessageRole.ASSISTANT, content="",
                                   tool_calls=[ChatMessageToolCall(id=name, type="function", function=function)])

        return ToolCallingAgent(tools=[tool], model=Scripted(), verbosity_level=0, max_steps=2).run("Reserve seats.")

    return get_tool_json_schema(tool)["function"]["parameters"], call


def smolagents(reserve):
    from smolagents import tool
    return smolagents_run(tool(reserve))


def smolagents_class(seen):
    from smolagents import Tool

    class Reserve(Tool):
        name = "reserve"
        description = "Reserve seats."
        inputs = {"seats": {"type": "integer", "description": "number of seats", "minimum": 1, "maximum": 12}}
        output_type = "string"

        def forward(self, seats):
            seen.append(seats)
            return "reserved"

    return smolagents_run(Reserve())


def llama_index_model(seen):
    from pydantic import BaseModel, Field

    class Seats(BaseModel):
        seats: int = Field(ge=1, le=12)

    return llama_index(make_reserve(seen), fn_schema=Seats)


def llama_index_wrapped(seen):
    from pydantic import validate_call
    return llama_index(validate_call(make_reserve(seen)))


DEFAULTS = {
    "agno": agno, "anthropic": anthropic, "dspy": dspy, "llama-index-core": llama_index, "mcp": mcp,
    "ollama": ollama, "openai-agents": openai_agents, "pydantic-ai-slim": pydantic_ai, "smolagents": smolagents,
}
OTHERS = {
    ("dspy", "args= with a schema"):
        lambda seen: dspy(make_reserve(seen), args={"seats": {"type": "integer", **LIMIT}}),
    ("llama-index-core", "fn_schema= with a model"): llama_index_model,
    ("llama-index-core", "validate_call wrapper"): llama_index_wrapped,
    ("smolagents", "Tool class inputs"): smolagents_class,
}


def probe(limited):
    """Measure every row and print them as one line of JSON."""
    builds = {(name, "default"): lambda seen, adapt=adapt: adapt(make_reserve(seen, limited))
              for name, adapt in DEFAULTS.items()}
    rows = []
    for (library, way), build in {**builds, **OTHERS}.items():
        result = measure(build, "seats", LIMIT, {"seats": 3}, {"seats": 999})
        outcome = NOT_CALLED if library == "ollama" else enforcement(result)
        rows.append([library, version(library), way, result.in_schema, outcome])
    print(json.dumps(rows))


# --- The replay. ---

class CannotRun(Exception):
    """The replay stopped before there was a result to judge."""


def judge(rows, expected=EXPECTED):
    """Return the exit code: 0 only if every row is present once and matches the table."""
    seen = {(library, way): (in_schema, outcome) for library, _, way, in_schema, outcome in rows}
    return 0 if len(rows) == len(expected) and seen == expected else 1


def probe_environment(environ, home):
    """Pass on only what Python needs to start. Leave out API keys, proxies and library settings."""
    needed = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL")
    kept = {name: value for name, value in environ.items() if name.upper() in needed}
    home = str(home)
    return {
        **kept, "HOME": home, "USERPROFILE": home, "XDG_CACHE_HOME": home, "HF_HOME": home,
        "DSPY_CACHEDIR": home, "LLAMA_INDEX_CACHE_DIR": home, "PYTHONDONTWRITEBYTECODE": "1",
        "AGNO_TELEMETRY": "false", "HF_HUB_DISABLE_TELEMETRY": "1", "OPENAI_AGENTS_DISABLE_TRACING": "1",
    }


def run(command, problem, env=None):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, check=False, env=env)
    if done.returncode:
        lines = (done.stderr.strip() or done.stdout.strip() or "no error output").splitlines()
        raise CannotRun(f"{problem}: {lines[-1]}")
    return done.stdout


def observe(workdir, limited):
    """Install the pinned releases in a new environment and run the probe there."""
    env, home = workdir / "env", workdir / "home"
    if env.exists():
        raise CannotRun(f"{env} already exists. Choose an empty --workdir")
    print("Installing the packages in requirements.txt ...", flush=True)
    run([sys.executable, "-m", "venv", env], "Could not create a virtual environment")
    home.mkdir(exist_ok=True)
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([python, "-I", "-m", "pip", "install", "--quiet", "--no-cache-dir", "--disable-pip-version-check",
         "-r", HERE / "requirements.txt"], "Could not install requirements.txt (is PyPI reachable?)")
    command = [python, HERE / "replay.py", "--probe"] + ([] if limited else ["--no-limit"])
    output = run(command, "The probe did not run", probe_environment(os.environ, home))
    return json.loads(output.splitlines()[-1])


def show(rows):
    print(f"\n{'library':<26} {'how the limit is written':<25} {'in the schema':<14} after a call with 999")
    for library, release, way, in_schema, outcome in rows:
        print(f"{library + ' ' + release:<26} {way:<25} {'yes' if in_schema else 'no':<14} {outcome}")


def replay(workdir, limited):
    rows = observe(workdir, limited)
    show([row for row in rows if row[2] == "default"])
    show([row for row in rows if row[2] != "default"])
    print("\n'In the schema' means as a rule. A limit written only as text counts as no.")
    code = judge(rows)
    if limited:
        print("\nREPRODUCED: every row matches the published tables." if code == 0 else
              "\nNOT REPRODUCED: at least one row differs from the published tables.")
    else:
        print("\nControl: the default rows used a plain int. " + (
            "None had the limit in the schema and none stopped 999." if judge(rows, CONTROL) == 0 else
            "UNEXPECTED: a row still had the limit in the schema or stopped 999, or another row changed."))
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workdir", metavar="DIR", type=Path,
                        help="keep the environment here (default: a temporary directory)")
    parser.add_argument("--no-limit", action="store_true",
                        help="control: use a plain int in the default rows, so the tables must differ")
    parser.add_argument("--probe", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.probe:
        return probe(not args.no_limit)
    try:
        if not (3, 12) <= sys.version_info[:2] <= (3, 14):
            raise CannotRun(f"This replay needs Python 3.12 to 3.14. This is {sys.version.split()[0]}")
        if args.workdir:
            return replay(args.workdir.resolve(), not args.no_limit)
        with tempfile.TemporaryDirectory(prefix="tool-limits-") as temporary:
            return replay(Path(temporary).resolve(), not args.no_limit)
    except CannotRun as reason:
        print(f"Could not run the replay. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
