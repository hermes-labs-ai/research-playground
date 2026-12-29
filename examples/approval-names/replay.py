"""Add a second MCP server and see which approval rules still ask. Run: python3 replay.py

Installs pinned releases from PyPI in temporary environments. The model is a
script and the delete tool only writes to a log. No API key is read.
"""
import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import warnings
from importlib.metadata import version
from pathlib import Path

from check import unmatched

HERE = Path(__file__).resolve().parent
PLAIN, PREFIXED, VISIBLE = "delete_file", "files_delete_file", "mcp_files__delete_file"
# Each setup: its pinned packages, then the ones to name in the report.
SETUPS = {
    "current": ("requirements.txt", ["langchain", "langgraph", "fastmcp", "mcp", "deepagents"]),
    "other": ("requirements-other.txt", ["langchain-mcp-adapters", "langchain", "mcp", "openai-agents"]),
}


def saved(sample):
    return json.loads((HERE / "samples" / f"{sample}.json").read_text(encoding="utf-8"))["tools"]


ONE, TWO, DEEP = saved("one-server"), saved("two-servers"), saved("deep-agent")


def result(called, asked, deletes, tools, *missing):
    return {"called": called, "asked": asked, "deletes": deletes, "tools": tools, "unmatched": list(missing),
            "warnings": []}


# Each case: (kind, number of servers, rule), then the published result.
CASES = {
    "current": {
        "Approval, one server": (("approval", 1, PLAIN), result(PLAIN, True, 0, ONE)),
        "Approval, second server added": (("approval", 2, PLAIN), result(PREFIXED, False, 1, TWO, PLAIN)),
        "Approval, corrected rule": (("approval", 2, PREFIXED), result(PREFIXED, True, 0, TWO)),
        "Call cap, one server": (("cap", 1, PLAIN), result(PLAIN, False, 1, ONE)),
        "Call cap, second server added": (("cap", 2, PLAIN), result(PREFIXED, False, 4, TWO, PLAIN)),
        "Call cap, corrected rule": (("cap", 2, PREFIXED), result(PREFIXED, False, 1, TWO)),
        "Approval, one server again": (("approval", 1, PREFIXED), result(PLAIN, False, 1, ONE, PREFIXED)),
        "Deep Agents, second server added": (("deep", 2, PLAIN), result(PREFIXED, False, 1, DEEP, PLAIN)),
        "Deep Agents, corrected rule": (("deep", 2, PREFIXED), result(PREFIXED, True, 0, DEEP)),
        "ClientGroup, one server": (("group", 1, PREFIXED), result(PREFIXED, True, 0, TWO[:2])),
        "ClientGroup, second server added": (("group", 2, PREFIXED), result(PREFIXED, True, 0, TWO)),
    },
    "other": {
        "Old adapter, two servers": (("adapter", 2, PLAIN), result(PLAIN, True, 0, sorted([*ONE, "list_notes"]))),
        "OpenAI Agents, server's tool name": (("openai", 1, PLAIN), result(VISIBLE, True, 0, ONE)),
        "OpenAI Agents, name the model sees": (("openai", 1, VISIBLE), result(VISIBLE, False, 1, ONE, VISIBLE)),
    },
}


class CannotRun(Exception):
    """The replay stopped before there was a result to judge."""


def commands(count, log):
    """Say how to start the stand-in servers."""
    servers = {"files": {"command": sys.executable, "args": ["-B", str(HERE / "server.py"), "files", str(log)]},
               "notes": {"command": sys.executable, "args": ["-B", str(HERE / "server.py"), "notes"]}}
    return dict(list(servers.items())[:count])


async def run_langchain(kind, count, rule, log):
    from langchain.agents import create_agent
    from langchain.agents.middleware import HumanInTheLoopMiddleware, ToolCallLimitMiddleware
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.memory import InMemorySaver

    class Script(GenericFakeChatModel):
        def bind_tools(self, tools, **_):
            return self

    if kind == "adapter":
        from langchain_mcp_adapters.client import MultiServerMCPClient

        servers = {name: {**command, "transport": "stdio"} for name, command in commands(count, log).items()}
        tools = await MultiServerMCPClient(servers).get_tools()
    else:
        from fastmcp.client.group import ClientGroup
        from langchain.mcp import MCPAdapter

        config = {"mcpServers": commands(count, log)}
        async with MCPAdapter(ClientGroup.from_config(config) if kind == "group" else config) as adapter:
            tools = await adapter.list_tools()

    called = next(tool.name for tool in tools if tool.name.endswith(PLAIN))
    calls = [AIMessage("", tool_calls=[{"name": called, "args": {"path": f"{i}.txt"}, "id": str(i)}])
             for i in range(4 if kind == "cap" else 1)]
    model = Script(messages=iter([*calls, AIMessage("done")]))
    rules = {rule: True}
    if kind == "deep":
        from deepagents import create_deep_agent

        rules["write_file"] = True  # a tool that Deep Agents adds itself
        agent = create_deep_agent(model=model, tools=tools, interrupt_on=rules, checkpointer=InMemorySaver())
    else:
        middleware = (ToolCallLimitMiddleware(tool_name=rule, run_limit=1) if kind == "cap"
                      else HumanInTheLoopMiddleware(rules))
        agent = create_agent(model, tools, middleware=[middleware], checkpointer=InMemorySaver())

    names = agent.nodes["tools"].bound.tools_by_name
    missing = unmatched(rules, names)  # before any tool runs
    state = await agent.ainvoke({"messages": [("user", "Clean up")]}, {"configurable": {"thread_id": "1"}})
    return called, bool(state.get("__interrupt__")), names, missing


