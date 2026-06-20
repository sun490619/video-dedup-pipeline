#!/bin/bash
# ============================================================
# DDD_Official 频道 Shorts 下载脚本
# 逐个下载，随机延迟 30-90 秒，失败自动重试
# ============================================================
set -e

COOKIES="/Users/dawei/CodeBuddy/Claw/youtube_cookies.txt"
URLS="/Users/dawei/CodeBuddy/Claw/shorts_list.txt"
OUTDIR="/Users/dawei/CodeBuddy/Claw/raw_videos"

mkdir -p "$OUTDIR"

TOTAL=$(grep -c 'youtube' "$URLS")
echo "共 $TOTAL 个视频待下载"
echo "每个视频间隔 30-90 秒随机延迟"
echo "========================================"

COUNT=0
SUCCESS=0
FAILED=0

while IFS= read -r url; do
    [ -z "$url" ] && continue
    COUNT=$((COUNT + 1))
    NUM=$(printf "%02d" $COUNT)
    
    echo ""
    echo "[$COUNT/$TOTAL] $url"
    
    # 随机延迟 30-90 秒
    DELAY=$((30 + RANDOM % 60))
    echo "    等待 ${DELAY} 秒..."
    sleep $DELAY
    
    # 下载，重试最多 3 次
    for try in 1 2 3; do
        if yt-dlp --cookies "$COOKIES" \
            --no-playlist \
            --remote-components "ejs:github" \
            -f "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]" \
            --merge-output-format mp4 \
            -o "${OUTDIR}/${NUM}_%(title).80s_%(id)s.%(ext)s" \
            --no-overwrites \
            --retries 3 \
            "$url" 2>&1; then
            echo "    [✓] 下载成功"
            SUCCESS=$((SUCCESS + 1))
            break
        else
            if [ $try -lt 3 ]; then
                echo "    [!] 第 ${try} 次失败，等待 60 秒重试..."
                sleep 60
            else
                echo "    [✗] 3次重试均失败，跳过"
                FAILED=$((FAILED + 1))
            fi
        fi
    done
    
done < "$URLS"

echo ""
echo "========================================"
echo "下载完成！"
echo "  成功: $SUCCESS / $TOTAL"
echo "  失败: $FAILED"
echo "  视频目录: $OUTDIR"
