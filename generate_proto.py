#!/usr/bin/env python3
"""Utility script to generate Python bindings from the tcpCamera_data.proto file."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def generate_proto() -> None:
    project_root = Path(__file__).parent
    proto_file = project_root / "tcpCamera_data.proto"
    output_dir = project_root / "tcp_camera_client" / "proto"

    output_dir.mkdir(parents=True, exist_ok=True)

    command = [
        sys.executable,
        "-m",
        "grpc_tools.protoc",
        f"-I{project_root}",
        f"--python_out={output_dir}",
        str(proto_file),
    ]

    print("Running:", " ".join(command))
    subprocess.run(command, check=True)


if __name__ == "__main__":
    generate_proto()
