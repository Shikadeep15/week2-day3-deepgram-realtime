#!/usr/bin/env python3
"""
Real-Time Streaming Transcription with Deepgram
- Streams live microphone audio via WebSocket
- Prints words as they're recognized in real-time
- Uses keyword boost for name recognition
"""

import os
import sys
import json
import asyncio
import signal
from dotenv import load_dotenv

load_dotenv()

# Check for required packages
try:
    import pyaudio
    import websockets
except ImportError as e:
    print(f"Missing package: {e}")
    print("Install with: pip3 install pyaudio websockets python-dotenv")
    sys.exit(1)


# Audio settings
SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_SIZE = 4096  # Smaller chunks for lower latency
FORMAT = pyaudio.paInt16

# Deepgram settings
DEEPGRAM_URL = "wss://api.deepgram.com/v1/listen"

# Keywords to boost (add your name and common terms)
KEYWORDS = [
    "Deepshika:10",  # Boost "Deepshika" with weight 10
    "streaming:5",
    "transcription:5",
    "ElevenLabs:5",
    "Deepgram:5",
]


class RealtimeTranscriber:
    def __init__(self):
        self.api_key = os.getenv("DEEPGRAM_API_KEY")
        if not self.api_key:
            raise ValueError("Please set DEEPGRAM_API_KEY in .env file")

        self.audio = None
        self.stream = None
        self.websocket = None
        self.running = False

    def build_url(self):
        """Build Deepgram WebSocket URL with parameters"""
        params = [
            f"model=nova-3",
            f"language=en",
            f"encoding=linear16",
            f"sample_rate={SAMPLE_RATE}",
            f"channels={CHANNELS}",
            "punctuate=true",
            "smart_format=true",
            "interim_results=true",  # Get partial results for real-time feel
            "endpointing=300",  # Faster endpointing (300ms)
            "vad_events=true",  # Voice activity detection
        ]

        # Add keyword boosting
        for keyword in KEYWORDS:
            params.append(f"keywords={keyword}")

        return f"{DEEPGRAM_URL}?{'&'.join(params)}"

    async def send_audio(self):
        """Stream audio from microphone to Deepgram"""
        print("\n🎤 Microphone active - speak now!")
        print("   (Press Ctrl+C to stop)\n")
        print("-" * 50)

        while self.running:
            try:
                # Read audio chunk from microphone
                data = self.stream.read(CHUNK_SIZE, exception_on_overflow=False)
                # Send to Deepgram via WebSocket
                await self.websocket.send(data)
                # Small delay to prevent overwhelming
                await asyncio.sleep(0.01)
            except Exception as e:
                if self.running:
                    print(f"\n⚠️  Audio error: {e}")
                break

    async def receive_transcripts(self):
        """Receive and display transcripts from Deepgram"""
        current_line = ""

        while self.running:
            try:
                response = await self.websocket.recv()
                data = json.loads(response)

                # Check for transcript
                if "channel" in data:
                    transcript = data["channel"]["alternatives"][0]["transcript"]
                    is_final = data.get("is_final", False)
                    speech_final = data.get("speech_final", False)

                    if transcript:
                        if is_final:
                            # Final transcript - print and move to new line
                            # Clear current line and print final
                            sys.stdout.write(f"\r{' ' * len(current_line)}\r")
                            print(f"✓ {transcript}")
                            current_line = ""
                        else:
                            # Interim result - update current line
                            sys.stdout.write(f"\r{' ' * len(current_line)}\r")
                            current_line = f"... {transcript}"
                            sys.stdout.write(current_line)
                            sys.stdout.flush()

                # Check for speech end
                if data.get("type") == "SpeechStarted":
                    pass  # Voice activity started

            except websockets.exceptions.ConnectionClosed:
                if self.running:
                    print("\n⚠️  Connection closed")
                break
            except Exception as e:
                if self.running:
                    print(f"\n⚠️  Receive error: {e}")
                break

    async def run(self):
        """Main run loop"""
        self.running = True

        # Initialize PyAudio
        self.audio = pyaudio.PyAudio()

        print("\n" + "=" * 50)
        print("🎙️  Real-Time Deepgram Transcription")
        print("=" * 50)
        print(f"   Model: Nova-3")
        print(f"   Sample Rate: {SAMPLE_RATE} Hz")
        print(f"   Keywords: {', '.join(k.split(':')[0] for k in KEYWORDS)}")

        # Open microphone stream
        try:
            self.stream = self.audio.open(
                format=FORMAT,
                channels=CHANNELS,
                rate=SAMPLE_RATE,
                input=True,
                frames_per_buffer=CHUNK_SIZE
            )
        except Exception as e:
            print(f"\n❌ Could not open microphone: {e}")
            print("   Make sure your microphone is connected and permissions are granted.")
            return

        # Connect to Deepgram WebSocket
        url = self.build_url()
        headers = {"Authorization": f"Token {self.api_key}"}

        print("\n   Connecting to Deepgram...")

        try:
            async with websockets.connect(url, extra_headers=headers) as ws:
                self.websocket = ws
                print("   ✅ Connected!")

                # Run send and receive concurrently
                send_task = asyncio.create_task(self.send_audio())
                receive_task = asyncio.create_task(self.receive_transcripts())

                # Wait for either to complete (or Ctrl+C)
                await asyncio.gather(send_task, receive_task)

        except websockets.exceptions.InvalidStatusCode as e:
            print(f"\n❌ Connection failed: {e}")
            print("   Check your API key.")
        except Exception as e:
            print(f"\n❌ Error: {e}")
        finally:
            await self.cleanup()

    async def cleanup(self):
        """Clean up resources"""
        self.running = False

        if self.stream:
            self.stream.stop_stream()
            self.stream.close()

        if self.audio:
            self.audio.terminate()

        if self.websocket:
            await self.websocket.close()

        print("\n" + "-" * 50)
        print("👋 Transcription stopped")


async def main():
    transcriber = RealtimeTranscriber()

    # Handle Ctrl+C gracefully
    loop = asyncio.get_event_loop()

    def signal_handler():
        transcriber.running = False

    loop.add_signal_handler(signal.SIGINT, signal_handler)

    try:
        await transcriber.run()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    asyncio.run(main())
