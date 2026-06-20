#!/usr/bin/env python3
"""
🎬 YouTube Shorts 全自动流水线
================================
一键完成：下载 → 去重处理 → ZIP打包

用法:
    # 从频道下载最新 Shorts
    python3 auto_pipeline.py --channel "@DDD_Official-m8y" --count 20

    # 从 URL 列表文件下载
    python3 auto_pipeline.py --urls shorts_urls.txt

    # 直接给网址（逗号分隔）
    python3 auto_pipeline.py --links "https://www.youtube.com/shorts/xxx,https://..."

    # 只处理已下载的视频（跳过下载）
    python3 auto_pipeline.py --skip-download

    # 自定义去重参数
    python3 auto_pipeline.py --channel "@xxx" --count 10 --crop 0.03 --speed 1.03 --no-flip

    # 添加背景音乐
    python3 auto_pipeline.py --channel "@xxx" --bgm bgm.mp3

输出:
    videos_YYYYMMDD_HHMMSS.zip  → 可以直接微信发给手机
"""

import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path


# ============================================================
# 工具函数
# ============================================================

def check_tool(name, install_hint=None):
    """检查命令行工具是否可用"""
    found = subprocess.run(["which", name], capture_output=True, text=True).returncode == 0
    if not found and install_hint:
        print(f"[!] 未找到 {name}")
        print(f"    安装: {install_hint}")
    return found


