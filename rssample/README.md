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
