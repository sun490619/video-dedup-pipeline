#!/usr/bin/env python3
"""
sq_audio_extractor.py - 使用 Demucs 分离人声 + 背景音乐

用法:
    python3 sq_audio_extractor.py --input video.mp4 --output ./audio_output

功能:
    1. 从视频提取音频
    2. 用 Demucs 分离人声和背景音乐
    3. 输出分离后的文件
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path


def check_demucs():
    """检查 Demucs 是否安装"""
    try:
        subprocess.run(
            [sys.executable, "-c", "import demucs"],
            capture_output=True, check=True
        )
        return True
    except subprocess.CalledProcessError:
        return False


def install_demucs():
    """安装 Demucs"""
    print("[*] 安装 Demucs（AI 音频分离）...")
    subprocess.run([
        sys.executable, "-m", "pip", "install", "demucs"
    ], check=True)


def extract_audio_from_video(video_path, output_audio):
    """从视频提取音频"""
    cmd = [
        "ffmpeg", "-y", "-i", str(video_path),
        "-vn", "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2",
        str(output_audio)
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    print(f"[✓] 音频提取完成: {output_audio}")


def separate_audio(audio_path, output_dir, model="htdemucs"):
    """
    使用 Demucs 分离音频
    分离为: vocals, bass, drums, other
    """
    cmd = [
        sys.executable, "-m", "demucs",
        "-n", model,           # 模型: htdemucs (高质量), htdemucs_ft (微调)
        "--two-stems", "vocals",  # 只分离人声和其他（更快）
        "-o", str(output_dir),
        str(audio_path),
    ]
    subprocess.run(cmd, check=True)
    print(f"[✓] 音频分离完成: {output_dir}")


def main():
    parser = argparse.ArgumentParser(description="AI 音频分离器")
    parser.add_argument("--input", "-i", required=True, help="输入视频文件")
    parser.add_argument("--output", "-o", default="./audio_output", help="输出目录")
    parser.add_argument("--model", default="htdemucs", help="Demucs 模型名")
    parser.add_argument("--install", action="store_true", help="安装依赖后退出")

    args = parser.parse_args()

    if args.install:
        install_demucs()
        return

    if not check_demucs():
        print("[!] Demucs 未安装，正在安装...")
        install_demucs()

    os.makedirs(args.output, exist_ok=True)

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"[!] 文件不存在: {args.input}")
        sys.exit(1)

    # 提取音频
    temp_audio = os.path.join(args.output, f"{input_path.stem}_audio.wav")
    extract_audio_from_video(args.input, temp_audio)

    # 分离人声和背景
    separate_audio(temp_audio, args.output, args.model)

    print(f"\n[✓] 完成！输出在: {args.output}")
    print("  - vocals.wav: 人声")
    print("  - no_vocals.wav: 背景音乐/伴奏")


if __name__ == "__main__":
    main()
