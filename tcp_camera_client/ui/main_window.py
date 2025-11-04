from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtChart import QChart, QChartView, QLineSeries, QValueAxis
from PyQt5.QtNetwork import QAbstractSocket
from PyQt5.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from ..image_utils import pixmap_from_bytes
from ..network_client import TcpCameraClient
from ..proto import tcpCamera_data_pb2
from ..settings import AppSettings
from ..stats_tracker import StatsTracker

LOG = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """PyQt GUI shell that orchestrates network client and presentation."""

    def __init__(self, settings: AppSettings, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._settings = settings
        self._client = TcpCameraClient(reconnect_interval_ms=settings.reconnect_interval_ms, parent=self)
        self._client.auto_reconnect = settings.auto_reconnect
        self._chart_window_seconds = 15.0
        
        # Setup log directory in project root
        project_root = Path(__file__).resolve().parents[2]  # Navigate up to project root
        log_dir = project_root / "log"
        log_dir.mkdir(parents=True, exist_ok=True)
        
        # 每次启动创建新的 CSV 文件，文件名包含启动时间
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        history_path = log_dir / f"stats_history_{timestamp}.csv"
        self._stats_tracker = StatsTracker(persist_path=history_path)
        LOG.info("Statistics will be saved to: %s", history_path)

        self._client.connected.connect(self._on_connected)
        self._client.disconnected.connect(self._on_disconnected)
        self._client.error_occurred.connect(self._on_error)
        self._client.message_received.connect(self._handle_message)
        self._client.status_message.connect(self._show_status)

        self._current_pixmap: Optional[QPixmap] = None
        self._max_chart_points = 150  # Limit chart points for performance
        
        # 本地累加的帧统计
        self._local_frames_received = 0  # 成功接收的帧数
        self._local_frames_dropped = 0   # 丢失的帧数
        self._last_frame_id: Optional[int] = None  # 上一次接收的帧ID

        self._build_ui()
        self._load_settings()

    # ----------------------------------------------------------------- UI setup
    def _build_ui(self) -> None:
        self.setWindowTitle("TCP Camera Client")
        self.resize(1920, 1080)  # Set default window size to 1920x1080
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)

        root_layout = QHBoxLayout(central_widget)

        # Image display area
        self.image_label = QLabel(alignment=Qt.AlignCenter)
        self.image_label.setText("等待图像…")
        self.image_label.setMinimumSize(320, 240)
        self.image_label.setStyleSheet("background-color: #1e1e1e; color: #aaaaaa;")
        root_layout.addWidget(self.image_label, stretch=2)

        # Side panel with controls and stats
        side_panel = QWidget()
        side_layout = QVBoxLayout(side_panel)
        root_layout.addWidget(side_panel, stretch=1)

        form_layout = QFormLayout()
        self.host_edit = QLineEdit()
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)

        self.auto_reconnect_checkbox = QCheckBox()
        self.auto_reconnect_checkbox.setChecked(self._settings.auto_reconnect)
        self.auto_reconnect_checkbox.stateChanged.connect(self._on_auto_reconnect_changed)

        form_layout.addRow("服务器地址", self.host_edit)
        form_layout.addRow("端口", self.port_spin)
        form_layout.addRow("自动重连", self.auto_reconnect_checkbox)

        button_row = QHBoxLayout()
        self.connect_button = QPushButton("连接")
        self.connect_button.clicked.connect(self._on_connect_clicked)
        self.disconnect_button = QPushButton("断开")
        self.disconnect_button.clicked.connect(self._on_disconnect_clicked)
        self.disconnect_button.setEnabled(False)
        button_row.addWidget(self.connect_button)
        button_row.addWidget(self.disconnect_button)

        side_layout.addLayout(form_layout)
        side_layout.addLayout(button_row)

        # Statistics group with two-column layout
        stats_group = QWidget()
        stats_layout = QGridLayout(stats_group)
        stats_layout.setColumnStretch(1, 1)
        stats_layout.setColumnStretch(3, 1)
        
        # Create labels
        self.fps_label = QLabel("-")
        self.drop_rate_label = QLabel("-")
        self.frames_received_label = QLabel("-")
        self.frames_dropped_label = QLabel("-")
        self.last_frame_id_label = QLabel("-")
        self.capture_timestamp_label = QLabel("-")
        self.frame_width_label = QLabel("-")
        self.frame_height_label = QLabel("-")
        self.pixel_format_label = QLabel("-")

        # Left column (row, column)
        stats_layout.addWidget(QLabel("FPS:"), 0, 0)
        stats_layout.addWidget(self.fps_label, 0, 1)
        stats_layout.addWidget(QLabel("丢包率:"), 1, 0)
        stats_layout.addWidget(self.drop_rate_label, 1, 1)
        stats_layout.addWidget(QLabel("成功帧数:"), 2, 0)
        stats_layout.addWidget(self.frames_received_label, 2, 1)
        stats_layout.addWidget(QLabel("丢失帧数:"), 3, 0)
        stats_layout.addWidget(self.frames_dropped_label, 3, 1)
        stats_layout.addWidget(QLabel("最新帧ID:"), 4, 0)
        stats_layout.addWidget(self.last_frame_id_label, 4, 1)

        # Right column
        stats_layout.addWidget(QLabel("采集时间戳:"), 0, 2)
        stats_layout.addWidget(self.capture_timestamp_label, 0, 3)
        stats_layout.addWidget(QLabel("图像宽度:"), 1, 2)
        stats_layout.addWidget(self.frame_width_label, 1, 3)
        stats_layout.addWidget(QLabel("图像高度:"), 2, 2)
        stats_layout.addWidget(self.frame_height_label, 2, 3)
        stats_layout.addWidget(QLabel("像素格式:"), 3, 2)
        stats_layout.addWidget(self.pixel_format_label, 3, 3)

        side_layout.addWidget(stats_group)

        # Chart area for FPS and drop rate (separate charts)
        self._fps_chart = QChart()
        self._fps_chart.setTitle("15秒窗口 - FPS")
        self._fps_chart.legend().hide()

        self._fps_series = QLineSeries(name="FPS")
        self._fps_chart.addSeries(self._fps_series)

        self._fps_x_axis = QValueAxis()
        self._fps_x_axis.setLabelFormat("%.1f")
        self._fps_x_axis.setTitleText("时间 (秒)")
        self._fps_chart.addAxis(self._fps_x_axis, Qt.AlignBottom)

        self._fps_y_axis = QValueAxis()
        self._fps_y_axis.setLabelFormat("%.1f")
        self._fps_y_axis.setTitleText("FPS")
        self._fps_chart.addAxis(self._fps_y_axis, Qt.AlignLeft)

        self._fps_series.attachAxis(self._fps_x_axis)
        self._fps_series.attachAxis(self._fps_y_axis)

        self._fps_chart_view = QChartView(self._fps_chart)
        self._fps_chart_view.setRenderHint(QPainter.Antialiasing)
        self._fps_chart_view.setMinimumHeight(150)
        self._fps_chart_view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        side_layout.addWidget(self._fps_chart_view, stretch=1)

        self._drop_chart = QChart()
        self._drop_chart.setTitle("15秒窗口 - 丢包率")
        self._drop_chart.legend().hide()

        self._drop_series = QLineSeries(name="丢包率 (%)")
        self._drop_series.setColor(QColor("#d04b4b"))
        self._drop_chart.addSeries(self._drop_series)

        self._drop_x_axis = QValueAxis()
        self._drop_x_axis.setLabelFormat("%.1f")
        self._drop_x_axis.setTitleText("时间 (秒)")
        self._drop_chart.addAxis(self._drop_x_axis, Qt.AlignBottom)

        self._drop_y_axis = QValueAxis()
        self._drop_y_axis.setLabelFormat("%.1f")
        self._drop_y_axis.setTitleText("丢包率 (%)")
        self._drop_chart.addAxis(self._drop_y_axis, Qt.AlignLeft)

        self._drop_series.attachAxis(self._drop_x_axis)
        self._drop_series.attachAxis(self._drop_y_axis)

        self._drop_chart_view = QChartView(self._drop_chart)
        self._drop_chart_view.setRenderHint(QPainter.Antialiasing)
        self._drop_chart_view.setMinimumHeight(150)
        self._drop_chart_view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        side_layout.addWidget(self._drop_chart_view, stretch=1)

        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        self.connection_status_label = QLabel("已断开")
        status_bar.addPermanentWidget(self.connection_status_label)

    def _load_settings(self) -> None:
        self.host_edit.setText(self._settings.host)
        self.port_spin.setValue(self._settings.port)

    # --------------------------------------------------------------- UI events
    def _on_connect_clicked(self) -> None:
        self._client.auto_reconnect = self.auto_reconnect_checkbox.isChecked()
        self._connect_from_inputs()

    def _on_disconnect_clicked(self) -> None:
        self._client.auto_reconnect = False
        self._client.disconnect_from_host()
        self._set_buttons_for_disconnected()

    def _on_auto_reconnect_changed(self, state: int) -> None:
        """Handle auto reconnect checkbox state change."""
        is_checked = state == Qt.Checked
        self._settings.auto_reconnect = is_checked
        # Update client's auto reconnect setting if already connected
        if self._client._socket.state() != QAbstractSocket.UnconnectedState:
            self._client.auto_reconnect = is_checked
            status = "已启用" if is_checked else "已禁用"
            self.statusBar().showMessage(f"自动重连{status}", 3000)

    # ----------------------------------------------------------- client events
    def _on_connected(self) -> None:
        LOG.info("Socket connected")
        self.connection_status_label.setText("已连接")
        self.connect_button.setEnabled(False)
        self.disconnect_button.setEnabled(True)
        
        # 重置本地统计
        self._local_frames_received = 0
        self._local_frames_dropped = 0
        self._last_frame_id = None
        LOG.info("Reset local frame statistics")

    def _on_disconnected(self) -> None:
        LOG.info("Socket disconnected")
        self.connection_status_label.setText("已断开")
        self._set_buttons_for_disconnected()

    def _on_error(self, message: str) -> None:
        LOG.warning("Socket error reported: %s", message)
        if not message:
            return
        QMessageBox.warning(self, "网络错误", message)

    def _show_status(self, message: str) -> None:
        self.statusBar().showMessage(message, 5000)

    # -------------------------------------------------------------- connection
    def _connect_from_settings(self) -> None:
        if not self._settings.host:
            return
        self._connect(self._settings.host, self._settings.port)

    def _connect_from_inputs(self) -> None:
        host = self.host_edit.text().strip()
        port = int(self.port_spin.value())
        if not host:
            QMessageBox.warning(self, "参数错误", "服务器地址不能为空。")
            return
        self._settings.update_connection(host, port)
        self._connect(host, port)

    def _connect(self, host: str, port: int) -> None:
        try:
            self._client.connect_to_host(host, port)
        except ValueError as exc:
            QMessageBox.warning(self, "连接失败", str(exc))
            return
        self.connect_button.setEnabled(False)
        self.disconnect_button.setEnabled(True)

    def _set_buttons_for_disconnected(self) -> None:
        self.connect_button.setEnabled(True)
        self.disconnect_button.setEnabled(False)

    # ------------------------------------------------------------- data update
    def _handle_message(self, message: tcpCamera_data_pb2.TcpCameraDataProto) -> None:
        if message.HasField("payload") and message.payload.HasField("frame") and message.payload.frame.image_bytes:
            self._update_image(message.payload.frame)
        if message.HasField("payload") and message.payload.HasField("stats"):
            self._update_stats(message.payload.stats)

    def _update_image(self, frame: tcpCamera_data_pb2.CameraFrame) -> None:
        pixmap = pixmap_from_bytes(frame.image_bytes)
        if pixmap is None:
            self.statusBar().showMessage("图像解码失败", 5000)
            return
        
        # 更新本地帧统计
        self._local_frames_received += 1
        
        # 检测丢失的帧（基于 frame_id 的跳跃）
        if self._last_frame_id is not None and frame.frame_id > self._last_frame_id + 1:
            dropped = frame.frame_id - self._last_frame_id - 1
            self._local_frames_dropped += dropped
            LOG.warning("Detected %d dropped frames (last: %d, current: %d)", 
                       dropped, self._last_frame_id, frame.frame_id)
        
        self._last_frame_id = frame.frame_id
        
        self._current_pixmap = pixmap
        self.last_frame_id_label.setText(str(frame.frame_id))
        self.capture_timestamp_label.setText(str(frame.capture_timestamp))
        self.frame_width_label.setText(f"{frame.width} px" if frame.width else "-")
        self.frame_height_label.setText(f"{frame.height} px" if frame.height else "-")
        self.pixel_format_label.setText(frame.pixel_format.upper() if frame.pixel_format else "-")
        self._display_pixmap()

    def _update_stats(self, stats: tcpCamera_data_pb2.FrameStatistics) -> None:
        self.fps_label.setText(f"{stats.fps:.2f}" if stats.fps else "-")
        
        # 计算本地丢包率：丢失帧数 / (成功帧数 + 丢失帧数) * 100
        total_frames = self._local_frames_received + self._local_frames_dropped
        if total_frames > 0:
            local_drop_rate = (self._local_frames_dropped / total_frames) * 100
            self.drop_rate_label.setText(f"{local_drop_rate:.2f}%")
        else:
            local_drop_rate = 0.0
            self.drop_rate_label.setText("0.00%")
        
        # 成功帧数和丢失帧数使用本地累加值
        self.frames_received_label.setText(str(self._local_frames_received))
        self.frames_dropped_label.setText(str(self._local_frames_dropped))
        
        # 使用本地计算的丢包率存入统计
        self._stats_tracker.add_sample(stats.fps, local_drop_rate)
        self._refresh_stats_chart()

    def _refresh_stats_chart(self) -> None:
        samples = self._stats_tracker.window(self._chart_window_seconds)
        if not samples:
            self._fps_series.clear()
            self._drop_series.clear()
            self._fps_x_axis.setRange(0, self._chart_window_seconds)
            self._drop_x_axis.setRange(0, self._chart_window_seconds)
            self._fps_y_axis.setRange(0, 1.0)
            self._drop_y_axis.setRange(0, 1.0)
            return

        # Limit the number of points to improve performance
        if len(samples) > self._max_chart_points:
            step = len(samples) // self._max_chart_points
            samples = samples[::step]

        start_time = max(samples[-1].timestamp - self._chart_window_seconds, samples[0].timestamp)
        
        # Only clear and redraw if the number of points changed significantly
        current_fps_count = len(self._fps_series)
        if abs(current_fps_count - len(samples)) > 10 or current_fps_count == 0:
            self._fps_series.clear()
            self._drop_series.clear()

            max_fps = 1.0
            max_drop = 1.0
            for sample in samples:
                x = sample.timestamp - start_time
                if x < 0:
                    x = 0.0
                self._fps_series.append(QPointF(x, sample.fps))
                self._drop_series.append(QPointF(x, sample.drop_rate))
                max_fps = max(max_fps, sample.fps)
                max_drop = max(max_drop, sample.drop_rate)

            self._fps_y_axis.setRange(0, max_fps * 1.2 if max_fps > 0 else 1.0)
            self._drop_y_axis.setRange(0, max_drop * 1.2 if max_drop > 0 else 1.0)
        else:
            # Incremental update: just add the latest point
            if samples:
                latest = samples[-1]
                x = latest.timestamp - start_time
                if x < 0:
                    x = 0.0
                
                # Remove old points outside the window
                while self._fps_series.count() > 0:
                    first_point = self._fps_series.at(0)
                    if first_point.x() < 0:
                        self._fps_series.remove(0)
                        self._drop_series.remove(0)
                    else:
                        break
                
                # Add new point
                self._fps_series.append(QPointF(x, latest.fps))
                self._drop_series.append(QPointF(x, latest.drop_rate))
                
                # Update y-axis range if needed
                if latest.fps > self._fps_y_axis.max() * 0.8:
                    self._fps_y_axis.setRange(0, latest.fps * 1.2)
                if latest.drop_rate > self._drop_y_axis.max() * 0.8:
                    self._drop_y_axis.setRange(0, latest.drop_rate * 1.2)

        self._fps_x_axis.setRange(0, self._chart_window_seconds)
        self._drop_x_axis.setRange(0, self._chart_window_seconds)

    def _display_pixmap(self) -> None:
        if not self._current_pixmap:
            return
        target_size = self.image_label.size()
        scaled = self._current_pixmap.scaled(target_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.image_label.setPixmap(scaled)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._display_pixmap()

    # -------------------------------------------------------------- lifecycle
    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._client.auto_reconnect = False
        self._client.disconnect_from_host()
        self._stats_tracker.flush()  # Flush any pending writes before closing
        super().closeEvent(event)