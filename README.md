# 3-Color + White ASCII Video Renderer (1080p / 4K)
# 黑底三色加白字元 ASCII 影片渲染器（支援 1080p / 4K）

A lightweight Python + Bash toolkit that converts standard videos into high-contrast **black-background ASCII videos** using **3 custom colors plus pure white highlights**, supporting native **4K (3840x2160)** character rendering and original audio preservation.

一套輕量級的 Python + Bash 影片轉檔工具，可將一般影片轉為高對比度的**純黑底 ASCII 影片**（**自訂 3 種顏色＋高亮純白字元**），支援 **4K (3840x2160)** 原生字元比例渲染並保留原始音軌。

---

## Project Structure / 檔案結構

* `ascii_3c_render.py`: Core Python renderer supporting 1080p/4K native character scaling, luminance-to-ASCII mapping, 3-color + pure white quantization, and `ffmpeg` audio muxing.
  核心 Python 渲染程式，支援 1080p/4K 原生字元比例縮放、亮度字元映射、三色加純白量化及 `ffmpeg` 音軌合併。
* `run_ascii_local.sh`: Local Bash wrapper script for quick execution on Linux.
  本機 Linux 快速執行腳本。
* `README.md`: Bilingual documentation.
  中英雙語使用說明文件。

---

## Requirements / 環境需求

* Linux / macOS with Python 3.10+
* `ffmpeg` installed on system `PATH`（系統需安裝 `ffmpeg`）
* Python packages / Python 套件：
  ```bash
  pip install opencv-python numpy pillow
