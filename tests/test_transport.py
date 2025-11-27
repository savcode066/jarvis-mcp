"""
Simple test script to verify stdio transport works.
Run this to see if messages can be sent and received via stdio.
"""
import json
import sys
import time
import logging
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Configure logging to see what's happening
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

from protocol.transport import StdioTransport

# Track received messages
received_messages = []

def handle_message(msg):
    """Callback when a message is received."""
    print(f"\n✓ SERVER RECEIVED: {msg}")
    received_messages.append(msg)
    # Echo back the message
    transport.send({"echo": msg, "status": "received"})

# Create and start transport
transport = StdioTransport(handle_message)
transport.start()

print("Transport started. Waiting for messages on stdin...")
print("Send a message in the format:")
print("  Content-Length: <length>\\r\\n")
print("  \\r\\n")
print("  <json>")
print("\nExample:")
print("  Content-Length: 13\\r\\n")
print("  \\r\\n")
print("  {\"test\": 123}")
print("\nPress Ctrl+C to stop\n")

try:
    # Keep the program running
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print(f"\n\nStopped. Received {len(received_messages)} message(s)")
    transport.stop()
