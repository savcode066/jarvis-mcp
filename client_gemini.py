import sys
import os
import json
import subprocess
import time
import traceback
from typing import List, Dict, Any
from google import genai
from google.genai import types
from google.genai import errors

from dotenv import load_dotenv

# --- Configuration ---
load_dotenv()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY not found in environment variables. Please check your .env file.")

class MCPClient:
    def __init__(self, server_script: str):
        self.server_script = server_script
        self.process = None
        self.tools_list = []

    def start(self):
        """Start the MCP server subprocess."""
        print(f"Starting MCP Server: {self.server_script}...")
        self.process = subprocess.Popen(
            [sys.executable, self.server_script],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=sys.stderr
        )
        self._initialize_server()

    def _initialize_server(self):
        """Perform MCP Handshake."""
        # 1. Initialize
        init_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "gemini-mcp-client", "version": "1.0"}
            }
        }
        self._send_message(init_req)
        resp = self._read_message()
        if not resp or "result" not in resp:
            raise RuntimeError(f"Initialization failed: {resp}")
        print("MCP Initialized.")

        # 2. Initialized Notification
        self._send_message({
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
            "params": {}
        })

        # 3. List Tools
        self._send_message({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {}
        })
        resp = self._read_message()
        if resp and "result" in resp:
            self.tools_list = resp["result"]["tools"]
            print(f"Discovered {len(self.tools_list)} tools.")
        else:
            print("Failed to list tools.")

    def _send_message(self, message: Dict):
        encoded = json.dumps(message).encode("utf-8")
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("utf-8")
        self.process.stdin.write(header)
        self.process.stdin.write(encoded)
        self.process.stdin.flush()

    def _read_message(self) -> Dict:
        while True:
            line = self.process.stdout.readline()
            if not line: return None
            line = line.decode("utf-8").strip()
            if line.lower().startswith("content-length:"):
                length = int(line.split(":")[1].strip())
                self.process.stdout.readline() # Consume empty line
                body = self.process.stdout.read(length)
                return json.loads(body.decode("utf-8"))

    def call_tool(self, name: str, arguments: Dict) -> Any:
        # Construct JSON-RPC request
        req = {
            "jsonrpc": "2.0",
            "id": int(time.time()),
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": arguments
            }
        }
        self._send_message(req)
        resp = self._read_message()
        
        if "error" in resp:
            return f"Error: {resp['error']['message']}"
        
        # Extract content
        content = resp["result"].get("content", [])
        text_content = []
        for item in content:
            if item.get("type") == "text":
                text_content.append(item.get("text", ""))
        
        return "\n".join(text_content) if text_content else "Success"

    def get_gemini_tools(self):
        """Convert MCP tools to Gemini function declarations."""
        declarations = []
        for tool in self.tools_list:
            declarations.append(types.FunctionDeclaration(
                name=tool["name"],
                description=tool["description"],
                parameters=tool["inputSchema"]
            ))
        return [types.Tool(function_declarations=declarations)]

def main():
    server_path = os.path.join(os.path.dirname(__file__), "server.py")
    client = MCPClient(server_path)
    
    try:
        client.start()
        
        # Initialize Gemini Client
        # Using the new google.genai.Client
        g_client = genai.Client(api_key=GEMINI_API_KEY)
        
        # Config for tools
        tool_config = types.GenerateContentConfig(
            tools=client.get_gemini_tools(),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True) # Manual control
        )

        if "gemini-1.5-flash" not in [m.name for m in g_client.models.list()]:
             # Fallback or just try a standard one if the specific one fails listing
             pass

        # Try using gemini-2.0-flash which is often the default/recommended
        chat = g_client.chats.create(
            model="gemini-2.0-flash-exp",
            config=tool_config
        )

        print("\n--- Gemini MCP Host (Type 'quit' to exit) ---")

        while True:
            user_input = input("\nYou: ")
            if user_input.lower() in ["quit", "exit"]:
                break
            
            try:
                # 1. Send message to Gemini (with retry logic)
                retries = 3
                response = None
                
                for attempt in range(retries):
                    try:
                        response = chat.send_message(user_input)
                        break
                    except errors.ClientError as e:
                        if e.code == 429:
                            if attempt < retries - 1:
                                print(f"[System] Rate limit exceeded. Waiting 20 seconds before retry ({attempt + 1}/{retries})...")
                                time.sleep(20)
                                continue
                        raise e
                
                if not response:
                    print("Failed to get response after retries.")
                    continue
                
                # The response object in the new SDK handles parts differently
                # We need to check for function calls in the candidates
                
                # Loop to handle multiple turns
                while True:
                    # Check the first candidate and its parts
                    if not response.candidates or not response.candidates[0].content.parts:
                        break
                        
                    parts = response.candidates[0].content.parts
                    
                    # Look for function calls
                    function_calls = [p.function_call for p in parts if p.function_call]
                    
                    if not function_calls:
                        print(f"[Gemini]: {response.text}")
                        break
                    
                    # Process function calls
                    function_responses = []
                    for fn in function_calls:
                        print(f"[Gemini] Requesting tool: {fn.name}({fn.args})")
                        
                        # Call MCP Tool
                        # fn.args is a dict-like object in the new SDK
                        args = {k: v for k, v in fn.args.items()} if fn.args else {}
                        result = client.call_tool(fn.name, args)
                        print(f"[MCP] Result: {result}")
                        
                        function_responses.append(types.FunctionResponse(
                            name=fn.name,
                            response={"result": result}
                        ))
                    
                    # Send results back to Gemini
                    # construct a specific part for function response
                    response_parts = [types.Part(function_response=fr) for fr in function_responses]
                    response = chat.send_message(response_parts)

            except Exception as e:
                print(f"Error: {e}")
                traceback.print_exc()

    except Exception as e:
        print(f"Client failed: {e}")
        traceback.print_exc()
    finally:
        if client.process:
            client.process.terminate()

if __name__ == "__main__":
    main()
