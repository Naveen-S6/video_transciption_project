# VideoToSRT

A desktop application that transcribes video files into English SRT subtitle files using OpenAI's Whisper speech recognition model. Supports 20+ source languages with automatic translation to English.

![VideoToSRT Interface](resources/interface.png)

## What It Does

- Takes any video file from your computer
- Transcribes the speech using OpenAI Whisper (runs locally, no internet needed after setup)
- Outputs a standard `.srt` subtitle file in English
- Translates non-English audio to English automatically

## Supported Languages

Tamil, Hindi, Telugu, Malayalam, Kannada, Bengali, Marathi, Gujarati, Urdu, Punjabi, English, Spanish, French, German, Italian, Portuguese, Russian, Japanese, Korean, Chinese, Arabic.

## How It Works

| Source Language | Whisper Model | Action |
|----------------|---------------|--------|
| English | `small` (~460 MB) | Transcribes English speech to English text |
| Any other language | `medium` (~1.5 GB) | Translates speech to English text |

The model is downloaded automatically on first use and cached for future runs.

## Quick Start (Easiest)

Just download and run the pre-built exe — no Python or setup required:

1. Download `VideoToSRT.exe` from the `dist/` folder in this repo
2. Double-click to launch
3. Select a video, pick the source language, and click **Transcribe to English SRT**

That's it.

## Developer Setup (Run from Source)

If you want to inspect the code, modify it, or validate what the app does:

### Requirements

- Python 3.8 or higher
- Windows 10/11

### Installation

1. Clone or download this project

2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

3. Run the app:
   ```
   python app.py
   ```

FFmpeg is bundled automatically via `imageio-ffmpeg` — no manual install needed.

### Building the EXE Yourself

```
.\build.bat
```

Or manually:
```
pyinstaller --onefile --windowed --name "VideoToSRT" app.py
```

The exe will be at `dist/VideoToSRT.exe`.

## Usage

1. Launch the app (exe or `python app.py`)
2. Click **Browse** and select a video file (`.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`, `.flv`, `.wmv`, `.m4v`)
3. Select the **source language** of the audio in the video
4. Click **Transcribe to English SRT**
5. Wait for the progress bar to reach 100%
6. The `.srt` file is saved in the same folder as the video, with the same name

### Example

If you select `D:\Videos\interview_tamil.mp4` with source language set to Tamil:
- Output: `D:\Videos\interview_tamil.srt` (English subtitles)

## Project Structure

```
video_transciption_project/
  app.py              # Main application
  build.bat           # Script to build the exe
  requirements.txt    # Python dependencies
  resources/
    interface.png     # App screenshot
  README.md           # This file
```

## Notes

- First run downloads the Whisper model (~460 MB or ~1.5 GB depending on language). Subsequent runs use the cached model.
- Transcription speed depends on your hardware. A 10-minute video typically takes 2-5 minutes on a modern CPU.
- GPU (CUDA) is used automatically if available, which significantly speeds up transcription.
- The `FP16 is not supported on CPU` warning is normal and can be ignored — the app falls back to FP32 automatically.
