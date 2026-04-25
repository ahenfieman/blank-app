# 🎬 Video Maker Web App

A Streamlit web app that creates downloadable video-style animations from text scenes.

## Features

- Define multiple scenes with custom text, duration, and background color.
- Configure output resolution and FPS.
- Render MP4 when `ffmpeg` is available, with automatic GIF fallback.
- Preview and download the generated output.

## Run locally

1. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Start the app:

   ```bash
   streamlit run streamlit_app.py
   ```
