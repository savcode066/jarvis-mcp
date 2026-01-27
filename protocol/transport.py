"""
STDIO Input and STDIO Output
"""
import sys
import json
import threading
import logging

logger = logging.getLogger(__name__)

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

        logger.info(f"Sending message: {message}")
        sys.stdout.buffer.write(header)
        sys.stdout.buffer.write(encoded)
        sys.stdout.buffer.flush()
        logger.debug(f"Sent {len(encoded)} bytes")

    # ------------------------------------------------------------
    # Reading Messages
    # ------------------------------------------------------------
    def _read_loop(self):
        """
        Continuously read framed JSON messages from stdin.
        """
        logger.info("Read loop started")
        while self._running:
            length = self._read_content_length()
            if length is None:
                continue

            logger.debug(f"Reading {length} bytes from stdin")
            body = sys.stdin.buffer.read(length)
            message = json.loads(body.decode("utf-8"))
            logger.info(f"Received message: {message}")

            # Pass the message to the server's handler
            self.on_message(message)

    def _read_content_length(self):
        """
        Reads header lines until it finds an empty line (end of headers).
        Returns the Content-Length as int, or None if stream ends.
        """
        content_length = None
        while True:
            line = sys.stdin.buffer.readline().decode("utf-8")
            if not line:
                logger.debug("End of stream reached")
                return None  # end of stream

            line = line.strip()
            logger.debug(f"Read header line: {line}")

            if line == "":
                # End of headers. If we found a content-length, return it.
                if content_length is not None:
                    return content_length
                # If we didn't find content length but hit empty line, maybe just continue?
                # But typically valid frame must have C-L.
                continue

            if line.lower().startswith("content-length:"):
                try:
                    content_length = int(line.split(":")[1].strip())
                    logger.debug(f"Found Content-Length: {content_length}")
                except:
                    logger.warning(f"Failed to parse Content-Length from: {line}")

    # ------------------------------------------------------------
    # Lifecycle Management
    # ------------------------------------------------------------
    def start(self):
        """Start listening on a separate thread."""
        logger.info("Starting transport")
        self._running = True
        thread = threading.Thread(target=self._read_loop, daemon=True)
        thread.start()

    def stop(self):
        """Stop the reading thread."""
        logger.info("Stopping transport")
        self._running = False
