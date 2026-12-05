<div align="center">

<img src="./assets/logo.svg" width="92" alt="vidi logo">

# vidi

**Local-first AI video editing for long interviews and research footage.**

Turn raw video into a shorter story with automatic highlights, full English subtitles, separate audio support, and an AI-generated summary — while Whisper and FFmpeg run on your own computer.

![Ubuntu](https://img.shields.io/badge/Ubuntu-supported-E95420?logo=ubuntu&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-local-007808?logo=ffmpeg&logoColor=white)
![Gemini](https://img.shields.io/badge/Google%20Gemini-analysis-4285F4?logo=google&logoColor=white)
![Local first](https://img.shields.io/badge/video-processing-local-70DF90)

[**Download for Ubuntu**](./downloads/vidi-ubuntu.zip) · [**Open the website**](./index.html)

</div>

---

## What is vidi?

`vidi` is a local browser-based AI video editor designed for long, unstructured interviews.

It combines:

- **faster-whisper** for local speech transcription and timestamps;
- **Google Gemini / AI Studio** for transcript analysis, subtitle translation, and summaries;
- **FFmpeg** for local cutting, audio replacement, subtitle burn-in, and final rendering;
- a simple browser UI running on `localhost`.

The original use case was research and interview footage where the important statements are buried inside 30–60 minutes of conversation.

## Features

| Feature | What it does |
|---|---|
| ✦ AI highlight selection | Finds strong timestamped excerpts based on your project context |
| CC Full English subtitles | Generates synchronized English subtitles for all retained speech |
| ♪ Separate audio | Allows a cleaner external WAV/MP3 track and synchronization offset |
| Σ AI summary | Produces a concise summary, key points, and project implications |
| ⌁ Local heavy processing | Whisper + FFmpeg run on your own Ubuntu computer |
| `{ }` Project context | Tell the AI what your project is about so selection is relevant |
| 16:9 output | Creates a presentation-friendly final MP4 |
| SRT export | Produces a separate `subtitles_en.srt` alongside the rendered video |

## Privacy model

`vidi` is **local-first**, not completely offline.

### Stays on your computer

- source video;
- source audio;
- Whisper processing;
- FFmpeg processing;
- the final rendered MP4.

### Sent to Google Gemini when AI features are enabled

- transcript text;
- your project/context prompt.

`vidi` does **not** send the source video file to Gemini for its normal analysis workflow.

## Download

The latest packaged Ubuntu version is included directly in this repository:

### [↓ Download `vidi-ubuntu.zip`](./downloads/vidi-ubuntu.zip)

The application source is also available in [`app/`](./app/).

## Quick start

```bash
unzip vidi-ubuntu.zip -d vidi
cd vidi

chmod +x setup_ubuntu.sh setup_gpu.sh run.sh
./setup_ubuntu.sh
```

Optional NVIDIA acceleration:

```bash
./setup_gpu.sh
```

Start the application:

```bash
./run.sh
```

Then open:

```text
http://127.0.0.1:7860
```

## Recommended workflow for huge files

For a multi-gigabyte source such as a 7 GB interview, do **not** browser-upload another copy.

Use the local path field inside vidi:

```text
/home/your-user/Videos/interview.mp4
```

The backend can read it directly.

## Separate audio synchronization

The application supports a dedicated audio recording.

Example:

```text
Video:
interview.mp4

Audio:
interview_audio.wav

Offset:
2.5
```

An offset of `2.5` means the external audio starts 2.5 seconds after the video timeline begins.

## Outputs

A processed job can generate:

```text
final_oxford_video.mp4
subtitles_en.srt
summary.md
transcript.txt
transcript.json
edit_plan.json
analysis.json
translations_en.json
```

The exact filenames can evolve as vidi develops.

## Google AI Studio

Gemini is used for text-level AI tasks such as:

1. understanding the timestamped transcript;
2. selecting important excerpts;
3. translating subtitles to English;
4. generating a short summary and project implications.

You provide your own Google AI Studio API key in the local interface.

## Why not process the entire video in a cloud function?

Large video editing is a poor fit for short-lived serverless functions. `vidi` intentionally keeps the heavyweight parts on the user's own computer, where FFmpeg and Whisper can use local disk, CPU, and GPU without uploading a multi-gigabyte source file.

## Repository structure

```text
.
├── index.html                  # GitHub Pages website
├── assets/                     # website styling / logo / JS
├── downloads/
│   └── vidi-ubuntu.zip         # packaged application download
├── app/                        # vidi application source
├── build_download.sh           # rebuilds the ZIP from app/
└── deploy_to_github.sh         # pushes the project and enables GitHub Pages
```

## Rebuild the downloadable archive

```bash
./build_download.sh
```

## Deploy the website to GitHub

The deployment script uses the authenticated GitHub CLI account automatically.

```bash
./deploy_to_github.sh
```

Default repository name:

```text
vidi
```

Or choose another:

```bash
./deploy_to_github.sh my-vidi
```

The script:

1. checks/install dependencies;
2. signs into GitHub CLI if needed;
3. rebuilds `downloads/vidi-ubuntu.zip`;
4. creates the repository if it does not exist;
5. safely clones the remote repository into a temporary directory;
6. synchronizes the current project;
7. commits and pushes `main`;
8. configures GitHub Pages from `/` on `main`;
9. prints the repository and website URLs.

## Current scope

`vidi` is an early local-first project. Automatic selection quality depends on the transcript, project prompt, and selected Gemini model. Always review competition-critical or publication-critical edits before publishing them.

## Run from a source checkout

The repository root contains the download website. The actual editor lives in [app](app); run its setup scripts from that directory:

```bash
git clone https://github.com/xondell/vidi.git
cd vidi/app
chmod +x setup_ubuntu.sh setup_gpu.sh run.sh
./setup_ubuntu.sh
./run.sh
```

For optional GPU setup, run `./setup_gpu.sh` in the same directory. See [app/README.md](app/README.md) for editor-specific instructions and [app/requirements.txt](app/requirements.txt) for Python dependencies.

To preview only the public download website, serve the repository root with `python3 -m http.server 8000`. This does not start the video editor, which runs separately on port 7860.

---

<div align="center">

Built around a simple idea: **AI should help you find the story without forcing you to upload the entire raw video.**

</div>

## Локальная проверка текущей копии

Из корня репозитория:

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

Откройте [http://127.0.0.1:8000](http://127.0.0.1:8000). Команда обслуживает статические файлы; она не запускает отдельный API или обработчик заявок.

Файлы точки входа: [index.html](index.html) · [site-config.js](site-config.js).

После правок проверьте переходы, кнопки и узкий экран. Если используются 3D-сцены, дополнительно проверьте вращение, масштаб и режим без WebGL.
