// Replay a single synthetic response through Ollama's parser without a model.
package main

import (
	"encoding/json"
	"fmt"
	"log"
	"os"

	"github.com/ollama/ollama/api"
	"github.com/ollama/ollama/model/parsers"
)

const raw = `<tool_call>
<function=quote_shipping>
<parameter=parcels>3</parameter>
<parameter=weight_kg>2.5</parameter>
<parameter=postal_code>02139</parameter>
</function>
</tool_call>`

type observation struct {
	Tool  api.Tool       `json:"tool"`
	Calls []api.ToolCall `json:"tool_calls"`
}

func parse(count, weight string) (observation, error) {
	schema := fmt.Sprintf(`{
	  "type":"function",
	  "function":{"name":"quote_shipping","parameters":{
	    "type":"object",
	    "properties":{
	      "parcels":{"type":%q},
	      "weight_kg":{"type":%q},
	      "postal_code":{"type":"string"}
	    },
	    "required":["parcels","weight_kg","postal_code"]
	  }}
	}`, count, weight)
	var tool api.Tool
	if err := json.Unmarshal([]byte(schema), &tool); err != nil {
		return observation{}, err
	}
	var parser parsers.Qwen35Parser
	parser.Init([]api.Tool{tool}, nil, &api.ThinkValue{Value: false})
	_, _, calls, err := parser.Add(raw, true)
	if err != nil {
		return observation{}, err
	}
	if len(calls) != 1 || calls[0].Function.Name != tool.Function.Name {
		return observation{}, fmt.Errorf("expected one shipping quote call")
	}
	return observation{tool, calls}, nil
}

func main() {
	before, err := parse("int", "float")
	if err != nil {
		log.Fatal(err)
	}
	after, err := parse("integer", "number")
	if err != nil {
		log.Fatal(err)
	}
	out := json.NewEncoder(os.Stdout)
	out.SetEscapeHTML(false)
	out.SetIndent("", "  ")
	if err := out.Encode(map[string]any{"raw": raw, "before": before, "after": after}); err != nil {
		log.Fatal(err)
	}
}
