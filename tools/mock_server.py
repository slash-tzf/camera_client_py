#!/usr/bin/env python3
"""Simple TCP mock server emitting TcpCameraDataProto frames for manual testing."""
from __future__ import annotations

import argparse
import io
import logging
import random
import socketserver
import struct
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tcp_camera_client.proto import tcpCamera_data_pb2

LOG = logging.getLogger("tcp_camera_mock_server")


@dataclass
class ServerConfig:
    host: str = "0.0.0.0"
    port: int = 12349
    fps: float = 60.0
    width: int = 640
    height: int = 360
    single_shot: bool = False

    @property
    def interval(self) -> float:
        return 1.0 / self.fps if self.fps > 0 else 1.0


class MockCameraTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True

    def __init__(self, server_address: Tuple[str, int], config: ServerConfig) -> None:
        super().__init__(server_address, CameraRequestHandler)
        self.config = config
        self.shutdown_event = threading.Event()

    def shutdown(self) -> None:  # type: ignore[override]
        self.shutdown_event.set()
        super().shutdown()


class CameraRequestHandler(socketserver.BaseRequestHandler):
    server: MockCameraTCPServer  # type: ignore[assignment]

    def handle(self) -> None:
        LOG.info("Client connected from %s:%s", *self.client_address)
        frame_id = 1
        try:
            while not self.server.shutdown_event.is_set():
                payload = build_message(frame_id, self.server.config)
                try:
                    self.request.sendall(payload)
                except OSError as exc:
                    LOG.info("Client disconnected (%s)", exc)
                    break
                frame_id += 1
                if self.server.config.single_shot:
                    break
                time.sleep(self.server.config.interval)
        finally:
            LOG.info("Client session ended for %s:%s", *self.client_address)


def build_message(frame_id: int, config: ServerConfig) -> bytes:
    frame_bytes, pixel_format = generate_image(config.width, config.height, frame_id)

    message = tcpCamera_data_pb2.TcpCameraDataProto()
    message.header.magic = 0x54434400  # "TCD\0"
    message.header.message_type = 2

    frame = message.payload.frame
    frame.frame_id = frame_id
    frame.width = config.width
    frame.height = config.height
    frame.pixel_format = pixel_format
    frame.image_bytes = frame_bytes
    frame.capture_timestamp = int(time.time() * 1_000_000_000)

    stats = message.payload.stats
    stats.fps = config.fps
    stats.drop_rate = random.uniform(0, 3)  # Fake metric
    stats.frames_received = frame_id
    stats.frames_dropped = max(0, frame_id // 20 - 1)

    encoded = message.SerializeToString()
    return struct.pack("<I", len(encoded)) + encoded


def generate_image(width: int, height: int, frame_id: int) -> Tuple[bytes, str]:
    image = Image.new("RGB", (width, height), color=pick_color(frame_id))
    draw = ImageDraw.Draw(image)
    text = f"Frame {frame_id}\n{time.strftime('%H:%M:%S')}"
    draw.rectangle([(20, 20), (width - 20, height - 20)], outline="white", width=3)
    draw.text((40, 40), text, fill="yellow")

    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    return buffer.getvalue(), "jpeg"


def pick_color(frame_id: int) -> Tuple[int, int, int]:
    random.seed(frame_id)
    base = random.randint(0, 255)
    return (base, (base * 3) % 255, (base * 7) % 255)


def parse_args(argv: Optional[list[str]] = None) -> ServerConfig:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="0.0.0.0", help="Bind address for the mock server")
    parser.add_argument("--port", type=int, default=12349, help="TCP port for the mock server")
    parser.add_argument("--fps", type=float, default=60.0, help="Frames per second to emit")
    parser.add_argument("--width", type=int, default=640, help="Frame width in pixels")
    parser.add_argument("--height", type=int, default=360, help="Frame height in pixels")
    parser.add_argument("--single-shot", action="store_true", help="Send a single frame then close")

    args = parser.parse_args(argv)
    return ServerConfig(
        host=args.host,
        port=args.port,
        fps=args.fps,
        width=args.width,
        height=args.height,
        single_shot=args.single_shot,
    )


def main(argv: Optional[list[str]] = None) -> None:
    config = parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
    LOG.info("Starting mock server on %s:%d", config.host, config.port)

    with MockCameraTCPServer((config.host, config.port), config) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            LOG.info("Keyboard interrupt received, shutting down…")
        finally:
            server.shutdown()
            LOG.info("Server stopped")


if __name__ == "__main__":
    main()
