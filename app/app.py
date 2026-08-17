#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
UPLOADS = DATA / "uploads"
JOBS_DIR = DATA / "jobs"
STATIC = BASE / "static"
for p in (DATA, UPLOADS, JOBS_DIR):
    p.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="vidi")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
STATES: dict[str, dict[str, Any]] = {}
LOCK = threading.Lock()


class StartRequest(BaseModel):
    video_token: str | None = None
    video_path: str | None = None
    audio_token: str | None = None
    audio_path: str | None = None

    # external audio t=0 occurs at this VIDEO timestamp.
    # +2.0 => audio recorder started two seconds after the video.
    audio_offset: float = 0.0
    use_external_audio_in_final: bool = True

    api_key: str | None = None
    analysis_model: str = "gemini-3.6-flash"
    translation_model: str = "gemini-3.5-flash-lite"
    whisper_model: str = "medium"

    target_minutes: float = Field(default=6.0, ge=0.5, le=30.0)
    summary_language: str = "English"
    project_context: str = ""

    full_english_subtitles: bool = True
    section_comments: bool = True
    make_summary: bool = True
    include_title_cards: bool = True
    framing: str = "auto"  # auto | fit | oxford_call


class Candidate(BaseModel):
    start: float
    end: float
    score: float
    section: str
    overlay: str
    reason: str


class AnalysisResponse(BaseModel):
    short_summary: str
    key_points: list[str]
    project_implications: list[str]
    candidates: list[Candidate]


class TranslationItem(BaseModel):
    id: int
    text: str


class TranslationResponse(BaseModel):
    translations: list[TranslationItem]


def state_update(job_id: str, **kwargs):
    with LOCK:
        st = STATES.setdefault(job_id, {})
        st.update(kwargs)
        st["updated_at"] = time.time()
        safe = dict(st)
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "status.json").write_text(
        json.dumps(safe, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def log(job_id: str, message: str):
    with LOCK:
        lines = STATES.setdefault(job_id, {}).setdefault("logs", [])
        lines.append(message)
        if len(lines) > 120:
            del lines[:-120]
    state_update(job_id)


def run(job_id: str, args: list[str], cwd: Path | None = None):
    log(job_id, "$ " + " ".join(str(x) for x in args))
    p = subprocess.Popen(
        args,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    tail: list[str] = []
    assert p.stdout is not None
    for line in p.stdout:
        line = line.rstrip()
        if line:
            tail.append(line)
            if len(tail) > 25:
                tail.pop(0)
    rc = p.wait()
    if rc != 0:
        for line in tail[-10:]:
            log(job_id, line)
        raise RuntimeError(f"Command failed ({rc}): {' '.join(args)}")


def resolve_input(token: str | None, local_path: str | None, kind: str) -> Path | None:
    if local_path:
        p = Path(local_path).expanduser().resolve()
        if not p.exists() or not p.is_file():
            raise RuntimeError(f"{kind} path does not exist: {p}")
        return p
    if token:
        matches = list(UPLOADS.glob(f"{token}_*"))
        if len(matches) != 1:
            raise RuntimeError(f"Uploaded {kind} file was not found.")
        return matches[0]
    return None


def ffprobe(path: Path) -> dict[str, Any]:
    p = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=index,codec_type,width,height:format=duration",
            "-of", "json", str(path),
        ],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
    )
    return json.loads(p.stdout)


def media_duration(path: Path) -> float:
    return float(ffprobe(path)["format"]["duration"])


def fmt_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:05.2f}"


def extract_whisper_audio(job_id: str, source: Path, out: Path):
    run(job_id, [
        "ffmpeg", "-y", "-i", str(source),
        "-vn", "-ac", "1", "-ar", "16000",
        "-c:a", "pcm_s16le", str(out)
    ])