def ensure_deps():
    """确保所有依赖都已安装"""
    ok = True

    # yt-dlp
    try:
        subprocess.run(["yt-dlp", "--version"], capture_output=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("[*] 安装 yt-dlp...")
        subprocess.run([sys.executable, "-m", "pip", "install", "yt-dlp"], check=True)

    # ffmpeg
    if not check_tool("ffmpeg", "brew install ffmpeg"):
        ok = False

    # ffprobe
    if not check_tool("ffprobe", "随 ffmpeg 一起安装"):
        ok = False

    return ok


# ============================================================
# 第 1 步：解析输入 → 获取视频链接列表
# ============================================================

def get_channel_shorts_urls(channel_handle, count=20):
    """
    从 YouTube 频道获取最新的 Shorts 视频链接。
    使用 yt-dlp 直接获取。
    """
    print(f"\n[1/4] 获取频道 {channel_handle} 的最新 {count} 个 Shorts...")

    # 用 yt-dlp 获取频道 Shorts 页面的视频列表
    channel_url = f"https://www.youtube.com/{channel_handle}/shorts"

    cmd = [
        "yt-dlp",
        "--cookies-from-browser", "chrome",
        "--flat-playlist",
        "--print", "%(url)s",
        "--playlist-end", str(count),
        "--no-warnings",
        channel_url,
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        urls = [line.strip() for line in result.stdout.strip().split("\n") if line.strip().startswith("http")]

        if not urls:
            # 回退：尝试用搜索方式
            print("[*] 频道页获取失败，尝试搜索方式...")
            search_term = channel_handle.replace("@", "")
            cmd2 = [
                "yt-dlp",
                "--cookies-from-browser", "chrome",
                "--flat-playlist",
                "--print", "%(url)s",
                "--playlist-end", str(count),
                f"ytsearch{count}:{search_term} shorts",
            ]
            result2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=60)
            urls = [line.strip() for line in result2.stdout.strip().split("\n") if "youtube.com/shorts" in line]

        print(f"   获取到 {len(urls)} 个视频链接")
        for i, u in enumerate(urls, 1):
            print(f"   {i}. {u}")
        return urls
    except subprocess.TimeoutExpired:
        print("[!] 获取超时，请检查网络或 Chrome 是否打开")
        return []
    except Exception as e:
        print(f"[!] 获取失败: {e}")
        return []


def load_urls_from_file(filepath):
    """从文件加载 URL 列表"""
    urls = []
    with open(filepath, "r") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                urls.append(line)
    return urls


# ============================================================
# 第 2 步：下载视频
# ============================================================

def download_videos(urls, output_dir, delay_range=(30, 90)):
    """
    逐个下载 YouTube Shorts，每个间隔随机延迟避免限速。
    使用 Chrome cookies 自动登录。
    """
    print(f"\n[2/4] 下载 {len(urls)} 个视频...")
    os.makedirs(output_dir, exist_ok=True)

    success = 0
    failed = []
    start_time = time.time()

    for i, url in enumerate(urls, 1):
        print(f"\n  [{i}/{len(urls)}] {url}")

        # 如果前面有成功下载的，就随机延迟
        if success > 0 or i > 1:
            delay = random.randint(*delay_range)
            print(f"    等待 {delay}s 避免限速...")
            time.sleep(delay)

        # 构建下载命令
        # 使用 Chrome cookies + remote-components 来通过 bot 检测
        out_template = os.path.join(output_dir, f"{i:02d}_%(title).100s_%(id)s.%(ext)s")
        cmd = [
            "yt-dlp",
            "--cookies-from-browser", "chrome",
            "--remote-components", "ejs:github",
            "--no-playlist",
            "-f", "best[height<=1920]",
            "--merge-output-format", "mp4",
            "-o", out_template,
            "--no-overwrites",
            "--no-warnings",
            url,
        ]

        # 重试最多 3 次
        for attempt in range(1, 4):
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                if result.returncode == 0:
                    print(f"    [✓] 下载成功")
                    success += 1
                    break
                else:
                    stderr_tail = result.stderr.strip().split("\n")[-5:]
                    err_summary = "\n".join(stderr_tail)

                    if "already been downloaded" in result.stdout or "already been downloaded" in result.stderr:
                        print(f"    [✓] 已存在（跳过）")
                        success += 1
                        break
                    elif "429" in result.stderr or "bot" in result.stderr.lower() or "sign in" in result.stderr.lower():
                        print(f"    [!] 被限速（第{attempt}次），等待更长时间...")
                        if attempt < 3:
                            time.sleep(120)
                        else:
                            print(f"    [✗] 重试3次失败，跳过")
                            failed.append(url)
                    else:
                        print(f"    [!] 失败（第{attempt}次）: {err_summary[:200]}")
                        if attempt < 3:
                            time.sleep(60)
                        else:
                            print(f"    [✗] 重试3次失败，跳过")
                            failed.append(url)
            except subprocess.TimeoutExpired:
                print(f"    [!] 超时（第{attempt}次）")
                if attempt >= 3:
                    failed.append(url)

    elapsed = time.time() - start_time
    print(f"\n  下载完成: {success}/{len(urls)} 成功, {len(failed)} 失败, 耗时 {elapsed:.0f}s")

    return success, failed


# ============================================================
# 第 3 步：去重处理
# ============================================================

def get_video_info(filepath):
    """获取视频分辨率信息"""
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_streams", str(filepath),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        for stream in data.get("streams", []):
            if stream["codec_type"] == "video":
                w = int(stream.get("width", 1080))
                h = int(stream.get("height", 1920))
                return w, h
    except Exception:
        pass
    return 1080, 1920


def has_audio_stream(filepath):
    """检查视频是否有音频轨道"""
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_streams", str(filepath),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        data = json.loads(result.stdout)
        for stream in data.get("streams", []):
            if stream["codec_type"] == "audio":
                return True
    except Exception:
        pass
    return False


def process_videos(input_dir, output_dir, crop_pct=0.02, speed=1.05,
                   do_flip=True, do_shake=True, bgm_file=None,
                   keep_audio=True, audio_volume=0.3):
    """
    批量处理视频：裁剪边缘 → 变速 → 随机水平翻转 → 微震动 → 音频处理

    keep_audio=True: 保留原声但降低音量到 audio_volume（默认30%）
    keep_audio=False: 去掉原声（静音）
    bgm_file: 如果提供 BGM，则混合原声和 BGM
    """
    print(f"\n[3/4] 去重处理视频...")
    os.makedirs(output_dir, exist_ok=True)

    # 收集所有视频文件
    video_files = sorted(Path(input_dir).glob("*.mp4"))
    if not video_files:
        for ext in ["*.mov", "*.mkv", "*.webm"]:
            video_files.extend(sorted(Path(input_dir).glob(ext)))

    if not video_files:
        print("[!] 未找到视频文件")
        return 0

    total = len(video_files)
    audio_mode = "静音"
    if bgm_file and os.path.exists(bgm_file):
        audio_mode = f"原声{audio_volume*100:.0f}%+BGM"
    elif keep_audio:
        audio_mode = f"原声{audio_volume*100:.0f}%"
    print(f"  待处理: {total} 个视频")
    print(f"  参数: 裁剪{crop_pct*100:.0f}% 变速{speed}x 翻转={'是' if do_flip else '否'} 震动={'是' if do_shake else '否'} 音频={audio_mode}")

    success = 0
    start_time = time.time()

    for i, vf in enumerate(video_files, 1):
        out_path = Path(output_dir) / vf.name
        w, h = get_video_info(vf)
        has_audio = has_audio_stream(vf)

        # 裁剪
        cw = int(w * (1 - crop_pct))
        ch = int(h * (1 - crop_pct))
        cw -= cw % 2
        ch -= ch % 2
        x = (w - cw) // 2
        y = (h - ch) // 2

        # 翻转（仅水平）
        flip = ""
        if do_flip:
            flip = random.choice(["hflip", ""])

        # 构建视频滤镜链
        filters = [
            f"crop={cw}:{ch}:{x}:{y}",
            f"setpts={1.0/speed:.4f}*PTS",
        ]
        if flip:
            filters.append(flip)
        if do_shake:
            filters.append("crop=iw-2:ih-2:1:1")
        filters.append("pad=ceil(iw/2)*2:ceil(ih/2)*2")
        filter_str = ",".join(filters)

        # 构建音频处理
        cmd = [
            "ffmpeg", "-y", "-i", str(vf),
        ]

        # 如果有 BGM 文件
        if bgm_file and os.path.exists(bgm_file):
            cmd.extend(["-i", bgm_file])
            # 视频滤镜
            video_map = "-vf" if len(cmd) <= 6 else "-filter_complex"
            # 用 filter_complex 处理视频和音频
            filter_parts = [f"[0:v]{filter_str}[vout]"]
            audio_parts = []
            out_maps = ["-map", "[vout]"]

            if has_audio and keep_audio:
                # 原声降音量+变速
                audio_parts.append(f"[0:a]atempo={speed:.4f},volume={audio_volume}[a0]")
                # BGM
                audio_parts.append(f"[1:a]volume=0.4[a1]")
                # 混合
                audio_parts.append(f"[a0][a1]amix=inputs=2:duration=shortest:dropout_transition=2[aout]")
                out_maps.extend(["-map", "[aout]"])
            elif has_audio and not keep_audio:
                # 只要 BGM
                out_maps.extend(["-map", "1:a:0", "-af", "volume=0.5"])
            elif not has_audio:
                # 原视频没音频，只加 BGM
                out_maps.extend(["-map", "1:a:0", "-af", "volume=0.5"])

            if audio_parts:
                filter_parts.extend(audio_parts)
                full_filter = ";".join(filter_parts)
                cmd.extend(["-filter_complex", full_filter])
            else:
                cmd.extend(["-vf", filter_str])
            cmd.extend(out_maps)

        elif has_audio and keep_audio:
            # 保留原声但降音量+变速
            cmd.extend([
                "-vf", filter_str,
                "-af", f"atempo={speed:.4f},volume={audio_volume}",
                "-c:a", "aac", "-b:a", "128k",
            ])
        else:
            # 去掉音频
            cmd.extend([
                "-vf", filter_str,
                "-an",
            ])

        cmd.extend([
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(out_path),
        ])

        print(f"  [{i}/{total}] {vf.name[:60]}... flip={flip or 'none'}", end=" ")

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0:
            print("[✓]")
            success += 1
        else:
            err = result.stderr.strip().split("\n")[-3:] if result.stderr else ["unknown"]
            print(f"[✗] {'; '.join(err)[:150]}")

    elapsed = time.time() - start_time
    print(f"\n  处理完成: {success}/{total} 成功, 耗时 {elapsed:.0f}s")

    return success


# ============================================================
# 第 4 步：打包 ZIP
# ============================================================

def pack_to_zip(input_dir, output_file):
    """将处理后的视频打包为 ZIP"""
    print(f"\n[4/4] 打包为 ZIP...")
    os.makedirs(os.path.dirname(output_file) or ".", exist_ok=True)

    video_files = sorted(Path(input_dir).glob("*.mp4"))
    if not video_files:
        print("[!] 没有视频可打包")
        return None

    with zipfile.ZipFile(output_file, "w", zipfile.ZIP_DEFLATED) as zf:
        for vf in video_files:
            zf.write(vf, vf.name)
            print(f"  + {vf.name}")

    size_mb = os.path.getsize(output_file) / (1024 * 1024)
    print(f"\n  打包完成: {output_file} ({size_mb:.1f}MB)")
    return output_file


# ============================================================
# 主流程
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="🎬 YouTube Shorts 全自动流水线 - 下载→去重→打包",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 从频道下载最新 20 个 Shorts
  python3 auto_pipeline.py --channel "@DDD_Official-m8y" --count 20

  # 从 URL 列表下载
  python3 auto_pipeline.py --urls shorts_urls.txt

  # 直接给链接
  python3 auto_pipeline.py --links "https://www.youtube.com/shorts/xxx,https://..."

  # 只处理已下载的（跳过下载步骤）
  python3 auto_pipeline.py --skip-download

  # 自定义去重参数
  python3 auto_pipeline.py --channel "@xxx" --count 10 --crop 0.03 --speed 1.03 --no-flip

  # 添加背景音乐（保留原声30% + BGM）
  python3 auto_pipeline.py --channel "@xxx" --bgm bgm.mp3

  # 去掉原声（静音）
  python3 auto_pipeline.py --channel "@xxx" --no-audio

  # 调整原声音量（比如50%）
  python3 auto_pipeline.py --channel "@xxx" --audio-volume 0.5
        """
    )

    # 输入源（三选一 + 配置文件）
    input_group = parser.add_mutually_exclusive_group()
    input_group.add_argument("--channel", "-c", help="YouTube 频道 handle，如 @DDD_Official-m8y")
    input_group.add_argument("--urls", "-u", help="包含视频链接的文本文件，每行一个")
    input_group.add_argument("--links", "-l", help="直接提供视频链接，逗号分隔")
    input_group.add_argument("--config", help="JSON 配置文件路径")

    # 下载参数
    parser.add_argument("--count", "-n", type=int, default=20, help="下载数量（默认 20）")
    parser.add_argument("--min-delay", type=int, default=30, help="下载最小间隔秒数（默认 30）")
    parser.add_argument("--max-delay", type=int, default=90, help="下载最大间隔秒数（默认 90）")
    parser.add_argument("--skip-download", action="store_true", help="跳过下载，只处理已有视频")

    # 去重参数
    parser.add_argument("--crop", type=float, default=0.02, help="裁剪边缘比例（默认 0.02）")
    parser.add_argument("--speed", type=float, default=1.05, help="变速倍率（默认 1.05）")
    parser.add_argument("--no-flip", action="store_true", help="不做水平翻转")
    parser.add_argument("--no-shake", action="store_true", help="不添加微震动")

    # 音频
    parser.add_argument("--bgm", help="背景音乐文件（mp3）")
    parser.add_argument("--no-audio", action="store_true", help="去掉原声（静音），默认保留原声30%%音量")
    parser.add_argument("--audio-volume", type=float, default=0.3, help="原声音量 0.0-1.0（默认 0.3=30%%）")

    # 目录
    parser.add_argument("--raw-dir", default="./raw_videos", help="原始视频目录（默认 ./raw_videos）")
    parser.add_argument("--processed-dir", default="./processed_videos", help="处理后视频目录（默认 ./processed_videos）")
    parser.add_argument("--output", "-o", help="输出 ZIP 文件名（默认自动生成时间戳）")

    args = parser.parse_args()

    # ========================================
    # 加载配置文件（如果提供）
    # ========================================
    if args.config:
        with open(args.config, "r") as f:
            cfg = json.load(f)
        # 用配置文件的值填充未在命令行指定的参数
        if not args.channel and not args.urls and not args.links and not args.skip_download:
            if "channel" in cfg:
                args.channel = cfg["channel"]
            elif "urls_file" in cfg:
                args.urls = cfg["urls_file"]
        if args.count == 20 and "count" in cfg:
            args.count = cfg["count"]
        if "crop" in cfg:
            args.crop = cfg["crop"]
        if "speed" in cfg:
            args.speed = cfg["speed"]
        if "raw_dir" in cfg:
            args.raw_dir = cfg["raw_dir"]
        if "processed_dir" in cfg:
            args.processed_dir = cfg["processed_dir"]
        if "min_delay" in cfg:
            args.min_delay = cfg["min_delay"]
        if "max_delay" in cfg:
            args.max_delay = cfg["max_delay"]
        if "keep_audio" in cfg and not args.no_audio:
            # 如果配置文件说 keep_audio=false，等于命令行 --no-audio
            if not cfg["keep_audio"]:
                args.no_audio = True
        if "audio_volume" in cfg:
            args.audio_volume = cfg["audio_volume"]

    # ========================================
    # 环境检查
    # ========================================
    print("=" * 60)
    print("  🎬 YouTube Shorts 全自动流水线")
    print("  下载 → 去重处理 → ZIP 打包")
    print("=" * 60)

    if not ensure_deps():
        print("[!] 缺少必要依赖，请安装后重试")
        sys.exit(1)
    print("[✓] 环境检查通过")

    # ========================================
    # 解析输入源
    # ========================================
    video_urls = []

    if args.skip_download:
        print("[*] 跳过下载步骤")
    elif args.links:
        video_urls = [u.strip() for u in args.links.split(",") if u.strip()]
        print(f"[*] 从命令行获取 {len(video_urls)} 个链接")
    elif args.urls:
        video_urls = load_urls_from_file(args.urls)
        print(f"[*] 从 {args.urls} 加载 {len(video_urls)} 个链接")
    elif args.channel:
        video_urls = get_channel_shorts_urls(args.channel, args.count)
    else:
        print("[!] 请提供输入源: --channel / --urls / --links / --config / --skip-download")
        sys.exit(1)

    # ========================================
    # 下载
    # ========================================
    if not args.skip_download and video_urls:
        success, failed = download_videos(
            video_urls, args.raw_dir,
            delay_range=(args.min_delay, args.max_delay)
        )
        if success == 0:
            print("[!] 没有成功下载任何视频，终止")
            sys.exit(1)

    # ========================================
    # 去重处理
    # ========================================
    processed = process_videos(
        args.raw_dir, args.processed_dir,
        crop_pct=args.crop,
        speed=args.speed,
        do_flip=not args.no_flip,
        do_shake=not args.no_shake,
        bgm_file=args.bgm,
        keep_audio=not args.no_audio,
        audio_volume=args.audio_volume,
    )

    if processed == 0:
        print("[!] 没有成功处理任何视频，终止")
        sys.exit(1)

    # ========================================
    # 打包 ZIP
    # ========================================
    if args.output:
        zip_file = args.output
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_file = f"videos_{timestamp}.zip"

    # 确保 zip_file 是绝对路径
    zip_file = os.path.abspath(zip_file)

    result = pack_to_zip(args.processed_dir, zip_file)

    # ========================================
    # 完成
    # ========================================
    if result:
        print("\n" + "=" * 60)
        print("  ✅ 全部完成！")
        print("=" * 60)
        print(f"  📦 {result}")
        print(f"  📊 共 {processed} 个视频")
        print()
        print("  📱 发到手机：微信文件传输助手 → 拖入 ZIP → 发送")
        print("  📱 iPhone 收到后：存储到「文件」→ 点击解压")
        print("=" * 60)


if __name__ == "__main__":
    main()
