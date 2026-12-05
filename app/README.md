# vidi — Local AI Video Editor for Ubuntu

Local-first AI video editor with a browser interface for Ubuntu. It was originally built for long research/interview footage and supports project-specific prompts such as AgroDev / Oxford Saïd.

## Features

- Video upload in the browser **or** direct local video path.
- Optional separate audio upload/path.
- Audio/video synchronization offset.
- Local `faster-whisper` transcription.
- Gemini analysis, automatic highlight selection and short summary.
- **Full English subtitles for every spoken segment kept in the final edit.**
- Optional English section comments.
- Final MP4 + external SRT + transcript + AI analysis + edit plan.

The large source video is processed locally by FFmpeg. Gemini receives transcript text, not the source video.

## Install

```bash
chmod +x setup_ubuntu.sh setup_gpu.sh run.sh
./setup_ubuntu.sh
```

Optional NVIDIA acceleration:

```bash
./setup_gpu.sh
```

## Run

```bash
./run.sh
```

Open:

```text
http://127.0.0.1:7860
```

## Recommended for the 7 GB interview

Use the **local video path** instead of browser upload:

```text
/home/wizzlink/Videos/interview.mp4
```

This avoids creating another 7 GB local copy.

For your existing 1080×2400 Samsung screen recording choose:

```text
Phone-call crop (1080×2400 preset)
```

## Separate audio sync

The offset means:

> external audio `00:00` occurs at this time on the VIDEO timeline.

Examples:

- `0` — files start together.
- `2.5` — the audio recording started 2.5 seconds after the video.
- `-1.2` — the audio recording started 1.2 seconds before the video.

The same offset is used for Whisper timestamps, AI clip selection, subtitle timing and final audio cuts.

## Google AI Studio

Defaults:

- analysis + summary: `gemini-3.6-flash`
- subtitle translation: `gemini-3.5-flash-lite`

Enter the API key in the UI, or export `GEMINI_API_KEY` before launching.

## Output files

Each job creates:

- `final_oxford_video.mp4`
- `subtitles_en.srt` — subtitles on the final edited timeline
- `source_subtitles_en.srt` — English subtitles for the complete source timeline
- `summary.md`
- `transcript.txt`
- `transcript.json`
- `edit_plan.json`
- `analysis.json`
- `translations_en.json`

They are stored under `data/jobs/<job_id>/` and shown as download buttons in the browser.

## Source checkout directory

The commands in this document run inside `app/`, not the repository root. From the root:

```sh
cd app
./run.sh
```

Run the setup steps first on a new machine. [requirements.txt](requirements.txt) defines editor dependencies; [the root README](../README.md) covers the download website and archive rebuild. Changing source files does not rebuild the packaged ZIP automatically.
