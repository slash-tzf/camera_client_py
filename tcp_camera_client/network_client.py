from __future__ import annotations

import logging
import struct
from typing import Optional

from PyQt5.QtCore import QObject, QTimer, pyqtSignal
from PyQt5.QtNetwork import QAbstractSocket, QTcpSocket

from .proto import tcpCamera_data_pb2

LOG = logging.getLogger(__name__)


class TcpCameraClient(QObject):
    """Length-prefixed protobuf stream reader backed by QTcpSocket."""

    connected = pyqtSignal()
    disconnected = pyqtSignal()
    error_occurred = pyqtSignal(str)
    message_received = pyqtSignal(object)
    status_message = pyqtSignal(str)

    def __init__(self, reconnect_interval_ms: int = 3000, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)

        self._socket = QTcpSocket(self)
        self._socket.readyRead.connect(self._on_ready_read)
        self._socket.connected.connect(self._on_connected)
        self._socket.disconnected.connect(self._on_disconnected)
        self._socket.errorOccurred.connect(self._on_socket_error)

        self._buffer = bytearray()
        self._expected_size: Optional[int] = None

        self._reconnect_interval_ms = reconnect_interval_ms
        self._auto_reconnect = True
        self._last_host: Optional[str] = None
        self._last_port: Optional[int] = None

        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.setSingleShot(True)
        self._reconnect_timer.timeout.connect(self._attempt_reconnect)

    # ------------------------------------------------------------------ config
    @property
    def auto_reconnect(self) -> bool:
        return self._auto_reconnect

    @auto_reconnect.setter
    def auto_reconnect(self, value: bool) -> None:
        self._auto_reconnect = value
        if not value:
            self._reconnect_timer.stop()

    # ----------------------------------------------------------------- control
    def connect_to_host(self, host: str, port: int) -> None:
        host = host.strip()
        if not host:
            raise ValueError("Host must not be empty")

        self._last_host = host
        self._last_port = port

        LOG.info("Connecting to %s:%d", host, port)
        self.status_message.emit(f"连接中 {host}:{port} …")

        self._reconnect_timer.stop()
        self._buffer.clear()
        self._expected_size = None

        self._socket.abort()
        self._socket.connectToHost(host, port)

    def disconnect_from_host(self) -> None:
        LOG.info("Disconnect requested by user")
        self._auto_reconnect = False
        self._reconnect_timer.stop()
        if self._socket.state() != QAbstractSocket.UnconnectedState:
            self._socket.abort()

    # ------------------------------------------------------------- socket slots
    def _on_connected(self) -> None:
        LOG.info("Connected to %s:%s", self._socket.peerName(), self._socket.peerPort())
        self.status_message.emit("已连接")
        self.connected.emit()

    def _on_disconnected(self) -> None:
        LOG.info("Disconnected from host")
        self.status_message.emit("已断开")
        self.disconnected.emit()
        self._buffer.clear()
        self._expected_size = None
        if self._auto_reconnect:
            self._reconnect_timer.start(self._reconnect_interval_ms)

    def _on_socket_error(self, error: QAbstractSocket.SocketError) -> None:
        if error == QAbstractSocket.RemoteHostClosedError:
            LOG.info("Remote host closed the connection")
        else:
            LOG.error("Socket error: %s", self._socket.errorString())
        self.error_occurred.emit(self._socket.errorString())
        self.status_message.emit(f"网络错误: {self._socket.errorString()}")
        if self._auto_reconnect:
            self._reconnect_timer.start(self._reconnect_interval_ms)

    def _attempt_reconnect(self) -> None:
        if not self._auto_reconnect:
            return
        if self._last_host is None or self._last_port is None:
            return
        if self._socket.state() in (QAbstractSocket.ConnectedState, QAbstractSocket.ConnectingState):
            return
        LOG.info("Attempting reconnect to %s:%d", self._last_host, self._last_port)
        try:
            self.connect_to_host(self._last_host, self._last_port)
        except ValueError:
            LOG.warning("Reconnect aborted due to missing host/port")

    # -------------------------------------------------------------- data flow
    def _on_ready_read(self) -> None:
        data = self._socket.readAll()
        if not data:
            return

        self._buffer.extend(bytes(data))
        self._process_buffer()

    def _process_buffer(self) -> None:
        while True:
            if self._expected_size is None:
                if len(self._buffer) < 4:
                    return
                self._expected_size = struct.unpack("<I", self._buffer[:4])[0]
                del self._buffer[:4]
                if self._expected_size <= 0:
                    LOG.warning("Received invalid message length: %d", self._expected_size)
                    self._expected_size = None
                    continue

            if len(self._buffer) < self._expected_size:
                return

            message_bytes = self._buffer[: self._expected_size]
            del self._buffer[: self._expected_size]
            self._expected_size = None

            self._handle_message(bytes(message_bytes))

    def _handle_message(self, payload: bytes) -> None:
        message = tcpCamera_data_pb2.TcpCameraDataProto()
        try:
            message.ParseFromString(payload)
        except Exception as exc:  # noqa: BLE001
            LOG.exception("Failed to parse protobuf message: %s", exc)
            self.status_message.emit("解析消息失败")
            return

        self.message_received.emit(message)