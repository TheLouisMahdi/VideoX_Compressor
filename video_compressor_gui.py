import sys
import os
import shutil
import subprocess
import threading
import re
import json
import platform
import time
import queue
import math
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed


# ==========================================================
# WINDOWS SUBPROCESS NO-CONSOLE HELPERS
# Prevent FFmpeg / FFprobe from opening a visible CMD window.
# ==========================================================

if os.name == "nt":
    CREATE_NO_WINDOW = 0x08000000
else:
    CREATE_NO_WINDOW = 0


def get_hidden_startupinfo():
    if os.name != "nt":
        return None

    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = 0
    return startupinfo


def run_hidden(cmd, **kwargs):
    if os.name == "nt":
        kwargs.setdefault("creationflags", CREATE_NO_WINDOW)
        kwargs.setdefault("startupinfo", get_hidden_startupinfo())
    return subprocess.run(cmd, **kwargs)


def popen_hidden(cmd, **kwargs):
    if os.name == "nt":
        kwargs.setdefault("creationflags", CREATE_NO_WINDOW)
        kwargs.setdefault("startupinfo", get_hidden_startupinfo())
    return subprocess.Popen(cmd, **kwargs)


import tkinter as tk
from tkinter import filedialog, messagebox, ttk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except Exception:
    DND_FILES = None
    TkinterDnD = None
    DND_AVAILABLE = False

# ==========================================================
# APP INFO
# ==========================================================

APP_NAME = "VideoX Compressor"
APP_VERSION = "v1.4.4"


# ==========================================================
# GENERAL SETTINGS
# ==========================================================

VALID_EXTENSIONS = (
    ".mp4", ".mkv", ".mov", ".avi", ".webm",
    ".flv", ".wmv", ".m4v", ".3gp", ".mpeg",
    ".mpg", ".ts", ".mts", ".m2ts"
)

OUTPUT_FORMATS = ("mp4", "mkv", "mov", "webm", "avi")
GPU_PREFERENCE_VALUES = ("Auto Best Available", "NVIDIA NVENC", "Intel QSV", "AMD AMF", "CPU Only")

UI_MODE_VALUES = ("Simple", "Advanced")

SIMPLE_LEVELS = [
    {
        "key": "High Quality",
        "en": "High Quality",
        "fa": "کیفیت بالا",
        "description_en": "Best simple choice when quality matters more than minimum size.",
        "description_fa": "بهترین انتخاب ساده وقتی کیفیت مهم‌تر از کمترین حجم است.",
        "settings": {
            "preset": "Recorded Class / Screen Recording",
            "workers": "1",
            "height": "1080",
            "fps": "30",
            "output_format": "mp4",
            "performance_mode": "Stable",
            "processing_strategy": "Auto Balanced",
            "hardware_preference": "Auto Best Available",
            "general_safe_mode": "On",
            "hardware_decode": "Off",
            "gpu_quality": "28",
            "cpu_crf": "24",
            "audio_bitrate": "64k",
            "audio_channels": "2",
        },
    },
    {
        "key": "Medium",
        "en": "Medium",
        "fa": "متوسط",
        "description_en": "Balanced size and quality for normal users.",
        "description_fa": "تعادل مناسب بین حجم و کیفیت برای بیشتر کاربران.",
        "settings": {
            "preset": "Recorded Class / Screen Recording",
            "workers": "1",
            "height": "720",
            "fps": "30",
            "output_format": "mp4",
            "performance_mode": "Stable",
            "processing_strategy": "Auto Balanced",
            "hardware_preference": "Auto Best Available",
            "general_safe_mode": "On",
            "hardware_decode": "Off",
            "gpu_quality": "32",
            "cpu_crf": "30",
            "audio_bitrate": "64k",
            "audio_channels": "1",
        },
    },
    {
        "key": "Compressed",
        "en": "Compressed",
        "fa": "فشرده",
        "description_en": "Smaller output while keeping quality acceptable for classes and tutorials.",
        "description_fa": "خروجی کم‌حجم‌تر با کیفیت قابل قبول برای کلاس و آموزش.",
        "settings": {
            "preset": "Recorded Class / Screen Recording",
            "workers": "1",
            "height": "720",
            "fps": "25",
            "output_format": "mp4",
            "performance_mode": "Stable",
            "processing_strategy": "Auto Balanced",
            "hardware_preference": "Auto Best Available",
            "general_safe_mode": "On",
            "hardware_decode": "Off",
            "gpu_quality": "35",
            "cpu_crf": "34",
            "audio_bitrate": "32k",
            "audio_channels": "1",
        },
    },
    {
        "key": "Very Compressed",
        "en": "Very Compressed",
        "fa": "خیلی فشرده",
        "description_en": "Stronger compression for low-motion videos. Quality risk is moderate.",
        "description_fa": "فشرده‌سازی قوی‌تر برای ویدیوهای کم‌تحرک. ریسک افت کیفیت متوسط است.",
        "settings": {
            "preset": "Recorded Class / Screen Recording",
            "workers": "1",
            "height": "720",
            "fps": "25",
            "output_format": "mp4",
            "performance_mode": "Stable",
            "processing_strategy": "Auto Balanced",
            "hardware_preference": "Auto Best Available",
            "general_safe_mode": "On",
            "hardware_decode": "Off",
            "gpu_quality": "38",
            "cpu_crf": "36",
            "audio_bitrate": "32k",
            "audio_channels": "1",
        },
    },
    {
        "key": "Very Very Compressed",
        "en": "Very Very Compressed (quality loss)",
        "fa": "خیلی خیلی فشرده (با افت کیفیت)",
        "description_en": "Aggressive compression. Visible quality loss may happen.",
        "description_fa": "فشرده‌سازی تهاجمی. احتمال افت کیفیت قابل مشاهده وجود دارد.",
        "settings": {
            "preset": "Recorded Class / Screen Recording",
            "workers": "1",
            "height": "720",
            "fps": "24",
            "output_format": "mp4",
            "performance_mode": "Stable",
            "processing_strategy": "Auto Balanced",
            "hardware_preference": "Auto Best Available",
            "general_safe_mode": "On",
            "hardware_decode": "Off",
            "gpu_quality": "42",
            "cpu_crf": "40",
            "audio_bitrate": "24k",
            "audio_channels": "1",
        },
    },
    {
        "key": "Maximum Compression",
        "en": "Maximum Compression",
        "fa": "فشرده‌ترین حالت ممکن",
        "description_en": "Smallest-size simple mode. Quality loss is expected on many videos.",
        "description_fa": "کم‌حجم‌ترین حالت ساده. در بسیاری از ویدیوها افت کیفیت قابل انتظار است.",
        "settings": {
            "preset": "Recorded Class / Screen Recording",
            "workers": "1",
            "height": "720",
            "fps": "24",
            "output_format": "mp4",
            "performance_mode": "Stable",
            "processing_strategy": "Auto Balanced",
            "hardware_preference": "Auto Best Available",
            "general_safe_mode": "On",
            "hardware_decode": "Off",
            "gpu_quality": "45",
            "cpu_crf": "45",
            "audio_bitrate": "16k",
            "audio_channels": "1",
        },
    },
]


PRESETS = {
    "Recorded Class / Screen Recording": {
        "workers": "1",
        "height": "720",
        "fps": "24",
        "output_format": "mp4",
        "performance_mode": "Stable",
        "processing_strategy": "Auto Balanced",
        "hardware_preference": "Auto Best Available",
        "general_safe_mode": "On",
        "hardware_decode": "Off",
        "gpu_quality": "32",
        "cpu_crf": "30",
        "audio_bitrate": "32k",
        "audio_channels": "1"
    },
    "Balanced": {
        "workers": "1",
        "height": "1080",
        "fps": "0",
        "output_format": "mp4",
        "performance_mode": "Stable",
        "processing_strategy": "Auto Balanced",
        "hardware_preference": "Auto Best Available",
        "general_safe_mode": "On",
        "hardware_decode": "Off",
        "gpu_quality": "30",
        "cpu_crf": "28",
        "audio_bitrate": "64k",
        "audio_channels": "2"
    },
    "Gaming / High Motion": {
        "workers": "1",
        "height": "1080",
        "fps": "0",
        "output_format": "mp4",
        "performance_mode": "Stable",
        "processing_strategy": "Auto Balanced",
        "hardware_preference": "Auto Best Available",
        "general_safe_mode": "On",
        "hardware_decode": "Off",
        "gpu_quality": "28",
        "cpu_crf": "25",
        "audio_bitrate": "64k",
        "audio_channels": "2"
    },
    "Movie / Cinematic": {
        "workers": "1",
        "height": "1080",
        "fps": "0",
        "output_format": "mp4",
        "performance_mode": "Stable",
        "processing_strategy": "Auto Balanced",
        "hardware_preference": "Auto Best Available",
        "general_safe_mode": "On",
        "hardware_decode": "Off",
        "gpu_quality": "27",
        "cpu_crf": "24",
        "audio_bitrate": "96k",
        "audio_channels": "2"
    },
    "Social Media / Ultra Small": {
        "workers": "1",
        "height": "480",
        "fps": "24",
        "output_format": "mp4",
        "performance_mode": "Stable",
        "processing_strategy": "Auto Balanced",
        "hardware_preference": "Auto Best Available",
        "general_safe_mode": "On",
        "hardware_decode": "Off",
        "gpu_quality": "35",
        "cpu_crf": "33",
        "audio_bitrate": "24k",
        "audio_channels": "1"
    },
    "Custom": None
}


# ==========================================================
# LANGUAGE TEXTS
# Log and error details are always English by design.
# ==========================================================

TEXTS = {
    "fa": {
        "app_title": "VideoX Compressor",
        "app_subtitle": "نسخه آزمایشی؛ مناسب کلاس، آموزش و ضبط صفحه",

        "settings_title": "تنظیمات VideoX Compressor",
        "input_videos": "ویدیوهای ورودی",
        "select_videos": "انتخاب ویدیو",
        "drag_drop_hint": "برای افزودن سریع، ویدیوها را اینجا رها کنید.",
        "no_files": "هیچ فایلی انتخاب نشده است.",
        "files_selected": "فایل انتخاب شده است.",
        "selected_files_title": "لیست فایل‌های انتخاب‌شده",
        "remove_file": "حذف",
        "file_queue_hint": "فایل‌های ورودی اینجا نمایش داده می‌شوند. برای حذف هر فایل از ورودی، روی ضربدر کنار آن بزنید.",
        "output_folder": "پوشه خروجی",
        "browse": "انتخاب مسیر",
        "compression_settings": "تنظیمات فشرده‌سازی",
        "interface_mode": "حالت رابط کاربری",
        "simple_mode": "ساده",
        "advanced_mode": "حرفه‌ای",
        "simple_compression_level": "سطح فشرده‌سازی",
        "simple_compression_hint": "برای کاربر عمومی فقط یک سطح انتخاب کنید؛ بقیه تنظیمات به‌صورت خودکار اعمال می‌شود.",
        "simple_mode_note": "حالت ساده برای کاربر عمومی است. فقط سطح فشرده‌سازی را انتخاب کنید. برای تنظیمات کامل، حالت حرفه‌ای را فعال کنید.",
        "simple_applied_settings": "تنظیمات خودکار این حالت",
        "simple_fast_mode": "حالت سریع؛ استفاده از GPU / موازی‌سازی",
        "simple_fast_hint": "اگر روشن باشد برنامه در حالت ساده مسیر GPU و پردازش سریع‌تر را ترجیح می‌دهد. اگر خاموش باشد فشرده‌سازی ساده با CPU انجام می‌شود. در هر دو حالت برنامه از بزرگ‌کردن ویدیوهای کوچک جلوگیری می‌کند.",

        "preset": "Preset",
        "workers": "Workers",
        "height": "Height",
        "fps": "FPS",
        "output_format": "Output Format",
        "performance_mode": "Performance Mode",
        "processing_strategy": "Processing Strategy",
        "hardware_preference": "GPU Preference",
        "general_safe_mode": "General Safe Mode",
        "hardware_decode": "Hardware Decode",
        "gpu_quality": "GPU Quality",
        "cpu_crf": "CPU CRF",
        "audio_bitrate": "Audio Bitrate",
        "audio_channels": "Audio Channels",

        "preset_hint": "نوع ویدیو را انتخاب کنید. تنظیمات پیشنهادی اعمال می‌شود؛ همچنان قابل تغییر است.",
        "workers_hint": "تعداد پردازش همزمان. در نسخه آزمایشی مقدار 1 پایدارتر است.",
        "height_hint": "ارتفاع خروجی. مقدارهای رایج: 1080، 720 و 480.",
        "fps_hint": "نرخ فریم. مقدار 0 یعنی حفظ نرخ فریم اصلی.",
        "output_format_hint": "فرمت خروجی. برای استفاده عمومی، mp4 پیشنهاد می‌شود.",
        "performance_mode_hint": "Stable امن‌ترین حالت است و معمولاً یک پردازش سخت‌افزاری را همزمان اجرا می‌کند. High Throughput ممکن است تا ۲ پردازش همزمان اجرا کند؛ کیفیت یا سرعت یک فایل تکی را مستقیم زیاد نمی‌کند.",
        "processing_strategy_hint": "Auto Balanced برای بیشتر کاربران مناسب است. Maximum Hardware Acceleration بیشتر وقتی معنی دارد که NVIDIA انتخاب شده و Hardware Decode روی Aggressive باشد. CPU Only پردازش GPU را غیرفعال می‌کند.",
        "hardware_preference_hint": "برای لپتاپ‌های دو گرافیکه انتخاب کنید برنامه کدام مسیر را ترجیح دهد: Auto، NVIDIA، Intel، AMD یا CPU Only. اگر مسیر انتخاب‌شده کار نکند، برنامه با CPU ادامه می‌دهد.",
        "general_safe_mode_hint": "برای انتشار عمومی روشن باشد. اگر خطا رخ دهد، برنامه اطلاعات عیب‌یابی را داخل فایل لاگ ذخیره می‌کند.",
        "hardware_decode_hint": "Off امن‌ترین حالت است و همچنان اجازه GPU Encode می‌دهد. Auto تلاش می‌کند Decode را سخت‌افزاری کند. Aggressive برای NVIDIA، Decode و Scale را با CUDA تست می‌کند و اگر خطا بدهد امن‌تر retry می‌شود.",
        "format_help": "راهنما: خروجی MP4، MKV و MOV در صورت پاس شدن تست واقعی می‌توانند با NVIDIA/Intel/AMD GPU Encode شوند. خروجی WEBM معمولاً با CPU انجام می‌شود.",
        "gpu_quality_hint": "کیفیت حالت GPU. عدد کمتر یعنی کیفیت بیشتر.",
        "cpu_crf_hint": "کیفیت حالت CPU. عدد کمتر یعنی کیفیت بیشتر.",
        "audio_bitrate_hint": "کیفیت صدا. مقدارهای رایج: 32k، 64k و 96k.",
        "audio_channels_hint": "تعداد کانال صدا. مقدار 1 یعنی مونو و مقدار 2 یعنی استریو.",

        "gpu_checking": "در حال بررسی وضعیت GPU...",
        "gpu_ok": "شتاب‌دهی GPU فعال است. NVIDIA NVENC قابل استفاده است.",
        "gpu_no": "شتاب‌دهی GPU فعال نیست. پردازش با CPU انجام می‌شود.",
        "ffmpeg_missing": "FFmpeg پیدا نشد. پوشه ffmpeg باید کنار برنامه باشد.",

        "start": "شروع فشرده‌سازی",
        "cancel": "توقف",
        "clear_log": "پاک کردن لاگ",
        "save_log": "ذخیره لاگ",
        "open_output": "باز کردن خروجی",
        "gpu_diagnostics": "عیب‌یابی GPU",
        "open_logs": "باز کردن لاگ‌ها",
        "export_bug_report": "ساخت گزارش خطا",
        "log": "Log",

        "error": "Error",
        "done": "Done",
        "busy": "Compression is already running.",
        "no_input": "No input videos selected.",
        "settings_invalid": "Invalid settings. Please check values.",
        "finished": "Compression finished.",
        "cancelled": "Compression cancelled.",

        "by": "Designed and developed by The Louis Mahdi"
    },

    "en": {
        "app_title": "VideoX Compressor",
        "app_subtitle": "Beta version - optimized for recorded classes, tutorials and screen recordings",

        "settings_title": "VideoX Compressor Settings",
        "input_videos": "Input Videos",
        "select_videos": "Select Videos",
        "drag_drop_hint": "Drag and drop video files here.",
        "no_files": "No files selected.",
        "files_selected": "files selected.",
        "selected_files_title": "Selected Files",
        "remove_file": "Remove",
        "file_queue_hint": "Input files are shown here. Click the X button next to a file to remove it before compression.",
        "output_folder": "Output Folder",
        "browse": "Browse",
        "compression_settings": "Compression Settings",
        "interface_mode": "Interface Mode",
        "simple_mode": "Simple",
        "advanced_mode": "Advanced",
        "simple_compression_level": "Compression Level",
        "simple_compression_hint": "For normal users, choose only one compression level; other settings are applied automatically.",
        "simple_mode_note": "Simple mode is for normal users. Choose only the compression level. Switch to Advanced for full control.",
        "simple_applied_settings": "Automatic settings for this level",
        "simple_fast_mode": "Fast mode: use GPU / parallel processing",
        "simple_fast_hint": "When enabled, Simple Mode prefers GPU and faster parallel processing. When disabled, Simple Mode uses CPU-only compression. In both modes, VideoX avoids upscaling smaller source videos.",

        "preset": "Preset",
        "workers": "Workers",
        "height": "Height",
        "fps": "FPS",
        "output_format": "Output Format",
        "performance_mode": "Performance Mode",
        "processing_strategy": "Processing Strategy",
        "hardware_preference": "GPU Preference",
        "general_safe_mode": "General Safe Mode",
        "hardware_decode": "Hardware Decode",
        "gpu_quality": "GPU Quality",
        "cpu_crf": "CPU CRF",
        "audio_bitrate": "Audio Bitrate",
        "audio_channels": "Audio Channels",

        "preset_hint": "Choose a video type. Suggested settings will be applied but remain editable.",
        "workers_hint": "Number of videos processed at the same time. In Beta, 1 is the most stable value.",
        "height_hint": "Output video height. Common values: 1080, 720 and 480.",
        "fps_hint": "Output frame rate. 0 means keep original FPS.",
        "output_format_hint": "Output file format. mp4 is recommended for general use.",
        "performance_mode_hint": "Stable is safest and processes one hardware job at a time. High Throughput may process up to 2 hardware jobs in parallel; it does not increase quality or single-file speed.",
        "processing_strategy_hint": "Auto Balanced is recommended. Maximum Hardware Acceleration mainly affects NVIDIA when Hardware Decode is Aggressive. CPU Only disables GPU encoding.",
        "hardware_preference_hint": "For dual-GPU laptops, choose which path VideoX should prefer: Auto, NVIDIA, Intel, AMD or CPU Only. If the selected path fails, the app falls back to CPU.",
        "general_safe_mode_hint": "Recommended for public release. If an error happens, the app saves a detailed diagnostic log file automatically.",
        "hardware_decode_hint": "Off is safest and still allows GPU encoding. Auto tries hardware decoding. Aggressive enables NVIDIA CUDA decode/scale when possible and may retry safely if it fails.",
        "format_help": "Guide: MP4, MKV and MOV can use GPU encoding if a tested NVIDIA/Intel/AMD encoder is available. WEBM usually uses CPU.",
        "gpu_quality_hint": "GPU mode quality. Lower number means better quality.",
        "cpu_crf_hint": "CPU mode quality. Lower number means better quality.",
        "audio_bitrate_hint": "Output audio quality. Common values: 32k, 64k and 96k.",
        "audio_channels_hint": "Audio channels. 1 means mono and 2 means stereo.",

        "gpu_checking": "Checking GPU status...",
        "gpu_ok": "GPU acceleration is active. NVIDIA NVENC is available.",
        "gpu_no": "GPU acceleration is not active. CPU mode will be used.",
        "ffmpeg_missing": "FFmpeg was not found. The ffmpeg folder must be next to the app.",

        "start": "Start Compress",
        "cancel": "Cancel",
        "clear_log": "Clear Log",
        "save_log": "Save Log",
        "open_output": "Open Output",
        "gpu_diagnostics": "GPU Diagnostics",
        "open_logs": "Open Logs",
        "export_bug_report": "Export Bug Report",
        "log": "Log",

        "error": "Error",
        "done": "Done",
        "busy": "Compression is already running.",
        "no_input": "No input videos selected.",
        "settings_invalid": "Invalid settings. Please check numbers and values.",
        "finished": "Compression finished.",
        "cancelled": "Compression cancelled.",

        "by": "Designed and developed by The Louis Mahdi"
    }
}


# ==========================================================
# PATHS
# ==========================================================

def app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = app_dir()
DEFAULT_OUTPUT_DIR = BASE_DIR / "videos_output"

