#!/bin/bash
# ============================================================
# 一键导出 YouTube cookies
# 你需要先在 Chrome 里登录 YouTube，然后运行这个脚本
# ============================================================

echo "正在从 Chrome 导出 YouTube cookies..."
echo "（如果弹窗要求输入密码，请输入你的 Mac 登录密码）"
echo ""

# 方法1：用 yt-dlp 自带的 cookies 导出（需要密钥链权限）
yt-dlp --cookies-from-browser chrome --cookies youtube_cookies.txt \
    "https://www.youtube.com" 2>/dev/null

if [ -f youtube_cookies.txt ] && [ -s youtube_cookies.txt ]; then
    echo "[✓] cookies 导出成功 → youtube_cookies.txt"
    COOKIE_COUNT=$(grep -c "youtube" youtube_cookies.txt)
    echo "[✓] 共 $COOKIE_COUNT 条 YouTube cookies"
else
    echo "[!] 自动导出失败，尝试备用方法..."
    echo ""
    echo "请手动操作："
    echo "  1. 打开 Chrome，访问 https://www.youtube.com 并确保已登录"
    echo "  2. 安装 Get cookies.txt LOCALLY 扩展："
    echo "     https://chrome.google.com/webstore/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc"
    echo "  3. 在 YouTube 页面点击扩展图标 → Export"
    echo "  4. 把下载的 cookies.txt 放到当前目录"
fi
