# Does your approval rule still name a real tool?

A LangChain agent has one MCP server, `files`, and a rule that asks a person before `delete_file` runs. You add a second, unrelated server, `notes`. The same rule now asks nobody, and the delete runs.

| Setup | Rule | Tool the agent has | Asks first? | Deletes |
| --- | --- | --- | --- | --- |
| One server | `delete_file` | `delete_file` | Yes | 0 |
| Second server added | `delete_file` | `files_delete_file` | **No** | **1** |
| Second server added, rule corrected | `files_delete_file` | `files_delete_file` | Yes | 0 |

With two servers in one `MCPAdapter` config, each tool name gets its server's name in front. Approval rules match exact names, so the old rule matches nothing. LangChain gave no error or warning about it.

A call cap has the same problem. `ToolCallLimitMiddleware(tool_name="delete_file", run_limit=1)` allowed 1 delete with one server, 4 of 4 with two, and 1 again with the corrected name.

This is documented behavior with a surprising combined effect. LangChain [documents the prefix](https://docs.langchain.com/oss/python/langchain/mcp/connections#multiple-servers), and its JavaScript page [warns about approval rules](#already-documented). We ran this on December 29, 2026 with langchain 1.7.1. `langchain.mcp` is in beta, so it may change.

## Check your own agent

Copy [`check.py`](check.py) next to your code. It needs only Python 3.10 or later. Compare the names when your program starts, before the agent runs:

```python
from check import unmatched

rules = {"delete_file": True}  # the dict you give to interrupt_on
agent = create_agent(model, tools, middleware=[HumanInTheLoopMiddleware(rules)], checkpointer=checkpointer)

missing = unmatched(rules, agent.nodes["tools"].bound.tools_by_name)
if missing:
    raise SystemExit(f"These approval rules match no tool: {missing}")
```

**Take the tool names from the running agent, not from your source code.** The source still says `delete_file`.

- **LangChain and Deep Agents:** use `agent.nodes["tools"].bound.tools_by_name`, as above. It includes tools that Deep Agents adds itself, such as `write_file`. It is an internal attribute, tested only on the versions in [`requirements.txt`](requirements.txt).
- **Call caps:** pass the name as a list, `unmatched(["delete_file"], ...)`.
- **OpenAI Agents SDK:** use the server's own names, `[tool.name for tool in await server.list_tools()]`, not the names the model sees. [See why](#other-cases).

You can also save both lists in a file, such as [`samples/two-servers.json`](samples/two-servers.json), and check it offline:

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/approval-names
python3 check.py samples/two-servers.json
```

```text
"delete_file" matches no tool. Close name: "files_delete_file"
What to do: stop, and compare each rule with the tool it was meant for. A close name is only a hint.
```

| Exit code | Meaning |
| --- | --- |
| 0 | Every active rule name matches a tool. |
| 1 | At least one active rule name matches no tool. |
| 2 | The check cannot decide: the file is missing, unreadable or has the wrong shape, there are no tools, or no rule is active. |

Matching is exact, including case and spaces. A rule set to `False` asks for no approval in LangChain, so it is not active. The command mentions it if it matches no tool, and the function leaves it out. `unmatched` raises `ValueError` where the command exits with 2. Neither calls a tool.

## What to do

Any one of these helps:

- **Stop at startup** if a rule matches no tool, as above.
- **Build the rules from the loaded tools.** [LangChain's Python page](https://docs.langchain.com/oss/python/langchain/mcp/tools#human-in-the-loop) shows how. Its example asks only for tools that their server marks as destructive.
- **Use `ClientGroup` from the start.** It adds the prefix even with one server, so a second server does not rename the first one's tools:

  ```python
  from fastmcp.client.group import ClientGroup

  adapter = MCPAdapter(ClientGroup.from_config(config))
  ```

  If you switch an existing agent to it, correct the rules at the same time.

## What a clean check does not show

Exit code 0 means only that each active rule name matches a supplied tool. It does not show that every dangerous tool has a rule, or that the agent is safe.

- **A rule can match the wrong tool.** Deep Agents has its own `read_file`. A rule with that name still matches after your server's tool becomes `files_read_file`.
- **Tools loaded later need a new check.** Until they load, a rule for one is reported as unmatched.
- **Subagents have their own tools.** The main agent's list does not include them. Check each subagent's rules against its own tools. In Deep Agents a subagent can inherit the main agent's rules, so a correct rule for a tool only the subagent has is reported as unmatched here. Compare that rule with the subagent's tools instead.
- **A rule can match and still not ask,** for example when its `when` function returns `False`.

To see what changed between two saved tool lists from one server, use the [tool list comparison in hook-dispatch](../hook-dispatch#did-the-tool-catalog-change). It compares tools with tools. This check compares your rules with the tools, and it needs no earlier list.

## Other cases

The replay runs these too:

- **The reverse mistake.** With one server and the rule `files_delete_file`, the agent does not ask either. This can happen when you remove a server.
- **Deep Agents 0.7.58.** `interrupt_on` misses the renamed tool in the same way. An open pull request, [deepagents #8572](https://github.com/langchain-ai/deepagents/pull/8572), would add a second kind of rule. We applied it to a copy, outside the replay: both kinds miss the tool when they use the old name.
- **Moving from `langchain-mcp-adapters`.** In 0.3.2, two servers with default settings keep the plain name, and the rule `delete_file` asks. Move the same servers to `MCPAdapter` and it no longer does. The [migration guide](https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters#constructor-arguments) says that prefixing is now automatic for several servers.
- **OpenAI Agents SDK 0.30.0.** With `include_server_in_tool_names`, the model sees `mcp_files__delete_file`, but `require_approval` needs `delete_file`. With the visible name it does not ask, and the delete runs.

## Run the replay

It needs Python 3.12 to 3.14, a connection to PyPI and about 350 MB of disk space. It installs pinned releases in two temporary environments. The model is a script, and [the delete tool](server.py) only adds a line to a log. No account, API key or AI model is used.

```sh
python3 replay.py
```

It prints one line per case and ends with:

```text
REPRODUCED: with a second server the same rule no longer asks, and the call cap no longer counts.
check.py names the unmatched rule in every such case, before any tool runs.
```

Exit code 0 means every case matched, 1 means something differs and 2 means the replay could not run. `python3 -m unittest` tests both scripts offline.

## Already documented

- [LangChain's JavaScript MCP page](https://docs.langchain.com/oss/javascript/langchain/mcp/tools#human-in-the-loop) says: "An unprefixed key never matches, so the tool runs without approval." We found no such warning on the [Python page](https://docs.langchain.com/oss/python/langchain/mcp/tools).
- [langchainjs #11759](https://github.com/langchain-ai/langchainjs/pull/11759) by [byhow](https://github.com/byhow), merged in September 2026, makes the JavaScript adapter add the prefix even with one server, "so adding a server never renames the tools already in use".
- [fleet-deepagents-export #20](https://github.com/langchain-ai/fleet-deepagents-export/pull/20) by [stephen-chu](https://github.com/stephen-chu), opened in June 2026, describes approval rules that never matched for a different reason: their keys held a URL and a source as well as the tool name.

We found no public report of someone affected by adding a second server. How common it is is unknown.