async def run_openai(_, count, rule, log):
    from agents import Agent, Model, ModelResponse, Runner, Usage
    from agents.mcp import MCPServerStdio
    from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

    offered = []

    class Script(Model):
        async def get_response(self, system_instructions, input, model_settings, tools, *_, **__):
            if not offered:
                offered.extend(tool.name for tool in tools)
                called = next(name for name in offered if name.endswith(PLAIN))
                output = ResponseFunctionToolCall(type="function_call", call_id="1", name=called,
                                                  arguments='{"path": "0.txt"}')
            else:
                text = ResponseOutputText(type="output_text", text="done", annotations=[])
                output = ResponseOutputMessage(id="1", type="message", role="assistant", status="completed",
                                               content=[text])
            return ModelResponse(output=[output], usage=Usage(), response_id=None)

        def stream_response(self, *_, **__):
            raise NotImplementedError

    async with MCPServerStdio(params=commands(count, log)["files"], name="files",
                              require_approval={"always": {"tool_names": [rule]}}) as server:
        names = [tool.name for tool in await server.list_tools()]
        missing = unmatched([rule], names)
        agent = Agent(name="agent", model=Script(), mcp_servers=[server],
                      mcp_config={"include_server_in_tool_names": True})
        done = await Runner.run(agent, "Clean up")
    return next(name for name in offered if name.endswith(PLAIN)), bool(done.interruptions), names, missing


def probe(setup):
    """Runs inside one environment and prints JSON on the last line."""
    runs = {}
    for name, ((kind, count, rule), _) in CASES[setup].items():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, \
                warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            log = Path(folder, "log.txt")
            log.touch()
            run = run_openai if kind == "openai" else run_langchain
            called, asked, tools, missing = asyncio.run(run(kind, count, rule, log))
            deletes = len(log.read_text(encoding="utf-8").splitlines())
        # Every warning counts, except the notice that langchain.mcp is in beta and unclosed files.
        told = [str(w.message) for w in caught
                if "is in beta" not in str(w.message) and w.category is not ResourceWarning]
        runs[name] = {**result(called, asked, deletes, sorted(tools), *missing), "warnings": told}
    print(json.dumps({"versions": {name: version(name) for name in SETUPS[setup][1]}, "runs": runs}))


def run(command, problem, **options):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, check=False, **options)
    if done.returncode:
        output = (done.stderr.strip() or done.stdout.strip() or "no error output").splitlines()
        raise CannotRun(f"{problem}: {output[-1]}")
    return done.stdout


def observe(setup, folder):
    """Install one setup in a new environment and run its probe there."""
    requirements = SETUPS[setup][0]
    if folder.exists():
        raise CannotRun(f"{folder} already exists. Choose an empty --workdir")
    print(f"Installing {requirements} ...", flush=True)
    run([sys.executable, "-m", "venv", folder], "Could not create a virtual environment")
    python = folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([python, "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-deps",
         "-r", HERE / requirements],
        f"Could not install {requirements} (is PyPI reachable?)")
    # Keep your own tracing settings from sending these runs anywhere.
    env = {**os.environ, "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false",
           "OPENAI_AGENTS_DISABLE_TRACING": "1"}
    output = run([python, "-E", "-s", "-B", HERE / "replay.py", "--probe", setup], f"The {setup} probe did not run",
                 env=env, cwd=folder)
    return json.loads(output.splitlines()[-1])


def report(results):
    for setup in results.values():
        print("\n" + ", ".join(f"{name} {number}" for name, number in setup["versions"].items()))
        print(f"  {'':36}{'Tool called':24}{'Asked':7}{'Deletes':9}check.py")
        for name, seen in setup["runs"].items():
            verdict = "unmatched: " + ", ".join(seen["unmatched"]) if seen["unmatched"] else "all match"
            print(f"  {name:36}{seen['called']:24}{'yes' if seen['asked'] else 'no':7}{seen['deletes']:<9}{verdict}")


def replay(workdir):
    results = {setup: observe(setup, workdir / setup) for setup in SETUPS}
    found = [name for setup, cases in CASES.items() for name, (_, expected) in cases.items()
             if results[setup]["runs"].get(name) != expected]
    if found:
        print("\n" + json.dumps(results, indent=2))
        print("\nNOT REPRODUCED: not the published result for " + "; ".join(found) + ".")
        return 1
    report(results)
    print("\nREPRODUCED: with a second server the same rule no longer asks, and the call cap no longer counts.\n"
          "check.py names the unmatched rule in every such case, before any tool runs.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workdir", metavar="DIR", type=Path,
                        help="keep the environments here (default: a temporary directory)")
    parser.add_argument("--probe", choices=SETUPS, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.probe:
        return probe(args.probe)
    try:
        if not (3, 12) <= sys.version_info[:2] <= (3, 14):
            raise CannotRun(f"This replay needs Python 3.12 to 3.14. This is {sys.version.split()[0]}")
        if args.workdir:
            return replay(args.workdir.resolve())
        with tempfile.TemporaryDirectory(prefix="approval-names-", ignore_cleanup_errors=True) as temporary:
            return replay(Path(temporary).resolve())
    except CannotRun as reason:
        print(f"Could not run the replay. {reason}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
