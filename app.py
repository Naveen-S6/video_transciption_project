import customtkinter as ctk
from tkinter import filedialog, messagebox
import threading
import os
import sys
import shutil
import subprocess
import json
import numpy as np
import tqdm

# Auto-configure FFmpeg: use system ffmpeg or fall back to imageio_ffmpeg
FFMPEG_CMD = "ffmpeg"
FFPROBE_CMD = "ffprobe"
if not shutil.which("ffmpeg"):
    import imageio_ffmpeg
    _ffmpeg_dir = os.path.dirname(imageio_ffmpeg.get_ffmpeg_exe())
    FFMPEG_CMD = imageio_ffmpeg.get_ffmpeg_exe()
    _probe = os.path.join(_ffmpeg_dir, "ffprobe.exe" if os.name == "nt" else "ffprobe")
    if os.path.isfile(_probe):
        FFPROBE_CMD = _probe

import whisper
import whisper.audio

# Patch whisper's audio loader to use our ffmpeg path
def _patched_load_audio(file, sr=16000):
    cmd = [
        FFMPEG_CMD, "-nostdin", "-threads", "0",
        "-i", file,
        "-f", "s16le", "-ac", "1",
        "-acodec", "pcm_s16le",
        "-ar", str(sr), "-"
    ]
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(out, np.int16).flatten().astype(np.float32) / 32768.0

whisper.audio.load_audio = _patched_load_audio