def gpu_available() -> bool:
    if not shutil.which("nvidia-smi"):
        return False
    return subprocess.run(
        ["nvidia-smi"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode == 0


def transcribe(job_id: str, wav: Path, model_name: str, job_dir: Path, timeline_offset: float):
    cached = job_dir / "transcript.json"
    if cached.exists():
        log(job_id, "Reusing transcript.json")
        return json.loads(cached.read_text(encoding="utf-8"))

    from faster_whisper import WhisperModel

    prefer_gpu = gpu_available()
    device = "cuda" if prefer_gpu else "cpu"
    compute = "float16" if prefer_gpu else "int8"
    log(job_id, f"Whisper {model_name}: {device}/{compute}")

    def execute(dev: str, comp: str):
        model = WhisperModel(model_name, device=dev, compute_type=comp)
        iterator, info = model.transcribe(
            str(wav),
            beam_size=5,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 450},
            condition_on_previous_text=False,
        )
        rows = []
        count = 0
        for s in iterator:
            text = " ".join((s.text or "").split())
            if not text:
                continue
            # Convert separate-audio timestamps to the VIDEO timeline.
            start = float(s.start) + timeline_offset
            end = float(s.end) + timeline_offset
            if end <= 0:
                continue
            rows.append({
                "start": round(max(0.0, start), 3),
                "end": round(max(0.001, end), 3),
                "text": text,
            })
            count += 1
            if count % 40 == 0:
                state_update(
                    job_id,
                    message=f"Transcribed {count} speech segments…",
                    progress=min(34, 13 + count // 18),
                )
        return info, rows

    try:
        info, rows = execute(device, compute)
    except Exception as e:
        if not prefer_gpu:
            raise
        log(job_id, f"CUDA failed: {e}")
        log(job_id, "Automatically falling back to CPU/int8.")
        info, rows = execute("cpu", "int8")

    result = {
        "language": getattr(info, "language", None),
        "language_probability": getattr(info, "language_probability", None),
        "timeline_offset": timeline_offset,
        "segments": rows,
    }
    cached.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    with (job_dir / "transcript.txt").open("w", encoding="utf-8") as f:
        f.write(f"Detected language: {result['language']}\n")
        f.write(f"Timeline offset applied: {timeline_offset:+.3f}s\n\n")
        for s in rows:
            f.write(f"[{fmt_time(s['start'])} - {fmt_time(s['end'])}] {s['text']}\n")
    return result


def gemini_client(api_key: str | None):
    from google import genai
    key = (api_key or os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        raise RuntimeError("Google AI Studio API key is required.")
    return genai.Client(api_key=key)


def gemini_structured(client, model: str, prompt: str, schema_model):
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": schema_model,
        },
    )
    parsed = getattr(response, "parsed", None)
    if parsed is not None:
        if hasattr(parsed, "model_dump"):
            return parsed.model_dump()
        return parsed
    text = (response.text or "").strip()
    if not text:
        raise RuntimeError("Gemini returned an empty response.")
    return json.loads(text)


def analyze_transcript(job_id: str, transcript: dict[str, Any], req: StartRequest, job_dir: Path):
    cached = job_dir / "analysis.json"
    if cached.exists():
        log(job_id, "Reusing analysis.json")
        return json.loads(cached.read_text(encoding="utf-8"))

    client = gemini_client(req.api_key)
    rows = "\n".join(
        f"[{s['start']:.2f}-{s['end']:.2f}] {s['text']}"
        for s in transcript["segments"]
    )
    context = req.project_context.strip()
    if not context:
        context = (BASE / "project_context.txt").read_text(encoding="utf-8")

    prompt = f"""You are a senior documentary editor and climate-tech competition researcher.

PROJECT CONTEXT:
{context}

Analyze this timestamped interview transcript for an edited competition video.

Return:
1. A concise summary in {req.summary_language}.
2. 3-8 key factual insights from the interview.
3. 2-6 implications for the AgroDev project.
4. 18-32 candidate video excerpts.

Candidate rules:
- start/end MUST be on the VIDEO timeline shown in the transcript.
- Prefer self-contained excerpts of 8-45 seconds.
- Up to 70 seconds only when necessary for coherence.
- Score each candidate 0-100.
- Keep useful criticism when it reveals a genuine product-design lesson.
- Do not cherry-pick only praise.
- Reject greetings, repetition, off-topic stories, and filler.
- Never invent statistics or facts.
- section: short ENGLISH label.
- overlay: professional ENGLISH context text, maximum 10 words.
- reason: explain why this excerpt matters to the competition narrative.
- Prefer evidence concerning climate resilience, input efficiency, environmental impact,
  farmer decision-making, technology adoption, data-to-action, food security, or traceability
  when the transcript actually supports it.

TARGET FINAL EDIT: about {req.target_minutes:.1f} minutes.

TRANSCRIPT:
{rows}
"""
    state_update(job_id, stage="analysis", progress=38, message="Gemini is analyzing the transcript…")
    result = gemini_structured(client, req.analysis_model, prompt, AnalysisResponse)
    cached.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def normalize_candidates(candidates: list[dict[str, Any]], source_duration: float):
    valid = []
    for c in candidates:
        try:
            start = max(0.0, float(c["start"]))
            end = min(source_duration, float(c["end"]))
            score = max(0.0, min(100.0, float(c["score"])))
        except Exception:
            continue
        dur = end - start
        if dur < 4.0 or dur > 80.0:
            continue
        valid.append({
            "start": round(start, 3),
            "end": round(end, 3),
            "score": score,
            "section": str(c.get("section", "KEY INSIGHT"))[:70],
            "overlay": " ".join(str(c.get("overlay", "")).split())[:120],
            "reason": str(c.get("reason", ""))[:700],
        })

    valid.sort(key=lambda x: x["score"], reverse=True)
    dedup = []
    for c in valid:
        duplicate = False
        for d in dedup:
            overlap = max(0.0, min(c["end"], d["end"]) - max(c["start"], d["start"]))
            shorter = min(c["end"] - c["start"], d["end"] - d["start"])
            if shorter > 0 and overlap / shorter > 0.62:
                duplicate = True
                break
        if not duplicate:
            dedup.append(c)
    return dedup


def choose_clips(candidates: list[dict[str, Any]], target_seconds: float):
    ranked = sorted(candidates, key=lambda x: x["score"], reverse=True)
    chosen = []
    total = 0.0
    sections = set()

    for c in ranked:
        dur = c["end"] - c["start"]
        diversity_bonus = 4.0 if c["section"].lower() not in sections else 0.0
        if c["score"] + diversity_bonus < 58 and total >= target_seconds * 0.72:
            continue
        if total + dur <= target_seconds * 1.10 or total < target_seconds * 0.70:
            chosen.append(c)
            total += dur
            sections.add(c["section"].lower())
        if total >= target_seconds * 0.92:
            break

    if total < target_seconds * 0.78:
        used = {(x["start"], x["end"]) for x in chosen}
        for c in ranked:
            if (c["start"], c["end"]) in used:
                continue
            dur = c["end"] - c["start"]
            if total + dur <= target_seconds * 1.15:
                chosen.append(c)
                total += dur
            if total >= target_seconds * 0.88:
                break

    return sorted(chosen, key=lambda x: x["start"])


def translate_transcript(job_id: str, transcript: dict[str, Any], req: StartRequest, job_dir: Path):
    cached = job_dir / "translations_en.json"
    if cached.exists():
        log(job_id, "Reusing translations_en.json")
        return json.loads(cached.read_text(encoding="utf-8"))

    client = gemini_client(req.api_key)
    segs = transcript["segments"]
    translated: dict[str, str] = {}
    batch_size = 32
    batches = max(1, (len(segs) + batch_size - 1) // batch_size)

    for bi in range(batches):
        start = bi * batch_size
        batch = segs[start:start + batch_size]
        items = [{"id": start + i, "text": s["text"]} for i, s in enumerate(batch)]
        prompt = """Translate EVERY item into natural English subtitles.

Rules:
- Preserve meaning and tone; do not add facts.
- Keep agricultural terminology accurate.
- Prefer concise spoken English suitable for subtitles.
- Preserve names and technical terms.
- Return every id exactly once.

ITEMS:
""" + json.dumps(items, ensure_ascii=False)

        data = gemini_structured(client, req.translation_model, prompt, TranslationResponse)
        for item in data.get("translations", []):
            try:
                translated[str(int(item["id"]))] = " ".join(str(item["text"]).split())
            except Exception:
                pass

        state_update(
            job_id,
            stage="translation",
            progress=47 + int(15 * (bi + 1) / batches),
            message=f"Translating subtitles {bi + 1}/{batches}…",
        )

    for i, seg in enumerate(segs):
        translated.setdefault(str(i), seg["text"])

    cached.write_text(json.dumps(translated, ensure_ascii=False, indent=2), encoding="utf-8")
    return translated


def ass_time(sec: float) -> str:
    sec = max(0.0, float(sec))
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ass_escape(text: str) -> str:
    return (
        str(text)
        .replace("\\", r"\\")
        .replace("{", r"\{")
        .replace("}", r"\}")
        .replace("\n", r"\N")
    )


def split_long_subtitle(text: str, start: float, end: float, max_words: int = 14):
    words = text.split()
    dur = max(0.2, end - start)
    if len(words) <= max_words or dur <= 4.5:
        return [(start, end, text)]
    chunks = [words[i:i + max_words] for i in range(0, len(words), max_words)]
    total = sum(len(c) for c in chunks)
    out = []
    cursor = start
    for i, chunk in enumerate(chunks):
        piece = dur * (len(chunk) / total)
        piece_end = end if i == len(chunks) - 1 else cursor + piece
        out.append((cursor, piece_end, " ".join(chunk)))
        cursor = piece_end
    return out


def build_final_cues(clips, transcript, translations, opening_seconds: float):
    cues = []
    final_cursor = opening_seconds
    segs = transcript["segments"]

    for clip in clips:
        cs, ce = float(clip["start"]), float(clip["end"])
        for i, seg in enumerate(segs):
            ss, se = float(seg["start"]), float(seg["end"])
            overlap_start = max(cs, ss)
            overlap_end = min(ce, se)
            if overlap_end <= overlap_start:
                continue

            final_start = final_cursor + (overlap_start - cs)
            final_end = final_cursor + (overlap_end - cs)
            text = translations.get(str(i), seg["text"])
            for a, b, piece in split_long_subtitle(text, final_start, final_end):
                cues.append({"start": a, "end": b, "text": piece})
        final_cursor += ce - cs
    return cues


def build_source_cues(transcript, translations):
    cues = []
    for i, seg in enumerate(transcript["segments"]):
        start = float(seg["start"])
        end = float(seg["end"])
        text = translations.get(str(i), seg["text"])
        for a, b, piece in split_long_subtitle(text, start, end):
            cues.append({"start": a, "end": b, "text": piece})
    return cues


def write_srt(path: Path, cues):
    def ts(sec: float):
        ms = int(round(max(0.0, sec) * 1000))
        h, rem = divmod(ms, 3_600_000)
        m, rem = divmod(rem, 60_000)
        s, milli = divmod(rem, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"

    with path.open("w", encoding="utf-8") as f:
        for i, c in enumerate(cues, 1):
            f.write(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n{c['text']}\n\n")


def write_overlay_ass(path: Path, clips, cues, opening_seconds: float, show_sections: bool, show_subtitles: bool):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Sub,DejaVu Sans,44,&H00FFFFFF,&H000000FF,&H00111111,&H88000000,-1,0,0,0,100,100,0,0,3,1,0,2,120,120,58,1
Style: Context,DejaVu Sans,38,&H00FFFFFF,&H000000FF,&H00111111,&H78000000,-1,0,0,0,100,100,0,0,3,1,0,8,120,120,55,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []

    if show_subtitles:
        for c in cues:
            if c["end"] - c["start"] >= 0.12:
                events.append(
                    f"Dialogue: 0,{ass_time(c['start'])},{ass_time(c['end'])},Sub,,0,0,0,,{ass_escape(c['text'])}"
                )

    if show_sections:
        t = opening_seconds
        for clip in clips:
            dur = clip["end"] - clip["start"]
            start = t + 0.35
            end = min(t + dur - 0.25, start + 4.8)
            if end > start:
                text = ass_escape(clip["section"].upper()) + r"\N" + ass_escape(clip["overlay"])
                events.append(
                    f"Dialogue: 1,{ass_time(start)},{ass_time(end)},Context,,0,0,0,,{text}"
                )
            t += dur

    path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")


def title_ass(title: str, subtitle: str, path: Path):
    body = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Title,DejaVu Sans,86,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,100,100,0,1
Style: Subtitle,DejaVu Sans,38,&H00EAEAEA,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,220,220,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.20,0:00:03.80,Title,,0,0,0,,{{\\pos(960,455)}}{ass_escape(title)}
Dialogue: 0,0:00:00.45,0:00:03.80,Subtitle,,0,0,0,,{{\\pos(960,585)}}{ass_escape(subtitle)}
"""
    path.write_text(body, encoding="utf-8")


def render_card(job_id: str, job_dir: Path, name: str, title: str, subtitle: str, seconds: float):
    ass = job_dir / f"{name}.ass"
    out = job_dir / f"{name}.mp4"
    title_ass(title, subtitle, ass)
    run(job_id, [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c=0x101512:s=1920x1080:r=30:d={seconds}",
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-t", str(seconds),
        "-vf", f"subtitles={ass.name}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-r", "30", "-video_track_timescale", "90000",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", str(out),
    ], cwd=job_dir)
    return out


def choose_video_filter(width: int, height: int, framing: str):
    if framing == "oxford_call" and width == 1080 and height == 2400:
        return "crop=1046:486:34:957,scale=1920:892:flags=lanczos,pad=1920:1080:0:94:black,fps=30,setsar=1"
    if framing == "fit":
        return "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black,fps=30,setsar=1"
    return (
        "split=2[bg][fg];"
        "[bg]scale=1920:1080:force_original_aspect_ratio=increase,"
        "crop=1920:1080,boxblur=22:2[bg2];"
        "[fg]scale=1920:1080:force_original_aspect_ratio=decrease[fg2];"
        "[bg2][fg2]overlay=(W-w)/2:(H-h)/2,fps=30,setsar=1"
    )


def render_final(job_id: str, video: Path, external_audio: Path | None, req: StartRequest,
                 clips, transcript, translations, job_dir: Path):
    meta = ffprobe(video)
    v = next((s for s in meta["streams"] if s.get("codec_type") == "video"), None)
    if not v:
        raise RuntimeError("No video stream found.")
    vf = choose_video_filter(int(v["width"]), int(v["height"]), req.framing)

    opening_seconds = 4.0 if req.include_title_cards else 0.0
    closing_seconds = 4.0 if req.include_title_cards else 0.0

    cues = build_final_cues(clips, transcript, translations, opening_seconds)
    write_srt(job_dir / "subtitles_en.srt", cues)

    ass = job_dir / "final_overlays.ass"
    write_overlay_ass(
        ass, clips, cues, opening_seconds,
        req.section_comments, req.full_english_subtitles
    )

    clips_dir = job_dir / "clips"
    clips_dir.mkdir(exist_ok=True)
    rendered = []

    for i, clip in enumerate(clips, 1):
        start = float(clip["start"])
        end = float(clip["end"])
        dur = end - start
        out = clips_dir / f"clip_{i:03d}.mp4"

        state_update(
            job_id, stage="render",
            progress=64 + int(20 * i / max(1, len(clips))),
            message=f"Rendering clip {i}/{len(clips)}…"
        )

        if external_audio and req.use_external_audio_in_final:
            # external-audio t=0 corresponds to VIDEO t=audio_offset
            audio_seek = max(0.0, start - req.audio_offset)
            run(job_id, [
                "ffmpeg", "-y",
                "-ss", f"{start:.3f}", "-i", str(video),
                "-ss", f"{audio_seek:.3f}", "-i", str(external_audio),
                "-t", f"{dur:.3f}",
                "-map", "0:v:0", "-map", "1:a:0",
                "-vf", vf,
                "-af", "aresample=48000:async=1:first_pts=0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-r", "30", "-video_track_timescale", "90000",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(out),
            ])
        else:
            run(job_id, [
                "ffmpeg", "-y",
                "-ss", f"{start:.3f}", "-i", str(video),
                "-t", f"{dur:.3f}",
                "-map", "0:v:0", "-map", "0:a:0?",
                "-vf", vf,
                "-af", "aresample=48000:async=1:first_pts=0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-r", "30", "-video_track_timescale", "90000",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(out),
            ])
        rendered.append(out)

    parts = []
    if req.include_title_cards:
        parts.append(render_card(
            job_id, job_dir, "opening",
            "AGRODEV",
            "Expert evidence for climate-smart agricultural decisions",
            opening_seconds
        ))
    parts.extend(rendered)
    if req.include_title_cards:
        parts.append(render_card(
            job_id, job_dir, "closing",
            "WHAT WE LEARNED",
            "Turn complex agricultural data into clear, field-specific actions.",
            closing_seconds
        ))

    concat = job_dir / "concat.txt"
    concat.write_text(
        "".join(f"file '{p.resolve().as_posix()}'\n" for p in parts),
        encoding="utf-8"
    )
    merged = job_dir / "merged.mp4"
    run(job_id, [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
        "-c", "copy", str(merged)
    ])

    final = job_dir / "final_oxford_video.mp4"
    if req.full_english_subtitles or req.section_comments:
        state_update(job_id, stage="subtitles", progress=90, message="Burning full English subtitles…")
        run(job_id, [
            "ffmpeg", "-y", "-i", str(merged),
            "-vf", f"subtitles={ass.name}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart", str(final)
        ], cwd=job_dir)
    else:
        shutil.copy2(merged, final)

    return final


def write_summary(job_dir: Path, analysis, clips):
    lines = ["# Short summary", "", analysis.get("short_summary", "").strip(), "", "## Key points", ""]
    for x in analysis.get("key_points", []):
        lines.append(f"- {x}")
    lines += ["", "## Implications for AgroDev", ""]
    for x in analysis.get("project_implications", []):
        lines.append(f"- {x}")
    lines += ["", "## Selected moments", ""]
    for i, c in enumerate(clips, 1):
        lines.append(
            f"{i}. **{fmt_time(c['start'])} → {fmt_time(c['end'])} — {c['section']}**: "
            f"{c['overlay']}  \n   {c['reason']}"
        )
    (job_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def process(job_id: str, req: StartRequest):
    job_dir = JOBS_DIR / job_id
    try:
        state_update(job_id, status="running", stage="prepare", progress=2, message="Preparing files…")

        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            raise RuntimeError("FFmpeg/ffprobe are missing. Run setup_ubuntu.sh.")

        video = resolve_input(req.video_token, req.video_path, "video")
        if not video:
            raise RuntimeError("Choose a video file or enter its local path.")
        external_audio = resolve_input(req.audio_token, req.audio_path, "audio")

        source_duration = float(ffprobe(video)["format"]["duration"])
        state_update(job_id, source_duration=source_duration)

        transcription_source = external_audio or video
        timeline_offset = req.audio_offset if external_audio else 0.0

        wav = job_dir / "audio_16k_mono.wav"
        state_update(job_id, stage="audio", progress=6, message="Preparing audio for Whisper…")
        extract_whisper_audio(job_id, transcription_source, wav)

        state_update(job_id, stage="transcription", progress=12, message="Transcribing locally with Whisper…")
        transcript = transcribe(job_id, wav, req.whisper_model, job_dir, timeline_offset)
        if not transcript.get("segments"):
            raise RuntimeError("Whisper detected no usable speech.")

        analysis = analyze_transcript(job_id, transcript, req, job_dir)
        candidates = normalize_candidates(analysis.get("candidates", []), source_duration)
        clips = choose_clips(candidates, req.target_minutes * 60)
        if not clips:
            raise RuntimeError("Gemini did not return usable video excerpts.")

        edit_plan = {
            "target_minutes": req.target_minutes,
            "selected_seconds": round(sum(c["end"] - c["start"] for c in clips), 2),
            "clips": clips,
        }
        (job_dir / "edit_plan.json").write_text(
            json.dumps(edit_plan, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        if req.make_summary:
            write_summary(job_dir, analysis, clips)

        if req.full_english_subtitles:
            translations = translate_transcript(job_id, transcript, req, job_dir)
            # Also export English subtitles on the ORIGINAL source-video timeline.
            write_srt(job_dir / "source_subtitles_en.srt", build_source_cues(transcript, translations))
        else:
            translations = {str(i): s["text"] for i, s in enumerate(transcript["segments"])}

        final = render_final(
            job_id, video, external_audio, req, clips, transcript, translations, job_dir
        )

        outputs = {}
        for name in (
            "final_oxford_video.mp4",
            "subtitles_en.srt",
            "source_subtitles_en.srt",
            "summary.md",
            "transcript.txt",
            "transcript.json",
            "edit_plan.json",
            "analysis.json",
            "translations_en.json",
        ):
            p = job_dir / name
            if p.exists():
                outputs[name] = f"/api/download/{job_id}/{name}"

        state_update(
            job_id,
            status="done", stage="done", progress=100, message="Finished.",
            summary_preview=analysis.get("short_summary", ""),
            outputs=outputs,
            final_duration=media_duration(final),
        )

    except Exception as e:
        log(job_id, f"ERROR: {type(e).__name__}: {e}")
        state_update(job_id, status="error", stage="error", message=str(e))


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health():
    return {"ok": True, "ffmpeg": bool(shutil.which("ffmpeg")), "nvidia": gpu_available()}


@app.post("/api/upload")
async def upload(kind: str, file: UploadFile = File(...)):
    if kind not in {"video", "audio"}:
        raise HTTPException(400, "kind must be video or audio")
    token = uuid.uuid4().hex
    safe_name = Path(file.filename or f"{kind}.bin").name
    dest = UPLOADS / f"{token}_{safe_name}"

    with dest.open("wb") as out:
        while True:
            chunk = await file.read(8 * 1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
    await file.close()
    return {"token": token, "name": safe_name, "bytes": dest.stat().st_size}


@app.post("/api/start")
def start(req: StartRequest):
    job_id = uuid.uuid4().hex[:12]
    STATES[job_id] = {
        "job_id": job_id, "status": "queued", "stage": "queued",
        "progress": 0, "message": "Queued.", "logs": [], "created_at": time.time()
    }
    threading.Thread(target=process, args=(job_id, req), daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/status/{job_id}")
def status(job_id: str):
    with LOCK:
        st = STATES.get(job_id)
        if st:
            return dict(st)
    p = JOBS_DIR / job_id / "status.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    raise HTTPException(404, "Job not found")


@app.get("/api/download/{job_id}/{filename}")
def download(job_id: str, filename: str):
    safe = Path(filename).name
    p = JOBS_DIR / job_id / safe
    if not p.exists() or not p.is_file():
        raise HTTPException(404, "File not found")
    return FileResponse(p, filename=safe)
