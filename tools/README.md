# Mock Server Tools

## Quick Start

### Basic Usage

运行默认配置的 mock server (127.0.0.1:12349, 60 FPS, 640x360):

```bash
./run_mock_server.sh
```

### Using Environment Variables

可以通过环境变量设置默认值：

```bash
HOST=0.0.0.0 PORT=8888 FPS=30 ./run_mock_server.sh
```

### Using Command Line Arguments

可以通过命令行参数覆盖默认值：

```bash
./run_mock_server.sh --host 0.0.0.0 --port 8888 --fps 30 --width 1280 --height 720
```

### Single Shot Mode

发送单帧后关闭（用于测试）：

```bash
./run_mock_server.sh --single-shot
```

## Configuration

### Default Values

| Parameter | Default Value | Environment Variable |
|-----------|---------------|---------------------|
| Host      | 127.0.0.1     | HOST                |
| Port      | 12349         | PORT                |
| FPS       | 60.0          | FPS                 |
| Width     | 640           | WIDTH               |
| Height    | 360           | HEIGHT              |

### Examples

**高分辨率低帧率：**
```bash
./run_mock_server.sh --fps 30 --width 1920 --height 1080
```

**监听所有网络接口：**
```bash
./run_mock_server.sh --host 0.0.0.0
```

**组合使用：**
```bash
FPS=120 ./run_mock_server.sh --width 1280 --height 720
```

## Direct Python Usage

也可以直接运行 Python 脚本：

```bash
python mock_server.py --host 127.0.0.1 --port 12349
```
