# rssample

多路 Intel RealSense（Python SDK / `pyrealsense2`）采集库：按 **serial** 区分设备，**每机独立线程** 抓取，同循环内 **显示 + 同频采样**，采样结果按 serial 存入带时间戳的字典。

## 需求汇总

| 项 | 说明 |
|----|------|
| 设备 | D435i + D405（或任意多台），按序列号启动 |
| 流 | 彩色 RGB，`1280×720`，默认 30fps |
| 显示 | 多窗口实时预览 |
| 采样 | 与显示同频；`wall_time` + `device_timestamp_ms` |
| 并发 | 禁止单循环轮询多机；每台 `CameraWorker` 一线程 |
| 主机 | 建议台式机，两台接 **不同 USB 3.0 根控制器** |

## 安装

```bash
pip install -r rssample/requirements.txt
```

系统需已安装 [librealsense2](https://github.com/IntelRealSense/librealsense) 驱动。

## 命令行演示

```bash
# 列出设备 / 自动使用两台
python -m rssample.main_demo

# 指定序列号
python -m rssample.main_demo --serials SN1,SN2

# 降帧率、限时、无头模式
python -m rssample.main_demo --serials SN1,SN2 --fps 15 --duration 30 --headless
```

## Python API

```python
from rssample import MultiCameraSession, list_realsense_devices

print(list_realsense_devices())

with MultiCameraSession(["<serial1>", "<serial2>"]) as session:
    session.run_until_key("q", duration_sec=10)
    samples = session.get_samples()  # dict[serial, list[FrameRecord]]
    dicts = session.get_samples_as_dicts()
```

## 采样数据字典 `samples`

采集结束后，通过 `session.get_samples()` 或 `session.get_samples_as_dicts()` 获取。顶层按设备 **serial** 分桶，每台相机对应一个列表，列表元素为按抓取顺序排列的帧记录。

### 类型别名

```text
SamplesDict = Dict[str, List[FrameRecord]]
```

### 顶层结构

| 层级 | 类型 | 说明 |
|------|------|------|
| 键 `serial` | `str` | 相机序列号（如 D435i / D405 各一台） |
| 值 | `List[FrameRecord]` | 该相机所有采样帧，按 `index` 从 0 递增 |

### 单帧记录 `FrameRecord`

| 字段 | 类型 | 说明 |
|------|------|------|
| `serial` | `str` | 设备序列号 |
| `model` | `str` | 设备名称（SDK 返回，如 `Intel RealSense D435I`） |
| `index` | `int` | 该相机会话内帧序号，从 0 开始 |
| `wall_time` | `float` | 主机墙钟时间（`time.time()`，Unix 秒，浮点） |
| `device_timestamp_ms` | `float` | 相机帧时间戳（`color_frame.get_timestamp()`，毫秒） |
| `width` | `int` | 图像宽度（默认 1280） |
| `height` | `int` | 图像高度（默认 720） |
| `image` | `np.ndarray` | RGB 图像，形状 `(height, width, 3)`，`dtype=uint8` |

### 结构示意（两台相机）

```python
samples = {
    "123456789012": [   # D435i serial
        FrameRecord(
            serial="123456789012",
            model="Intel RealSense D435I",
            index=0,
            wall_time=1716361200.125,
            device_timestamp_ms=12345.67,
            width=1280,
            height=720,
            image=<ndarray (720, 1280, 3)>,
        ),
        FrameRecord(...),  # index=1, 2, ...
    ],
    "987654321098": [   # D405 serial
        FrameRecord(
            serial="987654321098",
            model="Intel RealSense D405",
            index=0,
            ...
        ),
    ],
}
```

### 普通字典形式 `get_samples_as_dicts()`

`session.get_samples_as_dicts()` 将每条 `FrameRecord` 转为 `dict`，字段名相同：

```python
dicts = {
    "123456789012": [
        {
            "serial": "123456789012",
            "model": "Intel RealSense D435I",
            "index": 0,
            "wall_time": 1716361200.125,
            "device_timestamp_ms": 12345.67,
            "width": 1280,
            "height": 720,
            "image": <ndarray (720, 1280, 3)>,  # include_image=False 时可省略
        },
        ...
    ],
    "987654321098": [...],
}
```

### 获取方式

| 方法 | 返回 | 说明 |
|------|------|------|
| `get_samples()` | `Dict[str, List[FrameRecord]]` | 默认返回快照列表 |
| `get_samples(copy_images=True)` | 同上 | 图像数组深拷贝 |
| `get_samples_as_dicts(include_image=True)` | `Dict[str, list]` | 每条为普通 `dict` |
| `get_sample_count(serial=None)` | `int` | 指定 serial 或全部合计条数 |

### 备注

- 采样与预览**同频**：每抓取一帧写入一条记录。
- 各相机在**独立线程**中写入，互不影响；同一 `serial` 内 `index` 连续。
- `max_samples_per_device > 0`（如 CLI `--max-samples`）时，每台仅保留最近 N 条，避免内存无限增长。

## 上线前检查

```bash
rs-enumerate-devices -c
lsusb -t   # 确认两台相机在不同 Bus/Root Hub
```

## 目录结构

```
rssample/
├── api.py              # 对外 API
├── device_manager.py   # 枚举、按 serial 启停 pipeline
├── camera_worker.py    # 单相机线程：显示 + 采样
├── sampler.py          # 时间戳采样存储
├── display.py          # OpenCV 多窗口
├── config.py           # 默认 1280×720
├── main_demo.py        # CLI 演示
└── types.py / exceptions.py
```

## 带宽参考（1280×720 RGB8）

- 单路 @30fps ≈ 79 MB/s
- 双路合计 ≈ 158 MB/s → 建议分散到两个 USB 3.0 控制器
