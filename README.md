# TCP Camera PyQt Client

A PyQt5 desktop client that co## Mock server for local testing

### Quick Start

使用启动脚本（推荐）：
```bash
cd tools
./run_mock_server.sh
```

或直接使用 Python：
```bash
python tools/mock_server.py --host 127.0.0.1 --port 12349
```

### Configuration

通过环境变量：
```bash
HOST=0.0.0.0 PORT=8888 FPS=30 tools/run_mock_server.sh
```

通过命令行参数：
```bash
tools/run_mock_server.sh --host 0.0.0.0 --port 8888 --fps 30 --width 1280 --height 720
```

查看更多选项：
```bash
tools/run_mock_server.sh --help
```

更多详情请参考 [tools/README.md](tools/README.md)

Run this in a separate terminal to emit synthetic frames (JPEG images with overlaid metadata) at the configured FPS (defaults to 60). Then start the GUI client via `./run.sh` or `python -m tcp_camera_client` and click "连接" to attach. Append `--single-shot` to send a single frame and close the connection after the first client handshake.to a TCP server on port `12349`, receives length-prefixed protobuf messages defined in `tcpCamera_data.proto`, and displays decoded camera frames together with real-time statistics.

## Features

- Asynchronous TCP client built on `QTcpSocket`
- Protobuf-based message parsing (`TcpCameraDataProto`)
- Automatic reconnection with configurable host/port controls and persisted defaults
- Image preview with smooth scaling and Pillow fallback decoding
- Live statistics panel with FPS, drop rate, frame counters, and a rolling 15-second chart

## Prerequisites

- Python 3.12 (matching the bundled virtual environment)
- Protobuf-compatible TCP server that sends **big-endian 4-byte length-prefixed** messages containing `TcpCameraDataProto` payloads

If you plan to regenerate the protobuf bindings yourself, ensure `protoc` is available via `grpcio-tools` (already listed in `requirements.txt`).

## Quick start

```bash
# 1. Create and activate the virtual environment (already configured as .venv)
python3 -m venv .venv
source .venv/bin/activate

# 2. Install runtime dependencies
pip install -r requirements.txt

# 3. Generate protobuf bindings (re-run whenever tcpCamera_data.proto changes)
python generate_proto.py

# 4. Launch the PyQt client (host/port can be edited inside the UI)
python -m tcp_camera_client
```

From the UI you can adjust the host/port and reconnect manually. Connection settings are stored in memory only during runtime. To change default values, edit `tcp_camera_client/settings.py`.

## Configuration

Default settings are defined in `tcp_camera_client/settings.py`:

```python
host: str = "127.0.0.1"
port: int = 12349
reconnect_interval_ms: int = 3000
```

Statistics history is saved to `log/stats_history.csv` in the project directory.

## Running tests

```bash
python -m unittest discover -s tests
```

## Mock server for local testing

```bash
python tools/mock_server.py --host 127.0.0.1 --port 12349
```

Run this in a separate terminal to emit synthetic frames (JPEG images with overlaid metadata) at the configured FPS (defaults to 60). Then start the GUI client via `./run.sh` or `python -m tcp_camera_client` and click “连接” to attach. Append `--single-shot` to send a single frame and close the connection after the first client handshake.

## Charts & history

- The sidebar chart renders FPS and drop rate over a rolling **15 second** window.
- Historical samples are appended to `log/stats_history.csv` in the project directory for later analysis.

## Assumptions and protocol notes

- Each TCP frame contains a 4-byte big-endian length prefix followed by a serialized `TcpCameraDataProto` message.
- `CameraFrame.image_bytes` stores a full image (commonly JPEG/PNG). The client first attempts native Qt decoding and falls back to Pillow if necessary.
- The message header's `magic` and `message_type` fields are currently logged but not strictly validated; extend the UI if you need stricter checks.

## Project layout

- `tcpCamera_data.proto` – canonical protobuf schema
- `generate_proto.py` – helper script wrapping `grpc_tools.protoc`
- `tcp_camera_client/` – Python package with the PyQt GUI and generated bindings
- `tcp_camera_client/app.py` – QApplication/bootstrap helper with persisted settings
- `tcp_camera_client/network_client.py` – length-prefixed TCP reader and protobuf parser
- `tcp_camera_client/ui/main_window.py` – main window orchestrating the GUI
- `tcp_camera_client/settings.py` – JSON-backed configuration utilities
- `tcp_camera_client/image_utils.py` – helpers for decoding image bytes to QPixmap
- `requirements.txt` – pinned dependencies for reproducibility
