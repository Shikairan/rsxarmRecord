"""单台 RealSense 抓取线程：显示 + 同频采样。"""

from __future__ import annotations

import logging
import threading
from typing import Callable, Optional

import numpy as np
import pyrealsense2 as rs

from rssample.display import DisplayManager
from rssample.sampler import SampleStore
from rssample.types import ActiveDevice

logger = logging.getLogger(__name__)


class CameraWorker:
    """
    每台相机独立线程运行。
    循环内：wait_for_frames → 显示 → 写入采样（同频）。
    """

    def __init__(
        self,
        device: ActiveDevice,
        sample_store: SampleStore,
        display: DisplayManager,
        *,
        on_frame: Optional[Callable[[str, np.ndarray], None]] = None,
    ) -> None:
        self._device = device
        self._store = sample_store
        self._display = display
        self._on_frame = on_frame
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._error: Optional[BaseException] = None

    @property
    def serial(self) -> str:
        return self._device.serial

    @property
    def model_name(self) -> str:
        return self._device.name

    @property
    def error(self) -> Optional[BaseException]:
        return self._error

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._error = None
        self._thread = threading.Thread(
            target=self._run,
            name=f"CameraWorker-{self.serial}",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None

    def _run(self) -> None:
        window_id = f"RS-{self.serial} ({self._device.name})"
        pipeline = self._device.pipeline
        try:
            while not self._stop.is_set():
                try:
                    frames = pipeline.wait_for_frames(timeout_ms=5000)
                except RuntimeError as exc:
                    if self._stop.is_set():
                        break
                    logger.warning("[%s] wait_for_frames: %s", self.serial, exc)
                    continue
                color = frames.get_color_frame()
                if not color:
                    continue
                image = np.asanyarray(color.get_data())
                if image.ndim != 3:
                    continue
                ts_ms = color.get_timestamp()
                self._display.show(window_id, image)
                self._store.append(
                    self.serial,
                    self._device.name,
                    image,
                    ts_ms,
                )
                if self._on_frame:
                    self._on_frame(self.serial, image)
        except BaseException as exc:
            self._error = exc
            logger.exception("[%s] worker 异常: %s", self.serial, exc)
        finally:
            if not self._display.headless:
                try:
                    import cv2

                    cv2.destroyWindow(window_id)
                except Exception:
                    pass
