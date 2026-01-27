import sys
import logging
import traceback
import os
from typing import Dict, Any, Callable, Optional, List

from protocol.transport import StdioTransport
from protocol.jsonrpc import (
    JSONRPCRequest, JSONRPCResponse, JSONRPCError,
    PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INTERNAL_ERROR, INVALID_PARAMS
)

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', stream=sys.stderr)
logger = logging.getLogger("server")

class MCPServer:
    def __init__(self):
        self.transport = StdioTransport(self.handle_message)
        self.tools: Dict[str, Callable] = {}
        self.is_initialized = False
        self.is_shutting_down = False
        
        # Server Capabilities
        self.server_info = {
            "name": "jarvis-mcp",
            "version": "1.0.0"
        }

    def start(self):
        self.transport.start()
        # Keep main thread alive
        try:
            while self.transport._running:
                pass
        except KeyboardInterrupt:
            self.transport.stop()

    def register_tool(self, name: str, handler: Callable, description: str = "", input_schema: Dict = None):
        self.tools[name] = {
            "handler": handler,
            "description": description,
            "inputSchema": input_schema or {"type": "object", "properties": {}}
        }
        logger.info(f"Registered tool: {name}")

    def handle_message(self, message: Dict[str, Any]):
        # Handle Request
        if "method" in message:
            self.handle_request(message)
        # Handle Response (not implemented for server yet as we are not acting as client)
        elif "id" in message and ("result" in message or "error" in message):
            pass 
        else:
            logger.warning(f"Unknown message type: {message}")

    def handle_request(self, message: Dict[str, Any]):
        request_id = message.get("id")
        
        try:
            request = JSONRPCRequest.from_dict(message)
        except JSONRPCError as e:
            if request_id is not None:
                self.send_error(request_id, e.code, e.message, e.data)
            return

        # --- Request Dispatching ---
        try:
            if request.method == "initialize":
                result = self.handle_initialize(request.params)
            elif request.method == "notifications/initialized":
                # Notification, no response
                self.handle_initialized_notification(request.params)
                return
            elif request.method == "shutdown":
                result = self.handle_shutdown(request.params)
            elif request.method == "notifications/exit":
                self.handle_exit_notification(request.params)
                return
            elif request.method == "tools/list":
                result = self.handle_tools_list(request.params)
            elif request.method == "tools/call":
                result = self.handle_tools_call(request.params)
            else:
                raise JSONRPCError(METHOD_NOT_FOUND, f"Method {request.method} not found")

            # Send success response if it's a request (not notification)
            if not request.is_notification:
                self.send_response(request_id, result)

        except JSONRPCError as e:
            if not request.is_notification:
                self.send_error(request_id, e.code, e.message, e.data)
        except Exception as e:
            logger.error(f"Internal error: {traceback.format_exc()}")
            if not request.is_notification:
                self.send_error(request_id, INTERNAL_ERROR, "Internal Error", str(e))

    # --- Handlers ---

    def handle_initialize(self, params: Any) -> Dict[str, Any]:
        logger.info("Handling initialize")
        # In a real server, check protocol version, etc.
        return {
            "protocolVersion": "2024-11-05", # Latest MCP version
            "capabilities": {
                "tools": {
                    "listChanged": False 
                }
            },
            "serverInfo": self.server_info
        }

    def handle_initialized_notification(self, params: Any):
        logger.info("Client initialized")
        self.is_initialized = True

    def handle_shutdown(self, params: Any) -> None:
        logger.info("Server shutting down")
        self.is_shutting_down = True
        return None

    def handle_exit_notification(self, params: Any):
        logger.info("Clean exit")
        self.transport.stop()
        os._exit(0)

    def handle_tools_list(self, params: Any) -> Dict[str, Any]:
        tools_list = []
        for name, tool_info in self.tools.items():
            tools_list.append({
                "name": name,
                "description": tool_info["description"],
                "inputSchema": tool_info["inputSchema"]
            })
        return {"tools": tools_list}

    def handle_tools_call(self, params: Any) -> Dict[str, Any]:
        name = params.get("name")
        arguments = params.get("arguments", {})
        
        if name not in self.tools:
            raise JSONRPCError(METHOD_NOT_FOUND, f"Tool {name} not found")
        
        handler = self.tools[name]["handler"]
        try:
            # Execute the tool
            result_content = handler(arguments)
            
            # MCP expects content array
            # result_content should be a list of TextContent or ImageContent
            # For simplicity, we assume handler returns a string or list of dicts
            
            if isinstance(result_content, str):
                final_content = [{"type": "text", "text": result_content}]
            elif isinstance(result_content, list):
                final_content = result_content
            else:
                 final_content = [{"type": "text", "text": str(result_content)}]

            return {"content": final_content}

        except Exception as e:
            # Tool execution failed
            raise JSONRPCError(INTERNAL_ERROR, f"Tool execution failed: {str(e)}")

    # --- Helpers ---

    def send_response(self, id: Any, result: Any):
        response = JSONRPCResponse(id=id, result=result)
        self.transport.send(response.to_dict())

    def send_error(self, id: Any, code: int, message: str, data: Any = None):
        error = JSONRPCError(code, message, data)
        response = JSONRPCResponse(id=id, error=error)
        self.transport.send(response.to_dict())

if __name__ == "__main__":
    # Entry point
    server = MCPServer()
    
    # Import and register tools here
    # Register tools
    try:
        from tools import open_website, open_file, open_app
        for tool_module in [open_website, open_file, open_app]:
            server.register_tool(
                name=tool_module.TOOL_NAME,
                handler=tool_module.run,
                description=getattr(tool_module, "TOOL_DESCRIPTION", ""),
                input_schema=tool_module.TOOL_SCHEMA
            )
    except Exception as e:
        logger.error(f"Failed to register tools: {e}")

    server.start()
