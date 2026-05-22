"""rssample 数据结构定义。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np


@dataclass(frozen=True)
class DeviceInfo:
    """已连接的 RealSense 设备信息。"""

    serial: str
    name: str
    firmware: str
    product_line: str = ""


@dataclass
class FrameRecord:
    """单帧采样记录。"""

    serial: str
    model: str
    index: int
    wall_time: float
    device_timestamp_ms: float
    width: int
    height: int
    image: np.ndarray

    def to_dict(self, *, include_image: bool = True) -> Dict[str, Any]:
        """转为字典；默认包含图像 ndarray。"""
        d: Dict[str, Any] = {
            "serial": self.serial,
            "model": self.model,
            "index": self.index,
            "wall_time": self.wall_time,
            "device_timestamp_ms": self.device_timestamp_ms,
            "width": self.width,
            "height": self.height,
        }
        if include_image:
            d["image"] = self.image
        return d


@dataclass
class StreamConfig:
    """彩色流配置。"""

    width: int = 1280
    height: int = 720
    fps: int = 30
    format_name: str = "rgb8"


@dataclass
class ActiveDevice:
    """已启动设备运行时信息。"""

    serial: str
    name: str
    pipeline: Any
    profile: Any
    actual_width: int = 0
    actual_height: int = 0
    actual_fps: int = 0


SamplesDict = Dict[str, List[FrameRecord]]