# FFmpeg profiles:
# - modern: preferred build for current systems and updated GPU drivers
# - legacy-nvidia: optional fallback for older NVIDIA drivers where modern NVENC fails
# - classic: backward-compatible path used by older VideoX packages
LOCAL_FFMPEG_MODERN = BASE_DIR / "ffmpeg" / "modern" / "bin" / "ffmpeg.exe"
LOCAL_FFPROBE_MODERN = BASE_DIR / "ffmpeg" / "modern" / "bin" / "ffprobe.exe"
LOCAL_FFMPEG_LEGACY_NVIDIA = BASE_DIR / "ffmpeg" / "legacy-nvidia" / "bin" / "ffmpeg.exe"
LOCAL_FFPROBE_LEGACY_NVIDIA = BASE_DIR / "ffmpeg" / "legacy-nvidia" / "bin" / "ffprobe.exe"
LOCAL_FFMPEG_CLASSIC = BASE_DIR / "ffmpeg" / "bin" / "ffmpeg.exe"
LOCAL_FFPROBE_CLASSIC = BASE_DIR / "ffmpeg" / "bin" / "ffprobe.exe"

# Kept for compatibility with older internal references.
LOCAL_FFMPEG = LOCAL_FFMPEG_CLASSIC

DEFAULT_OUTPUT_DIR.mkdir(exist_ok=True)


def get_appdata_dir():
    local_appdata = os.getenv("LOCALAPPDATA")
    if local_appdata:
        path = Path(local_appdata) / "TheLouisMahdi" / "VideoXCompressor"
    else:
        path = BASE_DIR / "app_data"
    path.mkdir(parents=True, exist_ok=True)
    return path


APPDATA_DIR = get_appdata_dir()
SETTINGS_PATH = APPDATA_DIR / "settings.json"
LOGS_DIR = APPDATA_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)


def cleanup_previous_logs():
    """
    Keep log storage under control without deleting useful recent logs.

    Previous beta behavior deleted all old logs at the start of every session.
    This hotfix keeps recent reports, so users can still send diagnostics after a failed run.
    """
    try:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)

        patterns = [
            "videox_auto_log_*.txt",
            "videox_session_*.txt",
            "videox_bug_report_*.txt",
        ]

        files = []
        for pattern in patterns:
            files.extend([p for p in LOGS_DIR.glob(pattern) if p.is_file()])

        # Keep the newest logs and remove only older extras.
        files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        max_keep = 20

        for file_path in files[max_keep:]:
            try:
                file_path.unlink()
            except Exception:
                pass
    except Exception:
        pass


def safe_delete_file(path):
    """
    Delete a partial/corrupted output file safely.
    """
    try:
        path = Path(path)
        if path.exists() and path.is_file():
            path.unlink()
            return True
    except Exception:
        pass
    return False


def is_valid_output_video(ffprobe_path, output_path):
    """
    Basic output validation.
    If FFmpeg was interrupted or failed, a container file may still exist but be broken.
    This checks whether ffprobe can read a real duration and at least one video stream.
    """
    try:
        output_path = Path(output_path)

        if not output_path.exists():
            return False, "Output file was not created."

        if output_path.stat().st_size <= 1024:
            return False, "Output file is too small and is probably incomplete."

        info = get_video_info(ffprobe_path, output_path)

        if not info.get("duration") or info.get("duration") <= 0:
            return False, "Output file has no readable duration."

        if not info.get("width") or not info.get("height"):
            return False, "Output file has no readable video stream."

        return True, "Output file is valid."

    except Exception as e:
        return False, f"Output validation failed: {e}"


# ==========================================================
# SETTINGS STORAGE
# ==========================================================

def load_user_settings():
    defaults = {
        "language": "fa",
        "ui_mode": "Advanced",
        "simple_level": "Medium",
        "simple_fast_mode": "On",
        "preset": "Recorded Class / Screen Recording",
        "workers": "1",
        "height": "720",
        "fps": "24",
        "output_format": "mp4",
        "performance_mode": "Stable",
        "processing_strategy": "Auto Balanced",
        "hardware_preference": "Auto Best Available",
        "general_safe_mode": "On",
        "hardware_decode": "Off",
        "gpu_quality": "32",
        "cpu_crf": "30",
        "audio_bitrate": "32k",
        "audio_channels": "1",
        "output_folder": str(DEFAULT_OUTPUT_DIR),
        "window_geometry": "1120x840"
    }

    if not SETTINGS_PATH.exists():
        return defaults

    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        defaults.update(data)
        return defaults
    except Exception:
        return defaults


def save_user_settings(data):
    try:
        SETTINGS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


# ==========================================================
# FFMPEG FUNCTIONS
# ==========================================================

def find_ffmpeg():
    """
    Return the primary FFmpeg path.
    Prefer the modern profile, then the old classic package layout, then system FFmpeg.
    """
    if LOCAL_FFMPEG_MODERN.exists():
        return str(LOCAL_FFMPEG_MODERN)

    if LOCAL_FFMPEG_CLASSIC.exists():
        return str(LOCAL_FFMPEG_CLASSIC)

    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg

    return None


def find_legacy_nvidia_ffmpeg():
    """
    Optional NVIDIA legacy FFmpeg profile.
    Used only when an NVIDIA GPU exists but modern NVENC fails at runtime.
    """
    if LOCAL_FFMPEG_LEGACY_NVIDIA.exists():
        return str(LOCAL_FFMPEG_LEGACY_NVIDIA)
    return None


def get_ffmpeg_profile_name(ffmpeg_path):
    try:
        p = Path(ffmpeg_path).resolve()

        if LOCAL_FFMPEG_MODERN.exists() and p == LOCAL_FFMPEG_MODERN.resolve():
            return "modern"

        if LOCAL_FFMPEG_LEGACY_NVIDIA.exists() and p == LOCAL_FFMPEG_LEGACY_NVIDIA.resolve():
            return "legacy-nvidia"

        if LOCAL_FFMPEG_CLASSIC.exists() and p == LOCAL_FFMPEG_CLASSIC.resolve():
            return "classic"
    except Exception:
        pass

    return "system/custom"


def find_ffprobe(ffmpeg_path=None):
    """
    Prefer ffprobe beside the selected FFmpeg.
    """
    if ffmpeg_path:
        candidate = Path(ffmpeg_path).with_name("ffprobe.exe")
        if candidate.exists():
            return str(candidate)

    if LOCAL_FFPROBE_MODERN.exists():
        return str(LOCAL_FFPROBE_MODERN)

    if LOCAL_FFPROBE_CLASSIC.exists():
        return str(LOCAL_FFPROBE_CLASSIC)

    system_ffprobe = shutil.which("ffprobe")
    if system_ffprobe:
        return system_ffprobe

    return None


def find_legacy_nvidia_ffprobe():
    if LOCAL_FFPROBE_LEGACY_NVIDIA.exists():
        return str(LOCAL_FFPROBE_LEGACY_NVIDIA)

    legacy_ffmpeg = find_legacy_nvidia_ffmpeg()
    if legacy_ffmpeg:
        candidate = Path(legacy_ffmpeg).with_name("ffprobe.exe")
        if candidate.exists():
            return str(candidate)

    return None


def parse_driver_version(version_text):
    try:
        match = re.search(r"(\d+(?:\.\d+)?)", str(version_text))
        if not match:
            return None
        return float(match.group(1))
    except Exception:
        return None


