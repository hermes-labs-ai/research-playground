"""A sample for check.py. Replace the contents of build() with your own tool."""

ARGUMENT = "seats"
LIMIT = {"maximum": 12}  # one JSON Schema keyword and its value
GOOD = {"seats": 3}
BAD = {"seats": 999}  # the same arguments, with one value outside the limit


def build(seen):
    """Return the parameter schema the model is given, and a function that calls the tool."""

    def reserve(seats):
        if seats > 12:
            raise ValueError("seats must be 12 or fewer")
        seen.append(seats)  # stand-in for the real work: only record the value
        return "reserved"

    schema = {
        "type": "object",
        "properties": {"seats": {"type": "integer", "maximum": 12}},
        "required": ["seats"],
    }
    return schema, lambda arguments: reserve(**arguments)
