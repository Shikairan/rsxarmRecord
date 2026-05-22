"""采样与时间戳管理（线程安全，按 serial 分桶）。"""

from __future__ import annotations

import threading
import time
from typing import Dict, List, Optional

import numpy as np

from rssample.types import FrameRecord, SamplesDict


class SampleStore:
    """按设备 serial 存储带时间戳的采样帧。"""

    def __init__(self, max_per_device: int = 0) -> None:
        self._max_per_device = max_per_device
        self._lock = threading.Lock()
        self._samples: Dict[str, List[FrameRecord]] = {}
        self._counters: Dict[str, int] = {}

    def append(
        self,
        serial: str,
        model: str,
        image: np.ndarray,
        device_timestamp_ms: float,
    ) -> FrameRecord:
        """记录一帧采样并返回 FrameRecord。"""
        with self._lock:
            if serial not in self._samples:
                self._samples[serial] = []
                self._counters[serial] = 0
            index = self._counters[serial]
            self._counters[serial] += 1
            h, w = image.shape[:2]
            record = FrameRecord(
                serial=serial,
                model=model,
                index=index,
                wall_time=time.time(),
                device_timestamp_ms=device_timestamp_ms,
                width=w,
                height=h,
                image=image.copy(),
            )
            bucket = self._samples[serial]
            bucket.append(record)
            if self._max_per_device > 0 and len(bucket) > self._max_per_device:
                del bucket[: len(bucket) - self._max_per_device]
            return record

    def get_samples(self, *, copy_images: bool = False) -> SamplesDict:
        """返回采样字典快照。"""
        with self._lock:
            if not copy_images:
                return {k: list(v) for k, v in self._samples.items()}
            result: SamplesDict = {}
            for serial, records in self._samples.items():
                result[serial] = [
                    FrameRecord(
                        serial=r.serial,
                        model=r.model,
                        index=r.index,
                        wall_time=r.wall_time,
                        device_timestamp_ms=r.device_timestamp_ms,
                        width=r.width,
                        height=r.height,
                        image=r.image.copy(),
                    )
                    for r in records
                ]
            return result

    def get_sample_count(self, serial: Optional[str] = None) -> int:
        """返回采样条数；不指定 serial 时返回总和。"""
        with self._lock:
            if serial is not None:
                return len(self._samples.get(serial, []))
            return sum(len(v) for v in self._samples.values())

    def clear(self) -> None:
        """清空所有采样。"""
        with self._lock:
            self._samples.clear()
            self._counters.clear()