def get_audio_duration(file_path):
    """Get duration in seconds using ffprobe."""
    try:
        cmd = [
            FFPROBE_CMD, "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            file_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        info = json.loads(result.stdout)
        return float(info["format"]["duration"])
    except Exception:
        return 0


# --- Custom tqdm that reports progress to the GUI ---
_progress_callback = None

class GUIProgressBar(tqdm.tqdm):
    def update(self, n=1):
        super().update(n)
        if _progress_callback and self.total:
            _progress_callback(self.n / self.total)


# --- Theme & Colors ---
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

ACCENT = "#6C63FF"
ACCENT_HOVER = "#5A52D5"
SUCCESS = "#2ECC71"
BG_CARD = "#1E1E2E"
TEXT_DIM = "#8888AA"

# Whisper-supported languages (common subset)
LANGUAGES = {
    "Tamil": "ta",
    "Hindi": "hi",
    "Telugu": "te",
    "Malayalam": "ml",
    "Kannada": "kn",
    "Bengali": "bn",
    "Marathi": "mr",
    "Gujarati": "gu",
    "Urdu": "ur",
    "Punjabi": "pa",
    "English": "en",
    "Spanish": "es",
    "French": "fr",
    "German": "de",
    "Italian": "it",
    "Portuguese": "pt",
    "Russian": "ru",
    "Japanese": "ja",
    "Korean": "ko",
    "Chinese": "zh",
    "Arabic": "ar",
}

VIDEO_FILETYPES = [
    ("Video files", "*.mp4 *.mkv *.avi *.mov *.webm *.flv *.wmv *.m4v"),
    ("All files", "*.*"),
]


def format_timestamp(seconds):
    """Convert seconds to SRT timestamp format: HH:MM:SS,mmm"""
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{millis:03d}"


def segments_to_srt(segments):
    """Convert Whisper segments to SRT formatted string."""
    srt_parts = []
    for i, seg in enumerate(segments, start=1):
        start = format_timestamp(seg["start"])
        end = format_timestamp(seg["end"])
        text = seg["text"].strip()
        srt_parts.append(f"{i}\n{start} --> {end}\n{text}\n")
    return "\n".join(srt_parts)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VideoToSRT")
        self.geometry("620x480")
        self.resizable(False, False)

        self.video_path = ""
        self.is_running = False

        self._build_ui()

    def _build_ui(self):
        # --- Header ---
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(24, 4))

        ctk.CTkLabel(
            header,
            text="VideoToSRT",
            font=ctk.CTkFont(size=26, weight="bold"),
        ).pack(anchor="w")

        ctk.CTkLabel(
            header,
            text="Transcribe any video to English subtitles",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_DIM,
        ).pack(anchor="w", pady=(2, 0))

        # --- File Card ---
        file_card = ctk.CTkFrame(self, corner_radius=12, fg_color=BG_CARD)
        file_card.pack(fill="x", padx=28, pady=(16, 8))

        ctk.CTkLabel(
            file_card,
            text="VIDEO FILE",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=TEXT_DIM,
        ).pack(anchor="w", padx=16, pady=(14, 6))

        file_row = ctk.CTkFrame(file_card, fg_color="transparent")
        file_row.pack(fill="x", padx=16, pady=(0, 14))

        self.file_label = ctk.CTkLabel(
            file_row,
            text="No file selected",
            font=ctk.CTkFont(size=13),
            text_color="#AAAACC",
            anchor="w",
        )
        self.file_label.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            file_row,
            text="Browse",
            width=90,
            height=32,
            corner_radius=8,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            command=self._browse_file,
        ).pack(side="right")

        # --- Settings Card ---
        settings_card = ctk.CTkFrame(self, corner_radius=12, fg_color=BG_CARD)
        settings_card.pack(fill="x", padx=28, pady=8)

        ctk.CTkLabel(
            settings_card,
            text="SOURCE LANGUAGE",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=TEXT_DIM,
        ).pack(anchor="w", padx=16, pady=(14, 6))

        lang_row = ctk.CTkFrame(settings_card, fg_color="transparent")
        lang_row.pack(fill="x", padx=16, pady=(0, 14))

        self.lang_dropdown = ctk.CTkOptionMenu(
            lang_row,
            values=list(LANGUAGES.keys()),
            width=200,
            height=32,
            corner_radius=8,
            fg_color="#2A2A3E",
            button_color=ACCENT,
            button_hover_color=ACCENT_HOVER,
            dropdown_fg_color="#2A2A3E",
        )
        self.lang_dropdown.set("Tamil")
        self.lang_dropdown.pack(side="left")

        self.model_hint = ctk.CTkLabel(
            lang_row,
            text="medium model  ~1.5 GB",
            font=ctk.CTkFont(size=11),
            text_color=TEXT_DIM,
        )
        self.model_hint.pack(side="left", padx=(14, 0))

        # Update hint when language changes
        self.lang_dropdown.configure(command=self._on_language_change)

        # --- Progress Card ---
        progress_card = ctk.CTkFrame(self, corner_radius=12, fg_color=BG_CARD)
        progress_card.pack(fill="x", padx=28, pady=8)

        progress_inner = ctk.CTkFrame(progress_card, fg_color="transparent")
        progress_inner.pack(fill="x", padx=16, pady=14)

        # Progress bar row with percentage
        progress_row = ctk.CTkFrame(progress_inner, fg_color="transparent")
        progress_row.pack(fill="x")

        self.progress = ctk.CTkProgressBar(
            progress_row,
            height=6,
            corner_radius=3,
            fg_color="#2A2A3E",
            progress_color=ACCENT,
        )
        self.progress.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.progress.set(0)

        self.percent_label = ctk.CTkLabel(
            progress_row,
            text="0%",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=ACCENT,
            width=45,
        )
        self.percent_label.pack(side="right")

        self.status_label = ctk.CTkLabel(
            progress_inner,
            text="Ready",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_DIM,
            anchor="w",
        )
        self.status_label.pack(anchor="w", pady=(8, 0))

        # --- Transcribe Button ---
        self.btn_transcribe = ctk.CTkButton(
            self,
            text="Transcribe to English SRT",
            height=44,
            corner_radius=10,
            font=ctk.CTkFont(size=15, weight="bold"),
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            command=self._start_transcription,
        )
        self.btn_transcribe.pack(fill="x", padx=28, pady=(12, 24))

    def _on_language_change(self, lang_name):
        if LANGUAGES.get(lang_name) == "en":
            self.model_hint.configure(text="small model  ~460 MB")
        else:
            self.model_hint.configure(text="medium model  ~1.5 GB")

    def _browse_file(self):
        path = filedialog.askopenfilename(title="Select a video file", filetypes=VIDEO_FILETYPES)
        if path:
            self.video_path = path
            name = os.path.basename(path)
            display = name if len(name) <= 50 else name[:47] + "..."
            self.file_label.configure(text=display, text_color="#FFFFFF")

    def _update_progress(self, fraction):
        """Called from the background thread via the tqdm hook."""
        pct = min(int(fraction * 100), 100)
        self.after(0, lambda: self.progress.set(fraction))
        self.after(0, lambda: self.percent_label.configure(text=f"{pct}%"))

    def _start_transcription(self):
        if not self.video_path:
            messagebox.showwarning("No file", "Please select a video file first.")
            return
        if not os.path.isfile(self.video_path):
            messagebox.showerror("File not found", f"Cannot find:\n{self.video_path}")
            return
        if self.is_running:
            return

        self.is_running = True
        self.btn_transcribe.configure(state="disabled", fg_color="#444466")
        self.progress.set(0)
        self.percent_label.configure(text="0%")

        thread = threading.Thread(target=self._transcribe, daemon=True)
        thread.start()

    def _transcribe(self):
        global _progress_callback
        try:
            lang_name = self.lang_dropdown.get()
            lang_code = LANGUAGES.get(lang_name, "en")
            is_english = lang_code == "en"

            model_name = "small" if is_english else "medium"
            task = "transcribe" if is_english else "translate"

            # Step 1: Load model (10% of progress)
            self._set_status(
                f"Loading {model_name} model (first run downloads ~{'460 MB' if is_english else '1.5 GB'})..."
            )
            self._update_progress(0.05)
            model = whisper.load_model(model_name)
            self._update_progress(0.10)

            # Step 2: Transcribe with progress tracking
            self._set_status(
                f"Transcribing {'(English)' if is_english else f'({lang_name} -> English)'}..."
            )

            # Patch tqdm.tqdm globally — whisper uses the same module object
            _progress_callback = lambda frac: self._update_progress(0.10 + frac * 0.85)
            _original_tqdm_class = tqdm.tqdm
            tqdm.tqdm = GUIProgressBar

            try:
                result = model.transcribe(self.video_path, language=lang_code, task=task)
            finally:
                tqdm.tqdm = _original_tqdm_class
                _progress_callback = None

            # Step 3: Save SRT (final 5%)
            self._update_progress(0.95)
            self._set_status("Generating SRT file...")

            srt_content = segments_to_srt(result["segments"])

            base, _ = os.path.splitext(self.video_path)
            srt_path = base + ".srt"
            with open(srt_path, "w", encoding="utf-8") as f:
                f.write(srt_content)

            self._update_progress(1.0)
            self._set_status(f"Done! Saved: {os.path.basename(srt_path)}")
            self.after(0, lambda: self._show_success(srt_path))

        except Exception as e:
            err_msg = str(e)
            self._set_status("Error occurred.")
            self.after(0, lambda: messagebox.showerror("Error", err_msg))

        finally:
            _progress_callback = None
            self.after(0, self._finish)

    def _show_success(self, srt_path):
        self.progress.configure(progress_color=SUCCESS)
        self.percent_label.configure(text_color=SUCCESS)
        self.status_label.configure(text_color=SUCCESS)
        messagebox.showinfo("Success", f"SRT file saved to:\n{srt_path}")

    def _set_status(self, text):
        self.after(0, lambda: self.status_label.configure(text=text, text_color=TEXT_DIM))

    def _finish(self):
        self.is_running = False
        self.progress.configure(progress_color=ACCENT)
        self.progress.set(0)
        self.percent_label.configure(text="0%", text_color=ACCENT)
        self.btn_transcribe.configure(state="normal", fg_color=ACCENT)


if __name__ == "__main__":
    app = App()
    app.mainloop()
