"""默认配置。"""

from rssample.types import StreamConfig

# 彩色流：1280×720 RGB8（D435i + D405 通用）
DEFAULT_STREAM = StreamConfig(
    width=1280,
    height=720,
    fps=30,
    format_name="rgb8",
)

# strict：两台都必须支持目标 profile，否则启动失败
PROFILE_POLICY = "strict"

# 每台设备最多保留的内存采样条数（0 表示不限制）
MAX_SAMPLES_PER_DEVICE = 0

# 无显示器时仅采集不弹窗
HEADLESS = False
