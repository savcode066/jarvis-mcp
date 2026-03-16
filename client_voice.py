import sys
import os
import json
import subprocess
import time
import traceback
from typing import List, Dict, Any

from dotenv import load_dotenv
import speech_recognition as sr
import ollama
from elevenlabs.client import ElevenLabs
from elevenlabs import save

# --- Configuration ---
load_dotenv()
ELEVENLABS_API_KEY = os.environ.get("ELEVENLABS_API_KEY")

if not ELEVENLABS_API_KEY:
    raise ValueError("ELEVENLABS_API_KEY not found in environment variables. Please check your .env file.")

# Initialize ElevenLabs client
tts_client = ElevenLabs(api_key=ELEVENLABS_API_KEY)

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
                "clientInfo": {"name": "voice-mcp-client", "version": "1.0"}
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

    def get_ollama_tools(self):
        """Convert MCP tools to Ollama explicit tool definitions."""
        formatted_tools = []
        for tool in self.tools_list:
            formatted_tools.append({
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["inputSchema"]
                }
            })
        return formatted_tools


import sounddevice as sd
import numpy as np
import soundfile as sf

def listen_for_command(duration=5) -> str:
    print(f"\n\n=== Listening ({duration} seconds)... Speak now! ===")
    fs = 44100
    try:
        recording = sd.rec(int(duration * fs), samplerate=fs, channels=1)
        sd.wait()
        print("Processing speech...")
        sf.write('temp_audio.wav', recording, fs)
        
        recognizer = sr.Recognizer()
        with sr.AudioFile('temp_audio.wav') as source:
            audio = recognizer.record(source)
            
        text = recognizer.recognize_google(audio)
        print(f"You said: {text}")
        return text
    except sr.UnknownValueError:
        return ""
    except Exception as e:
        print(f"Error during speech recognition: {e}")
        return ""

def speak_response(text: str):
    print(f"[ElevenLabs TTS]: {text}")
    try:
        audio = tts_client.text_to_speech.convert(
            text=text,
            voice_id="N2lVS1w4EtoT3dr4eOWO",
            model_id="eleven_multilingual_v2",
            output_format="mp3_44100_128",
        )
        save(audio, "temp_response.mp3")
        
        # Cross platform way to play audio without extra python dependencies on 3.14
        if sys.platform == "win32":
            import ctypes
            mci = ctypes.windll.winmm.mciSendStringW
            mci(f'open "temp_response.mp3" alias tts_audio', None, 0, None)
            mci(f'play tts_audio wait', None, 0, None)
            mci(f'close tts_audio', None, 0, None)
        else:
            subprocess.run(["afplay" if sys.platform == "darwin" else "aplay", "temp_response.mp3"], capture_output=True)
            
    except Exception as e:
        print(f"Error playing TTS: {e}")

def main():
    server_path = os.path.join(os.path.dirname(__file__), "server.py")
    client = MCPClient(server_path)
    
    try:
        client.start()
        
        ollama_tools = client.get_ollama_tools()
        model_name = "llama3.2"
        
        print(f"\n--- Voice MCP Host ({model_name}) ---")
        
        # --- Persona Configuration ---
        assistant_name = "Jack"
        persona_description = (
            "You are an elegant, highly intelligent, and direct AI assistant. "
            "You speak clearly and concisely without unnecessary fluff. "
            "Because your responses are spoken out loud to the user via Text-to-Speech, "
            "you MUST NOT use markdown formatting, emojis, bullet points, asterisks, or long lists. "
            "Keep your verbal responses conversational, helpful, and under 2-3 sentences. "
            "Use your tools whenever necessary to fulfill the user's request."
        )
        
        messages = [
            {"role": "system", "content": f"Your name is {assistant_name}. {persona_description}"}
        ]

        while True:
            # 1. Listen for voice
            user_input = listen_for_command()
            
            if not user_input:
                continue
                
            if "quit" in user_input.lower() or "exit" in user_input.lower():
                print("Exiting...")
                speak_response("Goodbye!")
                break
                
            messages.append({"role": "user", "content": user_input})
            
            try:
                # 2. Send to Ollama
                print("\n[Ollama] Thinking...")
                response = ollama.chat(
                    model=model_name,
                    messages=messages,
                    tools=ollama_tools
                )
                
                messages.append(response['message'])
                
                # 3. Check for tool calls
                if response['message'].get('tool_calls'):
                    for tool in response['message']['tool_calls']:
                        function_name = tool['function']['name']
                        arguments = tool['function']['arguments']
                        
                        print(f"[Ollama] Requesting tool: {function_name}({arguments})")
                        
                        # Call MCP Tool
                        result = client.call_tool(function_name, arguments)
                        print(f"[MCP] Result: {result}")
                        
                        # Append tool response
                        messages.append({
                            "role": "tool",
                            "name": function_name,
                            "content": result
                        })
                    
                    # 4. Final text response from Ollama
                    print("\n[Ollama] Summarizing tool result...")
                    final_response = ollama.chat(
                        model=model_name,
                        messages=messages
                    )
                    messages.append(final_response['message'])
                    reply_text = final_response['message']['content']
                else:
                    reply_text = response['message']['content']
                
                # 5. Speak the response
                if reply_text:
                    speak_response(reply_text)
                    
            except Exception as e:
                print(f"Error interacting with Ollama: {e}")
                speak_response("I encountered an error trying to process that.")
                traceback.print_exc()

    except Exception as e:
        print(f"Client failed: {e}")
        traceback.print_exc()
    finally:
        if client.process:
            client.process.terminate()

if __name__ == "__main__":
    main()
