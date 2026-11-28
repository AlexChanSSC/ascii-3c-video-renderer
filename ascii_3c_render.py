#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Black-background + 3 custom colors + white ASCII video renderer (up to 4K native).
黑底 + 自訂 3 色 + 白色字元 ASCII 影片渲染器（支援原生 4K 高解析度字元輸出）
"""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ASCII_CHARS = " .:-=+*#%@"


def parse_hex_color(hex_str: str) -> tuple[int, int, int]:
    """Convert '#RRGGBB' or 'RRGGBB' to (R, G, B) tuple. / 將色碼轉為 (R, G, B) 元組"""
    clean = hex_str.strip().lstrip("#")
    if len(clean) != 6:
        raise ValueError(f"Invalid hex color / 無效的色碼: {hex_str}")
    return tuple(int(clean[i : i + 2], 16) for i in (0, 2, 4))


def find_monospace_font(font_path: str | None) -> str | None:
    """Locate a usable monospace font on Linux/macOS/Windows. / 尋找可用的等寬字型"""
    if font_path and os.path.isfile(font_path):
        return font_path

    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/truetype/ubuntu/UbuntuMono-R.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "C:/Windows/Fonts/consola.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def calc_font_for_target_width(
    font_file: str | None,
    cols: int,
    target_width: int,
    fallback_size: int = 12,
) -> tuple[ImageFont.ImageFont, int, int]:
    """
    Choose font size so `cols` characters fit cleanly across `target_width`.
    依目標寬度（例如 4K 的 3840）與橫向字元數（cols）自動推算字型大小，避免先畫小再拉伸變糊。
    """
    if not font_file:
        font = ImageFont.load_default()
        bbox = font.getbbox("M")
        return font, max(4, bbox[2] - bbox[0]), max(6, bbox[3] - bbox[1])

    ideal_w = max(3.0, target_width / max(cols, 1))
    best_size = max(4, int(round(ideal_w * 1.65)))
    font = ImageFont.truetype(font_file, best_size)

    # Fine-tune font size so cols * char_w is close to target_width
    # 微調字型大小，使 cols 個字元寬度貼近目標寬度
    for _ in range(6):
        bbox = font.getbbox("M")
        cw = max(2, bbox[2] - bbox[0])
        if cw <= ideal_w:
            break
        best_size = max(4, best_size - 1)
        font = ImageFont.truetype(font_file, best_size)

    bbox = font.getbbox("M")
    char_w = max(2, bbox[2] - bbox[0])
    char_h = max(4, bbox[3] - bbox[1])
    return font, char_w, char_h


def classify_colors_3plus_white(
    block_rgb: np.ndarray,
    palette_3: np.ndarray,
    white_luma_threshold: float = 215.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Map grid cells to luminance and 3 custom colors + pure white."""
    r = block_rgb[..., 0].astype(np.float32)
    g = block_rgb[..., 1].astype(np.float32)
    b = block_rgb[..., 2].astype(np.float32)
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    diff = block_rgb[..., None, :].astype(np.float32) - palette_3[None, None, :, :].astype(np.float32)
    dist_sq = np.sum(diff * diff, axis=-1)
    nearest_idx = np.argmin(dist_sq, axis=-1)

    mapped_rgb = palette_3[nearest_idx].astype(np.uint8)
    is_white = luma >= white_luma_threshold
    mapped_rgb[is_white] = np.array([255, 255, 255], dtype=np.uint8)

    return luma, mapped_rgb


