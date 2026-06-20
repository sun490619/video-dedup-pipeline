#!/bin/bash
# ============================================================
# RackNerd 服务器一键部署脚本
# 在服务器上运行此脚本完成所有环境配置
# 
# 用法:
#   chmod +x server_setup.sh && ./server_setup.sh
# ============================================================
set -e

echo "=========================================="
echo " 视频处理服务器 - 环境部署脚本"
echo "=========================================="

# 更新系统
echo "[*] 更新系统包..."
if command -v apt &>/dev/null; then
    sudo apt update && sudo apt upgrade -y
elif command -v yum &>/dev/null; then
    sudo yum update -y
fi

# 安装基础依赖
echo "[*] 安装基础依赖..."
if command -v apt &>/dev/null; then
    sudo apt install -y python3 python3-pip ffmpeg curl wget git
elif command -v yum &>/dev/null; then
    sudo yum install -y python3 python3-pip ffmpeg curl wget git
fi

# 安装 yt-dlp
echo "[*] 安装 yt-dlp..."
python3 -m pip install --upgrade yt-dlp

# 验证安装
echo ""
echo "[✓] 验证安装..."
python3 --version
ffmpeg -version | head -1
yt-dlp --version

echo ""
echo "=========================================="
echo " 部署完成！"
echo "=========================================="
echo ""
echo "接下来:"
echo "  1. 将项目文件上传到服务器:"
echo "     scp video_downloader.py video_processor.py run_all.sh config.json user@your-server:~/video-pipeline/"
echo ""
echo "  2. 在服务器上运行:"
echo "     cd ~/video-pipeline && bash run_all.sh"
echo ""
echo "  3. 下载处理后的视频到手机:"
echo "     scp user@your-server:~/video-pipeline/videos_*.tar.gz ."
