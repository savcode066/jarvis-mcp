from typing import Any, Dict, List, Optional, Union
import json

class JSONRPCError(Exception):
    def __init__(self, code: int, message: str, data: Any = None):
        self.code = code
        self.message = message
        self.data = data
        super().__init__(self.message)

    def to_dict(self) -> Dict[str, Any]:
        error = {"code": self.code, "message": self.message}
        if self.data is not None:
            error["data"] = self.data
        return error

# Standard JSON-RPC 2.0 Error Codes
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

class JSONRPCResponse:
    def __init__(self, id: Union[str, int, None], result: Any = None, error: Optional[JSONRPCError] = None):
        self.id = id
        self.result = result
        self.error = error

    def to_dict(self) -> Dict[str, Any]:
        resp = {"jsonrpc": "2.0", "id": self.id}
        if self.error:
            resp["error"] = self.error.to_dict()
        else:
            resp["result"] = self.result
        return resp

class JSONRPCRequest:
    def __init__(self, method: str, params: Optional[Union[List, Dict]] = None, id: Union[str, int, None] = None):
        self.method = method
        self.params = params
        self.id = id

    @property
    def is_notification(self) -> bool:
        return self.id is None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JSONRPCRequest':
        if "jsonrpc" not in data or data["jsonrpc"] != "2.0":
            raise JSONRPCError(INVALID_REQUEST, "Invalid JSON-RPC version")
        if "method" not in data or not isinstance(data["method"], str):
            raise JSONRPCError(INVALID_REQUEST, "Method not specified or invalid")
        
        return cls(
            method=data["method"],
            params=data.get("params"),
            id=data.get("id")
        )