def get_nvidia_driver_report():
    """
    Return NVIDIA driver diagnostics.
    level:
    - not_detected
    - unknown
    - current
    - old
    - very_old
    """
    report = {
        "detected": False,
        "name": None,
        "driver_version": None,
        "driver_number": None,
        "level": "not_detected",
        "message": "NVIDIA GPU was not detected by nvidia-smi."
    }

    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return report

    try:
        result = run_hidden(
            [
                nvidia_smi,
                "--query-gpu=name,driver_version",
                "--format=csv,noheader"
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=15
        )

        raw = (result.stdout or result.stderr or "").strip()
        if not raw:
            report["message"] = "nvidia-smi returned no NVIDIA data."
            return report

        first_line = raw.splitlines()[0]
        parts = [p.strip() for p in first_line.split(",")]
        name = parts[0] if parts else "NVIDIA GPU"
        driver_version = parts[1] if len(parts) > 1 else ""
        driver_number = parse_driver_version(driver_version)

        report.update({
            "detected": True,
            "name": name,
            "driver_version": driver_version,
            "driver_number": driver_number,
        })

        if driver_number is None:
            report["level"] = "unknown"
            report["message"] = "NVIDIA GPU detected, but driver version could not be parsed."
        elif driver_number < 390:
            report["level"] = "very_old"
            report["message"] = (
                f"NVIDIA driver {driver_version} is very old. "
                "VideoX may not be suitable for this driver unless it is updated."
            )
        elif driver_number < 520:
            report["level"] = "old"
            report["message"] = (
                f"NVIDIA driver {driver_version} is old. "
                "If modern FFmpeg NVENC fails, VideoX will try Legacy NVIDIA FFmpeg."
            )
        else:
            report["level"] = "current"
            report["message"] = f"NVIDIA driver {driver_version} looks suitable for modern FFmpeg."

        return report

    except Exception as e:
        report["message"] = f"nvidia-smi failed: {e}"
        return report


def get_available_encoders(ffmpeg_path):
    """
    Return a set of encoder names available in the bundled/system FFmpeg build.
    """
    encoders = set()
    try:
        result = run_hidden(
            [ffmpeg_path, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore"
        )

        for line in result.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                name = parts[1].strip()
                if name:
                    encoders.add(name)

    except Exception:
        pass

    return encoders


def test_video_encoder(ffmpeg_path, encoder_name):
    """
    Runtime-test an encoder with a real HD synthetic video.

    Important:
    Older NVIDIA/NVENC stacks may reject very small test frames.
    v1.3.8 used a 128x128 test frame, which could create a false negative:
    FFmpeg listed NVENC, the NVIDIA GPU was present, but the runtime test failed
    with "Frame dimensions are less than the minimum supported value".

    v1.3.9 uses a safe 1280x720 test frame and a common pixel format so NVIDIA
    NVENC, Intel QSV and AMD AMF are tested with realistic parameters.
    """
    try:
        test_cmd = [
            ffmpeg_path,
            "-hide_banner",
            "-loglevel", "error",
            "-f", "lavfi",
            "-i", "testsrc2=size=1280x720:rate=30",
            "-t", "2",
            "-vf", "format=nv12",
            "-c:v", encoder_name,
            "-an",
            "-f", "null",
            "-"
        ]

        result = run_hidden(
            test_cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore"
        )

        return result.returncode == 0, (result.stderr or result.stdout or "").strip()

    except Exception as e:
        return False, str(e)


def normalize_gpu_preference(value):
    value = (value or "Auto Best Available").strip().lower()

    if "cpu" in value:
        return "CPU"
    if "nvidia" in value or "nvenc" in value:
        return "NVIDIA"
    if "intel" in value or "qsv" in value:
        return "Intel"
    if "amd" in value or "amf" in value:
        return "AMD"

    return "Auto"



def get_runtime_gpu_preference_values(ffmpeg_path, legacy_nvidia_ffmpeg_path=None, output_format="mp4"):
    """
    Return only GPU preference options that actually pass a small runtime test.
    Auto and CPU are always kept because they are safe universal options.
    """
    values = ["Auto Best Available"]
    details = {
        "NVIDIA NVENC": False,
        "Intel QSV": False,
        "AMD AMF": False,
        "CPU Only": True,
    }

    output_format = (output_format or "mp4").lower()

    if not ffmpeg_path:
        return values + ["CPU Only"], details

    if output_format == "avi":
        nvidia_encoders = ["h264_nvenc"]
        intel_encoders = ["h264_qsv"]
        amd_encoders = ["h264_amf"]
    else:
        nvidia_encoders = ["hevc_nvenc", "h264_nvenc"]
        intel_encoders = ["hevc_qsv", "h264_qsv"]
        amd_encoders = ["hevc_amf", "h264_amf"]

    def passes_any(path, encoders):
        if not path:
            return False
        available = get_available_encoders(path)
        for encoder_name in encoders:
            if encoder_name not in available:
                continue
            ok, _ = test_video_encoder(path, encoder_name)
            if ok:
                return True
        return False

    # NVIDIA may work through either the modern build or the legacy NVIDIA build.
    if passes_any(ffmpeg_path, nvidia_encoders) or passes_any(legacy_nvidia_ffmpeg_path, nvidia_encoders):
        values.append("NVIDIA NVENC")
        details["NVIDIA NVENC"] = True

    if passes_any(ffmpeg_path, intel_encoders):
        values.append("Intel QSV")
        details["Intel QSV"] = True

    if passes_any(ffmpeg_path, amd_encoders):
        values.append("AMD AMF")
        details["AMD AMF"] = True

    values.append("CPU Only")
    return values, details


def detect_best_video_encoder(
    ffmpeg_path,
    output_format,
    processing_strategy="Auto Balanced",
    hardware_preference="Auto Best Available",
    legacy_nvidia_ffmpeg_path=None
):
    """
    Pick the best available video encoder.

    v1.3.7 rule:
    - Keep the stable v1.3.4/v1.3.6 UI and compression flow.
    - Add explicit GPU Preference for dual-GPU laptops.
    - Auto mode tests NVIDIA, then Intel, then AMD, then CPU.
    - NVIDIA mode tests NVIDIA modern + legacy, then CPU fallback.
    - Intel mode tests Intel QSV, then CPU fallback.
    - AMD mode tests AMD AMF, then CPU fallback.
    - CPU Only disables hardware encoders.
    """
    output_format = (output_format or "mp4").lower()
    processing_strategy = processing_strategy or "Auto Balanced"
    hardware_preference = hardware_preference or "Auto Best Available"
    preference = normalize_gpu_preference(hardware_preference)

    primary_profile = get_ffmpeg_profile_name(ffmpeg_path)
    nvidia_report = get_nvidia_driver_report()

    if output_format == "webm":
        return {
            "name": "libvpx-vp9",
            "kind": "cpu",
            "vendor": "CPU",
            "codec": "vp9",
            "available": True,
            "tested": True,
            "ffmpeg_path": ffmpeg_path,
            "ffprobe_path": find_ffprobe(ffmpeg_path),
            "ffmpeg_profile": primary_profile,
            "message": "WEBM output uses CPU VP9 mode for compatibility.",
            "nvidia_driver_report": nvidia_report,
            "failed_tests": [],
            "hardware_preference": hardware_preference,
            "legacy_nvidia_used": False
        }

    if output_format == "avi":
        cpu_encoder = "libx264"
        cpu_codec = "h264"
        nvidia_candidates = [("h264_nvenc", "NVIDIA", "h264", "hardware")]
        intel_candidates = [("h264_qsv", "Intel", "h264", "hardware")]
        amd_candidates = [("h264_amf", "AMD", "h264", "hardware")]
    else:
        cpu_encoder = "libx265"
        cpu_codec = "hevc"
        nvidia_candidates = [
            ("hevc_nvenc", "NVIDIA", "hevc", "hardware"),
            ("h264_nvenc", "NVIDIA", "h264", "hardware"),
        ]
        intel_candidates = [
            ("hevc_qsv", "Intel", "hevc", "hardware"),
            ("h264_qsv", "Intel", "h264", "hardware"),
        ]
        amd_candidates = [
            ("hevc_amf", "AMD", "hevc", "hardware"),
            ("h264_amf", "AMD", "h264", "hardware"),
        ]

    def cpu_result(message, failed_tests):
        return {
            "name": cpu_encoder,
            "kind": "cpu",
            "vendor": "CPU",
            "codec": cpu_codec,
            "available": True,
            "tested": True,
            "ffmpeg_path": ffmpeg_path,
            "ffprobe_path": find_ffprobe(ffmpeg_path),
            "ffmpeg_profile": primary_profile,
            "message": message,
            "nvidia_driver_report": nvidia_report,
            "failed_tests": failed_tests,
            "hardware_preference": hardware_preference,
            "legacy_nvidia_used": False
        }

    failed_tests = []

    if processing_strategy == "CPU Only" or preference == "CPU":
        return cpu_result(
            "CPU Only is selected. Hardware encoders are disabled.",
            failed_tests
        )

    available = get_available_encoders(ffmpeg_path)

    def try_candidates(candidates, profile_name, path, prefix_message=""):
        local_available = get_available_encoders(path)
        local_failed = []
        for encoder_name, vendor, codec, kind in candidates:
            if encoder_name not in local_available:
                local_failed.append({
                    "encoder": encoder_name,
                    "vendor": vendor,
                    "profile": profile_name,
                    "error": "Encoder is not listed in this FFmpeg build."
                })
                continue

            ok, err = test_video_encoder(path, encoder_name)
            if ok:
                message = f"Selected hardware encoder: {encoder_name} ({vendor}, {codec.upper()}) using {profile_name} FFmpeg."
                if prefix_message:
                    message = prefix_message + " " + message
                if encoder_name == "h264_nvenc" and output_format != "avi":
                    message += " HEVC NVENC failed or was not available. Using H.264 NVENC fallback."
                return {
                    "name": encoder_name,
                    "kind": kind,
                    "vendor": vendor,
                    "codec": codec,
                    "available": True,
                    "tested": True,
                    "ffmpeg_path": path,
                    "ffprobe_path": find_ffprobe(path),
                    "ffmpeg_profile": profile_name,
                    "message": message,
                    "failed_tests": failed_tests + local_failed,
                    "nvidia_driver_report": nvidia_report,
                    "hardware_preference": hardware_preference,
                    "legacy_nvidia_used": profile_name == "legacy-nvidia"
                }

            local_failed.append({
                "encoder": encoder_name,
                "vendor": vendor,
                "profile": profile_name,
                "error": err
            })

        failed_tests.extend(local_failed)
        return None

    def try_nvidia():
        modern_result = try_candidates(nvidia_candidates, primary_profile, ffmpeg_path)
        if modern_result:
            if nvidia_report.get("level") == "old":
                modern_result["message"] += " NVIDIA driver is old, but modern NVENC passed the runtime test."
            elif nvidia_report.get("level") == "very_old":
                modern_result["message"] += " Warning: NVIDIA driver is very old. Driver update is strongly recommended."
            return modern_result

        # Try legacy only when NVIDIA is actually detected and modern NVENC failed.
        if nvidia_report.get("detected") and legacy_nvidia_ffmpeg_path:
            legacy_profile = get_ffmpeg_profile_name(legacy_nvidia_ffmpeg_path)
            legacy_result = try_candidates(
                nvidia_candidates,
                legacy_profile,
                legacy_nvidia_ffmpeg_path,
                prefix_message="NVIDIA GPU detected, but modern FFmpeg NVENC failed. Trying Legacy NVIDIA FFmpeg."
            )
            if legacy_result:
                legacy_result["legacy_nvidia_used"] = True
                if nvidia_report.get("level") == "old":
                    legacy_result["message"] += " NVIDIA driver is old; legacy fallback is being used."
                elif nvidia_report.get("level") == "very_old":
                    legacy_result["message"] += " NVIDIA driver is very old. Legacy fallback worked, but updating the driver is strongly recommended."
                return legacy_result

        return None

    def try_intel():
        return try_candidates(intel_candidates, primary_profile, ffmpeg_path)

    def try_amd():
        return try_candidates(amd_candidates, primary_profile, ffmpeg_path)

    # Explicit user preference first.
    if preference == "NVIDIA":
        result = try_nvidia()
        if result:
            result["message"] = "GPU Preference: NVIDIA NVENC. " + result.get("message", "")
            return result
        return cpu_result("GPU Preference is NVIDIA NVENC, but NVIDIA NVENC did not pass runtime tests. CPU fallback will be used.", failed_tests)

    if preference == "Intel":
        result = try_intel()
        if result:
            result["message"] = "GPU Preference: Intel QSV. " + result.get("message", "")
            return result
        return cpu_result("GPU Preference is Intel QSV, but Intel QSV did not pass runtime tests. CPU fallback will be used.", failed_tests)

    if preference == "AMD":
        result = try_amd()
        if result:
            result["message"] = "GPU Preference: AMD AMF. " + result.get("message", "")
            return result
        return cpu_result("GPU Preference is AMD AMF, but AMD AMF did not pass runtime tests. CPU fallback will be used.", failed_tests)

    # Auto Best Available: preserve previous priority with better logging.
    result = try_nvidia()
    if result:
        result["message"] = "GPU Preference: Auto Best Available. " + result.get("message", "")
        return result

    result = try_intel()
    if result:
        if nvidia_report.get("detected"):
            result["message"] += " NVIDIA GPU was detected, but NVENC did not pass runtime tests. Using Intel QSV fallback."
        result["message"] = "GPU Preference: Auto Best Available. " + result.get("message", "")
        return result

    result = try_amd()
    if result:
        if nvidia_report.get("detected"):
            result["message"] += " NVIDIA GPU was detected, but NVENC did not pass runtime tests. Using AMD AMF fallback."
        result["message"] = "GPU Preference: Auto Best Available. " + result.get("message", "")
        return result

    return cpu_result("No compatible hardware encoder passed the runtime test. CPU fallback will be used.", failed_tests)

def test_nvenc(ffmpeg_path):
    """
    Backward-compatible helper used by older UI logic.
    Returns True if either HEVC NVENC or H.264 NVENC actually works.
    """
    for encoder_name in ("hevc_nvenc", "h264_nvenc"):
        ok, _ = test_video_encoder(ffmpeg_path, encoder_name)
        if ok:
            return True
    return False


def parse_fps(rate_text):
    if not rate_text:
        return None
    try:
        if "/" in rate_text:
            a, b = rate_text.split("/", 1)
            a = float(a)
            b = float(b)
            if b == 0:
                return None
            return a / b
        return float(rate_text)
    except Exception:
        return None


def get_video_info(ffprobe_path, input_path):
    info = {
        "duration": None,
        "width": None,
        "height": None,
        "fps": None,
        "video_codec": None,
        "audio_codec": None,
        "bitrate": None,          # container / total bitrate in bits per second
        "video_bitrate": None,    # video stream bitrate in bits per second when available
        "audio_bitrate": None     # audio stream bitrate in bits per second when available
    }

    if not ffprobe_path:
        return info

    try:
        cmd = [
            ffprobe_path,
            "-v", "error",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(input_path)
        ]

        result = run_hidden(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore"
        )

        if result.returncode != 0:
            return info

        data = json.loads(result.stdout)

        fmt = data.get("format", {})
        if fmt.get("duration"):
            info["duration"] = float(fmt.get("duration"))

        if fmt.get("bit_rate"):
            try:
                info["bitrate"] = int(fmt.get("bit_rate"))
            except Exception:
                pass

        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video" and info["video_codec"] is None:
                info["video_codec"] = stream.get("codec_name")
                info["width"] = stream.get("width")
                info["height"] = stream.get("height")
                info["fps"] = parse_fps(stream.get("avg_frame_rate") or stream.get("r_frame_rate"))

                if stream.get("bit_rate"):
                    try:
                        info["video_bitrate"] = int(stream.get("bit_rate"))
                    except Exception:
                        pass

            if stream.get("codec_type") == "audio" and info["audio_codec"] is None:
                info["audio_codec"] = stream.get("codec_name")

                if stream.get("bit_rate"):
                    try:
                        info["audio_bitrate"] = int(stream.get("bit_rate"))
                    except Exception:
                        pass

        return info
    except Exception:
        return info


def get_video_duration(ffmpeg_path, input_path):
    ffprobe_path = find_ffprobe(ffmpeg_path)
    info = get_video_info(ffprobe_path, input_path)
    if info.get("duration"):
        return info["duration"]

    try:
        cmd = [ffmpeg_path, "-hide_banner", "-i", str(input_path)]
        result = run_hidden(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore"
        )

        text = result.stderr
        match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", text)

        if not match:
            return None

        hours = int(match.group(1))
        minutes = int(match.group(2))
        seconds = float(match.group(3))
        return hours * 3600 + minutes * 60 + seconds
    except Exception:
        return None



def kbps(value):
    try:
        if value is None:
            return None
        return value / 1000
    except Exception:
        return None


def format_kbps(value):
    value_kbps = kbps(value)
    if value_kbps is None:
        return "N/A"
    return f"{value_kbps:.0f} kbps"


def estimate_video_bitrate(info):
    """
    Prefer video stream bitrate. If it is unavailable, estimate from total bitrate - audio bitrate.
    """
    if info.get("video_bitrate"):
        return info.get("video_bitrate")

    total = info.get("bitrate")
    audio = info.get("audio_bitrate")

    if total and audio and total > audio:
        return total - audio

    return total


def bitrate_per_pixel_frame(info):
    """
    Bits per pixel per frame. Low values usually mean the source is already highly compressed.
    """
    try:
        video_bitrate = estimate_video_bitrate(info)
        width = info.get("width")
        height = info.get("height")
        fps = info.get("fps")

        if not video_bitrate or not width or not height or not fps:
            return None

        denominator = float(width) * float(height) * float(fps)
        if denominator <= 0:
            return None

        return float(video_bitrate) / denominator

    except Exception:
        return None


def is_already_heavily_compressed(info):
    """
    Heuristic warning, not a strict rule.
    It detects sources that are already very low bitrate for their resolution/FPS.
    """
    video_bitrate = estimate_video_bitrate(info)
    total_bitrate = info.get("bitrate")
    height = info.get("height")
    bpppf = bitrate_per_pixel_frame(info)

    if not height or not video_bitrate:
        return False, "Source bitrate could not be analyzed."

    video_kbps = video_bitrate / 1000
    total_kbps = (total_bitrate / 1000) if total_bitrate else None

    # Resolution-aware low-bitrate thresholds.
    if height <= 480:
        threshold_kbps = 600
    elif height <= 720:
        threshold_kbps = 1000
    elif height <= 1080:
        threshold_kbps = 1800
    else:
        threshold_kbps = 3500

    reasons = []

    if video_kbps <= threshold_kbps:
        reasons.append(f"video bitrate is already low for {height}p ({video_kbps:.0f} kbps)")

    if bpppf is not None and bpppf <= 0.045:
        reasons.append(f"bits-per-pixel-frame is very low ({bpppf:.4f})")

    # A file is considered very compressed when either:
    # - bitrate is below resolution-aware threshold and bpppf is low/unknown
    # - bpppf is very low
    compressed = bool(reasons) and (
        video_kbps <= threshold_kbps or (bpppf is not None and bpppf <= 0.045)
    )

    if compressed:
        detail = ", ".join(reasons)
        if total_kbps:
            detail += f", total bitrate: {total_kbps:.0f} kbps"
        return True, detail

    return False, "Source does not look extremely compressed."


def build_precompressed_suggestion(info):
    """
    Quality-safe suggestion for already compressed videos.

    Important:
    We do NOT suggest 480p here because the goal is to avoid clearly visible quality loss.
    For already compressed 720p/1080p sources, the safer approach is:
    - keep original height or use the same resolution preset
    - reduce bitrate/quality carefully
    - reduce audio bitrate if possible
    """
    height = info.get("height") or 0

    if height >= 1080:
        return (
            "Quality-safe suggestion: keep Height 1080 or use Height 720 only if smaller size is more important. "
            "Use FPS 0 to keep original FPS, GPU Quality 32-35, CPU CRF 30-33, Audio 32k-64k. "
            "Compression can continue, but because the source is already heavily compressed, a large size reduction is not guaranteed."
        )

    if height >= 720:
        return (
            "Quality-safe suggestion: keep Height 720. Do not reduce to 480 if visible quality matters. "
            "Use FPS 0 to keep original FPS, GPU Quality 33-36, CPU CRF 31-34, Audio 32k mono or 64k stereo. "
            "Compression can continue, but because the source is already heavily compressed, a large size reduction is not guaranteed."
        )

    return (
        "Quality-safe suggestion: keep the original height, use FPS 0, GPU Quality 33-36, CPU CRF 31-34, "
        "and Audio 32k-64k. Compression can continue, but a large size reduction is not guaranteed."
    )


def parse_audio_kbps_value(value):
    try:
        text = str(value).strip().lower()
        if text.endswith("k"):
            return float(text[:-1])
        return float(text) / 1000
    except Exception:
        return None


def clamp_int(value, minimum, maximum, default):
    try:
        value = int(float(str(value).strip()))
    except Exception:
        value = default

    return max(minimum, min(maximum, value))


def quality_safe_min_video_kbps(height, target_ratio=0.50):
    """
    Minimum video bitrate floor for smart recompression.

    Important:
    - This does not guarantee perfect visual quality.
    - It prevents the app from going too destructive by default.
    - For 25% target mode, the floor is lower and quality risk is higher.
    """
    height = int(height or 0)

    if target_ratio <= 0.30:
        if height <= 480:
            return 120
        if height <= 720:
            return 220
        if height <= 1080:
            return 420
        return 850

    # Default half-size target. More conservative.
    if height <= 480:
        return 180
    if height <= 720:
        return 330
    if height <= 1080:
        return 650
    return 1300


def calculate_smart_recompression_targets(info, encoder_info, settings):
    """
    For already compressed videos, CQ/CRF-only encoding may create a similar
    or even larger output. This function switches to a target-size-oriented mode.

    Default goal:
    - keep original height
    - keep original FPS if FPS=0
    - reduce audio size
    - target around 50% total bitrate when possible

    Strong mode:
    - if user selects Social Media / Ultra Small or very aggressive quality values,
      target around 25% total bitrate, but quality risk is higher.
    """
    is_precompressed, reason = is_already_heavily_compressed(info)
    if not is_precompressed:
        return None

    source_video_bitrate = estimate_video_bitrate(info)
    if not source_video_bitrate:
        return None

    source_video_kbps = source_video_bitrate / 1000
    source_total_bitrate = info.get("bitrate")
    source_audio_bitrate = info.get("audio_bitrate")
    source_total_kbps = (source_total_bitrate / 1000) if source_total_bitrate else None
    source_audio_kbps = (source_audio_bitrate / 1000) if source_audio_bitrate else None

    # If total bitrate is missing, approximate it.
    if not source_total_kbps:
        source_total_kbps = source_video_kbps + (source_audio_kbps or 0)

    height = info.get("height") or settings.get("target_height") or 720
    preset = str(settings.get("preset", "")).lower()
    gpu_q = int(settings.get("nvenc_quality", 32))
    cpu_crf = int(settings.get("cpu_crf", 30))

    # Default target: about half size.
    target_ratio = 0.50
    mode_name = "Half-size target"

    # Strong target: about quarter size, only for aggressive/small-size usage.
    if (
        "social" in preset
        or "ultra" in preset
        or gpu_q >= 38
        or cpu_crf >= 36
    ):
        target_ratio = 0.25
        mode_name = "Quarter-size target"

    # Audio is the safest place to save size without visible quality loss.
    # For speech/class/videos, 32k mono is usually acceptable.
    target_audio_kbps = 32
    target_audio_channels = 1

    # If original audio is already tiny, don't make it worse.
    if source_audio_kbps and source_audio_kbps <= 40:
        target_audio_kbps = max(24, int(round(source_audio_kbps)))
        target_audio_channels = settings.get("audio_channels", 1)

    target_total_kbps = max(120, source_total_kbps * target_ratio)
    target_video_kbps = target_total_kbps - target_audio_kbps

    floor_kbps = quality_safe_min_video_kbps(height, target_ratio)

    # For half-size mode, stay above the quality floor.
    # For quarter-size mode, allow lower bitrate but warn in log.
    if target_ratio > 0.30:
        target_video_kbps = max(floor_kbps, target_video_kbps)
    else:
        target_video_kbps = max(floor_kbps, target_video_kbps)

    # Still make sure we are below source bitrate.
    if target_video_kbps >= source_video_kbps:
        target_video_kbps = source_video_kbps * 0.82

    if target_video_kbps <= 0:
        return None

    quality_risk = "medium"
    if target_ratio <= 0.30:
        quality_risk = "high"
    elif target_video_kbps < source_video_kbps * 0.65:
        quality_risk = "medium-high"

    return {
        "enabled": True,
        "reason": reason,
        "mode_name": mode_name,
        "target_ratio": target_ratio,
        "target_total_kbps": int(round(target_total_kbps)),
        "target_video_kbps": int(round(target_video_kbps)),
        "target_audio_bitrate": f"{int(target_audio_kbps)}k",
        "target_audio_channels": target_audio_channels,
        "source_video_kbps": source_video_kbps,
        "source_total_kbps": source_total_kbps,
        "source_audio_kbps": source_audio_kbps,
        "quality_risk": quality_risk,
        "note": (
            "The app keeps the original height and tries to reduce bitrate more intelligently. "
            "A smaller file is targeted, but invisible quality loss cannot be guaranteed for already compressed videos."
        )
    }


def get_file_size_mb(path):
    try:
        return Path(path).stat().st_size / (1024 * 1024)
    except Exception:
        return None


def make_unique_output_path(output_dir, stem, output_format):
    output_path = output_dir / f"compressed_{stem}.{output_format}"

    counter = 1
    while output_path.exists():
        output_path = output_dir / f"compressed_{stem}_{counter:03d}.{output_format}"
        counter += 1

    return output_path


def build_command(
    ffmpeg_path,
    input_path,
    output_path,
    target_height,
    fps,
    encoder_info,
    nvenc_quality,
    cpu_crf,
    audio_bitrate,
    audio_channels,
    output_format,
    hardware_decode="Off",
    processing_strategy="Auto Balanced",
    smart_targets=None
):
    encoder_info = encoder_info or {
        "name": "libx265",
        "kind": "cpu",
        "vendor": "CPU",
        "codec": "hevc"
    }

    encoder_name = encoder_info.get("name", "libx265")
    encoder_kind = encoder_info.get("kind", "cpu")
    encoder_vendor = encoder_info.get("vendor", "CPU")
    hardware_decode = hardware_decode or "Off"
    processing_strategy = processing_strategy or "Auto Balanced"
    smart_targets = smart_targets or {}

    smart_video_kbps = smart_targets.get("target_video_kbps") if smart_targets.get("enabled") else None
    smart_audio_bitrate = smart_targets.get("target_audio_bitrate") or audio_bitrate
    smart_audio_channels = smart_targets.get("target_audio_channels") or audio_channels

    cmd = [
        ffmpeg_path,
        "-y",
        "-hide_banner",
        "-nostdin",
    ]

    # Decode-side acceleration.
    # Aggressive mode tries NVIDIA CUDA decode when NVIDIA encoder is selected.
    # Auto uses FFmpeg generic hwaccel auto.
    decode_mode = "CPU decode"
    scale_mode = "CPU scale"

    if encoder_kind == "hardware" and processing_strategy != "CPU Only":
        if hardware_decode == "Aggressive" and encoder_vendor == "NVIDIA":
            cmd += ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"]
            decode_mode = "NVIDIA CUDA decode"
        elif hardware_decode in ("Auto", "Aggressive"):
            cmd += ["-hwaccel", "auto"]
            decode_mode = "FFmpeg hardware decode auto"

    cmd += ["-i", str(input_path)]

    # Scale strategy.
    # For NVIDIA aggressive mode, keep frames on GPU and scale with scale_cuda.
    # This can be faster, but if it fails, encode_one retries with safer settings.
    if (
        encoder_kind == "hardware"
        and encoder_vendor == "NVIDIA"
        and hardware_decode == "Aggressive"
        and processing_strategy == "Maximum Hardware Acceleration"
    ):
        cmd += ["-vf", f"scale_cuda=-2:{target_height}"]
        scale_mode = "NVIDIA scale_cuda"
    else:
        cmd += ["-vf", f"scale=-2:{target_height}"]

    if fps > 0:
        cmd += ["-r", str(fps)]

    if output_format == "webm":
        cmd += [
            "-c:v", "libvpx-vp9",
            "-b:v", "0",
            "-crf", str(cpu_crf),
            "-row-mt", "1",
            "-threads", "0",
            "-c:a", "libopus",
            "-b:a", audio_bitrate,
            "-ac", str(audio_channels),
            "-progress", "pipe:1",
            "-stats_period", "1",
            str(output_path)
        ]
        return cmd, {
            "decode_mode": "CPU decode",
            "scale_mode": "CPU scale",
            "encode_mode": "CPU VP9 encode",
            "reason": "WEBM output uses CPU VP9 mode for compatibility."
        }

    if encoder_kind == "hardware":
        if encoder_name.endswith("_nvenc"):
            cmd += [
                "-c:v", encoder_name,
                "-preset", "p7",
                "-tune", "hq",
                "-rc", "vbr",
                "-cq", str(nvenc_quality),
                "-spatial-aq", "1",
            ]

            if encoder_name == "hevc_nvenc":
                cmd += [
                    "-qmin", "28",
                    "-qmax", "42",
                    "-multipass", "2",
                ]

        elif encoder_name.endswith("_qsv"):
            cmd += [
                "-c:v", encoder_name,
                "-global_quality", str(nvenc_quality),
            ]

        elif encoder_name.endswith("_amf"):
            cmd += [
                "-c:v", encoder_name,
                "-quality", "quality",
                "-rc", "cqp",
                "-qp_i", str(nvenc_quality),
                "-qp_p", str(nvenc_quality),
            ]

        else:
            cmd += ["-c:v", encoder_name]

        if smart_video_kbps:
            cmd += [
                "-b:v", f"{int(smart_video_kbps)}k",
                "-maxrate", f"{int(smart_video_kbps)}k",
                "-bufsize", f"{int(smart_video_kbps * 2)}k",
            ]

        encode_mode = f"Hardware encode: {encoder_name}"

    else:
        if output_format == "avi":
            cmd += [
                "-c:v", "libx264",
                "-preset", "slow",
                "-crf", str(cpu_crf),
                "-threads", "0",
            ]

            if smart_video_kbps:
                cmd += [
                    "-b:v", f"{int(smart_video_kbps)}k",
                    "-maxrate", f"{int(smart_video_kbps)}k",
                    "-bufsize", f"{int(smart_video_kbps * 2)}k",
                ]

            encode_mode = "CPU x264 encode"
        else:
            cmd += [
                "-c:v", "libx265",
                "-preset", "slow",
                "-crf", str(cpu_crf),
                "-threads", "0",
            ]

            if smart_video_kbps:
                cmd += [
                    "-b:v", f"{int(smart_video_kbps)}k",
                    "-x265-params", f"vbv-maxrate={int(smart_video_kbps)}:vbv-bufsize={int(smart_video_kbps * 2)}"
                ]

            encode_mode = "CPU x265 encode"

    cmd += [
        "-c:a", "aac",
        "-b:a", smart_audio_bitrate,
        "-ac", str(smart_audio_channels),
    ]

    if output_format in ("mp4", "mov"):
        cmd += ["-movflags", "+faststart"]

    cmd += [
        "-progress", "pipe:1",
        "-stats_period", "1",
        str(output_path)
    ]

    plan = {
        "decode_mode": decode_mode,
        "scale_mode": scale_mode,
        "encode_mode": encode_mode,
        "reason": f"Strategy={processing_strategy}, HardwareDecode={hardware_decode}, Encoder={encoder_name}",
        "smart_recompression": (
            f"enabled, video cap={smart_video_kbps}k, audio={smart_audio_bitrate}, channels={smart_audio_channels}"
            if smart_video_kbps else
            f"audio-only adjustment, audio={smart_audio_bitrate}, channels={smart_audio_channels}"
            if smart_targets else
            "off"
        )
    }

    return cmd, plan


def effective_output_height(source_height, requested_height):
    """Return a safe target height that never upscales the source.

    VideoX should not turn a smaller/already-compressed video into a larger
    output just because the selected preset height is higher than the source.
    """
    try:
        requested = int(requested_height)
    except Exception:
        requested = 720

    try:
        source = int(source_height or 0)
    except Exception:
        source = 0

    if source > 0 and requested > source:
        requested = source

    # Most encoders prefer even dimensions. Never upscale to make it even.
    if requested > 2 and requested % 2:
        requested -= 1

    return max(2, requested)

def format_size_mb(value):
    if value is None:
        return "N/A"
    if value >= 1024:
        return f"{value / 1024:.2f} GB"
    return f"{value:.2f} MB"



# ==========================================================
# DIAGNOSTIC LOGGING HELPERS
# ==========================================================

def now_timestamp_for_file():
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def safe_text(value):
    try:
        return str(value)
    except Exception:
        return "<unprintable>"


def collect_basic_system_info(ffmpeg_path=None, ffprobe_path=None):
    info = {
        "app_name": APP_NAME,
        "app_version": APP_VERSION,
        "timestamp_local": datetime.now().isoformat(timespec="seconds"),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python_version": sys.version.replace("\n", " "),
        "platform": platform.platform(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "node": platform.node(),
        "ffmpeg_path": ffmpeg_path or "N/A",
        "ffprobe_path": ffprobe_path or "N/A",
        "base_dir": str(BASE_DIR),
        "appdata_dir": str(APPDATA_DIR),
        "logs_dir": str(LOGS_DIR),
    }

    try:
        usage = shutil.disk_usage(BASE_DIR)
        info["base_drive_total_gb"] = f"{usage.total / (1024**3):.2f}"
        info["base_drive_free_gb"] = f"{usage.free / (1024**3):.2f}"
    except Exception as e:
        info["disk_usage_error"] = str(e)

    return info


def collect_ffmpeg_version(ffmpeg_path):
    if not ffmpeg_path:
        return "FFmpeg not found."

    try:
        result = run_hidden(
            [ffmpeg_path, "-hide_banner", "-version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=15
        )
        return (result.stdout or result.stderr or "").strip()
    except Exception as e:
        return f"Could not read FFmpeg version: {e}"


def collect_nvidia_smi_info():
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return "nvidia-smi not found in PATH."

    try:
        result = run_hidden(
            [
                nvidia_smi,
                "--query-gpu=name,driver_version,memory.total,memory.free,utilization.gpu,utilization.encoder,utilization.decoder",
                "--format=csv,noheader"
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=15
        )
        return (result.stdout or result.stderr or "").strip() or "nvidia-smi returned no data."
    except Exception as e:
        return f"nvidia-smi failed: {e}"


# ==========================================================
# GUI APP
# ==========================================================

class VideoCompressorApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} - {APP_VERSION}")

        self.user_settings = load_user_settings()
        self.lang = self.user_settings.get("language", "fa")
        if self.lang not in ("fa", "en"):
            self.lang = "fa"

        self.root.geometry(self.user_settings.get("window_geometry", "1120x840"))
        self.root.minsize(930, 650)
        self.root.resizable(True, True)

        self.apply_style()

        self.ffmpeg_path = find_ffmpeg()
        self.ffprobe_path = find_ffprobe(self.ffmpeg_path)
        self.legacy_nvidia_ffmpeg_path = find_legacy_nvidia_ffmpeg()
        self.legacy_nvidia_ffprobe_path = find_legacy_nvidia_ffprobe()

        self.available_gpu_preferences = tuple(GPU_PREFERENCE_VALUES)
        self.last_encoder_info = None

        self.selected_files = []

        self.log_queue = queue.Queue()
        self.is_running = False
        self.cancel_requested = threading.Event()
        self.process_lock = threading.Lock()
        self.active_processes = []
        self.last_output_dir = None

        self.summary_lock = threading.Lock()
        self.summary_data = self.new_summary_data()
        self.current_session_log_path = None
        self.current_bug_report_path = None
        self.last_error_details = None

        self.root.after(100, self.process_log_queue)

        self.create_main_ui()

    # ======================================================
    # UI STYLE
    # ======================================================

    def apply_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure("TFrame", padding=0)
        style.configure("TLabelframe", padding=8)
        style.configure("TLabelframe.Label", font=("Arial", 10, "bold"))
        style.configure("Title.TLabel", font=("Arial", 20, "bold"))
        style.configure("Subtitle.TLabel", font=("Arial", 10))
        style.configure("Accent.TButton", font=("Arial", 10, "bold"))
        style.configure("Status.TLabel", font=("Arial", 10, "bold"))

    def t(self, key):
        return TEXTS[self.lang].get(key, key)

    def rtl(self, text):
        if self.lang == "fa":
            return "\u202B" + str(text) + "\u202C"
        return str(text)

    def align(self):
        if self.lang == "fa":
            return "e", "right"
        return "w", "left"

    def clear_window(self):
        self.save_current_settings()
        for widget in self.root.winfo_children():
            widget.destroy()

    def add_top_bar(self, parent):
        top_bar = ttk.Frame(parent)
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top_bar.columnconfigure(0, weight=1)

        ttk.Label(
            top_bar,
            text=f"{APP_NAME} {APP_VERSION}",
            font=("Arial", 10, "bold")
        ).grid(row=0, column=0, sticky="w")

        current_mode = self.user_settings.get("ui_mode", "Advanced")
        mode_button_text = "Simple" if current_mode == "Advanced" else "Advanced"

        ttk.Button(
            top_bar,
            text=mode_button_text,
            command=self.toggle_ui_mode,
            width=12
        ).grid(row=0, column=1, sticky="e", padx=(0, 6))

        lang_button_text = "FA / EN" if self.lang == "fa" else "EN / FA"

        ttk.Button(
            top_bar,
            text=lang_button_text,
            command=self.toggle_language,
            width=10
        ).grid(row=0, column=2, sticky="e")

    def toggle_language(self):
        self.lang = "en" if self.lang == "fa" else "fa"
        self.user_settings["language"] = self.lang
        self.save_current_settings()

        self.create_main_ui()

    def toggle_ui_mode(self):
        current_mode = self.user_settings.get("ui_mode", "Advanced")
        new_mode = "Simple" if current_mode == "Advanced" else "Advanced"
        self.user_settings["ui_mode"] = new_mode
        self.save_current_settings()

        self.create_main_ui()

    def save_current_settings(self):
        try:
            self.user_settings["language"] = self.lang
            self.user_settings["ui_mode"] = self.user_settings.get("ui_mode", "Advanced")
            if hasattr(self, "simple_level_var"):
                level = self.get_simple_level_by_label(self.simple_level_var.get())
                self.user_settings["simple_level"] = level.get("key", "Medium")
            if hasattr(self, "simple_fast_var"):
                self.user_settings["simple_fast_mode"] = "On" if bool(self.simple_fast_var.get()) else "Off"
            self.user_settings["window_geometry"] = self.root.geometry()

            if hasattr(self, "preset_var"):
                self.user_settings["preset"] = self.preset_var.get()
                self.user_settings["workers"] = self.workers_var.get()
                self.user_settings["height"] = self.height_var.get()
                self.user_settings["fps"] = self.fps_var.get()
                self.user_settings["output_format"] = self.output_format_var.get()
                self.user_settings["performance_mode"] = self.performance_mode_var.get()
                self.user_settings["processing_strategy"] = self.processing_strategy_var.get()
                self.user_settings["hardware_preference"] = self.hardware_preference_var.get()
                self.user_settings["general_safe_mode"] = self.general_safe_mode_var.get()
                self.user_settings["hardware_decode"] = self.hardware_decode_var.get()
                self.user_settings["gpu_quality"] = str(clamp_int(self.nvenc_quality_var.get(), 18, 45, 32))
                self.user_settings["cpu_crf"] = str(clamp_int(self.cpu_crf_var.get(), 18, 45, 30))
                self.user_settings["audio_bitrate"] = self.audio_bitrate_var.get()
                self.user_settings["audio_channels"] = self.audio_channels_var.get()
                self.user_settings["output_folder"] = self.output_var.get()

            save_user_settings(self.user_settings)
        except Exception:
            pass

    # ======================================================
    # MAIN PAGE
    # ======================================================

    def create_main_ui(self):
        self.clear_window()

        main = ttk.Frame(self.root, padding=10)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)

        self.add_top_bar(main)

        self.paned = ttk.PanedWindow(main, orient=tk.VERTICAL)
        self.paned.grid(row=1, column=0, sticky="nsew")

        self.settings_outer = ttk.Frame(self.paned)
        self.log_outer = ttk.Frame(self.paned)

        self.paned.add(self.settings_outer, weight=3)
        self.paned.add(self.log_outer, weight=2)

        self.create_scrollable_settings_area(self.settings_outer)
        self.create_log_area(self.log_outer)

        self.check_gpu_status()

    def bind_mousewheel_recursive(self, widget, callback):
        widget.bind("<MouseWheel>", callback)
        widget.bind("<Button-4>", lambda e: callback(type("Event", (), {"delta": 120})()))
        widget.bind("<Button-5>", lambda e: callback(type("Event", (), {"delta": -120})()))
        for child in widget.winfo_children():
            self.bind_mousewheel_recursive(child, callback)

    def get_simple_level_labels(self):
        label_key = "fa" if self.lang == "fa" else "en"
        return [item[label_key] for item in SIMPLE_LEVELS]

    def get_simple_level_by_label(self, label):
        label_key = "fa" if self.lang == "fa" else "en"
        for item in SIMPLE_LEVELS:
            if label == item.get(label_key) or label == item.get("key"):
                return item
        return SIMPLE_LEVELS[1]

    def get_simple_level_by_key(self, key):
        for item in SIMPLE_LEVELS:
            if item.get("key") == key:
                return item
        return SIMPLE_LEVELS[1]

    def set_simple_level_from_saved_key(self):
        saved_key = self.user_settings.get("simple_level", "Medium")
        level = self.get_simple_level_by_key(saved_key)
        label_key = "fa" if self.lang == "fa" else "en"
        return level[label_key]

    def get_simple_fast_mode_enabled(self):
        value = self.user_settings.get("simple_fast_mode", "On")
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() not in ("off", "false", "0", "no")

    def on_simple_fast_mode_changed(self, *args):
        self.apply_simple_level_to_vars()
        self.save_current_settings()

    def apply_simple_speed_policy(self, settings):
        """Apply Simple Mode speed policy without exposing advanced knobs.

        Fast ON: prefer GPU and allow safer parallel processing.
        Fast OFF: force CPU-only compression for maximum compatibility.
        """
        fast_enabled = True
        if hasattr(self, "simple_fast_var"):
            fast_enabled = bool(self.simple_fast_var.get())

        if fast_enabled:
            settings["workers"] = "2"
            settings["performance_mode"] = "High Throughput"
            settings["processing_strategy"] = "Auto Balanced"
            settings["hardware_preference"] = "Auto Best Available"
            settings["hardware_decode"] = "Off"
        else:
            settings["workers"] = "1"
            settings["performance_mode"] = "Stable"
            settings["processing_strategy"] = "CPU Only"
            settings["hardware_preference"] = "CPU Only"
            settings["hardware_decode"] = "Off"

        settings["general_safe_mode"] = "On"
        return settings

    def apply_simple_level_to_vars(self):
        if not hasattr(self, "simple_level_var"):
            return

        level = self.get_simple_level_by_label(self.simple_level_var.get())
        self.user_settings["simple_level"] = level["key"]

        settings = dict(level["settings"])
        settings = self.apply_simple_speed_policy(settings)
        self.preset_var.set(settings["preset"])
        self.workers_var.set(settings["workers"])
        self.height_var.set(settings["height"])
        self.fps_var.set(settings["fps"])
        self.output_format_var.set(settings["output_format"])
        self.performance_mode_var.set(settings["performance_mode"])
        self.processing_strategy_var.set(settings["processing_strategy"])
        self.hardware_preference_var.set(settings["hardware_preference"])
        self.general_safe_mode_var.set(settings["general_safe_mode"])
        self.hardware_decode_var.set(settings["hardware_decode"])
        self.nvenc_quality_var.set(settings["gpu_quality"])
        self.cpu_crf_var.set(settings["cpu_crf"])
        self.audio_bitrate_var.set(settings["audio_bitrate"])
        self.audio_channels_var.set(settings["audio_channels"])

        if hasattr(self, "simple_description_label"):
            desc_key = "description_fa" if self.lang == "fa" else "description_en"
            self.simple_description_label.config(text=self.rtl(level.get(desc_key, "")))

        if hasattr(self, "simple_settings_label"):
            detail = (
                f"Output: {settings['output_format']} | Height: max {settings['height']} (no upscale) | FPS: {settings['fps']} | "
                f"GPU Quality: {settings['gpu_quality']} | CPU CRF: {settings['cpu_crf']} | "
                f"Audio: {settings['audio_bitrate']} / {settings['audio_channels']}ch | "
                f"Speed: {'Fast/GPU' if (hasattr(self, 'simple_fast_var') and self.simple_fast_var.get()) else 'CPU Only'}"
            )
            self.simple_settings_label.config(text=self.rtl(detail))

        self.update_pipeline_hint_label()

    def on_simple_level_changed(self, *args):
        self.apply_simple_level_to_vars()
        self.save_current_settings()

    def create_scrollable_settings_area(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)

        canvas = tk.Canvas(parent, highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)

        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        canvas.configure(yscrollcommand=scrollbar.set)

        content = ttk.Frame(canvas, padding=10)
        content_id = canvas.create_window((0, 0), window=content, anchor="nw")

        def update_scroll_region(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def resize_content(event):
            canvas.itemconfigure(content_id, width=event.width)

        content.bind("<Configure>", update_scroll_region)
        canvas.bind("<Configure>", resize_content)

        def on_mousewheel(event):
            try:
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except Exception:
                pass

        canvas.bind("<MouseWheel>", on_mousewheel)

        content.columnconfigure(0, weight=1)

        ttk.Label(
            content,
            text=self.t("settings_title"),
            font=("Arial", 16, "bold")
        ).grid(row=0, column=0, pady=5)

        file_frame = ttk.LabelFrame(content, text=self.t("input_videos"))
        file_frame.grid(row=1, column=0, sticky="ew", pady=8)
        file_frame.columnconfigure(1, weight=1)

        self.select_videos_button = ttk.Button(
            file_frame,
            text=self.t("select_videos"),
            command=self.select_files
        )
        self.select_videos_button.grid(row=0, column=0, padx=10, pady=10)

        self.files_label = ttk.Label(file_frame, text=self.rtl(self.t("no_files")))
        self.files_label.grid(row=0, column=1, sticky="w", padx=10)

        self.drop_label = ttk.Label(
            file_frame,
            text=self.rtl(self.t("drag_drop_hint")),
            font=("Arial", 9, "italic")
        )
        self.drop_label.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 4))

        ttk.Label(
            file_frame,
            text=self.rtl(self.t("file_queue_hint")),
            font=("Arial", 9),
            wraplength=900
        ).grid(row=2, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 6))

        self.files_list_outer = ttk.LabelFrame(file_frame, text=self.t("selected_files_title"))
        self.files_list_outer.grid(row=3, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 10))
        self.files_list_outer.columnconfigure(0, weight=1)

        self.files_list_canvas = tk.Canvas(self.files_list_outer, height=105, highlightthickness=0)
        self.files_list_scrollbar = ttk.Scrollbar(self.files_list_outer, orient="vertical", command=self.files_list_canvas.yview)
        self.files_list_canvas.configure(yscrollcommand=self.files_list_scrollbar.set)

        self.files_list_canvas.grid(row=0, column=0, sticky="ew")
        self.files_list_scrollbar.grid(row=0, column=1, sticky="ns")

        self.files_list_frame = ttk.Frame(self.files_list_canvas)
        self.files_list_window = self.files_list_canvas.create_window((0, 0), window=self.files_list_frame, anchor="nw")

        def update_files_scroll_region(event=None):
            self.files_list_canvas.configure(scrollregion=self.files_list_canvas.bbox("all"))

        def resize_files_list(event):
            self.files_list_canvas.itemconfigure(self.files_list_window, width=event.width)

        self.files_list_frame.bind("<Configure>", update_files_scroll_region)
        self.files_list_canvas.bind("<Configure>", resize_files_list)

        def on_files_mousewheel(event):
            try:
                self.files_list_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except Exception:
                pass

        self.files_list_canvas.bind("<MouseWheel>", on_files_mousewheel)
        self.files_list_frame.bind("<MouseWheel>", on_files_mousewheel)

        if DND_AVAILABLE:
            for target in (file_frame, self.drop_label, self.files_list_canvas, self.files_list_frame):
                try:
                    target.drop_target_register(DND_FILES)
                    target.dnd_bind("<<Drop>>", self.handle_drop)
                except Exception:
                    pass
        else:
            self.drop_label.config(text="Drag & drop needs tkinterdnd2. File selection button is available.")

        self.refresh_selected_files_list()

        output_frame = ttk.LabelFrame(content, text=self.t("output_folder"))
        output_frame.grid(row=2, column=0, sticky="ew", pady=8)
        output_frame.columnconfigure(0, weight=1)

        self.output_var = tk.StringVar(value=self.user_settings.get("output_folder", str(DEFAULT_OUTPUT_DIR)))

        self.output_entry = ttk.Entry(
            output_frame,
            textvariable=self.output_var
        )
        self.output_entry.grid(row=0, column=0, sticky="ew", padx=10, pady=10)

        self.browse_output_button = ttk.Button(
            output_frame,
            text=self.t("browse"),
            command=self.select_output_folder
        )
        self.browse_output_button.grid(row=0, column=1, padx=5)

        settings = ttk.LabelFrame(content, text=self.t("compression_settings"))
        settings.grid(row=3, column=0, sticky="ew", pady=8)
        settings.columnconfigure(0, weight=1)

        self.preset_var = tk.StringVar(value=self.user_settings.get("preset", "Recorded Class / Screen Recording"))
        self.workers_var = tk.StringVar(value=self.user_settings.get("workers", "1"))
        self.height_var = tk.StringVar(value=self.user_settings.get("height", "720"))
        self.fps_var = tk.StringVar(value=self.user_settings.get("fps", "24"))
        self.output_format_var = tk.StringVar(value=self.user_settings.get("output_format", "mp4"))
        self.performance_mode_var = tk.StringVar(value=self.user_settings.get("performance_mode", "Stable"))
        self.processing_strategy_var = tk.StringVar(value=self.user_settings.get("processing_strategy", "Auto Balanced"))
        self.hardware_preference_var = tk.StringVar(value=self.user_settings.get("hardware_preference", "Auto Best Available"))
        self.general_safe_mode_var = tk.StringVar(value=self.user_settings.get("general_safe_mode", "On"))
        self.hardware_decode_var = tk.StringVar(value=self.user_settings.get("hardware_decode", "Off"))
        self.nvenc_quality_var = tk.StringVar(value=str(clamp_int(self.user_settings.get("gpu_quality", "32"), 18, 45, 32)))
        self.cpu_crf_var = tk.StringVar(value=str(clamp_int(self.user_settings.get("cpu_crf", "30"), 18, 45, 30)))
        self.audio_bitrate_var = tk.StringVar(value=self.user_settings.get("audio_bitrate", "32k"))
        self.audio_channels_var = tk.StringVar(value=self.user_settings.get("audio_channels", "1"))

        if self.output_format_var.get() not in OUTPUT_FORMATS:
            self.output_format_var.set("mp4")

        if self.performance_mode_var.get() not in ("Stable", "High Throughput"):
            self.performance_mode_var.set("Stable")

        if self.processing_strategy_var.get() not in ("Auto Balanced", "Maximum Hardware Acceleration", "Stable Mode", "CPU Only"):
            self.processing_strategy_var.set("Auto Balanced")

        if self.hardware_preference_var.get() not in GPU_PREFERENCE_VALUES:
            self.hardware_preference_var.set("Auto Best Available")

        if self.general_safe_mode_var.get() not in ("On", "Off"):
            self.general_safe_mode_var.set("On")

        if self.hardware_decode_var.get() not in ("Off", "Auto", "Aggressive"):
            self.hardware_decode_var.set("Off")

        row_index = 0
        self.ui_mode = self.user_settings.get("ui_mode", "Advanced")
        if self.ui_mode not in UI_MODE_VALUES:
            self.ui_mode = "Advanced"
            self.user_settings["ui_mode"] = "Advanced"

        if self.ui_mode == "Simple":
            self.simple_level_var = tk.StringVar(value=self.set_simple_level_from_saved_key())

            simple_frame = ttk.LabelFrame(settings, text=self.t("simple_mode"))
            simple_frame.grid(row=row_index, column=0, sticky="ew", padx=10, pady=8)
            simple_frame.columnconfigure(1, weight=1)
            row_index += 1

            ttk.Label(
                simple_frame,
                text=self.t("simple_mode_note"),
                wraplength=900,
                justify=self.align()[1],
                anchor=self.align()[0]
            ).grid(row=0, column=0, columnspan=3, sticky="ew", padx=10, pady=(8, 6))

            ttk.Label(
                simple_frame,
                text=self.t("simple_compression_level"),
                width=18,
                anchor="w"
            ).grid(row=1, column=0, sticky="w", padx=10, pady=6)

            self.simple_level_combo = ttk.Combobox(
                simple_frame,
                textvariable=self.simple_level_var,
                values=self.get_simple_level_labels(),
                width=42,
                state="readonly"
            )
            self.simple_level_combo.grid(row=1, column=1, sticky="w", padx=5, pady=6)
            self.simple_level_combo.bind("<<ComboboxSelected>>", self.on_simple_level_changed)

            ttk.Label(
                simple_frame,
                text=self.rtl(self.t("simple_compression_hint")),
                wraplength=600,
                justify=self.align()[1],
                anchor=self.align()[0]
            ).grid(row=1, column=2, sticky="ew", padx=10, pady=6)

            self.simple_fast_var = tk.BooleanVar(value=self.get_simple_fast_mode_enabled())
            self.simple_fast_check = ttk.Checkbutton(
                simple_frame,
                text=self.t("simple_fast_mode"),
                variable=self.simple_fast_var,
                command=self.on_simple_fast_mode_changed
            )
            self.simple_fast_check.grid(row=2, column=0, columnspan=2, sticky="w", padx=10, pady=(4, 2))

            ttk.Label(
                simple_frame,
                text=self.rtl(self.t("simple_fast_hint")),
                wraplength=850,
                justify=self.align()[1],
                anchor=self.align()[0]
            ).grid(row=3, column=0, columnspan=3, sticky="ew", padx=10, pady=(0, 6))

            self.simple_description_label = ttk.Label(
                simple_frame,
                text="",
                font=("Arial", 9, "italic"),
                wraplength=900,
                justify=self.align()[1],
                anchor=self.align()[0]
            )
            self.simple_description_label.grid(row=4, column=0, columnspan=3, sticky="ew", padx=10, pady=(4, 4))

            self.simple_settings_label = ttk.Label(
                simple_frame,
                text="",
                font=("Arial", 9),
                wraplength=900,
                justify=self.align()[1],
                anchor=self.align()[0]
            )
            self.simple_settings_label.grid(row=5, column=0, columnspan=3, sticky="ew", padx=10, pady=(0, 8))

            self.apply_simple_level_to_vars()

            hint_anchor, hint_justify = self.align()
            self.pipeline_hint_label = ttk.Label(
                settings,
                text="",
                font=("Arial", 9, "italic"),
                wraplength=900,
                justify=hint_justify,
                anchor=hint_anchor
            )
            self.pipeline_hint_label.grid(row=row_index, column=0, sticky="ew", padx=10, pady=(2, 4))
            row_index += 1

            self.update_pipeline_hint_label()

            # These attributes do not exist in Simple mode. Set them to None so
            # running-state code and callbacks can safely ignore them.
            self.preset_combo = None
            self.workers_entry = None
            self.height_entry = None
            self.fps_entry = None
            self.output_format_combo = None
            self.performance_mode_combo = None
            self.processing_strategy_combo = None
            self.hardware_preference_combo = None
            self.general_safe_mode_combo = None
            self.hardware_decode_combo = None
            self.gpu_quality_slider = None
            self.cpu_crf_slider = None
            self.audio_bitrate_entry = None
            self.audio_channels_entry = None

        else:
            self.preset_combo = self.add_combo_setting(settings, row_index, self.t("preset"), self.preset_var, list(PRESETS.keys()), self.t("preset_hint"))
            row_index += 1

            self.workers_entry = self.add_setting(settings, row_index, self.t("workers"), self.workers_var, self.t("workers_hint"))
            row_index += 1

            self.height_entry = self.add_setting(settings, row_index, self.t("height"), self.height_var, self.t("height_hint"))
            row_index += 1

            self.fps_entry = self.add_setting(settings, row_index, self.t("fps"), self.fps_var, self.t("fps_hint"))
            row_index += 1

            self.output_format_combo = self.add_combo_setting(settings, row_index, self.t("output_format"), self.output_format_var, OUTPUT_FORMATS, self.t("output_format_hint"))
            row_index += 1

            self.performance_mode_combo = self.add_combo_setting(settings, row_index, self.t("performance_mode"), self.performance_mode_var, ("Stable", "High Throughput"), self.t("performance_mode_hint"))
            row_index += 1

            self.processing_strategy_combo = self.add_combo_setting(
                settings,
                row_index,
                self.t("processing_strategy"),
                self.processing_strategy_var,
                ("Auto Balanced", "Maximum Hardware Acceleration", "Stable Mode", "CPU Only"),
                self.t("processing_strategy_hint")
            )
            row_index += 1

            self.hardware_preference_combo = self.add_combo_setting(
                settings,
                row_index,
                self.t("hardware_preference"),
                self.hardware_preference_var,
                self.available_gpu_preferences,
                self.t("hardware_preference_hint")
            )
            row_index += 1

            self.general_safe_mode_combo = self.add_combo_setting(
                settings,
                row_index,
                self.t("general_safe_mode"),
                self.general_safe_mode_var,
                ("On", "Off"),
                self.t("general_safe_mode_hint")
            )
            row_index += 1

            self.hardware_decode_combo = self.add_combo_setting(settings, row_index, self.t("hardware_decode"), self.hardware_decode_var, ("Off", "Auto", "Aggressive"), self.t("hardware_decode_hint"))
            row_index += 1

            hint_anchor, hint_justify = self.align()
            self.pipeline_hint_label = ttk.Label(
                settings,
                text="",
                font=("Arial", 9, "italic"),
                wraplength=900,
                justify=hint_justify,
                anchor=hint_anchor
            )
            self.pipeline_hint_label.grid(row=row_index, column=0, sticky="ew", padx=10, pady=(2, 4))
            row_index += 1

            for watched_var in (
                self.performance_mode_var,
                self.processing_strategy_var,
                self.hardware_preference_var,
                self.hardware_decode_var,
                self.output_format_var,
            ):
                try:
                    watched_var.trace_add("write", self.update_pipeline_hint_label)
                except Exception:
                    pass

            self.update_pipeline_hint_label()

            ttk.Label(
                settings,
                text=self.rtl(self.t("format_help")),
                font=("Arial", 9),
                wraplength=900,
                justify=hint_justify,
                anchor=hint_anchor
            ).grid(row=row_index, column=0, sticky="ew", padx=10, pady=4)
            row_index += 1

            self.gpu_quality_slider = self.add_slider_setting(settings, row_index, self.t("gpu_quality"), self.nvenc_quality_var, 18, 45, self.t("gpu_quality_hint"), help_command=self.show_gpu_quality_help)
            row_index += 1

            self.cpu_crf_slider = self.add_slider_setting(settings, row_index, self.t("cpu_crf"), self.cpu_crf_var, 18, 45, self.t("cpu_crf_hint"), help_command=self.show_cpu_crf_help)
            row_index += 1

            self.audio_bitrate_entry = self.add_setting(settings, row_index, self.t("audio_bitrate"), self.audio_bitrate_var, self.t("audio_bitrate_hint"))
            row_index += 1

            self.audio_channels_entry = self.add_setting(settings, row_index, self.t("audio_channels"), self.audio_channels_var, self.t("audio_channels_hint"))
            row_index += 1

        self.preset_var.trace_add("write", lambda *args: self.on_preset_changed())
        self.hardware_preference_var.trace_add("write", lambda *args: self.on_hardware_preference_changed())

        status_frame = ttk.Frame(content)
        status_frame.grid(row=4, column=0, sticky="ew", pady=8)
        status_frame.columnconfigure(0, weight=1)

        self.gpu_label = ttk.Label(status_frame, text=self.rtl(self.t("gpu_checking")), style="Status.TLabel")
        self.gpu_label.grid(row=0, column=0, sticky="w", padx=5)

        progress_frame = ttk.LabelFrame(content, text="Progress")
        progress_frame.grid(row=5, column=0, sticky="ew", pady=8)
        progress_frame.columnconfigure(0, weight=1)

        self.current_progress = ttk.Progressbar(progress_frame, orient="horizontal", mode="determinate", maximum=100)
        self.current_progress.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 2))

        self.total_progress = ttk.Progressbar(progress_frame, orient="horizontal", mode="determinate", maximum=100)
        self.total_progress.grid(row=1, column=0, sticky="ew", padx=8, pady=(2, 8))

        self.progress_label = ttk.Label(progress_frame, text="Ready")
        self.progress_label.grid(row=2, column=0, sticky="w", padx=8, pady=(0, 8))

        button_frame = ttk.Frame(content)
        button_frame.grid(row=6, column=0, pady=8)

        self.start_button = ttk.Button(
            button_frame,
            text=self.t("start"),
            command=self.start_compression_thread,
            style="Accent.TButton"
        )
        self.start_button.pack(side="left", padx=5)

        self.cancel_button = ttk.Button(
            button_frame,
            text=self.t("cancel"),
            command=self.cancel_compression,
            state="disabled"
        )
        self.cancel_button.pack(side="left", padx=5)

        self.clear_log_button = ttk.Button(
            button_frame,
            text=self.t("clear_log"),
            command=self.clear_log
        )
        self.clear_log_button.pack(side="left", padx=5)

        self.save_log_button = ttk.Button(
            button_frame,
            text=self.t("save_log"),
            command=self.save_log_to_file
        )
        self.save_log_button.pack(side="left", padx=5)

        self.open_output_button = ttk.Button(
            button_frame,
            text=self.t("open_output"),
            command=self.open_output_folder
        )
        self.open_output_button.pack(side="left", padx=5)

        self.gpu_diagnostics_button = ttk.Button(
            button_frame,
            text=self.t("gpu_diagnostics"),
            command=self.run_gpu_diagnostics_thread
        )
        self.gpu_diagnostics_button.pack(side="left", padx=5)

        self.export_bug_report_button = ttk.Button(
            button_frame,
            text=self.t("export_bug_report"),
            command=self.export_bug_report_manual
        )
        self.export_bug_report_button.pack(side="left", padx=5)

        self.open_logs_button = ttk.Button(
            button_frame,
            text=self.t("open_logs"),
            command=self.open_logs_folder
        )
        self.open_logs_button.pack(side="left", padx=5)

        ttk.Label(
            content,
            text=self.t("by"),
            font=("Arial", 9, "italic")
        ).grid(row=7, column=0, pady=5)

        self.bind_mousewheel_recursive(content, on_mousewheel)

    def create_log_area(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)

        log_frame = ttk.LabelFrame(parent, text=self.t("log"))
        log_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        self.log_box = tk.Text(
            log_frame,
            height=12,
            wrap="none",
            undo=False
        )
        self.log_box.grid(row=0, column=0, sticky="nsew", padx=(5, 0), pady=5)

        y_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_box.yview)
        y_scroll.grid(row=0, column=1, sticky="ns", padx=(0, 5), pady=5)

        x_scroll = ttk.Scrollbar(log_frame, orient="horizontal", command=self.log_box.xview)
        x_scroll.grid(row=1, column=0, sticky="ew", padx=(5, 0), pady=(0, 5))

        self.log_box.configure(
            yscrollcommand=y_scroll.set,
            xscrollcommand=x_scroll.set
        )

        def log_mousewheel(event):
            try:
                self.log_box.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except Exception:
                pass

        self.log_box.bind("<MouseWheel>", log_mousewheel)

        self.log("VideoX Compressor log ready.")
        self.log("All logs and error messages are shown in English.")
        self.log("Tip: Resize the window or drag the separator above the log area.")

    def show_quality_help_popup(self, title, body):
        popup = tk.Toplevel(self.root)
        popup.title(title)
        popup.transient(self.root)
        popup.grab_set()
        popup.resizable(False, False)

        is_fa = self.lang == "fa"

        container = ttk.Frame(popup, padding=14)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)

        top = ttk.Frame(container)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)

        ttk.Label(
            top,
            text=title,
            font=("Tahoma" if is_fa else "Arial", 12, "bold"),
            anchor=("e" if is_fa else "w"),
            justify=("right" if is_fa else "left")
        ).grid(row=0, column=0, sticky=("e" if is_fa else "w"))

        ttk.Button(
            top,
            text="✕",
            width=3,
            command=popup.destroy
        ).grid(row=0, column=1, sticky="e")

        ttk.Separator(container).grid(row=1, column=0, sticky="ew", pady=8)

        text_widget = tk.Text(
            container,
            width=78,
            height=18,
            wrap="word",
            font=("Tahoma" if is_fa else "Arial", 10),
            relief="flat",
            borderwidth=0
        )
        text_widget.grid(row=2, column=0, sticky="nsew")

        if is_fa:
            # RTL rendering for Persian help text.
            # The RLM mark keeps mixed Persian/English terms from breaking line direction.
            rtl_body = "\u200f" + body.replace("\n", "\n\u200f")
            text_widget.tag_configure("rtl", justify="right", rmargin=10, lmargin1=10, lmargin2=10)
            text_widget.insert("1.0", rtl_body, "rtl")
        else:
            text_widget.tag_configure("ltr", justify="left", lmargin1=4, lmargin2=4)
            text_widget.insert("1.0", body, "ltr")

        text_widget.configure(state="disabled")

        button_frame = ttk.Frame(container)
        button_frame.grid(row=3, column=0, sticky="e", pady=(10, 0))

        ttk.Button(
            button_frame,
            text="OK",
            command=popup.destroy
        ).pack(side="right")

        popup.update_idletasks()
        x = self.root.winfo_rootx() + max(20, (self.root.winfo_width() - popup.winfo_width()) // 2)
        y = self.root.winfo_rooty() + max(20, (self.root.winfo_height() - popup.winfo_height()) // 2)
        popup.geometry(f"+{x}+{y}")

    def show_gpu_quality_help(self):
        if self.lang == "fa":
            title = "راهنمای GPU Quality"
            body = (
                "کیفیت GPU، کیفیت فشرده‌سازی در حالت کارت گرافیک را کنترل می‌کند.\n\n"
                "بازه مجاز: 18 تا 45\n\n"
                "عدد کمتر یعنی:\n"
                "- کیفیت تصویر بهتر\n"
                "- حجم فایل بیشتر\n"
                "- فشار کمتر برای فشرده‌سازی شدید\n\n"
                "عدد بالاتر یعنی:\n"
                "- حجم فایل کمتر\n"
                "- فشرده‌سازی بیشتر\n"
                "- احتمال افت کیفیت بیشتر\n\n"
                "راهنمای سریع:\n"
                "18 تا 25: کیفیت خیلی بالا، حجم بیشتر\n"
                "26 تا 32: تعادل خوب بین کیفیت و حجم\n"
                "33 تا 36: حجم کمتر، مناسب کلاس، آموزش و ویدیوهای کم‌تحرک\n"
                "37 تا 45: فشرده‌سازی شدیدتر، احتمال افت کیفیت بیشتر\n\n"
                "برای ویدیوهایی که از قبل فشرده هستند:\n"
                "اگر می‌خواهید تغییر کیفیت با چشم کمتر دیده شود، معمولاً 33 تا 36 مناسب‌تر است.\n"
                "اگر هدف حجم خیلی کمتر است، 38 تا 40 را تست کنید، اما افت کیفیت ممکن است در بعضی صحنه‌ها دیده شود.\n\n"
                "نکته: این گزینه بیشتر روی خروجی‌هایی اثر دارد که با شتاب‌دهنده سخت‌افزاری مثل NVIDIA، Intel یا AMD پردازش می‌شوند."
            )
        else:
            title = "GPU Quality Guide"
            body = (
                "GPU Quality controls compression quality in hardware-accelerated GPU mode.\n\n"
                "Allowed range: 18 to 45\n\n"
                "Lower number means:\n"
                "- better visual quality\n"
                "- larger output file\n"
                "- less aggressive compression\n\n"
                "Higher number means:\n"
                "- smaller output file\n"
                "- stronger compression\n"
                "- higher chance of visible quality loss\n\n"
                "Quick guide:\n"
                "18 to 25: very high quality, larger file\n"
                "26 to 32: balanced quality and size\n"
                "33 to 36: smaller file, good for classes, tutorials and low-motion videos\n"
                "37 to 45: stronger compression, higher quality-loss risk\n\n"
                "For already compressed videos:\n"
                "Use 33 to 36 if you want less visible quality change.\n"
                "Use 38 to 40 only when much smaller size is more important, because some scenes may show quality loss.\n\n"
                "Note: this setting mainly affects outputs encoded with hardware acceleration such as NVIDIA, Intel or AMD encoders."
            )

        self.show_quality_help_popup(title, body)

    def show_cpu_crf_help(self):
        if self.lang == "fa":
            title = "راهنمای CPU CRF"
            body = (
                "کیفیت CPU، کیفیت فشرده‌سازی در حالت پردازنده را کنترل می‌کند.\n\n"
                "این گزینه زمانی مهم است که برنامه با CPU کار کند یا شتاب‌دهنده سخت‌افزاری در دسترس نباشد.\n\n"
                "بازه پیشنهادی: 18 تا 45\n\n"
                "عدد کمتر یعنی:\n"
                "- کیفیت بهتر\n"
                "- حجم بیشتر\n"
                "- پردازش معمولاً سنگین‌تر و کندتر\n\n"
                "عدد بالاتر یعنی:\n"
                "- حجم کمتر\n"
                "- فشرده‌سازی بیشتر\n"
                "- احتمال افت کیفیت بیشتر\n\n"
                "راهنمای سریع:\n"
                "18 تا 24: کیفیت بالا، حجم بیشتر\n"
                "25 تا 30: حالت متعادل\n"
                "31 تا 34: حجم کمتر، مناسب کلاس و آموزش\n"
                "35 تا 45: فشرده‌سازی شدیدتر، احتمال افت کیفیت بیشتر\n\n"
                "برای ویدیوهای از قبل فشرده‌شده:\n"
                "اگر نمی‌خواهید افت کیفیت واضح باشد، معمولاً 31 تا 34 مناسب‌تر است.\n"
                "برای حجم خیلی کمتر، 35 تا 38 را تست کنید؛ اما کیفیت تضمین نمی‌شود.\n\n"
                "نکته: کیفیت CPU در حالت گرافیکی عامل اصلی نیست؛ در حالت گرافیکی معمولاً کیفیت GPU مهم‌تر است."
            )
        else:
            title = "CPU CRF Guide"
            body = (
                "CPU CRF controls compression quality in CPU encoding mode.\n\n"
                "This setting matters when the app uses CPU fallback or when hardware acceleration is not available.\n\n"
                "Recommended range: 18 to 45\n\n"
                "Lower number means:\n"
                "- better visual quality\n"
                "- larger output file\n"
                "- usually slower/heavier processing\n\n"
                "Higher number means:\n"
                "- smaller output file\n"
                "- stronger compression\n"
                "- higher chance of visible quality loss\n\n"
                "Quick guide:\n"
                "18 to 24: high quality, larger file\n"
                "25 to 30: balanced mode\n"
                "31 to 34: smaller file, good for classes and tutorials\n"
                "35 to 45: stronger compression, higher quality-loss risk\n\n"
                "For already compressed videos:\n"
                "Use 31 to 34 if you want less visible quality change.\n"
                "Use 35 to 38 only when much smaller size is more important; quality cannot be guaranteed.\n\n"
                "Note: CPU CRF is not the main quality control in GPU mode. In GPU mode, GPU Quality is usually more important."
            )

        self.show_quality_help_popup(title, body)

    def add_setting(self, parent, row_number, label, variable, hint, help_command=None):
        row = ttk.Frame(parent)
        row.grid(row=row_number, column=0, sticky="ew", padx=10, pady=4)
        row.columnconfigure(3, weight=1)

        label_anchor, hint_justify = self.align()

        ttk.Label(
            row,
            text=label,
            width=16,
            anchor="w"
        ).grid(row=0, column=0, sticky="w")

        entry = ttk.Entry(row, textvariable=variable, width=15)
        entry.grid(row=0, column=1, sticky="w")

        if help_command:
            ttk.Button(
                row,
                text="!",
                width=3,
                command=help_command
            ).grid(row=0, column=2, sticky="w", padx=(6, 0))

        ttk.Label(
            row,
            text=self.rtl(hint),
            anchor=label_anchor,
            justify=hint_justify,
            wraplength=720
        ).grid(row=0, column=3, sticky="ew", padx=10)

        return entry

    def add_slider_setting(self, parent, row_number, label, variable, from_value, to_value, hint, help_command=None):
        row = ttk.Frame(parent)
        row.grid(row=row_number, column=0, sticky="ew", padx=10, pady=4)
        row.columnconfigure(3, weight=1)
        row.columnconfigure(4, weight=1)

        label_anchor, hint_justify = self.align()

        ttk.Label(
            row,
            text=label,
            width=16,
            anchor="w"
        ).grid(row=0, column=0, sticky="w")

        value_label = ttk.Label(row, text=str(variable.get()), width=4, anchor="center")
        value_label.grid(row=0, column=1, sticky="w", padx=(0, 4))

        if help_command:
            ttk.Button(
                row,
                text="!",
                width=3,
                command=help_command
            ).grid(row=0, column=2, sticky="w", padx=(2, 6))

        scale = ttk.Scale(
            row,
            from_=from_value,
            to=to_value,
            orient="horizontal",
            length=240
        )
        scale.set(clamp_int(variable.get(), from_value, to_value, 32))
        scale.grid(row=0, column=3, sticky="ew", padx=(0, 8))

        def on_scale(value):
            int_value = clamp_int(value, from_value, to_value, 32)
            variable.set(str(int_value))
            value_label.config(text=str(int_value))

        scale.configure(command=on_scale)

        # Keep slider synced when preset changes the variable.
        def on_var_changed(*_):
            int_value = clamp_int(variable.get(), from_value, to_value, 32)
            current = int(round(float(scale.get())))
            if current != int_value:
                scale.set(int_value)
            value_label.config(text=str(int_value))

        variable.trace_add("write", on_var_changed)

        ttk.Label(
            row,
            text=self.rtl(hint),
            anchor=label_anchor,
            justify=hint_justify,
            wraplength=720
        ).grid(row=0, column=4, sticky="ew", padx=10)

        return scale

    def add_combo_setting(self, parent, row_number, label, variable, values, hint):
        row = ttk.Frame(parent)
        row.grid(row=row_number, column=0, sticky="ew", padx=10, pady=4)
        row.columnconfigure(2, weight=1)

        label_anchor, hint_justify = self.align()

        ttk.Label(
            row,
            text=label,
            width=16,
            anchor="w"
        ).grid(row=0, column=0, sticky="w")

        combo = ttk.Combobox(
            row,
            textvariable=variable,
            values=values,
            width=28,
            state="readonly"
        )
        combo.grid(row=0, column=1, sticky="w")

        ttk.Label(
            row,
            text=self.rtl(hint),
            anchor=label_anchor,
            justify=hint_justify,
            wraplength=720
        ).grid(row=0, column=2, sticky="ew", padx=10)

        return combo

    def on_preset_changed(self):
        self.apply_preset()
        self.save_current_settings()

    def on_hardware_preference_changed(self):
        self.save_current_settings()
        if not self.is_running:
            self.check_gpu_status()

    def apply_preset(self):
        preset_name = self.preset_var.get()

        if preset_name == "Custom":
            return

        preset = PRESETS.get(preset_name)
        if not preset:
            return

        self.workers_var.set(preset["workers"])
        self.height_var.set(preset["height"])
        self.fps_var.set(preset["fps"])
        self.output_format_var.set(preset["output_format"])
        self.performance_mode_var.set(preset.get("performance_mode", "Stable"))
        self.processing_strategy_var.set(preset.get("processing_strategy", "Auto Balanced"))
        self.hardware_preference_var.set(preset.get("hardware_preference", "Auto Best Available"))
        self.general_safe_mode_var.set(preset.get("general_safe_mode", "On"))
        self.hardware_decode_var.set(preset.get("hardware_decode", "Off"))
        self.nvenc_quality_var.set(preset["gpu_quality"])
        self.cpu_crf_var.set(preset["cpu_crf"])
        self.audio_bitrate_var.set(preset["audio_bitrate"])
        self.audio_channels_var.set(preset["audio_channels"])

    # ======================================================
    # UI LOCK DURING COMPRESSION
    # ======================================================

    def set_controls_running_state(self, running: bool):
        """
        Prevent changing the job queue/settings while compression is running.
        This fixes the bug where users could add files during processing.
        """
        state_normal = "disabled" if running else "normal"
        state_readonly = "disabled" if running else "readonly"

        for attr in [
            "select_videos_button",
            "browse_output_button",
            "open_output_button",
            "save_log_button",
            "clear_log_button",
        ]:
            widget = getattr(self, attr, None)
            if widget is not None:
                try:
                    widget.configure(state=state_normal)
                except Exception:
                    pass

        for attr in [
            "preset_combo",
            "output_format_combo",
            "performance_mode_combo",
            "processing_strategy_combo",
            "hardware_preference_combo",
            "general_safe_mode_combo",
            "hardware_decode_combo",
            "simple_level_combo",
            "simple_fast_check",
        ]:
            widget = getattr(self, attr, None)
            if widget is not None:
                try:
                    widget.configure(state=state_readonly)
                except Exception:
                    pass

        for attr in [
            "workers_entry",
            "height_entry",
            "fps_entry",
            "gpu_quality_slider",
            "cpu_crf_slider",
            "audio_bitrate_entry",
            "audio_channels_entry",
            "output_entry",
        ]:
            widget = getattr(self, attr, None)
            if widget is not None:
                try:
                    widget.configure(state=state_normal)
                except Exception:
                    pass

        self.refresh_selected_files_list()

    # ======================================================
    # FILE SELECTION / DND
    # ======================================================

    def handle_drop(self, event):
        if self.is_running:
            self.log("Input changes are locked while compression is running.")
            return

        try:
            raw_files = self.root.tk.splitlist(event.data)
            paths = []
            for item in raw_files:
                p = Path(item)
                if p.is_file() and p.suffix.lower() in VALID_EXTENSIONS:
                    paths.append(p)
            if paths:
                self.add_selected_files(paths)
        except Exception as e:
            self.log(f"Drag and drop failed: {e}")
            messagebox.showerror("Error", f"Drag and drop failed:\n{e}")

    def add_selected_files(self, paths):
        existing = {str(p.resolve()).lower() for p in self.selected_files}
        for p in paths:
            try:
                key = str(p.resolve()).lower()
            except Exception:
                key = str(p).lower()
            if key not in existing:
                self.selected_files.append(p)
                existing.add(key)

        self.update_files_label()
        if paths:
            self.log(f"Input queue updated. Selected files: {len(self.selected_files)}")

    def select_files(self):
        if self.is_running:
            self.log("Input changes are locked while compression is running.")
            return

        files = filedialog.askopenfilenames(
            title="Select videos",
            filetypes=[
                (
                    "Video files",
                    "*.mp4 *.mkv *.mov *.avi *.webm *.flv *.wmv *.m4v *.3gp *.mpeg *.mpg *.ts *.mts *.m2ts"
                ),
                ("All files", "*.*")
            ]
        )

        if files:
            self.add_selected_files([Path(f) for f in files])

    def update_files_label(self):
        if self.selected_files:
            self.files_label.config(text=self.rtl(f"{len(self.selected_files)} {self.t('files_selected')}"))
        else:
            self.files_label.config(text=self.rtl(self.t("no_files")))

        self.refresh_selected_files_list()

    def refresh_selected_files_list(self):
        if not hasattr(self, "files_list_frame") or not self.files_list_frame.winfo_exists():
            return

        for widget in self.files_list_frame.winfo_children():
            widget.destroy()

        if not self.selected_files:
            ttk.Label(
                self.files_list_frame,
                text=self.rtl(self.t("no_files")),
                font=("Arial", 9, "italic")
            ).grid(row=0, column=0, sticky="w", padx=8, pady=6)
            return

        for index, path in enumerate(self.selected_files):
            row = ttk.Frame(self.files_list_frame)
            row.grid(row=index, column=0, sticky="ew", padx=4, pady=2)
            row.columnconfigure(0, weight=1)

            try:
                size_mb = get_file_size_mb(path)
                size_text = f" - {format_size_mb(size_mb)}" if size_mb is not None else ""
            except Exception:
                size_text = ""

            display_text = f"{index + 1}. {Path(path).name}{size_text}"

            ttk.Label(
                row,
                text=display_text,
                anchor="w"
            ).grid(row=0, column=0, sticky="ew", padx=(4, 8))

            remove_button = ttk.Button(
                row,
                text="✕",
                width=3,
                command=lambda i=index: self.remove_selected_file(i)
            )
            remove_button.grid(row=0, column=1, sticky="e")

            if self.is_running:
                remove_button.config(state="disabled")

    def remove_selected_file(self, index):
        if self.is_running:
            self.log("Input changes are locked while compression is running.")
            return

        try:
            removed = self.selected_files.pop(index)
            self.log(f"Removed from input queue: {Path(removed).name}")
        except Exception:
            pass

        self.update_files_label()

    def select_output_folder(self):
        if self.is_running:
            self.log("Output folder cannot be changed while compression is running.")
            return

        folder = filedialog.askdirectory(title="Select output folder")
        if folder:
            self.output_var.set(folder)
            self.save_current_settings()

    # ======================================================
    # LOGGING
    # ======================================================

    def log(self, text):
        self.log_queue.put(str(text))

    def process_log_queue(self):
        try:
            while True:
                text = self.log_queue.get_nowait()
                if hasattr(self, "log_box") and self.log_box.winfo_exists():
                    self.log_box.insert("end", text + "\n")
                    self.log_box.see("end")
        except queue.Empty:
            pass

        self.root.after(100, self.process_log_queue)

    def clear_log(self):
        if hasattr(self, "log_box") and self.log_box.winfo_exists():
            self.log_box.delete("1.0", "end")

    def save_log_to_file(self):
        if not hasattr(self, "log_box") or not self.log_box.winfo_exists():
            return

        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        default_path = LOGS_DIR / f"videox_log_{timestamp}.txt"

        file_path = filedialog.asksaveasfilename(
            title="Save log",
            initialfile=default_path.name,
            defaultextension=".txt",
            filetypes=[("Text file", "*.txt"), ("All files", "*.*")]
        )

        if not file_path:
            return

        try:
            content = self.log_box.get("1.0", "end").strip()
            Path(file_path).write_text(content, encoding="utf-8")
            messagebox.showinfo("Done", "Log file saved.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not save log:\n{e}")

    def auto_save_log(self):
        if not hasattr(self, "log_box") or not self.log_box.winfo_exists():
            return None

        try:
            path = self.current_session_log_path
            if not path:
                timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                path = LOGS_DIR / f"videox_auto_log_{timestamp}.txt"
            content = self.log_box.get("1.0", "end").strip()
            path.write_text(content, encoding="utf-8")
            self.current_session_log_path = path
            return path
        except Exception:
            return None

    def open_logs_folder(self):
        try:
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(str(LOGS_DIR))
        except Exception as e:
            messagebox.showerror("Error", f"Could not open logs folder:\n{e}")

    def get_current_ui_log_text(self):
        try:
            if hasattr(self, "log_box") and self.log_box.winfo_exists():
                return self.log_box.get("1.0", "end").strip()
        except Exception:
            pass
        return ""

    def create_diagnostic_report(self, title="Diagnostic Report", error_details=None, settings=None, encoder_info=None, file_path=None, stderr_text=None):
        """
        Create a detailed diagnostic report file for support/debugging.
        This function is safe to call manually or automatically after errors.
        """
        try:
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            report_path = LOGS_DIR / f"videox_bug_report_{now_timestamp_for_file()}.txt"

            lines = []
            lines.append("=" * 80)
            lines.append(f"{APP_NAME} {APP_VERSION} - {title}")
            lines.append("=" * 80)
            lines.append("")

            lines.append("[SYSTEM INFO]")
            for k, v in collect_basic_system_info(self.ffmpeg_path, self.ffprobe_path).items():
                lines.append(f"{k}: {safe_text(v)}")
            lines.append("")

            lines.append("[NVIDIA-SMI]")
            lines.append(collect_nvidia_smi_info())
            lines.append("")

            lines.append("[FFMPEG VERSION]")
            lines.append(collect_ffmpeg_version(self.ffmpeg_path))
            lines.append("")

            lines.append("[IMPORTANT ENCODERS]")
            try:
                available = get_available_encoders(self.ffmpeg_path)
                for enc in [
                    "hevc_nvenc", "h264_nvenc",
                    "hevc_qsv", "h264_qsv",
                    "hevc_amf", "h264_amf",
                    "libx265", "libx264", "libvpx-vp9"
                ]:
                    lines.append(f"{enc}: {'YES' if enc in available else 'NO'}")
            except Exception as e:
                lines.append(f"Could not list encoders: {e}")
            lines.append("")

            lines.append("[ENCODER RUNTIME TESTS]")
            try:
                for enc in ["hevc_nvenc", "h264_nvenc", "hevc_qsv", "h264_qsv", "hevc_amf", "h264_amf"]:
                    available = get_available_encoders(self.ffmpeg_path)
                    if enc not in available:
                        lines.append(f"{enc}: not included")
                        continue
                    ok, err = test_video_encoder(self.ffmpeg_path, enc)
                    lines.append(f"{enc}: {'OK' if ok else 'FAILED'}")
                    if err and not ok:
                        lines.append(f"  error: {err[-1000:]}")
            except Exception as e:
                lines.append(f"Runtime tests failed: {e}")
            lines.append("")

            lines.append("[SELECTED SETTINGS]")
            if settings:
                for k, v in settings.items():
                    if k == "files":
                        lines.append(f"files: {[str(x) for x in v]}")
                    elif k == "encoder_info":
                        lines.append("encoder_info: <see selected encoder section>")
                    else:
                        lines.append(f"{k}: {safe_text(v)}")
            else:
                try:
                    lines.append(f"preset: {self.preset_var.get() if hasattr(self, 'preset_var') else 'N/A'}")
                    lines.append(f"output_format: {self.output_format_var.get() if hasattr(self, 'output_format_var') else 'N/A'}")
                    lines.append(f"performance_mode: {self.performance_mode_var.get() if hasattr(self, 'performance_mode_var') else 'N/A'}")
                    lines.append(f"processing_strategy: {self.processing_strategy_var.get() if hasattr(self, 'processing_strategy_var') else 'N/A'}")
                    lines.append(f"hardware_preference: {self.hardware_preference_var.get() if hasattr(self, 'hardware_preference_var') else 'N/A'}")
                    lines.append(f"general_safe_mode: {self.general_safe_mode_var.get() if hasattr(self, 'general_safe_mode_var') else 'N/A'}")
                    lines.append(f"hardware_decode: {self.hardware_decode_var.get() if hasattr(self, 'hardware_decode_var') else 'N/A'}")
                    lines.append(f"height: {self.height_var.get() if hasattr(self, 'height_var') else 'N/A'}")
                    lines.append(f"fps: {self.fps_var.get() if hasattr(self, 'fps_var') else 'N/A'}")
                    lines.append(f"workers: {self.workers_var.get() if hasattr(self, 'workers_var') else 'N/A'}")
                    lines.append(f"gpu_quality: {self.nvenc_quality_var.get() if hasattr(self, 'nvenc_quality_var') else 'N/A'}")
                    lines.append(f"cpu_crf: {self.cpu_crf_var.get() if hasattr(self, 'cpu_crf_var') else 'N/A'}")
                    lines.append(f"audio_bitrate: {self.audio_bitrate_var.get() if hasattr(self, 'audio_bitrate_var') else 'N/A'}")
                    lines.append(f"audio_channels: {self.audio_channels_var.get() if hasattr(self, 'audio_channels_var') else 'N/A'}")
                    lines.append(f"output_folder: {self.output_var.get() if hasattr(self, 'output_var') else 'N/A'}")
                except Exception as e:
                    lines.append(f"Could not collect UI settings: {e}")
            lines.append("")

            lines.append("[SELECTED ENCODER]")
            if encoder_info:
                for k, v in encoder_info.items():
                    lines.append(f"{k}: {safe_text(v)}")
            else:
                try:
                    fmt = self.output_format_var.get() if hasattr(self, "output_format_var") else "mp4"
                    strategy = self.processing_strategy_var.get() if hasattr(self, "processing_strategy_var") else "Auto Balanced"
                    selected = detect_best_video_encoder(self.ffmpeg_path, fmt, strategy, self.hardware_preference_var.get() if hasattr(self, "hardware_preference_var") else "Auto Best Available", legacy_nvidia_ffmpeg_path=self.legacy_nvidia_ffmpeg_path)
                    for k, v in selected.items():
                        lines.append(f"{k}: {safe_text(v)}")
                except Exception as e:
                    lines.append(f"Could not detect selected encoder: {e}")
            lines.append("")

            lines.append("[CURRENT FILE]")
            lines.append(str(file_path) if file_path else "N/A")
            lines.append("")

            lines.append("[ERROR DETAILS]")
            lines.append(safe_text(error_details) if error_details else "N/A")
            lines.append("")

            lines.append("[FFMPEG STDERR]")
            lines.append(safe_text(stderr_text[-5000:] if stderr_text else "N/A"))
            lines.append("")

            lines.append("[CURRENT UI LOG]")
            lines.append(self.get_current_ui_log_text()[-12000:] or "N/A")
            lines.append("")

            report_path.write_text("\n".join(lines), encoding="utf-8")
            self.current_bug_report_path = report_path
            self.log(f"Diagnostic report saved: {report_path}")
            return report_path

        except Exception as e:
            self.log(f"Could not create diagnostic report: {e}")
            return None

    def export_bug_report_manual(self):
        path = self.create_diagnostic_report(
            title="Manual Diagnostic Report",
            error_details=self.last_error_details
        )
        if path:
            messagebox.showinfo("Done", f"Diagnostic report saved:\n{path}")

    def set_current_progress(self, value, label=None):
        def update():
            if hasattr(self, "current_progress") and self.current_progress.winfo_exists():
                self.current_progress["value"] = max(0, min(100, value))
            if label and hasattr(self, "progress_label") and self.progress_label.winfo_exists():
                self.progress_label.config(text=label)
        self.root.after(0, update)

    def set_total_progress(self, value):
        def update():
            if hasattr(self, "total_progress") and self.total_progress.winfo_exists():
                self.total_progress["value"] = max(0, min(100, value))
        self.root.after(0, update)

    # ======================================================
    # SYSTEM ACTIONS
    # ======================================================

    def check_gpu_status(self):
        if not self.ffmpeg_path:
            self.gpu_label.config(text=self.rtl(self.t("ffmpeg_missing")))
            return

        if hasattr(self, "gpu_label") and self.gpu_label.winfo_exists():
            pref = self.hardware_preference_var.get() if hasattr(self, "hardware_preference_var") else "Auto Best Available"
            self.gpu_label.config(text=self.rtl(f"GPU Preference: {pref} | Checking available hardware..."))

        def worker():
            output_format = "mp4"
            if hasattr(self, "output_format_var"):
                output_format = self.output_format_var.get()

            available_preferences, preference_details = get_runtime_gpu_preference_values(
                self.ffmpeg_path,
                self.legacy_nvidia_ffmpeg_path,
                output_format
            )

            current_preference = self.hardware_preference_var.get() if hasattr(self, "hardware_preference_var") else "Auto Best Available"
            effective_preference = current_preference
            if current_preference not in available_preferences:
                effective_preference = "Auto Best Available"

            encoder_info = detect_best_video_encoder(
                self.ffmpeg_path,
                output_format,
                self.processing_strategy_var.get() if hasattr(self, "processing_strategy_var") else "Auto Balanced",
                effective_preference,
                legacy_nvidia_ffmpeg_path=self.legacy_nvidia_ffmpeg_path
            )
            encoder_info["available_gpu_preferences"] = available_preferences
            encoder_info["preference_details"] = preference_details
            encoder_info["requested_preference"] = current_preference
            encoder_info["effective_preference"] = effective_preference

            def update_ui():
                self.update_gpu_preference_options(available_preferences, effective_preference, current_preference)
                self.update_gpu_label(encoder_info)

            self.root.after(0, update_ui)

        threading.Thread(target=worker, daemon=True).start()

    def update_gpu_preference_options(self, available_preferences, effective_preference=None, requested_preference=None):
        self.available_gpu_preferences = tuple(available_preferences or ("Auto Best Available", "CPU Only"))

        combo = getattr(self, "hardware_preference_combo", None)
        if combo is not None and combo.winfo_exists():
            try:
                combo.configure(values=self.available_gpu_preferences)
            except Exception:
                pass

        if hasattr(self, "hardware_preference_var"):
            current = self.hardware_preference_var.get()
            if current not in self.available_gpu_preferences:
                self.hardware_preference_var.set(effective_preference or "Auto Best Available")

    def update_pipeline_hint_label(self, *_):
        """Show the real meaning of Performance Mode, Processing Strategy and Hardware Decode.

        This label is intentionally explanatory only. It does not change encoding logic.
        The goal is to prevent users from thinking that every option moves the whole
        pipeline to the GPU on every vendor.
        """
        label = getattr(self, "pipeline_hint_label", None)
        if label is None:
            return
        try:
            if not label.winfo_exists():
                return
        except Exception:
            return

        lang = getattr(self, "language", "en")
        performance = self.performance_mode_var.get() if hasattr(self, "performance_mode_var") else "Stable"
        strategy = self.processing_strategy_var.get() if hasattr(self, "processing_strategy_var") else "Auto Balanced"
        preference = self.hardware_preference_var.get() if hasattr(self, "hardware_preference_var") else "Auto Best Available"
        hardware_decode = self.hardware_decode_var.get() if hasattr(self, "hardware_decode_var") else "Off"
        output_format = self.output_format_var.get() if hasattr(self, "output_format_var") else "mp4"

        encoder_info = getattr(self, "last_encoder_info", None) or {}
        vendor = encoder_info.get("vendor") or "Auto"
        encoder_name = encoder_info.get("name") or "auto"

        if output_format == "webm":
            if lang == "fa":
                text = "Pipeline: Decode: CPU | Scale: CPU | Encode: CPU VP9. خروجی WEBM معمولاً مسیر GPU Encode را استفاده نمی‌کند."
            else:
                text = "Pipeline: Decode: CPU | Scale: CPU | Encode: CPU VP9. WEBM usually does not use GPU encoding."
            label.config(text=self.rtl(text))
            return

        # Decode/scale estimate based on current options.
        if hardware_decode == "Off":
            decode = "CPU"
            scale = "CPU"
        elif hardware_decode == "Auto":
            decode = "Hardware Auto"
            scale = "CPU"
        else:  # Aggressive
            if vendor == "NVIDIA" and strategy == "Maximum Hardware Acceleration":
                decode = "NVIDIA CUDA"
                scale = "NVIDIA CUDA"
            elif vendor == "NVIDIA":
                decode = "NVIDIA CUDA"
                scale = "CPU"
            else:
                decode = "Hardware Auto"
                scale = "CPU"

        if strategy == "CPU Only" or preference == "CPU Only":
            encode = "CPU"
        elif encoder_info.get("kind") == "hardware":
            encode = f"{encoder_name} / {vendor}"
        elif preference in ("NVIDIA NVENC", "Intel QSV", "AMD AMF", "Auto Best Available"):
            encode = preference
        else:
            encode = "CPU fallback"

        if lang == "fa":
            perf_note = "Stable: پایدارتر؛ High Throughput: فقط برای چند فایل همزمان مفیدتر است."
            if strategy == "Maximum Hardware Acceleration" and not (vendor == "NVIDIA" and hardware_decode == "Aggressive"):
                strategy_note = "نکته: Maximum Hardware Acceleration فقط در حالت NVIDIA + Aggressive واقعاً Decode/Scale را بیشتر به GPU می‌برد؛ برای AMD/Intel عمدتاً Encode با GPU می‌ماند."
            elif strategy == "CPU Only":
                strategy_note = "CPU Only یعنی GPU Encode خاموش می‌شود."
            else:
                strategy_note = "Auto Balanced برای بیشتر سیستم‌ها پایدارتر است."
            text = f"Pipeline preview: Decode: {decode} | Scale: {scale} | Encode: {encode}. {perf_note} {strategy_note}"
        else:
            perf_note = "Stable is safer; High Throughput mainly helps when processing multiple files."
            if strategy == "Maximum Hardware Acceleration" and not (vendor == "NVIDIA" and hardware_decode == "Aggressive"):
                strategy_note = "Note: Maximum Hardware Acceleration only moves more of the pipeline to GPU in NVIDIA + Aggressive mode; on AMD/Intel it mainly remains GPU encode with CPU scaling."
            elif strategy == "CPU Only":
                strategy_note = "CPU Only disables GPU encoding."
            else:
                strategy_note = "Auto Balanced is the safest default for most systems."
            text = f"Pipeline preview: Decode: {decode} | Scale: {scale} | Encode: {encode}. {perf_note} {strategy_note}"

        label.config(text=self.rtl(text))

    def update_gpu_label(self, encoder_info):
        if not hasattr(self, "gpu_label") or not self.gpu_label.winfo_exists():
            return

        self.last_encoder_info = encoder_info

        requested = encoder_info.get("requested_preference") or encoder_info.get("hardware_preference") or "Auto Best Available"
        effective = encoder_info.get("effective_preference") or encoder_info.get("hardware_preference") or requested
        profile = encoder_info.get("ffmpeg_profile", get_ffmpeg_profile_name(self.ffmpeg_path))
        available = encoder_info.get("available_gpu_preferences") or self.available_gpu_preferences
        available_text = ", ".join([item.replace("Auto Best Available", "Auto") for item in available])

        if encoder_info.get("kind") == "hardware":
            selected = f"{encoder_info.get('name')} / {encoder_info.get('vendor')}"
            text = f"GPU Preference: {effective} | Selected: {selected} | FFmpeg: {profile}"
        else:
            selected = f"{encoder_info.get('name', 'CPU')} / CPU"
            text = f"GPU Preference: {effective} | Selected: {selected} | CPU fallback"

        if requested != effective:
            text += f" | Requested {requested} is not available"

        text += f" | Available: {available_text}"
        self.gpu_label.config(text=self.rtl(text))
        self.update_pipeline_hint_label()

    def run_gpu_diagnostics_thread(self):
        if not self.ffmpeg_path:
            messagebox.showerror("Error", "FFmpeg was not found.")
            return

        threading.Thread(target=self.run_gpu_diagnostics, daemon=True).start()

    def run_gpu_diagnostics(self):
        self.log("===================================")
        self.log("GPU DIAGNOSTICS")
        self.log(f"Modern/Primary FFmpeg path: {self.ffmpeg_path}")
        self.log(f"Modern/Primary FFmpeg profile: {get_ffmpeg_profile_name(self.ffmpeg_path) if self.ffmpeg_path else 'N/A'}")
        self.log(f"Modern/Primary FFprobe path: {self.ffprobe_path or 'Not found'}")
        self.log(f"Legacy NVIDIA FFmpeg path: {self.legacy_nvidia_ffmpeg_path or 'Not found'}")
        self.log(f"Legacy NVIDIA FFprobe path: {self.legacy_nvidia_ffprobe_path or 'Not found'}")

        nvidia_report = get_nvidia_driver_report()
        self.log("NVIDIA driver diagnostics:")
        self.log(f"- Detected: {'YES' if nvidia_report.get('detected') else 'NO'}")
        if nvidia_report.get("detected"):
            self.log(f"- GPU: {nvidia_report.get('name')}")
            self.log(f"- Driver: {nvidia_report.get('driver_version')}")
            self.log(f"- Level: {nvidia_report.get('level')}")
        self.log(f"- Message: {nvidia_report.get('message')}")

        available = get_available_encoders(self.ffmpeg_path)

        interesting = [
            "hevc_nvenc", "h264_nvenc",
            "hevc_qsv", "h264_qsv",
            "hevc_amf", "h264_amf",
            "libx265", "libx264", "libvpx-vp9"
        ]

        self.log("Available important encoders in primary FFmpeg:")
        for enc in interesting:
            self.log(f"- {enc}: {'YES' if enc in available else 'NO'}")

        self.log("Runtime encoder tests with primary FFmpeg:")

        for enc in ["hevc_nvenc", "h264_nvenc", "hevc_qsv", "h264_qsv", "hevc_amf", "h264_amf"]:
            if enc not in available:
                self.log(f"- {enc}: not included in this FFmpeg build")
                continue

            ok, err = test_video_encoder(self.ffmpeg_path, enc)
            if ok:
                self.log(f"- {enc}: OK")
            else:
                clean_err = err[-500:] if err else "No details"
                self.log(f"- {enc}: FAILED")
                self.log(f"  Reason: {clean_err}")

        if self.legacy_nvidia_ffmpeg_path:
            legacy_available = get_available_encoders(self.legacy_nvidia_ffmpeg_path)
            self.log("Runtime NVIDIA encoder tests with legacy-nvidia FFmpeg:")

            for enc in ["hevc_nvenc", "h264_nvenc"]:
                if enc not in legacy_available:
                    self.log(f"- {enc}: not included in legacy-nvidia FFmpeg")
                    continue

                ok, err = test_video_encoder(self.legacy_nvidia_ffmpeg_path, enc)
                if ok:
                    self.log(f"- {enc}: OK")
                else:
                    clean_err = err[-500:] if err else "No details"
                    self.log(f"- {enc}: FAILED")
                    self.log(f"  Reason: {clean_err}")
        else:
            self.log("Legacy NVIDIA FFmpeg: not found. Skipping legacy NVENC tests.")

        selected = detect_best_video_encoder(
            self.ffmpeg_path,
            self.output_format_var.get() if hasattr(self, "output_format_var") else "mp4",
            self.processing_strategy_var.get() if hasattr(self, "processing_strategy_var") else "Auto Balanced",
            self.hardware_preference_var.get() if hasattr(self, "hardware_preference_var") else "Auto Best Available",
            legacy_nvidia_ffmpeg_path=self.legacy_nvidia_ffmpeg_path
        )

        self.log("Selected encoder for current output format:")
        self.log(f"- Encoder: {selected.get('name')}")
        self.log(f"- Mode: {selected.get('kind')}")
        self.log(f"- Vendor: {selected.get('vendor')}")
        self.log(f"- FFmpeg Profile: {selected.get('ffmpeg_profile')}")
        self.log(f"- FFmpeg Used: {selected.get('ffmpeg_path')}")
        self.log(f"- Legacy NVIDIA Used: {'YES' if selected.get('legacy_nvidia_used') else 'NO'}")
        self.log(f"- Message: {selected.get('message')}")
        self.log(f"- Processing Strategy: {self.processing_strategy_var.get() if hasattr(self, 'processing_strategy_var') else 'N/A'}")
        self.log(f"- GPU Preference: {self.hardware_preference_var.get() if hasattr(self, 'hardware_preference_var') else 'N/A'}")
        self.log(f"- Hardware Decode: {self.hardware_decode_var.get() if hasattr(self, 'hardware_decode_var') else 'N/A'}")
        self.log("- Pipeline plan is shown during actual compression because it depends on the selected file and output settings.")
        self.log("===================================")
        self.create_diagnostic_report(title="GPU Diagnostics Report")

    def open_output_folder(self):
        folder = None

        if self.last_output_dir:
            folder = self.last_output_dir
        elif hasattr(self, "output_var"):
            folder = Path(self.output_var.get())

        if not folder:
            return

        try:
            folder = Path(folder)
            folder.mkdir(parents=True, exist_ok=True)
            os.startfile(str(folder))
        except Exception as e:
            messagebox.showerror("Error", f"Could not open output folder:\n{e}")

    # ======================================================
    # VALIDATION
    # ======================================================

    def validate_settings(self):
        if not self.ffmpeg_path:
            messagebox.showerror("Error", "FFmpeg was not found. Put ffmpeg.exe in ffmpeg\\modern\\bin\\ffmpeg.exe or ffmpeg\\bin\\ffmpeg.exe.")
            return None

        if not self.selected_files:
            messagebox.showerror("Error", "No input videos selected.")
            return None

        if self.user_settings.get("ui_mode", "Advanced") == "Simple":
            self.apply_simple_level_to_vars()

        try:
            workers = int(self.workers_var.get())
            target_height = int(self.height_var.get())
            fps = int(self.fps_var.get())
            output_format = self.output_format_var.get().strip().lower()
            performance_mode = self.performance_mode_var.get().strip()
            processing_strategy = self.processing_strategy_var.get().strip()
            hardware_preference = self.hardware_preference_var.get().strip()
            general_safe_mode = self.general_safe_mode_var.get().strip()
            hardware_decode = self.hardware_decode_var.get().strip()
            nvenc_quality = clamp_int(self.nvenc_quality_var.get(), 18, 45, 32)
            self.nvenc_quality_var.set(str(nvenc_quality))
            cpu_crf = clamp_int(self.cpu_crf_var.get(), 18, 45, 30)
            self.cpu_crf_var.set(str(cpu_crf))
            audio_channels = int(self.audio_channels_var.get())
            audio_bitrate = self.audio_bitrate_var.get().strip()

            if workers < 1 or workers > 4:
                raise ValueError("Workers must be between 1 and 4.")

            if target_height < 144:
                raise ValueError("Height must be 144 or higher.")

            if fps < 0:
                raise ValueError("FPS cannot be negative.")

            if output_format not in OUTPUT_FORMATS:
                raise ValueError("Unsupported output format.")

            if performance_mode not in ("Stable", "High Throughput"):
                raise ValueError("Performance Mode must be Stable or High Throughput.")

            if processing_strategy not in ("Auto Balanced", "Maximum Hardware Acceleration", "Stable Mode", "CPU Only"):
                raise ValueError("Processing Strategy is invalid.")

            if hardware_preference not in GPU_PREFERENCE_VALUES:
                raise ValueError("GPU Preference is invalid.")

            if hasattr(self, "available_gpu_preferences") and hardware_preference not in self.available_gpu_preferences:
                # Hardware list can change after runtime tests. If a previously saved
                # preference is no longer available, use Auto instead of failing.
                hardware_preference = "Auto Best Available"
                self.hardware_preference_var.set(hardware_preference)

            if general_safe_mode not in ("On", "Off"):
                raise ValueError("General Safe Mode must be On or Off.")

            if hardware_decode not in ("Off", "Auto", "Aggressive"):
                raise ValueError("Hardware Decode must be Off, Auto or Aggressive.")

            if not 18 <= nvenc_quality <= 45:
                raise ValueError("GPU Quality must be between 18 and 45.")

            if not 18 <= cpu_crf <= 45:
                raise ValueError("CPU CRF must be between 18 and 45.")

            if audio_channels not in [1, 2]:
                raise ValueError("Audio channels must be 1 or 2.")

            if not re.match(r"^\d+k$", audio_bitrate):
                raise ValueError("Audio bitrate must be like 32k, 64k or 96k.")

            output_dir = Path(self.output_var.get())
            output_dir.mkdir(parents=True, exist_ok=True)

            self.check_disk_space(output_dir)

            self.check_motion_warnings(fps)

            self.check_precompressed_warnings()

            self.save_current_settings()

            return {
                "preset": self.preset_var.get(),
                "workers": workers,
                "target_height": target_height,
                "fps": fps,
                "output_format": output_format,
                "performance_mode": performance_mode,
                "processing_strategy": processing_strategy,
                "hardware_preference": hardware_preference,
                "general_safe_mode": general_safe_mode,
                "hardware_decode": hardware_decode,
                "nvenc_quality": nvenc_quality,
                "cpu_crf": cpu_crf,
                "audio_bitrate": audio_bitrate,
                "audio_channels": audio_channels,
                "output_dir": output_dir,
                "files": list(self.selected_files),
                "precompressed_warnings": getattr(self, "precompressed_warnings", [])
            }

        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return None
        except Exception as e:
            messagebox.showerror("Error", f"Invalid settings:\n{e}")
            return None

    def check_disk_space(self, output_dir):
        try:
            total_input = sum(p.stat().st_size for p in self.selected_files if p.exists())
            usage = shutil.disk_usage(output_dir)
            free_space = usage.free

            # Conservative check: at least 20% of input size or 500 MB.
            recommended_free = max(int(total_input * 0.20), 500 * 1024 * 1024)

            if free_space < recommended_free:
                answer = messagebox.askyesno(
                    "Disk Space Warning",
                    "The selected output drive may not have enough free space.\n\n"
                    f"Free space: {free_space / (1024**3):.2f} GB\n"
                    f"Recommended minimum: {recommended_free / (1024**3):.2f} GB\n\n"
                    "Do you want to continue anyway?"
                )
                if not answer:
                    raise ValueError("Operation cancelled because of low disk space.")
        except ValueError:
            raise
        except Exception:
            pass

    def check_motion_warnings(self, selected_fps):
        if selected_fps == 0:
            return

        high_fps_files = []
        for file_path in list(self.selected_files)[:5]:
            info = get_video_info(self.ffprobe_path, file_path)
            original_fps = info.get("fps")
            if original_fps and original_fps >= 50 and selected_fps < 30:
                high_fps_files.append((file_path.name, original_fps))

        if high_fps_files:
            details = "\n".join([f"- {name}: {fps:.1f} FPS" for name, fps in high_fps_files])
            answer = messagebox.askyesno(
                "FPS Warning",
                "Some selected videos appear to be high-FPS videos.\n\n"
                f"{details}\n\n"
                f"Selected output FPS: {selected_fps}\n\n"
                "This may reduce motion smoothness or create a frame-dropping feeling.\n"
                "Recommended value for high-motion videos is 0 to keep original FPS, or 30/60.\n\n"
                "Do you want to continue?"
            )
            if not answer:
                raise ValueError("Operation cancelled because selected FPS may be too low for high-motion videos.")

    def check_precompressed_warnings(self):
        """
        Warn users when selected files already appear highly compressed.
        The app can still compress them, but significant size reduction is not guaranteed.
        """
        warnings = []

        for file_path in list(self.selected_files)[:8]:
            info = get_video_info(self.ffprobe_path, file_path)
            is_compressed, reason = is_already_heavily_compressed(info)

            if is_compressed:
                warnings.append({
                    "file": file_path.name,
                    "reason": reason,
                    "suggestion": build_precompressed_suggestion(info),
                    "info": info
                })

        self.precompressed_warnings = warnings

        if not warnings:
            return

        shown = []
        for item in warnings[:5]:
            info = item["info"]
            shown.append(
                f"- {item['file']}\n"
                f"  Source: {info.get('width') or 'N/A'}x{info.get('height') or 'N/A'}, "
                f"FPS: {info.get('fps') or 'N/A'}, "
                f"Video bitrate: {format_kbps(estimate_video_bitrate(info))}, "
                f"Total bitrate: {format_kbps(info.get('bitrate'))}\n"
                f"  Reason: {item['reason']}"
            )

        details = "\n\n".join(shown)

        answer = messagebox.askyesno(
            "Already Compressed Video Warning",
            "Some selected videos already look highly compressed.\n\n"
            f"{details}\n\n"
            "VideoX can still try to reduce the size, but a big size reduction is not guaranteed.\n"
            "To force a smaller output, the app may need lower bitrate, lower resolution, stronger compression, "
            "or lower audio settings. This can reduce visual or audio quality.\n\n"
            "Suggestion: for these files, try Social Media / Ultra Small, Height 480, "
            "GPU Quality 36-40 or CPU CRF 34-38, and Audio 32k mono.\n\n"
            "Do you want to continue compression anyway?"
        )

        if not answer:
            raise ValueError("Operation cancelled because selected files appear to be already highly compressed.")

    # ======================================================
    # COMPRESSION
    # ======================================================

    def new_summary_data(self):
        return {
            "total_files": 0,
            "success": 0,
            "failed": 0,
            "cancelled": False,
            "total_input_mb": 0.0,
            "total_output_mb": 0.0,
            "results": []
        }

    def start_compression_thread(self):
        if self.is_running:
            messagebox.showinfo("Busy", "Compression is already running.")
            return

        settings = self.validate_settings()
        if not settings:
            return

        self.is_running = True
        self.cancel_requested.clear()
        self.summary_data = self.new_summary_data()

        cleanup_previous_logs()
        self.current_session_log_path = LOGS_DIR / f"videox_session_{now_timestamp_for_file()}.txt"
        self.current_bug_report_path = None
        self.last_error_details = None

        self.start_button.config(state="disabled")
        self.cancel_button.config(state="normal")
        self.set_controls_running_state(True)

        self.current_progress["value"] = 0
        self.total_progress["value"] = 0
        self.progress_label.config(text="Starting...")

        thread = threading.Thread(target=self.start_compression, args=(settings,))
        thread.daemon = True
        thread.start()

    def cancel_compression(self):
        if not self.is_running:
            return

        self.cancel_requested.set()
        self.log("Cancel requested. Stopping active FFmpeg processes...")

        with self.process_lock:
            for process in list(self.active_processes):
                try:
                    process.terminate()
                except Exception:
                    pass

    def finish_compression_ui(self, success=True):
        self.is_running = False

        if hasattr(self, "start_button") and self.start_button.winfo_exists():
            self.start_button.config(state="normal")

        if hasattr(self, "cancel_button") and self.cancel_button.winfo_exists():
            self.cancel_button.config(state="disabled")

        self.set_controls_running_state(False)

        self.auto_save_log()

        if self.summary_data.get("cancelled"):
            messagebox.showinfo("Cancelled", "Compression was cancelled.")
        elif success:
            extra = ""
            if self.current_bug_report_path:
                extra = f"\n\nDiagnostic report was saved:\n{self.current_bug_report_path}"
            answer = messagebox.askyesno("Done", f"Compression finished successfully.{extra}\n\nDo you want to open the output folder?")
            if answer:
                self.open_output_folder()
        else:
            extra = ""
            if self.current_bug_report_path:
                extra = f"\n\nDiagnostic report was saved:\n{self.current_bug_report_path}"
            messagebox.showwarning(
                "Finished with errors",
                f"Compression finished, but one or more files failed.{extra}\n\n"
                "Please check the log and the output folder."
            )

    def start_compression(self, settings):
        try:
            encoder_info = detect_best_video_encoder(
                self.ffmpeg_path,
                settings["output_format"],
                settings.get("processing_strategy", "Auto Balanced"),
                settings.get("hardware_preference", "Auto Best Available"),
                legacy_nvidia_ffmpeg_path=self.legacy_nvidia_ffmpeg_path
            )
            settings["encoder_info"] = encoder_info
            use_hardware = encoder_info.get("kind") == "hardware"

            if use_hardware:
                max_hw_workers = 1

                if settings.get("performance_mode") == "High Throughput":
                    vendor = encoder_info.get("vendor")
                    if vendor in ("NVIDIA", "Intel", "AMD"):
                        max_hw_workers = 2

                if settings["workers"] > max_hw_workers:
                    if settings.get("performance_mode") == "Stable":
                        self.log("Performance Mode: Stable. Workers changed to 1 for safer hardware encoding.")
                    else:
                        self.log(f"Performance Mode: High Throughput. Workers limited to {max_hw_workers} for current hardware encoder.")
                    settings["workers"] = max_hw_workers

                if settings.get("performance_mode") == "High Throughput":
                    self.log("High Throughput is enabled. The app may run more than one hardware job when the selected encoder allows it.")
                    self.log("If errors occur, switch Performance Mode to Stable.")

            self.last_output_dir = settings["output_dir"]

            self.summary_data["total_files"] = len(settings['files'])

            self.log("===================================")
            self.log(f"{APP_NAME} {APP_VERSION}")
            self.log("Compression started.")
            self.log(f"Preset: {settings['preset']}")
            self.log(f"Files: {len(settings['files'])}")
            self.log(f"Output Format: {settings['output_format']}")
            self.log(f"Performance Mode: {settings.get('performance_mode')}")
            self.log(f"Processing Strategy: {settings.get('processing_strategy')}")
            self.log(f"GPU Preference: {settings.get('hardware_preference')}")
            self.log(f"Hardware Decode: {settings.get('hardware_decode')}")
            self.log(f"General Safe Mode: {settings.get('general_safe_mode')}")
            self.log(f"Workers: {settings['workers']}")
            self.log(f"Selected Encoder: {encoder_info.get('name')}")
            self.log(f"Encoder Mode: {encoder_info.get('kind')} / {encoder_info.get('vendor')}")
            self.log(f"FFmpeg Profile: {encoder_info.get('ffmpeg_profile', get_ffmpeg_profile_name(self.ffmpeg_path))}")
            self.log(f"FFmpeg Used: {encoder_info.get('ffmpeg_path', self.ffmpeg_path)}")
            self.log(f"Encoder Message: {encoder_info.get('message')}")

            nvidia_report = encoder_info.get("nvidia_driver_report") or {}
            if nvidia_report.get("detected"):
                self.log(f"NVIDIA GPU: {nvidia_report.get('name')} | Driver: {nvidia_report.get('driver_version')}")
                self.log(f"NVIDIA Driver Status: {nvidia_report.get('level')} - {nvidia_report.get('message')}")

            if use_hardware:
                self.log("Hardware acceleration is active. Real speed may be much faster than rough ETA.")
            else:
                self.log("Hardware acceleration is not active for this job. CPU fallback is being used.")

            self.log("===================================")

            start_all = time.time()
            completed_count = 0

            with ThreadPoolExecutor(max_workers=settings["workers"]) as executor:
                futures = [
                    executor.submit(self.encode_one, file_path, settings, encoder_info, index + 1, len(settings['files']))
                    for index, file_path in enumerate(settings['files'])
                ]

                for future in as_completed(futures):
                    completed_count += 1
                    total_percent = (completed_count / max(len(settings['files']), 1)) * 100
                    self.set_total_progress(total_percent)

                    try:
                        future.result()
                    except Exception as e:
                        self.log(f"[ERROR] Worker failed: {e}")
                        self.last_error_details = f"Worker failed: {e}"

                        if settings.get("general_safe_mode", "On") == "On":
                            self.create_diagnostic_report(
                                title="Automatic Worker Error Diagnostic Report",
                                error_details=self.last_error_details,
                                settings=settings,
                                encoder_info=settings.get("encoder_info")
                            )

                        with self.summary_lock:
                            self.summary_data["failed"] += 1

                    if self.cancel_requested.is_set():
                        break

            elapsed_all = time.time() - start_all

            if self.cancel_requested.is_set():
                self.summary_data["cancelled"] = True

            self.print_final_report(elapsed_all, use_hardware)

            self.root.after(0, lambda: self.finish_compression_ui((not self.summary_data.get("cancelled")) and self.summary_data.get("failed", 0) == 0))

        except Exception as e:
            self.log(f"[FATAL ERROR] {e}")
            self.last_error_details = f"Fatal error: {e}"

            try:
                self.create_diagnostic_report(
                    title="Automatic Fatal Error Diagnostic Report",
                    error_details=self.last_error_details,
                    settings=settings if 'settings' in locals() else None,
                    encoder_info=(settings.get("encoder_info") if 'settings' in locals() and isinstance(settings, dict) else None)
                )
            except Exception:
                pass

            self.root.after(0, lambda: self.finish_compression_ui(False))

    def encode_one(self, file_path, settings, encoder_info, file_index, file_total, retry_count=0):
        if self.cancel_requested.is_set():
            return

        output_path = make_unique_output_path(
            settings["output_dir"],
            file_path.stem,
            settings["output_format"]
        )

        active_ffmpeg_path = encoder_info.get("ffmpeg_path") or self.ffmpeg_path
        active_ffprobe_path = encoder_info.get("ffprobe_path") or find_ffprobe(active_ffmpeg_path) or self.ffprobe_path

        info = get_video_info(active_ffprobe_path, file_path)
        duration = info.get("duration") or get_video_duration(active_ffmpeg_path, file_path)
        input_size = get_file_size_mb(file_path)

        self.log(f"[start] ({file_index}/{file_total}) {file_path.name}")

        if input_size is not None:
            self.log(f"Input size: {format_size_mb(input_size)}")

        if info.get("width") and info.get("height"):
            source_fps_value = info.get("fps")
            source_fps_text = f"{source_fps_value:.2f}" if source_fps_value else "N/A"
            self.log(
                f"Source: {info.get('width')}x{info.get('height')} | "
                f"FPS: {source_fps_text} | "
                f"Video: {info.get('video_codec') or 'N/A'} | "
                f"Audio: {info.get('audio_codec') or 'N/A'}"
            )
        else:
            self.log("Source metadata: unavailable")

        video_bitrate = estimate_video_bitrate(info)
        source_bpppf = bitrate_per_pixel_frame(info)

        self.log(
            f"Source bitrate: video={format_kbps(video_bitrate)} | "
            f"total={format_kbps(info.get('bitrate'))} | "
            f"audio={format_kbps(info.get('audio_bitrate'))}"
        )

        if source_bpppf is not None:
            self.log(f"Source compression density: {source_bpppf:.4f} bits/pixel/frame")

        is_precompressed, precompressed_reason = is_already_heavily_compressed(info)
        if is_precompressed:
            self.log("[warning] This source already looks heavily compressed.")
            self.log(f"Reason: {precompressed_reason}")
            self.log(build_precompressed_suggestion(info))

        if duration:
            if encoder_info.get("kind") == "hardware":
                estimated = duration * 0.25
            else:
                estimated = duration * 1.5

            self.log(f"Video duration: {duration / 60:.1f} min.")
            self.log(f"Rough estimated time for this file: {estimated / 60:.1f} min.")
            self.log("ETA is approximate and may be inaccurate in GPU mode.")
        else:
            self.log("Rough ETA for this file could not be calculated.")

        effective_height = effective_output_height(info.get("height"), settings["target_height"])
        if info.get("height") and effective_height < int(settings["target_height"]):
            self.log(
                f"[safe] No upscale: source height is {info.get('height')}p, "
                f"requested output height was {settings['target_height']}p, using {effective_height}p."
            )

        smart_settings = dict(settings)
        smart_settings["target_height"] = effective_height
        smart_targets = calculate_smart_recompression_targets(info, encoder_info, smart_settings)

        if smart_targets:
            if smart_targets.get("enabled"):
                self.log("[smart] Already-compressed source detected. Smart Size Target is active.")
                self.log(
                    f"[smart] Mode: {smart_targets.get('mode_name')} | "
                    f"Target total bitrate: ~{smart_targets.get('target_total_kbps')} kbps"
                )
                self.log(
                    f"[smart] Video bitrate target: {smart_targets.get('source_video_kbps'):.0f} kbps -> "
                    f"{smart_targets.get('target_video_kbps')} kbps"
                )
                self.log(
                    f"[smart] Audio target: {smart_targets.get('target_audio_bitrate')} | "
                    f"Channels: {smart_targets.get('target_audio_channels')}"
                )
                self.log(f"[smart] Quality risk: {smart_targets.get('quality_risk')}")
                self.log("[smart] Height is kept; no automatic 480p downscale is applied.")
            else:
                self.log("[smart] Source is too compressed for safe video bitrate reduction.")
                self.log("[smart] Only safer audio reduction may be applied.")

        cmd, pipeline_plan = build_command(
            active_ffmpeg_path,
            file_path,
            output_path,
            effective_height,
            settings["fps"],
            encoder_info,
            settings["nvenc_quality"],
            settings["cpu_crf"],
            settings["audio_bitrate"],
            settings["audio_channels"],
            settings["output_format"],
            settings.get("hardware_decode", "Off"),
            settings.get("processing_strategy", "Auto Balanced"),
            smart_targets=smart_targets
        )

        self.log(f"Pipeline Decode: {pipeline_plan.get('decode_mode')}")
        self.log(f"Pipeline Scale: {pipeline_plan.get('scale_mode')}")
        self.log(f"Pipeline Encode: {pipeline_plan.get('encode_mode')}")
        self.log(f"Pipeline Reason: {pipeline_plan.get('reason')}")
        self.log(f"Smart Recompression: {pipeline_plan.get('smart_recompression')}")

        started = time.time()
        last_logged_percent = -10
        last_progress_time = 0

        process = popen_hidden(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="ignore",
            bufsize=1
        )

        with self.process_lock:
            self.active_processes.append(process)

        stderr_lines = []

        def read_stderr():
            try:
                for line in process.stderr:
                    if line:
                        stderr_lines.append(line)
                        if len(stderr_lines) > 400:
                            del stderr_lines[:100]
            except Exception:
                pass

        stderr_thread = threading.Thread(target=read_stderr, daemon=True)
        stderr_thread.start()

        try:
            if duration and process.stdout:
                for line in process.stdout:
                    if self.cancel_requested.is_set():
                        try:
                            process.terminate()
                        except Exception:
                            pass
                        break

                    line = line.strip()
                    if not line:
                        continue

                    if line.startswith("out_time_ms="):
                        value = line.split("=", 1)[1]
                        try:
                            out_time_sec = int(value) / 1_000_000
                            percent = max(0, min(99, (out_time_sec / duration) * 100))

                            now = time.time()
                            # Log only meaningful progress to avoid noisy/slow feeling.
                            if percent >= last_logged_percent + 10 or now - last_progress_time >= 15:
                                display_percent = int(percent)
                                self.log(f"Progress [{file_path.name}]: {display_percent}%")
                                self.set_current_progress(display_percent, f"Current file: {file_path.name} - {display_percent}%")
                                last_logged_percent = display_percent
                                last_progress_time = now
                            else:
                                self.set_current_progress(percent, f"Current file: {file_path.name} - {int(percent)}%")
                        except Exception:
                            pass
            else:
                self.set_current_progress(25, f"Processing: {file_path.name}")

            return_code = process.wait()

        finally:
            with self.process_lock:
                if process in self.active_processes:
                    self.active_processes.remove(process)

        elapsed = time.time() - started
        stderr_text = "".join(stderr_lines)

        # If optional decode/scale acceleration caused a failure, retry once with a safer pipeline.
        if (
            return_code != 0
            and settings.get("hardware_decode") in ("Auto", "Aggressive")
            and encoder_info.get("kind") == "hardware"
            and not self.cancel_requested.is_set()
        ):
            if safe_delete_file(output_path):
                self.log(f"Deleted incomplete output before retry: {output_path.name}")

            self.log("Hardware decode/scale acceleration failed. Retrying this file with Hardware Decode Off and safer CPU scaling...")
            retry_settings = dict(settings)
            retry_settings["hardware_decode"] = "Off"
            retry_settings["processing_strategy"] = "Stable Mode"
            return self.encode_one(file_path, retry_settings, encoder_info, file_index, file_total, retry_count=retry_count + 1)

        if self.cancel_requested.is_set():
            self.log(f"[cancelled] {file_path.name}")

            if safe_delete_file(output_path):
                self.log(f"Deleted incomplete cancelled output: {output_path.name}")

            with self.summary_lock:
                self.summary_data["cancelled"] = True
            return

        if return_code != 0:
            self.log(f"[ERROR] {file_path.name}")

            if safe_delete_file(output_path):
                self.log(f"Deleted failed/incomplete output: {output_path.name}")

            simple_error = self.simplify_ffmpeg_error(stderr_text)
            self.log(simple_error)
            if stderr_text:
                self.log(stderr_text[-2000:])

            if encoder_info.get("kind") == "hardware" and retry_count < 1 and not self.cancel_requested.is_set():
                self.log("Hardware encoder failed. Retrying this file once with CPU fallback...")
                if safe_delete_file(output_path):
                    self.log(f"Deleted failed hardware output before CPU retry: {output_path.name}")

                cpu_encoder = {
                    "name": "libx264" if settings.get("output_format") == "avi" else "libx265",
                    "kind": "cpu",
                    "vendor": "CPU",
                    "codec": "h264" if settings.get("output_format") == "avi" else "hevc",
                    "message": "Automatic CPU retry after hardware encoder failure.",
                    "ffmpeg_path": self.ffmpeg_path,
                    "ffprobe_path": self.ffprobe_path,
                    "ffmpeg_profile": get_ffmpeg_profile_name(self.ffmpeg_path)
                }
                retry_settings = dict(settings)
                retry_settings["hardware_decode"] = "Off"
                retry_settings["processing_strategy"] = "Stable Mode"
                return self.encode_one(file_path, retry_settings, cpu_encoder, file_index, file_total, retry_count=retry_count + 1)

            self.last_error_details = f"FFmpeg failed for {file_path.name}. Return code: {return_code}. {simple_error}"

            if settings.get("general_safe_mode", "On") == "On":
                self.create_diagnostic_report(
                    title="Automatic Error Diagnostic Report",
                    error_details=self.last_error_details,
                    settings=settings,
                    encoder_info=encoder_info,
                    file_path=file_path,
                    stderr_text=stderr_text
                )

            with self.summary_lock:
                self.summary_data["failed"] += 1
                self.summary_data["results"].append({
                    "file": file_path.name,
                    "status": "failed",
                    "input_mb": input_size or 0,
                    "output_mb": 0,
                    "time_sec": elapsed,
                    "input_video_kbps": kbps(video_bitrate) or 0,
                    "output_video_kbps": kbps(output_video_bitrate) or 0 if 'output_video_bitrate' in locals() else 0
                })
        else:
            output_size = get_file_size_mb(output_path)

            valid_output, validation_message = is_valid_output_video(active_ffprobe_path, output_path)

            if not valid_output:
                self.log(f"[ERROR] {file_path.name}")
                self.log(f"Output validation failed: {validation_message}")

                if safe_delete_file(output_path):
                    self.log(f"Deleted invalid/corrupted output: {output_path.name}")

                if encoder_info.get("kind") == "hardware" and retry_count < 1 and not self.cancel_requested.is_set():
                    self.log("Hardware output was invalid. Retrying this file once with CPU fallback...")

                    cpu_encoder = {
                        "name": "libx264" if settings.get("output_format") == "avi" else "libx265",
                        "kind": "cpu",
                        "vendor": "CPU",
                        "codec": "h264" if settings.get("output_format") == "avi" else "hevc",
                        "message": "Automatic CPU retry after invalid hardware output.",
                        "ffmpeg_path": self.ffmpeg_path,
                        "ffprobe_path": self.ffprobe_path,
                        "ffmpeg_profile": get_ffmpeg_profile_name(self.ffmpeg_path)
                    }
                    retry_settings = dict(settings)
                    retry_settings["hardware_decode"] = "Off"
                    retry_settings["processing_strategy"] = "Stable Mode"
                    return self.encode_one(file_path, retry_settings, cpu_encoder, file_index, file_total, retry_count=retry_count + 1)

                self.last_error_details = f"Output validation failed for {file_path.name}: {validation_message}"

                if settings.get("general_safe_mode", "On") == "On":
                    self.create_diagnostic_report(
                        title="Automatic Invalid Output Diagnostic Report",
                        error_details=self.last_error_details,
                        settings=settings,
                        encoder_info=encoder_info,
                        file_path=file_path,
                        stderr_text=stderr_text
                    )

                with self.summary_lock:
                    self.summary_data["failed"] += 1
                    self.summary_data["results"].append({
                        "file": file_path.name,
                        "status": "failed",
                        "input_mb": input_size or 0,
                        "output_mb": 0,
                        "time_sec": elapsed,
                        "input_video_kbps": kbps(video_bitrate) or 0,
                        "output_video_kbps": 0
                    })

                return

            self.set_current_progress(100, f"Current file: {file_path.name} - 100%")

            self.log(f"[done] {file_path.name} -> {output_path.name}")
            self.log(f"Output validation: {validation_message}")
            self.log(f"Real processing time: {elapsed / 60:.2f} min.")

            if output_size is not None:
                self.log(f"Output size: {format_size_mb(output_size)}")

                output_info = get_video_info(active_ffprobe_path, output_path)
                output_video_bitrate = estimate_video_bitrate(output_info)

                self.log(
                    f"Output bitrate: video={format_kbps(output_video_bitrate)} | "
                    f"total={format_kbps(output_info.get('bitrate'))} | "
                    f"audio={format_kbps(output_info.get('audio_bitrate'))}"
                )

                if video_bitrate and output_video_bitrate:
                    bitrate_change = (1 - (output_video_bitrate / video_bitrate)) * 100
                    if bitrate_change >= 0:
                        self.log(f"Video bitrate reduction: {bitrate_change:.1f}%")
                    else:
                        self.log(f"Video bitrate increased by: {abs(bitrate_change):.1f}%")

                if input_size and input_size > 0:
                    reduction = (1 - (output_size / input_size)) * 100
                    self.log(f"Size reduction: {reduction:.1f}%")

                    if reduction < 5:
                        self.log(
                            "[note] Output size is very close to the original. "
                            "This usually means the source was already highly compressed, "
                            "or the selected settings preserved too much quality/bitrate."
                        )
                        self.log(
                            "For a smaller file without obvious visual loss, keep the same height, use FPS 0, "
                            "try GPU Quality 33-36 or CPU CRF 31-34, and reduce audio to 32k-64k. "
                            "A very large reduction is not guaranteed for already compressed sources."
                        )

            with self.summary_lock:
                self.summary_data["success"] += 1
                self.summary_data["total_input_mb"] += input_size or 0
                self.summary_data["total_output_mb"] += output_size or 0
                self.summary_data["results"].append({
                    "file": file_path.name,
                    "status": "success",
                    "input_mb": input_size or 0,
                    "output_mb": output_size or 0,
                    "time_sec": elapsed
                })

    def simplify_ffmpeg_error(self, stderr_text):
        text = (stderr_text or "").lower()

        if "no capable devices found" in text or "cannot load nvcuda.dll" in text or "failed loading nvenc" in text:
            return (
                "Simple error: NVIDIA NVENC is not available.\n"
                "Possible fixes: update NVIDIA driver, use CPU mode, or choose WEBM/CPU-compatible settings."
            )

        if "unsupported" in text and "codec" in text:
            return (
                "Simple error: unsupported codec or container.\n"
                "Possible fixes: try MP4 output, use another input file, or re-save the source video."
            )

        if "invalid data found" in text or "moov atom not found" in text:
            return (
                "Simple error: the input video may be damaged or incomplete.\n"
                "Possible fixes: play the file first, repair it, or convert it with another tool before using VideoX."
            )

        if "permission denied" in text:
            return (
                "Simple error: permission denied.\n"
                "Possible fixes: choose another output folder, close the output video if it is open, or run the app with proper permissions."
            )

        if "no space left" in text or "not enough space" in text:
            return (
                "Simple error: not enough disk space.\n"
                "Possible fixes: free disk space or choose another output drive."
            )

        if "unknown encoder" in text:
            return (
                "Simple error: required encoder is missing in this FFmpeg build.\n"
                "Possible fixes: use the bundled FFmpeg folder or download a full FFmpeg build."
            )

        if "error while opening encoder" in text:
            return (
                "Simple error: FFmpeg could not open the selected encoder.\n"
                "Possible fixes: lower workers to 1, try CPU mode, update GPU driver, or change output format."
            )

        if "could not write header" in text:
            return (
                "Simple error: output container/header could not be written.\n"
                "Possible fixes: choose MP4 output, check output folder access, or use a different output filename."
            )

        if "audio" in text and ("error" in text or "invalid" in text):
            return (
                "Simple error: audio stream problem.\n"
                "Possible fixes: try Audio Channels = 1, Audio Bitrate = 64k, or convert the source video first."
            )

        return (
            "Simple error: FFmpeg failed.\n"
            "Please check the technical details below, or try MP4 output with the Balanced preset."
        )

    def print_final_report(self, elapsed_all, use_gpu):
        total_input = self.summary_data["total_input_mb"]
        total_output = self.summary_data["total_output_mb"]
        reduction = 0

        if total_input > 0 and total_output > 0:
            reduction = (1 - (total_output / total_input)) * 100

        self.log("===================================")
        self.log("FINAL REPORT")
        status_text = "Cancelled" if self.summary_data.get("cancelled") else ("Finished with errors" if self.summary_data.get("failed", 0) else "Finished")
        self.log(f"Status: {status_text}")
        self.log(f"Processing mode: {'Hardware acceleration' if use_gpu else 'CPU / fallback'}")
        self.log(f"Total files: {self.summary_data['total_files']}")
        self.log(f"Successful: {self.summary_data['success']}")
        self.log(f"Failed: {self.summary_data['failed']}")
        self.log(f"Total input size: {format_size_mb(total_input)}")
        self.log(f"Total output size: {format_size_mb(total_output)}")
        if total_input > 0 and total_output > 0:
            self.log(f"Total size reduction: {reduction:.1f}%")
        self.log(f"Total real processing time: {elapsed_all / 60:.2f} min.")
        self.log(f"Output folder: {self.last_output_dir}")
        self.log("===================================")

        if self.summary_data["results"]:
            self.log("File Summary:")
            for item in self.summary_data["results"]:
                if item["status"] == "success":
                    in_mb = item["input_mb"]
                    out_mb = item["output_mb"]
                    red = (1 - (out_mb / in_mb)) * 100 if in_mb > 0 and out_mb > 0 else 0
                    self.log(f"- OK: {item['file']} | {format_size_mb(in_mb)} -> {format_size_mb(out_mb)} | reduction {red:.1f}%")
                else:
                    self.log(f"- FAILED: {item['file']}")
            self.log("===================================")


# ==========================================================
# RUN APP
# ==========================================================

if __name__ == "__main__":
    # Use TkinterDnD root when available, otherwise normal Tk.
    if DND_AVAILABLE:
        root = TkinterDnD.Tk()
    else:
        root = tk.Tk()

    app = VideoCompressorApp(root)

    def on_close():
        if app.is_running:
            answer = messagebox.askyesno("Exit", "Compression is running. Do you want to cancel and exit?")
            if not answer:
                return
            app.cancel_compression()
            time.sleep(0.3)

        app.save_current_settings()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()