def render_ascii_frame(
    frame_bgr: np.ndarray,
    cols: int,
    out_width: int,
    out_height: int,
    palette_3: np.ndarray,
    font: ImageFont.ImageFont,
    char_w: int,
    char_h: int,
    white_threshold: float,
) -> np.ndarray:
    """Render a single BGR frame into a crisp black-bg 3-color + white ASCII frame."""
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    h_src, w_src, _ = frame_rgb.shape

    cell_aspect = char_w / max(char_h, 1)
    rows = max(1, int(round(cols * (h_src / max(w_src, 1)) * cell_aspect)))

    grid_rgb = cv2.resize(frame_rgb, (cols, rows), interpolation=cv2.INTER_AREA)
    luma, mapped_rgb = classify_colors_3plus_white(
        grid_rgb, palette_3=palette_3, white_luma_threshold=white_threshold
    )

    norm_luma = np.clip(luma / 255.0, 0.0, 0.9999)
    char_indices = (norm_luma * len(ASCII_CHARS)).astype(np.int32)

    canvas_w = cols * char_w
    canvas_h = rows * char_h
    canvas = Image.new("RGB", (canvas_w, canvas_h), (0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    unique_colors = np.unique(mapped_rgb.reshape(-1, 3), axis=0)
    for col_rgb in unique_colors:
        color_tuple = (int(col_rgb[0]), int(col_rgb[1]), int(col_rgb[2]))
        mask = np.all(mapped_rgb == col_rgb, axis=-1)
        ys, xs = np.where(mask)
        for y, x in zip(ys.tolist(), xs.tolist()):
            ch = ASCII_CHARS[int(char_indices[y, x])]
            if ch != " ":
                draw.text((x * char_w, y * char_h), ch, fill=color_tuple, font=font)

    out_rgb = np.array(canvas)

    # Place onto exact (out_width, out_height) black canvas without stretching characters
    # 將字元畫布置中或裁補到精準的目標解析度（如 3840x2160），避免字元變形模糊
    final_rgb = np.zeros((out_height, out_width, 3), dtype=np.uint8)
    paste_w = min(out_width, out_rgb.shape[1])
    paste_h = min(out_height, out_rgb.shape[0])
    y_off = max(0, (out_height - paste_h) // 2)
    x_off = max(0, (out_width - paste_w) // 2)
    final_rgb[y_off : y_off + paste_h, x_off : x_off + paste_w] = out_rgb[:paste_h, :paste_w]

    return cv2.cvtColor(final_rgb, cv2.COLOR_RGB2BGR)


def mux_with_audio(
    silent_video_path: str,
    original_video_path: str,
    output_path: str,
    fps: float,
    use_nvenc: bool = False,
) -> None:
    """Mux silent rendered video with original audio stream using ffmpeg."""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    vcodec = "h264_nvenc" if use_nvenc else "libx264"
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        silent_video_path,
        "-i",
        original_video_path,
        "-map",
        "0:v:0",
        "-map",
        "1:a:0?",
        "-c:v",
        vcodec,
    ]
    if use_nvenc:
        cmd += ["-preset", "p4", "-cq", "19", "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-crf", "19", "-preset", "medium", "-pix_fmt", "yuv420p"]

    cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest", output_path]
    subprocess.run(cmd, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render 4K/HD 3-color + white ASCII video")
    parser.add_argument("-i", "--input", required=True, help="Input video path / 輸入影片路徑")
    parser.add_argument("-o", "--output", required=True, help="Output MP4 path / 輸出 MP4 路徑")
    parser.add_argument("--width", type=int, default=3840, help="Output width (default 3840 for 4K)")
    parser.add_argument("--height", type=int, default=2160, help="Output height (default 2160 for 4K)")
    parser.add_argument("--cols", type=int, default=640, help="ASCII grid columns (default 640)")
    parser.add_argument("--font-size", type=int, default=0, help="Override font size (0 = auto fit width)")
    parser.add_argument("--font-path", default=None, help="Path to TTF/OTF font / 字型檔路徑")
    parser.add_argument("--c1", default="#00E5FF", help="Color 1 hex / 第 1 色")
    parser.add_argument("--c2", default="#FF4081", help="Color 2 hex / 第 2 色")
    parser.add_argument("--c3", default="#FFD740", help="Color 3 hex / 第 3 色")
    parser.add_argument("--white-threshold", type=float, default=215.0, help="Luminance threshold for pure white")
    parser.add_argument("--nvenc", action="store_true", help="Use NVIDIA NVENC encoding")
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.input)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open input video / 無法開啟影片: {args.input}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 1.0:
        fps = 24.0

    palette_3 = np.array(
        [parse_hex_color(args.c1), parse_hex_color(args.c2), parse_hex_color(args.c3)],
        dtype=np.uint8,
    )

    font_file = find_monospace_font(args.font_path)
    if args.font_size > 0 and font_file:
        font = ImageFont.truetype(font_file, args.font_size)
        bbox = font.getbbox("M")
        char_w = max(2, bbox[2] - bbox[0])
        char_h = max(4, bbox[3] - bbox[1])
    else:
        font, char_w, char_h = calc_font_for_target_width(font_file, args.cols, args.width)

    tmp_dir = tempfile.mkdtemp(prefix="ascii3c_4k_")
    raw_avi = os.path.join(tmp_dir, "raw_ascii.avi")

    try:
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        writer = cv2.VideoWriter(raw_avi, fourcc, fps, (args.width, args.height))
        if not writer.isOpened():
            raise RuntimeError(f"Cannot open temporary video writer / 無法建立暫存影片寫入器: {raw_avi}")

        frame_idx = 0
        while True:
            ok, frame_bgr = cap.read()
            if not ok:
                break

            out_bgr = render_ascii_frame(
                frame_bgr=frame_bgr,
                cols=args.cols,
                out_width=args.width,
                out_height=args.height,
                palette_3=palette_3,
                font=font,
                char_w=char_w,
                char_h=char_h,
                white_threshold=args.white_threshold,
            )
            writer.write(out_bgr)
            frame_idx += 1
            if frame_idx % 15 == 0:
                print(f"[INFO] Processed frames / 已處理影格: {frame_idx}", flush=True)

        writer.release()
        cap.release()

        print(f"[INFO] Muxing audio & encoding final video / 合併音軌與編碼輸出: {args.output}", flush=True)
        mux_with_audio(
            silent_video_path=raw_avi,
            original_video_path=args.input,
            output_path=args.output,
            fps=fps,
            use_nvenc=args.nvenc,
        )
        print("[DONE] Finished / 完成！", flush=True)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
