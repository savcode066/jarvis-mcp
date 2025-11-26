"""
STDIO Input and STDIO Output
"""
import sys
import json
import threading

class StdioTransport:
    """
    Minimal MCP-compatible transport using stdio.
    Reads framed JSON messages from stdin and sends framed messages to stdout.
    """

    def __init__(self, on_message):
        """
        :param on_message: callback(message_dict) that is called
                           whenever a full JSON message is received.
        """
        self.on_message = on_message
        self._running = False

    # ------------------------------------------------------------
    # Sending Messages
    # ------------------------------------------------------------
    def send(self, message: dict):
        """
        Serialize a dict to JSON and send it with proper MCP framing:
            Content-Length: xxx\r\n
            \r\n
            {json}
        """
        encoded = json.dumps(message).encode("utf-8")
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("utf-8")

        sys.stdout.buffer.write(header)
        sys.stdout.buffer.write(encoded)
        sys.stdout.buffer.flush()

    # ------------------------------------------------------------
    # Reading Messages
    # ------------------------------------------------------------
    def _read_loop(self):
        """
        Continuously read framed JSON messages from stdin.
        """
        while self._running:
            length = self._read_content_length()
            if length is None:
                continue

            body = sys.stdin.buffer.read(length)
            message = json.loads(body.decode("utf-8"))

            # Pass the message to the server's handler
            self.on_message(message)

    def _read_content_length(self):
        """
        Reads header lines until it finds Content-Length.
        Returns int length or None.
        """
        while True:
            line = sys.stdin.readline()
            if not line:
                return None  # end of stream

            line = line.strip()

            # Empty line = end of headers
            if line == "":
                continue

            if line.lower().startswith("content-length:"):
                try:
                    return int(line.split(":")[1].strip())
                except:
                    return None

    # ------------------------------------------------------------
    # Lifecycle Management
    # ------------------------------------------------------------
    def start(self):
        """Start listening on a separate thread."""
        self._running = True
        thread = threading.Thread(target=self._read_loop, daemon=True)
        thread.start()

    def stop(self):
        """Stop the reading thread."""
        self._running = False
