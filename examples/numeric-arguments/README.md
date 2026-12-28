# Is the parcel count a number?

A shipping quote needs three parcels, a weight of 2.5 kg and the postal code 02139. The assistant returns the same text in both trials. Which values should reach the quote service as numbers?

| Field | First declaration | Parsed value | Second declaration | Parsed value |
| --- | --- | --- | --- | --- |
| Parcels | `int` | `"3"` | `integer` | `3` |
| Weight in kg | `float` | `"2.5"` | `number` | `2.5` |
| Postal code | `string` | `"02139"` | `string` | `"02139"` |

[Inspect the one input and both parsed calls](replay.json). The tool name and visible digits agree. A service that requires numeric quantities could reject the first call. Converting every digit string would lose the leading zero in the postal code.

## Run the example

From this directory, use Python 3.10 or later. Both commands work offline with the standard library.

```sh
python3 check.py
python3 -m unittest -q
```

The first command reports two declarations to review and two mismatched values in the first call. The second call has matching field types. The tests also check that a boolean cannot stand in for a count and that a missing call differs from an omitted call sample.

## Check your own tool locally

Save one definition under `tool` in a file called `quote.json`. Include `tool_calls` to check one captured response before your application converts its arguments. Omit that key to inspect only the declaration. Keep private examples on your machine.

```json
{
  "tool": {
    "type": "function",
    "function": {
      "name": "quote_shipping",
      "parameters": {
        "type": "object",
        "properties": {"parcels": {"type": "integer"}},
        "required": ["parcels"]
      }
    }
  },
  "tool_calls": [
    {"function": {"name": "quote_shipping", "arguments": {"parcels": "3"}}}
  ]
}
```

```sh
python3 check.py quote.json
```

Expect `field 1: expected integer`. Change only the argument from `"3"` to `3` and run it again. Try `3.5` and `true`. Which would you allow as a parcel count?

- Field numbers follow the order in `properties`, starting at one. The report omits names and values. Use `-` as the path to read standard input.
- Exit 0 means the supported checks found no issue, 1 requests review and 2 means the checker could not read the record or support its shape. The built-in demonstration exits 0 after showing both outcomes.
- This exercise checks a single function with flat `integer`, `number`, `string` or `boolean` fields. It flags `int` and `float` and compares values against their suggested equivalents. A supplied call must be unique, name the tool, include required fields and use declared keys. Arguments can be an object or a JSON string encoding one.
- This exercise reads flat fields only, so for lists, nested objects or nullable fields run `python3 -m pip install jsonschema==4.26.0` and validate the saved arguments with this script, next to `quote.json`. It exits 1 if any value fails and, unlike `check.py`, prints argument values, so keep private examples on your machine.
  ```python
  import json
  from jsonschema import Draft202012Validator

  record = json.load(open("quote.json", encoding="utf-8"))
  schema = record["tool"]["function"]["parameters"]
  arguments = record["tool_calls"][0]["function"]["arguments"]
  if isinstance(arguments, str):
      arguments = json.loads(arguments)
  errors = list(Draft202012Validator(schema).iter_errors(arguments))
  for error in errors:
      print(error.json_path, error.message)
  raise SystemExit(bool(errors))
  ```
- The checker skips other schema constraints, including ranges, patterns and enumerations. A negative quantity can pass. Check business rules separately. No prompt, tool or model runs.

## Recreate the parser result

The [Go program](parser/main.go) sends one hand-written response through Ollama v0.40.23's [Qwen3.5 parser](https://github.com/ollama/ollama/blob/eaa0a17dfbf61ef062452e45f676c4d8ccc30803/model/parsers/qwen35.go#L25-L32) twice. Only the two numeric declarations change. Its [tool parser](https://github.com/ollama/ollama/blob/eaa0a17dfbf61ef062452e45f676c4d8ccc30803/model/parsers/qwen3coder.go#L260-L286) looks up each parameter's declared type before [converting the text](https://github.com/ollama/ollama/blob/eaa0a17dfbf61ef062452e45f676c4d8ccc30803/model/parsers/qwen3coder.go#L346-L378). The [JSON Schema numeric types](https://json-schema.org/understanding-json-schema/reference/numeric) are `integer` and `number`.

With Go 1.26.11 or compatible, run the following from this directory. The first build may download Go dependencies. No Ollama server or model weights are needed.

```sh
(cd parser && go run -mod=readonly .) > reproduced.json
cmp replay.json reproduced.json
```

This isolates one parser version. A different runtime might reject an unfamiliar type before inference or apply its own conversion rules. For a live failure, retain the raw reply and parsed arguments separately. Check the service receipt before assuming a call ran.

**Next exercise** · [What if the date is valid and the year is wrong?](../date-arguments)
