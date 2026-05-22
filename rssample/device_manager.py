"""RealSense 设备枚举与按 serial 启动 pipeline。"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import pyrealsense2 as rs

from rssample.exceptions import DeviceNotFoundError, ProfileNotSupportedError
from rssample.types import ActiveDevice, DeviceInfo, StreamConfig


def _format_from_name(name: str) -> int:
    mapping = {
        "rgb8": rs.format.rgb8,
        "bgr8": rs.format.bgr8,
        "rgba8": rs.format.rgba8,
        "yuyv": rs.format.yuyv,
    }
    key = name.lower()
    if key not in mapping:
        raise ProfileNotSupportedError(f"不支持的格式: {name}")
    return mapping[key]


def list_devices(ctx: Optional[rs.context] = None) -> List[DeviceInfo]:
    """枚举当前连接的所有 RealSense 设备。"""
    own_ctx = ctx is None
    if own_ctx:
        ctx = rs.context()
    devices: List[DeviceInfo] = []
    for dev in ctx.query_devices():
        try:
            serial = dev.get_info(rs.camera_info.serial_number)
            name = dev.get_info(rs.camera_info.name)
            firmware = dev.get_info(rs.camera_info.firmware_version)
            try:
                product_line = dev.get_info(rs.camera_info.product_line)
            except RuntimeError:
                product_line = ""
            devices.append(
                DeviceInfo(
                    serial=serial,
                    name=name,
                    firmware=firmware,
                    product_line=product_line,
                )
            )
        except RuntimeError:
            continue
    return devices



def _get_color_sensor(device) -> rs.sensor:
    """获取可提供彩色流的 sensor（兼容 D435i / D405）。"""
    try:
        return device.first_color_sensor()
    except RuntimeError:
        pass
    for sensor in device.sensors:
        for prof in sensor.get_stream_profiles():
            if prof.is_video_stream_profile():
                vp = prof.as_video_stream_profile()
                if vp.stream_type() == rs.stream.color:
                    return sensor
    serial = device.get_info(rs.camera_info.serial_number)
    raise ProfileNotSupportedError(f"设备 {serial} 无彩色 sensor")

def _find_profile(
    profiles,
    width: int,
    height: int,
    fps: int,
    fmt: int,
) -> Optional[rs.stream_profile]:
    for p in profiles:
        if not p.is_video_stream_profile():
            continue
        vp = p.as_video_stream_profile()
        if (
            vp.stream_type() == rs.stream.color
            and vp.format() == fmt
            and vp.width() == width
            and vp.height() == height
            and vp.fps() == fps
        ):
            return p
    return None


def resolve_color_profile(
    serial: str,
    stream_config: StreamConfig,
    ctx: Optional[rs.context] = None,
) -> Tuple[rs.pipeline, rs.config, int, int, int]:
    """
    为指定 serial 创建 pipeline/config。
    返回 (pipeline, config, width, height, fps)。
    """
    own_ctx = ctx is None
    if own_ctx:
        ctx = rs.context()
    available = {d.serial: d for d in list_devices(ctx)}
    if serial not in available:
        raise DeviceNotFoundError(f"未找到序列号为 {serial} 的设备")

    fmt = _format_from_name(stream_config.format_name)
    pipeline = rs.pipeline(ctx)
    config = rs.config()
    config.enable_device(serial)
    config.enable_stream(
        rs.stream.color,
        stream_config.width,
        stream_config.height,
        fmt,
        stream_config.fps,
    )

    # 校验 profile 是否存在（不启动流）
    device = None
    for dev in ctx.query_devices():
        if dev.get_info(rs.camera_info.serial_number) == serial:
            device = dev
            break
    if device is None:
        raise DeviceNotFoundError(f"未找到序列号为 {serial} 的设备")

    sensor = _get_color_sensor(device)
    profiles = sensor.get_stream_profiles()
    matched = _find_profile(
        profiles,
        stream_config.width,
        stream_config.height,
        stream_config.fps,
        fmt,
    )
    if matched is None:
        supported = []
        for p in profiles:
            if not p.is_video_stream_profile():
                continue
            vp = p.as_video_stream_profile()
            if vp.stream_type() == rs.stream.color:
                supported.append(
                    f"{vp.width()}x{vp.height()} @{vp.fps()} {vp.format()}"
                )
        raise ProfileNotSupportedError(
            f"设备 {serial} ({available[serial].name}) 不支持 "
            f"{stream_config.width}x{stream_config.height} "
            f"@{stream_config.fps} {stream_config.format_name}。"
            f" 可用彩色 profile: {supported[:12]}"
        )
    return pipeline, config, stream_config.width, stream_config.height, stream_config.fps


class DeviceManager:
    """管理多台 RealSense 的 pipeline 启停。"""

    def __init__(
        self,
        serial_ids: List[str],
        stream_config: Optional[StreamConfig] = None,
        policy: str = "strict",
    ) -> None:
        if not serial_ids:
            raise ValueError("serial_ids 不能为空")
        if len(serial_ids) != len(set(serial_ids)):
            raise ValueError("serial_ids 存在重复")
        self._serial_ids = list(serial_ids)
        self._stream_config = stream_config or StreamConfig()
        self._policy = policy
        self._ctx = rs.context()
        self._active: Dict[str, ActiveDevice] = {}

    @property
    def serial_ids(self) -> List[str]:
        return list(self._serial_ids)

    def validate_devices(self) -> List[DeviceInfo]:
        """校验所有 serial 存在且 profile 可用。"""
        available = {d.serial: d for d in list_devices(self._ctx)}
        infos: List[DeviceInfo] = []
        for serial in self._serial_ids:
            if serial not in available:
                raise DeviceNotFoundError(
                    f"未找到序列号 {serial}。已连接: {list(available.keys())}"
                )
            resolve_color_profile(serial, self._stream_config, self._ctx)
            infos.append(available[serial])
        return infos

    def start_all(self) -> Dict[str, ActiveDevice]:
        """启动所有设备的 pipeline。"""
        if self._active:
            return dict(self._active)
        infos = self.validate_devices()
        info_by_serial = {i.serial: i for i in infos}
        for serial in self._serial_ids:
            pipeline, config, w, h, fps = resolve_color_profile(
                serial, self._stream_config, self._ctx
            )
            profile = pipeline.start(config)
            vp = profile.get_stream(rs.stream.color).as_video_stream_profile()
            self._active[serial] = ActiveDevice(
                serial=serial,
                name=info_by_serial[serial].name,
                pipeline=pipeline,
                profile=profile,
                actual_width=vp.width(),
                actual_height=vp.height(),
                actual_fps=vp.fps(),
            )
        return dict(self._active)

    def stop_all(self) -> None:
        """停止所有 pipeline。"""
        for dev in self._active.values():
            try:
                dev.pipeline.stop()
            except RuntimeError:
                pass
        self._active.clear()

    def get_active(self) -> Dict[str, ActiveDevice]:
        return dict(self._active)
