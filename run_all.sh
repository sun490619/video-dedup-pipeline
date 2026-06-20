#!/bin/bash
# ============================================================
# 🎬 YouTube Shorts 全自动流水线
# 一键：下载 → 去重处理 → ZIP打包
# ============================================================
# 用法:
#   bash run_all.sh                        # 用 config.json 配置
#   bash run_all.sh --channel "@xxx" --count 20   # 指定频道
#   bash run_all.sh --urls shorts_urls.txt        # 从 URL 列表
#   bash run_all.sh --skip-download               # 只处理已有视频
# ============================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║   🎬 YouTube Shorts 全自动流水线         ║"
echo "║   下载 → 去重 → ZIP 打包                 ║"
echo "╚══════════════════════════════════════════╝"
echo ""

# 如果没有传参数，就用 config.json
if [ $# -eq 0 ] && [ -f "${SCRIPT_DIR}/config.json" ]; then
    python3 "${SCRIPT_DIR}/auto_pipeline.py" --config "${SCRIPT_DIR}/config.json" "$@"
else
    python3 "${SCRIPT_DIR}/auto_pipeline.py" "$@"
fi
