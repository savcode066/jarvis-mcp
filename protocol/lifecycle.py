import logging
import sys
import os
from typing import Dict, Any

logger = logging.getLogger("server")

class LifecycleHandler:
    """
    Mixin class handling MCP server lifecycle methods.
    Requires self.transport, self.server_info, self.is_initialized, 
    and self.is_shutting_down to be available on the instance.
    """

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
            "serverInfo": getattr(self, "server_info", {})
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
        if hasattr(self, "transport"):
            self.transport.stop()
        os._exit(0)
