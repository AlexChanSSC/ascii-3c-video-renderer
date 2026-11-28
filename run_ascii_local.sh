#!/usr/bin/env bash
# ==============================================================================
# Local execution wrapper for 4K 3-color + white ASCII video rendering.
# 本機 4K 執行腳本：將影片轉為 4K 黑底 + 3 色 + 白色字元影片
# ==============================================================================

set -euo pipefail

# Ensure we run from the script's directory / 確保切換至腳本所在目錄
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Default paths / 預設輸入與輸出路徑
INPUT_VIDEO="${1:-MiniMax_H3_00023_.mp4}"
OUTPUT_VIDEO="${2:-MiniMax_H3_00023_ascii_3c_4k.mp4}"

# 3 custom colors + pure white characters on black background
# 自訂 3 色（青、桃紅、暖黃），高亮處自動轉為純白字元
COLOR_1="#00E5FF"
COLOR_2="#FF4081"
COLOR_3="#FFD740"

# 4K target resolution & higher ASCII column density for finer detail
# 4K 目標解析度與較高字元列數（0 代表由 Python 依目標寬度自動推算字型大小）
WIDTH=3840
HEIGHT=2160
COLS=480
FONT_SIZE=0
WHITE_THRESHOLD=215

# Check required tools and files / 檢查必要工具與檔案
command -v python3 >/dev/null 2>&1 || { echo "Error: python3 not found / 找不到 python3"; exit 1; }
command -v ffmpeg  >/dev/null 2>&1 || { echo "Error: ffmpeg not found / 找不到 ffmpeg"; exit 1; }

if [ ! -f "$SCRIPT_DIR/ascii_3c_render.py" ]; then
    echo "Error: ascii_3c_render.py not found in $SCRIPT_DIR"
    exit 1
fi

if [ ! -f "$INPUT_VIDEO" ]; then
    echo "Error: Input video not found / 找不到輸入影片: $INPUT_VIDEO"
    exit 1
fi

OUT_DIR="$(dirname "$OUTPUT_VIDEO")"
mkdir -p "$OUT_DIR"

echo "Starting 4K ASCII render / 開始 4K 轉檔: $INPUT_VIDEO"
python3 -u "$SCRIPT_DIR/ascii_3c_render.py" \
    --input "$INPUT_VIDEO" \
    --output "$OUTPUT_VIDEO" \
    --width "$WIDTH" \
    --height "$HEIGHT" \
    --cols "$COLS" \
    --font-size "$FONT_SIZE" \
    --c1 "$COLOR_1" \
    --c2 "$COLOR_2" \
    --c3 "$COLOR_3" \
    --white-threshold "$WHITE_THRESHOLD"

echo "Saved to / 已輸出至: $OUTPUT_VIDEO"
