# Luna Voice Assistant

Self-hosted voice assistant replacing Alexa with local/cloud LLMs, smart home control, and privacy-first design.

## Features

- **Wake word detection** - Custom "Hey Luna" model via OpenWakeWord
- **Speech-to-text** - faster-whisper (runs on server)
- **LLM backends** - Anthropic Claude, Ollama (local), or Groq — single provider or an automatic fallback chain
- **Runtime LLM switching** - swap provider/model live via the brain's `/admin/provider` API (no restart; persists across restarts)
- **Text-to-speech** - Piper TTS (local, fast)
- **Smart home control** - Kasa switches and bulbs
- **Tools** - Web search (SearXNG), weather (Open-Meteo), sensor data (TimescaleDB), timers
- **Follow-up conversations** - Listens after asking questions without wake word
- **Spoken alerts** - Prometheus Alertmanager can have Luna say an alert out loud
- **Observability** - Prometheus metrics, structured JSON logging

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Raspberry Pi (Voice Node)                    │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐     │
│  │ Wake Word│ → │ Record   │ → │ Whisper  │ → │ Brain    │     │
│  │ Detector │   │ Audio    │   │ (remote) │   │ Service  │     │
│  └──────────┘   └──────────┘   └──────────┘   └──────────┘     │
│                                                    ↓            │
│  ┌──────────┐   ┌──────────┐                 ┌──────────┐      │
│  │ Speaker  │ ← │ Piper    │ ←───────────────│ LLM      │      │
│  │ Output   │   │ TTS      │                 │ +Tools   │      │
│  └──────────┘   └──────────┘                 └──────────┘      │
└─────────────────────────────────────────────────────────────────┘
                                                    ↓
┌─────────────────────────────────────────────────────────────────┐
│                     Server (Compute Node)                        │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐                    │
│  │ Whisper  │   │ Ollama   │   │ SearXNG  │                    │
│  │ STT      │   │ LLM      │   │ Search   │                    │
│  └──────────┘   └──────────┘   └──────────┘                    │
└─────────────────────────────────────────────────────────────────┘
```

## Hardware Used (Reference Build)

### Voice Node
| Component | Model | Notes |
|-----------|-------|-------|
| SBC | Raspberry Pi 5 (8GB) | Pi 4 works, Pi 3 is slow |
| Audio | Anker PowerConf S330 | USB speakerphone with AEC, works great |
| Storage | 32GB+ SD card | |

### Compute Node (Optional - for local LLM)
| Component | Model | Notes |
|-----------|-------|-------|
| GPU | AMD Radeon RX 7900 XTX | 24GB VRAM; NVIDIA/AMD/Intel Arc all work |
| CPU | AMD Ryzen 7 7800X3D | |
| RAM | 32GB DDR5 | |
| OS | Windows 11 + WSL2 | Or native Linux |

**GPU Recommendations:**
- **NVIDIA**: Best compatibility with Ollama/CUDA. RTX 3060 12GB+ works well.
- **AMD**: Works with ROCm. 7900 XTX (24GB) handles large models easily.
- **Intel Arc**: Experimental support in Ollama.
- **CPU-only**: Possible but slow. 32GB+ RAM recommended for 7B models.

### LLM & Speech Models
| Service | Model | Where it runs |
|---------|-------|---------------|
| LLM (cloud) | Claude 3.5 Haiku | Anthropic API |
| LLM (local) | Qwen 2.5 14B | Ollama on server |
| STT | faster-whisper large-v3 | Server (CUDA) |
| TTS | Piper en_US-hfc_female-medium | Pi (local) |
| Wake word | OpenWakeWord (custom) | Pi (local) |

### Supporting Services
| Service | Purpose | Where it runs |
|---------|---------|---------------|
| SearXNG | Web search | Docker on server |
| TimescaleDB | Sensor data | Docker or k3s on server |
| Prometheus | System metrics | Docker on server |
| MQTT (Mosquitto) | Timer notifications | Docker on server |

### Smart Home Devices
| Device | Model | Protocol |
|--------|-------|----------|
| Kitchen switch | TP-Link Kasa HS200 | Kasa (works) |
| Patio switch | TP-Link Kasa HS200 | Kasa (works) |
| Living room bulbs | TP-Link Kasa KL125 (x2) | Kasa (works) |
| Ethan's room bulb | TP-Link Kasa KL125 | Kasa (works) |

**Note:** Tuya-based devices (Geeni, Amazon Basics) require cloud key extraction and are not straightforward to set up.

## Prerequisites

### Hardware
- **Raspberry Pi 4/5** (Pi 3 works but slower) - runs voice service
- **USB speakerphone** (e.g., Anker PowerConf S330) or separate mic + speaker
- **Server** (optional) - for local LLM and Whisper if not using cloud APIs

### Software Dependencies

**On the Pi:**
```bash
# System packages
sudo apt install python3-venv python3-dev portaudio19-dev pipewire pipewire-audio wireplumber

