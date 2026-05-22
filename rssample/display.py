"""多路 RealSense 画面显示。"""

from __future__ import annotations

import threading

import cv2
import numpy as np


class DisplayManager:
    """管理多个 OpenCV 窗口；线程安全地更新帧。"""

    def __init__(self, headless: bool = False) -> None:
        self._headless = headless
        self._lock = threading.Lock()
        self._windows: set[str] = set()

    @property
    def headless(self) -> bool:
        return self._headless

    def show(self, window_id: str, frame: np.ndarray) -> None:
        """在指定窗口显示 BGR 帧。"""
        if self._headless:
            return
        bgr = frame
        if frame.ndim == 3 and frame.shape[2] == 3:
            bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
        with self._lock:
            if window_id not in self._windows:
                cv2.namedWindow(window_id, cv2.WINDOW_AUTOSIZE)
                self._windows.add(window_id)
            cv2.imshow(window_id, bgr)

    def poll_key(self, delay_ms: int = 1) -> int:
        """主线程调用：处理 OpenCV 事件并返回按键码。"""
        if self._headless:
            return -1
        return cv2.waitKey(delay_ms) & 0xFF

    def close_all(self) -> None:
        """关闭所有窗口。"""
        if self._headless:
            return
        with self._lock:
            for name in list(self._windows):
                try:
                    cv2.destroyWindow(name)
                except cv2.error:
                    pass
            self._windows.clear()
        cv2.destroyAllWindows()
