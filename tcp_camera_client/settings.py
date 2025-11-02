from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AppSettings:
    """Application settings with hardcoded defaults."""

    host: str = "127.0.0.1"
    port: int = 12349
    reconnect_interval_ms: int = 3000
    auto_reconnect: bool = False  # Auto reconnect is disabled by default

    @classmethod
    def load(cls) -> "AppSettings":
        """Return default settings (no persistence)."""
        return cls()

    def update_connection(self, host: str, port: int) -> None:
        """Update connection settings in memory only."""
        self.host = host
        self.port = port