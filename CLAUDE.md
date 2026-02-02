# Deepgram Real-Time Streaming Transcription

## Project Overview
Real-time speech-to-text using Deepgram's WebSocket API with live microphone input.

## Key Features
- **Streaming audio**: Live microphone input streamed via WebSocket
- **Streaming transcription**: Words appear as they're spoken (interim + final results)
- **Keyword boosting**: Enhanced recognition for "Deepshika" and domain terms
- **Web interface**: Browser-based real-time transcription UI

## Tech Stack
- **STT**: Deepgram Nova-3 (WebSocket streaming)
- **Audio**: PyAudio (microphone capture)
- **Web**: Flask + Flask-Sock (WebSocket server)
- **Frontend**: Vanilla JS with Web Audio API

## Files
- `realtime_transcribe.py` - CLI streaming transcription
- `web_realtime.py` - Web-based real-time UI

## API Configuration
- Model: `nova-3`
- Sample rate: 16000 Hz
- Encoding: linear16 (CLI) / opus (web)
- interim_results: true (streaming feel)
- endpointing: 300ms (fast response)

## Keyword Boosting
```python
KEYWORDS = [
    "Deepshika:10",  # Weight 10 = highest boost
    "streaming:5",
    "Deepgram:5",
    "ElevenLabs:5",
]
```

## Running
```bash
# CLI version
python3 realtime_transcribe.py

# Web version
python3 web_realtime.py
# Open http://localhost:5001
```

## Environment Variables
- `DEEPGRAM_API_KEY` - Deepgram API key
- `ELEVENLABS_API_KEY` - ElevenLabs API key (for TTS integration)
