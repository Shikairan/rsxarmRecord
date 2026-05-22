"""rssample 自定义异常。"""


class RSSampleError(Exception):
    """rssample 基础异常。"""


class DeviceNotFoundError(RSSampleError):
    """请求的设备序列号不存在。"""


class ProfileNotSupportedError(RSSampleError):
    """设备不支持请求的流配置。"""


class SessionError(RSSampleError):
    """会话状态错误（如重复启动、未启动即停止）。"""
