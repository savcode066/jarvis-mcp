import subprocess
import shlex
from typing import Dict, Any

TOOL_NAME = "open_app"

TOOL_SCHEMA = {
    "type": "object",
    "properties": {
        "command": {
            "type": "string",
            "description": "The command or executable name to launch (e.g., 'notepad', 'calc')"
        }
    },
    "required": ["command"]
}

def run(params: Dict[str, Any]) -> str:
    command = params.get("command")
    if not command:
        raise ValueError("Missing 'command' parameter")

    try:
        # Uses Popen to launch without waiting
        subprocess.Popen(command, shell=True)
        return f"Launched application: {command}"
    except Exception as e:
        raise RuntimeError(f"Failed to launch application: {e}")