# Piper TTS - download binary
mkdir -p ~/piper
wget https://github.com/rhasspy/piper/releases/download/v1.2.0/piper_arm64.tar.gz
tar -xzf piper_arm64.tar.gz -C ~/piper

# Piper voice model
mkdir -p ~/piper-voices
wget -O ~/piper-voices/en_US-hfc_female-medium.onnx \
  https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/hfc_female/medium/en_US-hfc_female-medium.onnx
wget -O ~/piper-voices/en_US-hfc_female-medium.onnx.json \
  https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/hfc_female/medium/en_US-hfc_female-medium.onnx.json
```

**On the server (if using local LLM/Whisper):**
```bash
# Ollama
curl -fsSL https://ollama.ai/install.sh | sh
ollama pull qwen2.5:14b  # or your preferred model

# faster-whisper-compatible transcription server
# Luna prefers an OpenAI-style endpoint at /v1/audio/transcriptions
# and falls back to /transcribe if needed.
```

### External Services (choose LLM provider)

| Provider | Requirement | Cost |
|----------|-------------|------|
| Anthropic Claude | API key | ~$0.25/1M tokens |
| Ollama (local) | Server with GPU | Free |
| Groq | API key | Free tier available |

## Installation

### 1. Clone and setup

```bash
git clone https://github.com/aachtenberg/luna-voice-assistant.git
cd luna-voice-assistant

# Brain service
cd brain
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Voice service
cd ../voice
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment

Start from the committed examples:

```bash
cp brain/.env.example brain/.env
cp voice/.env.example voice/.env
```

**brain/.env:**
```bash
# LLM Provider: single (ollama, anthropic, groq) or fallback chain (comma-separated)
LLM_PROVIDER=ollama,groq,anthropic

# Anthropic (if using Claude)
ANTHROPIC_API_KEY=sk-ant-xxx
ANTHROPIC_MODEL=claude-3-5-haiku-latest

# Ollama (if using local)
OLLAMA_URL=http://your-server:11434
# Auto-select currently loaded model on Ollama server
OLLAMA_AUTO_MODEL=true
# Fallback if no model is currently loaded
OLLAMA_MODEL=qwen2.5:14b
# Refresh interval for active-model detection
OLLAMA_MODEL_REFRESH_SECONDS=5

# Groq (if using Groq)
GROQ_API_KEY=gsk_xxx
GROQ_MODEL=llama-3.3-70b-versatile

# Services
MQTT_BROKER=192.168.x.x
MQTT_PORT=1883
TIMESCALEDB_HOST=192.168.x.x
TIMESCALEDB_PORT=5433
TIMESCALEDB_DATABASE=sensors
TIMESCALEDB_USER=telegraf
TIMESCALEDB_PASSWORD=replace-me
PROMETHEUS_URL=http://192.168.x.x:9090
SEARXNG_URL=http://192.168.x.x:8089

# Optional location override for weather
LOCATION_CITY=Pembroke
LOCATION_REGION=Ontario
LOCATION_COUNTRY=Canada
LOCATION_TIMEZONE=Eastern Time
LOCATION_LAT=45.8167
LOCATION_LON=-77.1167
```

**voice/.env:**
```bash
BRAIN_URL=http://your-brain-host:8000
WHISPER_URL=http://your-server:8000
PIPER_PATH=/home/youruser/piper/piper
PIPER_MODEL=/home/youruser/piper-voices/en_US-hfc_female-medium.onnx
WAKEWORD_THRESHOLD=0.5
# VAD threshold for OpenWakeWord (0.0 = disabled, recommended for home use)
VAD_THRESHOLD=0.0
STREAMING_STT_ENABLED=true
BARGE_IN_ENABLED=true

# MQTT for timer notifications
MQTT_BROKER=192.168.x.x
MQTT_PORT=1883

# Logging format: text or json
LOG_FORMAT=text
```

### 3. Configure smart devices

