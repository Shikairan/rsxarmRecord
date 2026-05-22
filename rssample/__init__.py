"""
rssample — 多路 Intel RealSense 采集、显示与采样库。

默认：1280×720 RGB8 @30fps，按 serial 区分，每机独立线程。
"""

from rssample.api import MultiCameraSession, list_realsense_devices, run_demo
from rssample.exceptions import (
    DeviceNotFoundError,
    ProfileNotSupportedError,
    RSSampleError,
    SessionError,
)
from rssample.types import DeviceInfo, FrameRecord, StreamConfig

__all__ = [
    "MultiCameraSession",
    "list_realsense_devices",
    "run_demo",
    "DeviceInfo",
    "FrameRecord",
    "StreamConfig",
    "RSSampleError",
    "DeviceNotFoundError",
    "ProfileNotSupportedError",
    "SessionError",
]

__version__ = "0.1.0"
