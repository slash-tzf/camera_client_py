import unittest

from tcp_camera_client.proto import tcpCamera_data_pb2


class TestProtoRoundTrip(unittest.TestCase):
    def test_frame_roundtrip(self) -> None:
        original = tcpCamera_data_pb2.TcpCameraDataProto()
        original.header.magic = 0x54434400  # "TCD\0"
        original.header.message_type = 2

        frame = original.payload.frame
        frame.frame_id = 42
        frame.width = 1920
        frame.height = 1080
        frame.pixel_format = "jpeg"
        frame.image_bytes = b"fake_jpeg_bytes"
        frame.capture_timestamp = 1234567890

        stats = original.payload.stats
        stats.fps = 29.97
        stats.drop_rate = 0.5
        stats.frames_received = 100
        stats.frames_dropped = 1

        encoded = original.SerializeToString()

        decoded = tcpCamera_data_pb2.TcpCameraDataProto()
        decoded.ParseFromString(encoded)

        self.assertEqual(decoded.header.magic, original.header.magic)
        self.assertEqual(decoded.header.message_type, original.header.message_type)
        self.assertEqual(decoded.payload.frame.frame_id, frame.frame_id)
        self.assertEqual(decoded.payload.frame.pixel_format, frame.pixel_format)
        self.assertEqual(decoded.payload.frame.image_bytes, frame.image_bytes)
        self.assertAlmostEqual(decoded.payload.stats.fps, stats.fps, places=2)
        self.assertEqual(decoded.payload.stats.frames_received, stats.frames_received)
        self.assertEqual(decoded.payload.stats.frames_dropped, stats.frames_dropped)


if __name__ == "__main__":
    unittest.main()
