import os
from typing import Dict, Any

TOOL_NAME = "open_file"

TOOL_SCHEMA = {
    "type": "object",
    "properties": {
        "path": {
            "type": "string",
            "description": "The absolute path to the file or directory to open"
        }
    },
    "required": ["path"]
}

def run(params: Dict[str, Any]) -> str:
    path = params.get("path")
    if not path:
        raise ValueError("Missing 'path' parameter")
    
    if not os.path.exists(path):
        raise FileNotFoundError(f"Path does not exist: {path}")

    try:
        os.startfile(path)
        return f"Opened path: {path}"
    except Exception as e:
        raise RuntimeError(f"Failed to open path: {e}")
