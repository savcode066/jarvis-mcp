import sys
import subprocess
import os
import json

def main():
    server_path = os.path.join(os.path.dirname(__file__), "..", "server.py")
    process = subprocess.Popen(
        [sys.executable, server_path],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=sys.stderr
    )

    print("--- Starting Simple Verification ---")
    
    # 1. Initialize
    init_req = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05", # 2024-11-05
            "capabilities": {},
            "clientInfo": {"name": "test-client", "version": "1.0"}
        }
    }
    
    encoded = json.dumps(init_req).encode("utf-8")
    header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("utf-8")
    process.stdin.write(header)
    process.stdin.write(encoded)
    process.stdin.flush()

    # Read Header
    while True:
        line = process.stdout.readline()
        if not line: break
        print(f"HEADER: {line}")
        if line.strip() == b"":
            break
            
    # Read Payload (just read some bytes to see)
    payload = process.stdout.read(1024) # Read potentially more than needed
    print(f"PAYLOAD: {payload}")
    
    process.kill()

if __name__ == "__main__":
    main()
