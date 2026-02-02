#!/usr/bin/env python3
"""
Real-Time Voice AI Web App
- Streams microphone audio to Deepgram via WebSocket (streaming transcription)
- Sends transcribed text to ElevenLabs for TTS (streaming audio response)
- All in real-time from a web browser
"""

import os
import json
import asyncio
import base64
from dotenv import load_dotenv
from flask import Flask, render_template_string
from flask_sock import Sock
import websockets
import requests

load_dotenv()

app = Flask(__name__)
sock = Sock(app)

# API Keys
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")

# Keywords to boost
KEYWORDS = ["Deepshika:10", "streaming:5", "Deepgram:5", "ElevenLabs:5"]

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Real-Time Voice AI</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            color: #fff;
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 800px;
            margin: 0 auto;
        }
        h1 {
            text-align: center;
            margin-bottom: 10px;
            font-size: 2em;
        }
        .subtitle {
            text-align: center;
            color: #888;
            margin-bottom: 30px;
        }
        .status-bar {
            display: flex;
            justify-content: center;
            gap: 20px;
            margin-bottom: 20px;
        }
        .status {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 8px 16px;
            background: rgba(255,255,255,0.1);
            border-radius: 20px;
            font-size: 14px;
        }
        .status-dot {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #666;
        }
        .status-dot.active { background: #4ade80; }
        .status-dot.recording { background: #ef4444; animation: pulse 1s infinite; }
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        .controls {
            display: flex;
            justify-content: center;
            gap: 15px;
            margin-bottom: 30px;
        }
        button {
            padding: 15px 40px;
            font-size: 16px;
            border: none;
            border-radius: 30px;
            cursor: pointer;
            transition: all 0.3s;
            font-weight: 600;
        }
        #startBtn {
            background: linear-gradient(135deg, #4ade80, #22c55e);
            color: #000;
        }
        #startBtn:hover { transform: scale(1.05); }
        #startBtn:disabled { background: #444; color: #888; cursor: not-allowed; transform: none; }
        #stopBtn {
            background: linear-gradient(135deg, #ef4444, #dc2626);
            color: #fff;
        }
        #stopBtn:hover { transform: scale(1.05); }
        #stopBtn:disabled { background: #444; color: #888; cursor: not-allowed; transform: none; }
        .transcript-box {
            background: rgba(255,255,255,0.05);
            border-radius: 15px;
            padding: 20px;
            margin-bottom: 20px;
            min-height: 200px;
            max-height: 400px;
            overflow-y: auto;
        }
        .transcript-box h3 {
            color: #888;
            font-size: 14px;
            margin-bottom: 15px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        #transcript {
            font-size: 18px;
            line-height: 1.6;
        }
        .interim { color: #888; font-style: italic; }
        .final { color: #fff; }
        .final::after { content: ' '; }
        .visualizer {
            display: flex;
            justify-content: center;
            align-items: center;
            height: 60px;
            gap: 4px;
            margin-bottom: 20px;
        }
        .bar {
            width: 4px;
            height: 20px;
            background: #4ade80;
            border-radius: 2px;
            transition: height 0.1s;
        }
        .info {
            text-align: center;
            color: #666;
            font-size: 14px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🎙️ Real-Time Voice AI</h1>
        <p class="subtitle">Deepgram Streaming STT + ElevenLabs TTS</p>

        <div class="status-bar">
            <div class="status">
                <div class="status-dot" id="wsDot"></div>
                <span>WebSocket</span>
            </div>
            <div class="status">
                <div class="status-dot" id="micDot"></div>
                <span>Microphone</span>
            </div>
        </div>

        <div class="visualizer" id="visualizer">
            <div class="bar"></div><div class="bar"></div><div class="bar"></div>
            <div class="bar"></div><div class="bar"></div><div class="bar"></div>
            <div class="bar"></div><div class="bar"></div><div class="bar"></div>
            <div class="bar"></div><div class="bar"></div><div class="bar"></div>
        </div>

        <div class="controls">
            <button id="startBtn" onclick="startRecording()">🎤 Start Recording</button>
            <button id="stopBtn" onclick="stopRecording()" disabled>⏹️ Stop</button>
        </div>

        <div class="transcript-box">
            <h3>Live Transcript</h3>
            <div id="transcript">
                <span class="interim">Press "Start Recording" and speak...</span>
            </div>
        </div>

        <p class="info">
            Keywords boosted: Deepshika, streaming, Deepgram, ElevenLabs
        </p>
    </div>

    <script>
        let socket = null;
        let mediaRecorder = null;
        let audioContext = null;
        let analyser = null;
        let isRecording = false;

        const startBtn = document.getElementById('startBtn');
        const stopBtn = document.getElementById('stopBtn');
        const transcript = document.getElementById('transcript');
        const wsDot = document.getElementById('wsDot');
        const micDot = document.getElementById('micDot');
        const bars = document.querySelectorAll('.bar');

        async function startRecording() {
            try {
                // Get microphone access
                const stream = await navigator.mediaDevices.getUserMedia({
                    audio: {
                        sampleRate: 16000,
                        channelCount: 1,
                        echoCancellation: true,
                        noiseSuppression: true,
                    }
                });

                micDot.classList.add('recording');

                // Set up audio visualizer
                audioContext = new AudioContext();
                analyser = audioContext.createAnalyser();
                const source = audioContext.createMediaStreamSource(stream);
                source.connect(analyser);
                analyser.fftSize = 32;
                visualize();

                // Connect to WebSocket
                const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
                socket = new WebSocket(`${wsProtocol}//${window.location.host}/ws`);

                socket.onopen = () => {
                    wsDot.classList.add('active');
                    transcript.innerHTML = '';
                };

                socket.onmessage = (event) => {
                    const data = JSON.parse(event.data);
                    if (data.type === 'transcript') {
                        updateTranscript(data.text, data.is_final);
                    }
                };

                socket.onclose = () => {
                    wsDot.classList.remove('active');
                };

                // Set up MediaRecorder
                mediaRecorder = new MediaRecorder(stream, {
                    mimeType: 'audio/webm;codecs=opus'
                });

                mediaRecorder.ondataavailable = async (event) => {
                    if (event.data.size > 0 && socket && socket.readyState === WebSocket.OPEN) {
                        const buffer = await event.data.arrayBuffer();
                        socket.send(buffer);
                    }
                };

                mediaRecorder.start(100); // Send chunks every 100ms
                isRecording = true;

                startBtn.disabled = true;
                stopBtn.disabled = false;

            } catch (err) {
                console.error('Error:', err);
                alert('Could not access microphone: ' + err.message);
            }
        }

        function stopRecording() {
            isRecording = false;

            if (mediaRecorder && mediaRecorder.state !== 'inactive') {
                mediaRecorder.stop();
                mediaRecorder.stream.getTracks().forEach(track => track.stop());
            }

            if (socket) {
                socket.close();
            }

            if (audioContext) {
                audioContext.close();
            }

            micDot.classList.remove('recording');
            wsDot.classList.remove('active');

            startBtn.disabled = false;
            stopBtn.disabled = true;

            // Reset visualizer
            bars.forEach(bar => bar.style.height = '20px');
        }

        let finalTranscript = '';
        let interimTranscript = '';

        function updateTranscript(text, isFinal) {
            if (isFinal) {
                finalTranscript += text + ' ';
                interimTranscript = '';
            } else {
                interimTranscript = text;
            }

            transcript.innerHTML =
                `<span class="final">${finalTranscript}</span>` +
                `<span class="interim">${interimTranscript}</span>`;

            // Auto-scroll
            transcript.parentElement.scrollTop = transcript.parentElement.scrollHeight;
        }

        function visualize() {
            if (!isRecording || !analyser) return;

            const dataArray = new Uint8Array(analyser.frequencyBinCount);
            analyser.getByteFrequencyData(dataArray);

            bars.forEach((bar, i) => {
                const value = dataArray[i] || 0;
                const height = Math.max(4, (value / 255) * 50);
                bar.style.height = height + 'px';
            });

            requestAnimationFrame(visualize);
        }
    </script>
</body>
</html>
"""


@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)


@sock.route('/ws')
def websocket_handler(ws):
    """Handle WebSocket connection from browser"""
    print("🔌 Client connected")

    async def process_audio():
        """Process audio stream through Deepgram"""
        # Build Deepgram URL
        params = [
            "model=nova-3",
            "language=en",
            "encoding=opus",  # Browser sends opus
            "sample_rate=48000",
            "channels=1",
            "punctuate=true",
            "smart_format=true",
            "interim_results=true",
            "endpointing=300",
        ]
        for keyword in KEYWORDS:
            params.append(f"keywords={keyword}")

        url = f"wss://api.deepgram.com/v1/listen?{'&'.join(params)}"
        headers = {"Authorization": f"Token {DEEPGRAM_API_KEY}"}

        try:
            async with websockets.connect(url, extra_headers=headers) as dg_ws:
                print("✅ Connected to Deepgram")

                async def send_to_deepgram():
                    """Forward audio from browser to Deepgram"""
                    while True:
                        try:
                            data = ws.receive(timeout=0.1)
                            if data:
                                await dg_ws.send(data)
                        except Exception:
                            await asyncio.sleep(0.01)

                async def receive_from_deepgram():
                    """Forward transcripts from Deepgram to browser"""
                    async for message in dg_ws:
                        data = json.loads(message)
                        if "channel" in data:
                            alt = data["channel"]["alternatives"][0]
                            transcript = alt.get("transcript", "")
                            is_final = data.get("is_final", False)

                            if transcript:
                                ws.send(json.dumps({
                                    "type": "transcript",
                                    "text": transcript,
                                    "is_final": is_final
                                }))

                # Run both tasks
                send_task = asyncio.create_task(send_to_deepgram())
                receive_task = asyncio.create_task(receive_from_deepgram())

                await asyncio.gather(send_task, receive_task)

        except Exception as e:
            print(f"❌ Deepgram error: {e}")

    # Run async process
    asyncio.run(process_audio())


if __name__ == '__main__':
    print("\n" + "=" * 50)
    print("🎙️  Real-Time Voice AI Web App")
    print("=" * 50)
    print(f"\nOpen in browser: http://localhost:5001")
    print("\nPress Ctrl+C to stop\n")
    app.run(host='0.0.0.0', port=5001, debug=False)
