#!/usr/bin/env python3
"""
视频批量下载器 - 基于 yt-dlp
支持：YouTube、TikTok、B站、抖音、Instagram 等多平台无水印下载

用法:
    python3 video_downloader.py --config config.json
    python3 video_downloader.py --urls urls.txt --output ./videos --max 50
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime


def check_yt_dlp():
    """检查 yt-dlp 是否已安装"""
    try:
        subprocess.run(["yt-dlp", "--version"], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def install_yt_dlp():
    """安装 yt-dlp"""
    print("[*] 正在安装 yt-dlp...")
    # 优先用 pip 安装
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"], check=True)
        return True
    except subprocess.CalledProcessError:
        pass
    # 备选：用 brew / curl
    print("[*] pip 安装失败，尝试直接下载二进制...")
    try:
        subprocess.run([
            "curl", "-L", "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp",
            "-o", "/usr/local/bin/yt-dlp"
        ], check=True)
        subprocess.run(["chmod", "+x", "/usr/local/bin/yt-dlp"], check=True)
        return True
    except subprocess.CalledProcessError:
        print("[!] yt-dlp 安装失败，请手动安装：pip install yt-dlp")
        return False


def load_urls_from_file(filepath):
    """从文件加载 URL 列表"""
    urls = []
    with open(filepath, "r") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                urls.append(line)
    return urls


def load_config(config_path):
    """加载 JSON 配置文件"""
    with open(config_path, "r") as f:
        return json.load(f)


def generate_search_urls(keywords, platform, max_results):
    """根据关键词生成搜索 URL"""
    urls = []
    for kw in keywords:
        if platform == "youtube":
            # yt-dlp 支持直接搜索
            urls.append(f"ytsearch{max_results}:{kw}")
        elif platform == "bilibili":
            urls.append(f"bilisearch{max_results}:{kw}")
        elif platform == "tiktok":
            urls.append(kw)  # TikTok 需要用户 ID 或 hashtag
        else:
            urls.append(kw)
    return urls


def download_videos(
    urls,
    output_dir="./videos",
    max_downloads=50,
    platform="youtube",
    min_duration=15,
    max_duration=180,
    min_views=None,
    subtitle_lang=None,
    cookies_file=None,
):
    """
    批量下载视频

    Args:
        urls: 视频 URL 列表
        output_dir: 输出目录
        max_downloads: 最大下载数量
        platform: 平台 (youtube/bilibili/tiktok/instagram)
        min_duration: 最短时长(秒)
        max_duration: 最长时长(秒)
        min_views: 最低播放量过滤
        subtitle_lang: 下载字幕的语言代码
        cookies_file: cookies 文件路径（用于需要登录的平台）
    """
    os.makedirs(output_dir, exist_ok=True)

    # yt-dlp 通用参数
    base_args = [
        "yt-dlp",
        # 输出模板：标题+ID，避免重名
        "--output", os.path.join(output_dir, "%(title).100s_%(id)s.%(ext)s"),
        # 下载最佳视频+音频
        "--format", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "--merge-output-format", "mp4",
        # 限制下载数量
        "--max-downloads", str(max_downloads),
        # 不下载播放列表全部
        "--no-playlist",
        # 嵌入元数据
        "--embed-metadata",
        # 不覆盖已有文件
        "--no-overwrites",
        # 重试
        "--retries", "3",
        # 限制并发
        "--concurrent-fragments", "3",
        # 进度条
        "--progress",
        # 不在文件名中写入太长的标题
        "--restrict-filenames",
    ]

    # 时长过滤
    if min_duration:
        base_args.extend(["--match-filter", f"duration >= {min_duration}"])
    if max_duration:
        filter_arg = f"duration >= {min_duration} & duration <= {max_duration}" if min_duration else f"duration <= {max_duration}"
        # 找到已有的 --match-filter 并替换
        for i, arg in enumerate(base_args):
            if arg == "--match-filter":
                base_args[i + 1] = filter_arg
                break
        else:
            base_args.extend(["--match-filter", filter_arg])

    # 最低播放量过滤（仅 YouTube 有效）
    if min_views and platform == "youtube":
        # 用 --match-filter 按播放量过滤
        base_args.extend(["--match-filter", f"view_count >= {min_views}"])

    # 字幕下载
    if subtitle_lang:
        base_args.extend([
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs", subtitle_lang,
            "--convert-subs", "srt",
        ])

    # Cookies（用于需要登录的平台，如 B站、TikTok）
    if cookies_file and os.path.exists(cookies_file):
        base_args.extend(["--cookies", cookies_file])

    # 平台特定参数
    platform_args = []
    if platform == "bilibili":
        platform_args = [
            "--extractor-args", "bilibili:format=HD",
        ]
    elif platform == "tiktok":
        # TikTok 下载
        base_args.append("--no-playlist")
    elif platform == "instagram":
        platform_args = ["--no-playlist"]

    # 逐个 URL 下载
    total = len(urls)
    success = 0
    failed = []

    for idx, url in enumerate(urls, 1):
        print(f"\n{'='*60}")
        print(f"[{idx}/{total}] 下载: {url}")
        print(f"{'='*60}")

        cmd = base_args + platform_args + [url]
        try:
            result = subprocess.run(cmd, capture_output=False)
            if result.returncode == 0:
                success += 1
                print(f"[✓] 下载成功")
            else:
                failed.append(url)
                print(f"[✗] 下载失败，返回码: {result.returncode}")
        except KeyboardInterrupt:
            print("\n[!] 用户中断")
            break
        except Exception as e:
            failed.append(url)
            print(f"[✗] 异常: {e}")

        # 适当延迟，避免被限流
        if idx < total:
            time.sleep(2)

    # 汇总
    print(f"\n{'='*60}")
    print(f"下载完成: 成功 {success}/{total}, 失败 {len(failed)}")
    if failed:
        print("失败列表:")
        for u in failed:
            print(f"  - {u}")
    print(f"视频保存在: {os.path.abspath(output_dir)}")

    return success, failed


def main():
    parser = argparse.ArgumentParser(
        description="视频批量下载器 - 基于 yt-dlp",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 从 URL 列表下载
  python3 video_downloader.py --urls urls.txt --output ./videos

  # 用关键词搜索 YouTube 下载
  python3 video_downloader.py --search "搞笑视频,宠物,美食" --platform youtube --max 20

  # 用配置文件
  python3 video_downloader.py --config config.json

  # 下载 B站视频
  python3 video_downloader.py --urls bilibili_urls.txt --platform bilibili --cookies cookies.txt
        """
    )

    parser.add_argument("--config", "-c", help="JSON 配置文件路径")
    parser.add_argument("--urls", "-u", help="包含视频 URL 的文本文件，每行一个")
    parser.add_argument("--search", "-s", help="搜索关键词，逗号分隔")
    parser.add_argument("--output", "-o", default="./videos", help="输出目录 (默认: ./videos)")
    parser.add_argument("--max", "-m", type=int, default=50, help="最大下载数量 (默认: 50)")
    parser.add_argument("--platform", "-p", default="youtube",
                        choices=["youtube", "bilibili", "tiktok", "instagram"],
                        help="目标平台 (默认: youtube)")
    parser.add_argument("--min-duration", type=int, default=15, help="最短时长/秒 (默认: 15)")
    parser.add_argument("--max-duration", type=int, default=180, help="最长时长/秒 (默认: 180)")
    parser.add_argument("--min-views", type=int, help="最低播放量 (仅 YouTube)")
    parser.add_argument("--subtitle-lang", help="下载字幕，如 en,zh-Hans")
    parser.add_argument("--cookies", help="Cookies 文件路径")
    parser.add_argument("--install", action="store_true", help="仅安装 yt-dlp 并退出")

    args = parser.parse_args()

    # 仅安装模式
    if args.install:
        if check_yt_dlp():
            print("[✓] yt-dlp 已安装")
        else:
            install_yt_dlp()
        return

    # 检查 yt-dlp
    if not check_yt_dlp():
        print("[!] yt-dlp 未安装，正在自动安装...")
        if not install_yt_dlp():
            print("[!] 请手动安装: pip install yt-dlp")
            sys.exit(1)

    urls = []
    platform = args.platform
    max_downloads = args.max

    # 从配置文件加载
    if args.config:
        config = load_config(args.config)
        if "urls_file" in config:
            urls = load_urls_from_file(config["urls_file"])
        if "keywords" in config:
            kw_urls = generate_search_urls(
                config["keywords"],
                config.get("platform", "youtube"),
                config.get("max_per_keyword", 10)
            )
            urls.extend(kw_urls)
        output_dir = config.get("output", "./videos")
        max_downloads = config.get("max_downloads", 50)
        platform = config.get("platform", "youtube")
        min_duration = config.get("min_duration", 15)
        max_duration = config.get("max_duration", 180)
        min_views = config.get("min_views")
        subtitle_lang = config.get("subtitle_lang")
        cookies_file = config.get("cookies_file")
    else:
        # 命令行参数
        if args.urls:
            urls = load_urls_from_file(args.urls)
        if args.search:
            keywords = [k.strip() for k in args.search.split(",")]
            kw_urls = generate_search_urls(keywords, args.platform, max_downloads)
            urls.extend(kw_urls)
        output_dir = args.output
        min_duration = args.min_duration
        max_duration = args.max_duration
        min_views = args.min_views
        subtitle_lang = args.subtitle_lang
        cookies_file = args.cookies

    if not urls:
        print("[!] 请提供 URL 列表或搜索关键词")
        print("    用法: python3 video_downloader.py --help")
        sys.exit(1)

    print(f"[*] 共 {len(urls)} 个目标")
    print(f"[*] 输出目录: {output_dir}")
    print(f"[*] 平台: {platform}")
    print()

    download_videos(
        urls=urls,
        output_dir=output_dir,
        max_downloads=max_downloads,
        platform=platform,
        min_duration=min_duration,
        max_duration=max_duration,
        min_views=min_views,
        subtitle_lang=subtitle_lang,
        cookies_file=cookies_file,
    )


if __name__ == "__main__":
    main()