Edit `brain/tools/kasa.py` with your device IPs. Right now the Kasa device mappings are code-based, not environment-driven. Switches are on/off; bulbs are grouped by room and also take brightness and white temperature. Give every device a DHCP reservation, since the map is by IP:
```python
KASA_DEVICES = {
    "kitchen": "192.168.x.x",
    "patio": "192.168.x.x",
}

KASA_BULBS = {
    "living room": ["192.168.x.x", "192.168.x.x"],  # Multiple bulbs as group
    "ethan's room": ["192.168.x.x"],
}

# Extra spoken names for a room
BULB_ALIASES = {
    "ethans room": "ethan's room",
}
```

### 4. Run services

**Option A: Docker (brain only)**
```bash
docker compose up -d brain
cd voice && source venv/bin/activate && python main.py
```

**Option B: Manual**
```bash
# Terminal 1 - Brain
cd brain && source venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000

# Terminal 2 - Voice
cd voice && source venv/bin/activate
python main.py
```

**Option C: k3s (homelab cluster, GitOps)**

`brain/` is deployed to k3s, while `voice/` runs bare metal on Raspberry Pi.
Deployment is fully GitOps — **just push to `main`**:

1. The [`build-luna-brain`](.github/workflows/build-luna-brain.yml) GitHub
   Actions workflow builds a `linux/arm64` image (the pod is pinned to a Pi) and
   pushes `ghcr.io/aachtenberg/luna-brain:main` + an immutable `:main-<sha>` tag.
2. It then bumps the image tag in the private deploy repo
   (`luna-voice-assistant-deploy`, which holds the topology-bearing manifests).
3. ArgoCD syncs the bump and rolls the pod.

