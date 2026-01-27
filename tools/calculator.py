from typing import Dict

def add(args: Dict) -> str:
    a = args.get("a")
    b = args.get("b")
    if a is None or b is None:
        raise ValueError("Missing 'a' or 'b' arguments")
    return str(float(a) + float(b))

def multiply(args: Dict) -> str:
    a = args.get("a")
    b = args.get("b")
    if a is None or b is None:
        raise ValueError("Missing 'a' or 'b' arguments")
    return str(float(a) * float(b))

def calculator_handler(args: Dict) -> str:
    op = args.get("operation")
    if op == "add":
        return add(args)
    elif op == "multiply":
        return multiply(args)
    else:
        raise ValueError(f"Unknown operation: {op}")

def register(server):
    server.register_tool(
        name="calculator",
        handler=calculator_handler,
        description="A simple calculator",
        input_schema={
            "type": "object",
            "properties": {
                "operation": {"type": "string", "enum": ["add", "multiply"]},
                "a": {"type": "number"},
                "b": {"type": "number"}
            },
            "required": ["operation", "a", "b"]
        }
    )
