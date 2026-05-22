"""rssample 对外稳定 API。"""

from __future__ import annotations

import logging
import time
from typing import Callable, Dict, List, Optional

import numpy as np

from rssample import config as default_config
from rssample.camera_worker import CameraWorker
from rssample.device_manager import DeviceManager, list_devices
from rssample.display import DisplayManager
from rssample.exceptions import SessionError
from rssample.sampler import SampleStore
from rssample.types import DeviceInfo, FrameRecord, SamplesDict, StreamConfig

logger = logging.getLogger(__name__)


def list_realsense_devices() -> List[DeviceInfo]:
    """枚举当前连接的 RealSense 设备。"""
    return list_devices()


class MultiCameraSession:
    """
    多路 RealSense 会话：按 serial 启动、多线程抓取、采样字典、可选显示。

    用法:
        with MultiCameraSession(["sn1", "sn2"]) as session:
            session.run_until_key("q", duration_sec=60)
            samples = session.get_samples()
    """

    def __init__(
        self,
        serial_ids: List[str],
        *,
        stream_config: Optional[StreamConfig] = None,
        profile_policy: str = default_config.PROFILE_POLICY,
        max_samples_per_device: int = default_config.MAX_SAMPLES_PER_DEVICE,
        headless: bool = default_config.HEADLESS,
        on_frame: Optional[Callable[[str, np.ndarray], None]] = None,
    ) -> None:
        self._serial_ids = serial_ids
        self._stream_config = stream_config or default_config.DEFAULT_STREAM
        self._policy = profile_policy
        self._headless = headless
        self._on_frame = on_frame
        self._device_manager = DeviceManager(
            serial_ids, self._stream_config, policy=self._policy
        )
        self._sample_store = SampleStore(max_per_device=max_samples_per_device)
        self._display = DisplayManager(headless=headless)
        self._workers: Dict[str, CameraWorker] = {}
        self._started = False
        self._latest_frames: Dict[str, np.ndarray] = {}
        self._frame_lock = __import__("threading").Lock()

    @property
    def serial_ids(self) -> List[str]:
        return list(self._serial_ids)

    @property
    def stream_config(self) -> StreamConfig:
        return self._stream_config

    def start(self) -> None:
        """启动 pipeline 与各相机 worker 线程。"""
        if self._started:
            raise SessionError("会话已启动")
        devices = self._device_manager.start_all()
        for serial, active in devices.items():
            worker = CameraWorker(
                active,
                self._sample_store,
                self._display,
                on_frame=self._on_frame_callback,
            )
            self._workers[serial] = worker
            worker.start()
        self._started = True
        for serial, active in devices.items():
            logger.info(
                "已启动 %s (%s): %dx%d @%dfps",
                serial,
                active.name,
                active.actual_width,
                active.actual_height,
                active.actual_fps,
            )

    def _on_frame_callback(self, serial: str, image: np.ndarray) -> None:
        with self._frame_lock:
            self._latest_frames[serial] = image.copy()
        if self._on_frame:
            self._on_frame(serial, image)

    def stop(self) -> None:
        """停止 worker 与 pipeline。"""
        if not self._started:
            return
        for worker in self._workers.values():
            worker.stop()
        self._workers.clear()
        self._device_manager.stop_all()
        self._display.close_all()
        self._started = False

    def get_samples(self, *, copy_images: bool = False) -> SamplesDict:
        """返回 {serial: [FrameRecord, ...]} 采样字典。"""
        return self._sample_store.get_samples(copy_images=copy_images)

    def get_samples_as_dicts(self, *, include_image: bool = True) -> Dict[str, list]:
        """返回每条样本为普通 dict 的结构。"""
        raw = self.get_samples(copy_images=False)
        return {
            serial: [r.to_dict(include_image=include_image) for r in records]
            for serial, records in raw.items()
        }

    def get_sample_count(self, serial: Optional[str] = None) -> int:
        return self._sample_store.get_sample_count(serial)

    def get_latest_frame(self, serial: str) -> Optional[np.ndarray]:
        with self._frame_lock:
            frame = self._latest_frames.get(serial)
            return frame.copy() if frame is not None else None

    def get_active_profiles(self) -> Dict[str, dict]:
        """返回各设备实际运行的流参数。"""
        result = {}
        for serial, dev in self._device_manager.get_active().items():
            result[serial] = {
                "name": dev.name,
                "width": dev.actual_width,
                "height": dev.actual_height,
                "fps": dev.actual_fps,
            }
        return result

    def poll_key(self, delay_ms: int = 1) -> int:
        return self._display.poll_key(delay_ms)

    def run_until_key(
        self,
        key: str = "q",
        *,
        duration_sec: Optional[float] = None,
    ) -> None:
        """阻塞直到按下指定键或达到时长。"""
        if not self._started:
            raise SessionError("请先调用 start()")
        key_code = ord(key) if len(key) == 1 else ord("q")
        deadline = None if duration_sec is None else time.time() + duration_sec
        while True:
            if duration_sec is not None and time.time() >= deadline:
                break
            k = self.poll_key(1)
            if k == key_code:
                break
            for worker in self._workers.values():
                if worker.error is not None:
                    raise worker.error

    def __enter__(self) -> "MultiCameraSession":
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.stop()


def run_demo(
    serial_ids: Optional[List[str]] = None,
    *,
    fps: Optional[int] = None,
    duration_sec: Optional[float] = None,
    headless: bool = False,
) -> SamplesDict:
    """
    运行演示：列出设备、启动多机预览与采样、按键 q 或超时退出。

    serial_ids 为空时：若恰好连接 2 台则全部使用，否则列出设备并退出。
    """
    devices = list_realsense_devices()
    if not devices:
        logger.error("未检测到 RealSense 设备")
        return {}

    if not serial_ids:
        if len(devices) == 2:
            serial_ids = [d.serial for d in devices]
        else:
            logger.info("已连接设备:")
            for d in devices:
                logger.info("  serial=%s name=%s firmware=%s", d.serial, d.name, d.firmware)
            logger.info("请使用 --serials 指定要启动的设备（建议两台）")
            return {}

    stream = StreamConfig()
    if fps is not None:
        stream = StreamConfig(
            width=stream.width,
            height=stream.height,
            fps=fps,
            format_name=stream.format_name,
        )

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    with MultiCameraSession(
        serial_ids,
        stream_config=stream,
        headless=headless,
    ) as session:
        logger.info("预览中，按 q 退出…")
        session.run_until_key("q", duration_sec=duration_sec)
        for serial, prof in session.get_active_profiles().items():
            logger.info("实际 profile [%s]: %s", serial, prof)
        for serial in serial_ids:
            logger.info("采样条数 [%s]: %d", serial, session.get_sample_count(serial))
        return session.get_samples()
