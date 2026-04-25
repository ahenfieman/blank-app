from __future__ import annotations

import io
import math
import subprocess
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import streamlit as st
from PIL import Image, ImageDraw, ImageFont


@dataclass
class Scene:
    text: str
    duration: float
    background: str


DEFAULT_SCENES: List[Scene] = [
    Scene("Welcome to my video", 2.5, "#0E7490"),
    Scene("Build with Streamlit", 2.0, "#6D28D9"),
    Scene("Download and share", 2.5, "#15803D"),
]


def ffmpeg_available() -> bool:
    try:
        probe = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
        return probe.returncode == 0
    except FileNotFoundError:
        return False


def hex_to_rgb(color: str) -> Tuple[int, int, int]:
    color = color.strip().lstrip("#")
    if len(color) != 6:
        return (0, 0, 0)
    return tuple(int(color[i : i + 2], 16) for i in (0, 2, 4))


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> List[str]:
    words = text.split()
    if not words:
        return [""]

    lines = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        width = draw.textbbox((0, 0), candidate, font=font)[2]
        if width <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def render_frame(scene: Scene, width: int, height: int, font: ImageFont.ImageFont) -> Image.Image:
    img = Image.new("RGB", (width, height), hex_to_rgb(scene.background))
    draw = ImageDraw.Draw(img)

    lines = wrap_text(draw, scene.text, font, int(width * 0.8))
    line_height = draw.textbbox((0, 0), "Ag", font=font)[3] + 12
    block_height = line_height * len(lines)
    y = (height - block_height) // 2

    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        text_width = bbox[2] - bbox[0]
        x = (width - text_width) // 2
        draw.text((x, y), line, fill="white", font=font)
        y += line_height

    return img


def render_animation(scenes: List[Scene], width: int, height: int, fps: int, prefer_mp4: bool) -> tuple[bytes, str, str]:
    if not scenes:
        raise ValueError("Add at least one scene.")

    font = ImageFont.load_default(size=44)
    frames: list[Image.Image] = []

    for scene in scenes:
        frame = render_frame(scene, width, height, font)
        total_frames = max(1, math.ceil(scene.duration * fps))
        frames.extend([frame.copy() for _ in range(total_frames)])

    if prefer_mp4 and ffmpeg_available():
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            for index, frame in enumerate(frames):
                frame.save(temp_path / f"frame_{index:06d}.png")

            output_path = temp_path / "output.mp4"
            cmd = [
                "ffmpeg",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                str(temp_path / "frame_%06d.png"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(output_path),
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                return output_path.read_bytes(), "video/mp4", "video-maker-output.mp4"

    # GIF fallback works with Pillow only.
    out = io.BytesIO()
    frame_duration_ms = int(1000 / fps)
    frames[0].save(
        out,
        format="GIF",
        append_images=frames[1:],
        save_all=True,
        loop=0,
        duration=frame_duration_ms,
        optimize=False,
    )
    out.seek(0)
    return out.read(), "image/gif", "video-maker-output.gif"


st.set_page_config(page_title="Video Maker", page_icon="🎬", layout="wide")
st.title("🎬 Video Maker")
st.caption("Create a simple slideshow video with custom scenes.")

with st.sidebar:
    st.header("Video settings")
    width = st.selectbox("Width", [640, 854, 1280, 1920], index=2)
    height = st.selectbox("Height", [360, 480, 720, 1080], index=2)
    fps = st.slider("FPS", min_value=4, max_value=30, value=10, step=1)
    prefer_mp4 = st.toggle("Prefer MP4 output", value=True)

if prefer_mp4 and not ffmpeg_available():
    st.warning("ffmpeg is not available, so the app will export a GIF instead of MP4.")

st.subheader("Scenes")
scene_count = st.number_input("Number of scenes", min_value=1, max_value=12, value=3)

scenes: List[Scene] = []
for idx in range(scene_count):
    defaults = DEFAULT_SCENES[idx] if idx < len(DEFAULT_SCENES) else Scene(f"Scene {idx + 1}", 2.0, "#111827")
    with st.expander(f"Scene {idx + 1}", expanded=True):
        text = st.text_area("Text", value=defaults.text, key=f"text_{idx}", help="This text is centered on the frame.")
        cols = st.columns(2)
        duration = cols[0].number_input(
            "Duration (seconds)", min_value=0.5, max_value=10.0, value=float(defaults.duration), step=0.5, key=f"dur_{idx}"
        )
        background = cols[1].color_picker("Background color", value=defaults.background, key=f"bg_{idx}")
        scenes.append(Scene(text=text.strip() or defaults.text, duration=duration, background=background))

preview_cols = st.columns(min(3, len(scenes)))
for idx, scene in enumerate(scenes[:3]):
    with preview_cols[idx]:
        st.markdown(f"**Preview {idx + 1}**")
        html = textwrap.dedent(
            f"""
            <div style="
                background:{scene.background};
                border-radius:12px;
                color:white;
                min-height:120px;
                display:flex;
                align-items:center;
                justify-content:center;
                text-align:center;
                padding:12px;
                font-weight:700;
            ">{scene.text}</div>
            """
        )
        st.markdown(html, unsafe_allow_html=True)

if st.button("Render video", type="primary"):
    with st.spinner("Rendering animation..."):
        try:
            video_bytes, mime_type, file_name = render_animation(scenes, width, height, fps, prefer_mp4)
            st.success("Output ready!")
            st.video(video_bytes)
            st.download_button("Download", data=video_bytes, file_name=file_name, mime=mime_type)
        except Exception as exc:
            st.error(f"Could not render output: {exc}")
else:
    st.info("Set up scenes and click **Render video**.")