No node access, no manual image build. The deploy manifests live in the private
[`luna-voice-assistant-deploy`](https://github.com/aachtenberg/luna-voice-assistant-deploy)
repo; see its README for the full pipeline + the `luna-llm` switch CLI.

Full guide: `docs/k3s-deploy.md`

## Usage

Say "Hey Luna" followed by your command:

- "Hey Luna, turn on the kitchen light"
- "Hey Luna, set living room to 50%"
- "Hey Luna, turn on Ethan's room"
- "Hey Luna, make the living room warm"
- "Hey Luna, what's the temperature in the garage?"
- "Hey Luna, set a timer for 5 minutes"
- "Hey Luna, what's the weather?"

### Follow-up Conversations
When Luna asks a question (response ends with "?"), she listens for your answer without needing the wake word again.

### Spoken alerts

Luna can say a Prometheus alert out loud, with the chimes and three repeats she uses for a timer. Alertmanager posts its webhook to the brain, and the brain hands one sentence per firing alert to the voice service over MQTT.

Point an Alertmanager receiver at the brain and route the alerts you want heard to it:

```yaml
route:
  routes:
    - matchers: ['voice="luna"']
      receiver: luna-voice
      continue: true          # still reaches your other receivers

receivers:
  - name: luna-voice
    webhook_configs:
      - url: http://<brain-host>:8000/alerts
        send_resolved: false
```

She says the alert's `spoken` annotation, so write it for the ear. Without one she reads `summary`.

```yaml
- alert: HotTubTemperatureLow
  expr: hot_tub_celsius < 35
  for: 30m
  labels:
    voice: luna
  annotations:
    spoken: "The hot tub is cold. Check the breaker."
```

Only firing alerts are spoken, and at most three per webhook call, so an alert storm does not become ten minutes of speech. If the MQTT broker is unreachable the brain answers 503 and Alertmanager retries. The endpoint has no authentication, like the rest of the brain: keep it off the public internet.

Try it without Alertmanager:

```bash
curl -X POST http://<brain-host>:8000/alerts -H "Content-Type: application/json" \
  -d '{"alerts":[{"status":"firing","labels":{"alertname":"Test"},"annotations":{"spoken":"This is a test alert."}}]}'
```

### Switching the LLM backend at runtime

The `LLM_PROVIDER` / `*_MODEL` env vars are the **startup defaults**. You can
switch the provider or model **live** — without a restart. The brain serves a
small web UI at **`GET /admin`** (point a browser at it), or drive the JSON
`/admin/provider` endpoint directly:

```bash
# Inspect the current routing config + live provider chain
curl http://<brain-host>:8000/admin/provider

# Switch provider and/or model (only the supplied fields change)
curl -X POST http://<brain-host>:8000/admin/provider \
  -H "Content-Type: application/json" \
  -d '{"provider": "groq"}'
curl -X POST http://<brain-host>:8000/admin/provider \
  -H "Content-Type: application/json" \
  -d '{"provider": "ollama", "ollama_model": "qwen2.5:14b"}'

# Revert to the env-var defaults
curl -X DELETE http://<brain-host>:8000/admin/provider
```

The override is persisted to the data volume (`LLM_OVERRIDE_PATH`, default
`brain/data/llm_override.json`) so it survives restarts. A switch is rejected
(and the running provider kept) if the new config can't be built — e.g. a
required API key is missing. **API keys are never set this way**; they always
come from the environment/secret. On the homelab cluster, the `luna-llm` CLI in
the deploy repo wraps these calls.

## Gotchas & Troubleshooting

### Audio Issues

**No audio input detected:**
```bash
# Check PipeWire is running
systemctl --user status pipewire

# List audio devices
pactl list sources short

# Set default source
pactl set-default-source <device-name>
```

**Wake word triggers on TTS playback:**
- The code has barge-in detection with cooldown logic; tune via `COOLDOWN_SECONDS` and `WAKEWORD_THRESHOLD` env vars
- Using a speakerphone with AEC (acoustic echo cancellation) helps

### Smart Home

**Kasa devices not responding:**
```bash
# Test from a shell with network access to the device
cd brain && source venv/bin/activate && python3 -c "
from kasa import Discover
import asyncio
async def test():
    dev = await Discover.discover_single('192.168.x.x', timeout=5)
    print(dev.alias, dev.model)
asyncio.run(test())
"
```

**Kasa bulbs fail to authenticate ("Device response did not match our challenge"):**
- Newer KL125 firmware closes the unauthenticated port 9999 protocol and wants a KLAP login that python-kasa cannot complete for these bulbs
- Turn on **Third-Party Compatibility** in the Kasa app; that reopens port 9999 and no credentials are needed
- Give the bulbs DHCP reservations: the device map is by IP

### LLM Issues

**Ollama tool calling not working:**
- Ollama's tool calling can be inconsistent with some models
- Try `qwen2.5:14b` or switch to Anthropic Claude
- Claude handles tool calling more reliably

**Slow responses:**
- Local LLMs on CPU are slow - use GPU or cloud API
- Whisper transcription adds latency - consider cloud STT

### Timer Notifications

**Timers not announcing:**
- Ensure MQTT broker is running and accessible
- Check voice service is subscribed: look for `[MQTT] Subscribed to voice-assistant/timer` in logs
- Brain persists timers to `brain/data/timers.json` and restores active timers on startup
- Voice still needs MQTT connectivity to receive and announce timer completions

## Metrics & Observability

**Prometheus endpoints:**
- Brain: `http://<brain-host>:8000/metrics`
- Voice: `http://<voice-host>:8001/metrics`

**Key metrics:**
- `brain_request_duration_seconds` - LLM response time
- `brain_tool_calls_total{tool_name}` - Tool usage
- `brain_alerts_spoken_total{result}` - Alerts spoken, failed (broker unreachable) or left out (over the per-call limit)
- `voice_wakeword_detections_total` - Wake word triggers
- `voice_conversation_duration_seconds` - End-to-end latency
- `voice_listening` - Current voice loop state (1=listening, 0=processing)

**Structured logging:**
- Set `LOG_FORMAT=json` for Loki-compatible JSON logs
- Default is plain text

**Tracing:**
- Set `OTEL_EXPORTER_OTLP_ENDPOINT` on both services to export OpenTelemetry spans; unset means off
- One trace per conversation, across voice and brain. Spans carry no transcript text; log lines carry the `trace_id`

## Smart Device Compatibility

| Device Type | Protocol | Supported |
|------------|----------|-----------|
| TP-Link Kasa switches | Kasa | ✅ |
| TP-Link Kasa plugs | Kasa | ✅ |
| TP-Link Kasa bulbs (KL125) | Kasa | ✅ (Third-Party Compatibility on) |
| Tuya/Geeni/Amazon Basics | Tuya | ❌ (needs cloud key) |

To add Tuya devices, you need to extract local keys via Tuya IoT platform - not straightforward.

## Project Structure

```
├── .github/workflows/
│   └── build-luna-brain.yml # CI: build arm64 image → GHCR → bump deploy repo
├── brain/                    # FastAPI LLM service
│   ├── main.py              # API endpoints (/ask, /ask/stream, /alerts, /admin/provider)
│   ├── alerts.py            # Spoken alerts: Alertmanager webhook to a sentence on MQTT
│   ├── config.py            # Env-based startup config
│   ├── runtime_config.py    # Persisted runtime LLM override (load/save/clear)
│   ├── llm/                 # LLM provider implementations
│   │   ├── anthropic.py     # Claude
│   │   ├── ollama.py        # Local Ollama
│   │   ├── groq.py          # Groq cloud
│   │   └── fallback.py      # FallbackProvider chain
│   ├── tools/               # Tool implementations
│   │   ├── kasa.py          # Smart lights (Kasa switches + bulbs)
│   │   ├── timers.py        # Timer functionality
│   │   ├── web_search.py    # SearXNG
│   │   ├── timescaledb.py   # Sensor data
│   │   └── weather.py       # Forecast and current weather
│   └── Dockerfile
├── voice/                    # Voice interface
│   ├── main.py              # Main loop
│   ├── wakeword.py          # OpenWakeWord detection
│   ├── audio.py             # Recording
│   ├── stt.py               # Whisper client
│   ├── tts.py               # Piper TTS
│   ├── luna-voice.service   # Systemd unit for bare-metal runtime
│   └── assets/              # Wake word models
├── status-dashboard/         # Full-screen kiosk status display
│   ├── server.py            # Aggregates systemd + /metrics → /api/status (:8090)
│   ├── launch-kiosk.sh      # Chromium kiosk launcher (Wayland/labwc)
│   ├── luna-status-dashboard.service  # Systemd unit for the HTTP server
│   ├── kiosk-watchdog.py    # Relaunches Chromium if the kiosk renders blank white
│   ├── kiosk-watchdog.{service,timer}  # systemd --user units for the watchdog
│   └── labwc-autostart.example        # Example kiosk autostart entry
├── docs/
│   └── k3s-deploy.md        # Build/deploy runbook for k3s
└── docker-compose.yml
```

### Running as a Systemd Service (Bare Metal)

To run the voice service resiliently on bare metal (e.g., Raspberry Pi), use the provided systemd service file.

Before installing it, adjust `voice/luna-voice.service` for your environment:
- `User=` must match the Linux user that owns the PipeWire session
- `WorkingDirectory=` and `ExecStart=` must match your checkout path
- `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`, and `PULSE_SERVER` must match that user's runtime directory

1. Copy the service file:
   ```
   sudo cp voice/luna-voice.service /etc/systemd/system/
   ```

2. Reload systemd:
   ```
   sudo systemctl daemon-reload
   ```

3. Enable and start the service:
   ```
   sudo systemctl enable --now luna-voice.service
   ```

4. Check status:
   ```
   sudo systemctl status luna-voice.service
   ```

5. If the service user does not stay logged in, enable lingering so `/run/user/<uid>` stays available after reboot/logout:
   ```
   sudo loginctl enable-linger <user>
   ```

The service will automatically restart on failures, wait for the network to be online, load environment variables from `voice/.env` via `EnvironmentFile=` when that file exists, and export the user PipeWire runtime variables needed by `pw-play` and `wpctl`.

To follow logs:
```
sudo journalctl -u luna-voice.service -f
```

## Status dashboard (optional kiosk display)

`status-dashboard/` provides a full-screen status display for a Pi attached to a
monitor. `server.py` (stdlib only) aggregates the `luna-voice.service` systemd
state and the voice `/metrics` endpoint into a same-origin `/api/status` feed and
serves a dashboard on `:8090` — a color-coded status orb (listening / processing /
starting / offline), uptime, and live counters (conversations, wake words, STT
ok/empty, brain ok, TTS, stream recoveries).

Install the HTTP server as a service:
```
sudo cp status-dashboard/luna-status-dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now luna-status-dashboard.service
```

Launch it full-screen at login. On Raspberry Pi OS (labwc/Wayland), add the kiosk
to your labwc autostart — see `status-dashboard/labwc-autostart.example` (note:
`~/.config/labwc/autostart` replaces the system default rather than merging, so
copy the system file first and append the kiosk line). To test the kiosk manually:
```
status-dashboard/launch-kiosk.sh
```

Chromium on the Pi can come up alive but painting only white, which `lwrespawn`
cannot see because nothing exits. `kiosk-watchdog.py` screenshots the display
every 2 minutes (`grim`) and, if it is white twice in a row, terminates the
kiosk browser so `lwrespawn` relaunches it. Install it as a user timer:
```
mkdir -p ~/.config/systemd/user
cp status-dashboard/kiosk-watchdog.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now kiosk-watchdog.timer
journalctl --user -u kiosk-watchdog.service   # restarts are logged here
```

# License

MIT
