#!/usr/bin/env python3
"""rssample 命令行演示入口。"""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="多路 RealSense 预览与同频采样演示（1280×720 RGB）",
    )
    parser.add_argument(
        "--serials",
        type=str,
        default="",
        help="逗号分隔的设备序列号；留空且连接恰好 2 台时自动使用",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=30,
        help="彩色流帧率（默认 30，不稳时可试 15）",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=None,
        help="运行秒数，到达后自动退出",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="无 GUI 环境：不弹窗，仅采集采样",
    )
    parser.add_argument(
        "--max-samples",
        type=int,
        default=0,
        help="每台设备最多保留的内存采样条数，0 为不限制",
    )
    args = parser.parse_args(argv)

    serials = [s.strip() for s in args.serials.split(",") if s.strip()]

    from rssample.api import MultiCameraSession, list_realsense_devices
    from rssample.types import StreamConfig

    devices = list_realsense_devices()
    if not devices:
        print("未检测到 RealSense 设备", file=sys.stderr)
        return 1

    if not serials:
        if len(devices) == 2:
            serials = [d.serial for d in devices]
            print("自动使用两台设备:", ", ".join(serials))
        else:
            print("已连接设备:")
            for d in devices:
                print(f"  {d.serial}  {d.name}  fw={d.firmware}")
            print("请指定 --serials SN1,SN2", file=sys.stderr)
            return 1

    stream = StreamConfig(fps=args.fps)
    try:
        with MultiCameraSession(
            serials,
            stream_config=stream,
            headless=args.headless,
            max_samples_per_device=args.max_samples,
        ) as session:
            print("预览中，按 q 退出…")
            session.run_until_key("q", duration_sec=args.duration)
            print("\n实际 profile:")
            for serial, prof in session.get_active_profiles().items():
                print(f"  [{serial}] {prof}")
            print("\n采样统计:")
            for serial in serials:
                n = session.get_sample_count(serial)
                samples = session.get_samples().get(serial, [])
                if samples:
                    t0 = samples[0].wall_time
                    t1 = samples[-1].wall_time
                    print(f"  [{serial}] {n} 帧, wall_time {t0:.3f} .. {t1:.3f}")
                else:
                    print(f"  [{serial}] 0 帧")
    except Exception as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
