import webbrowser
from typing import Dict, Any

TOOL_NAME = "open_website"

TOOL_SCHEMA = {
    "type": "object",
    "properties": {
        "url": {
            "type": "string",
            "description": "The URL to open in the default browser"
        }
    },
    "required": ["url"]
}

def run(params: Dict[str, Any]) -> str:
    url = params.get("url")
    if not url:
        raise ValueError("Missing 'url' parameter")
    
    # Basic validation
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    try:
        webbrowser.open(url)
        return f"Opened website: {url}"
    except Exception as e:
        raise RuntimeError(f"Failed to open website: {e}")
