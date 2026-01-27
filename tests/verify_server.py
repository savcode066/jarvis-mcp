import sys
import json
import subprocess
import threading
import time
import os

# Adjust path to find server.py
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

def read_message(process):
    """
    Read a single framed message from the process stdout.
    """
    while True:
        line = process.stdout.readline()
        if not line:
            return None
        
        line_str = line.decode("utf-8").strip()
        if line_str.lower().startswith("content-length:"):
            length = int(line_str.split(":")[1].strip())
            # Read empty line
            process.stdout.readline()
            # Read body
            body = process.stdout.read(length)
            return json.loads(body.decode("utf-8"))

def send_message(process, message):
    encoded = json.dumps(message).encode("utf-8")
    header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("utf-8")
    process.stdin.write(header)
    process.stdin.write(encoded)
    process.stdin.flush()

def main():
    server_path = os.path.join(os.path.dirname(__file__), "..", "server.py")
    process = subprocess.Popen(
        [sys.executable, server_path],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=sys.stderr  # Let stderr pass through to console
    )

    print("--- Starting Verification ---")

    try:
        # 1. Initialize
        print("\n[Client] Sending initialize...")
        init_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test-client", "version": "1.0"}
            }
        }
        send_message(process, init_req)
        
        resp = read_message(process)
        print(f"[Server] Received: {resp}")
        assert resp["id"] == 1
        assert "serverInfo" in resp["result"]
        print("✅ Initialize Success")
        
        # 2. Initialized Notification
        print("\n[Client] Sending notifications/initialized...")
        init_notif = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
            "params": {}
        }
        send_message(process, init_notif)
        
        # 3. List Tools
        print("\n[Client] Sending tools/list...")
        list_req = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {}
        }
        send_message(process, list_req)
        
        resp = read_message(process)
        print(f"[Server] Received: {resp}")
        tools = resp["result"]["tools"]
        tool_names = [t["name"] for t in tools]
        assert "open_website" in tool_names
        assert "open_file" in tool_names
        assert "open_app" in tool_names
        print("✅ List Tools Success")

        # 4. Call Tool (open_website - chess.com)
        print("\n[Client] Sending tools/call (open_website chess.com)...")
        call_req = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "open_website",
                "arguments": {
                    "url": "https://chess.com"
                }
            }
        }
        send_message(process, call_req)
        
        resp = read_message(process)
        print(f"[Server] Received: {resp}")
        assert "content" in resp["result"]
        print("✅ Call Tool Success")

        # 5. Shutdown
        print("\n[Client] Sending shutdown...")
        shutdown_req = {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "shutdown",
            "params": {}
        }
        send_message(process, shutdown_req)
        
        resp = read_message(process)
        print(f"[Server] Received: {resp}")
        assert resp["result"] is None
        print("✅ Shutdown Success")

        # 6. Exit
        print("\n[Client] Sending notifications/exit...")
        exit_notif = {
            "jsonrpc": "2.0",
            "method": "notifications/exit",
            "params": {}
        }
        send_message(process, exit_notif)
        
        # Wait for process to exit
        try:
            process.wait(timeout=2)
            print("✅ Process Exited Cleanly")
        except subprocess.TimeoutExpired:
            print("❌ Process did not exit")
            process.kill()

    except Exception as e:
        print(f"❌ Verification Failed: {e}")
        process.kill()
    finally:
        if process.poll() is None:
            process.kill()

if __name__ == "__main__":
    main()
