import sys
import os
import shutil
import threading
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QProgressBar,
    QComboBox, QFileDialog, QTextEdit, QFrame, QSizePolicy
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QObject
from PyQt5.QtGui import QFont, QColor, QPalette, QIcon
import yt_dlp


# ─── ffmpeg detection ─────────────────────────────────────────────────────────

def find_ffmpeg():
    """Return the folder containing ffmpeg(.exe), or None if not found."""
    # 1. Already on PATH
    path = shutil.which("ffmpeg")
    if path:
        return os.path.dirname(path)
    # 2. Common Windows install locations
    candidates = [
        r"C:\ffmpeg\bin",
        r"C:\Program Files\ffmpeg\bin",
        r"C:\Program Files (x86)\ffmpeg\bin",
        os.path.join(os.environ.get("USERPROFILE", ""), "ffmpeg", "bin"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "ffmpeg", "bin"),
        r"C:\ProgramData\chocolatey\bin",
        os.path.join(os.environ.get("USERPROFILE", ""), "scoop", "shims"),
    ]
    for folder in candidates:
        if folder and os.path.isfile(os.path.join(folder, "ffmpeg.exe")):
            return folder
    return None

FFMPEG_LOCATION = find_ffmpeg() or r"C:\Users\Mohamed Saber\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin"


# ─── Worker ───────────────────────────────────────────────────────────────────

class DownloadWorker(QObject):
    progress   = pyqtSignal(float, str)   # percent, speed/eta string
    finished   = pyqtSignal(str)          # output path
    error      = pyqtSignal(str)
    log        = pyqtSignal(str)

    def __init__(self, url, output_dir, quality):
        super().__init__()
        self.url        = url
        self.output_dir = output_dir
        self.quality    = quality
        self._cancelled = False

    def run(self):
        def hook(d):
            if self._cancelled:
                raise yt_dlp.utils.DownloadCancelled()
            if d["status"] == "downloading":
                pct   = d.get("_percent_str", "0%").strip().replace("%", "")
                speed = d.get("_speed_str", "").strip()
                eta   = d.get("_eta_str", "").strip()
                try:
                    self.progress.emit(float(pct), f"{speed}  ETA {eta}")
                except ValueError:
                    pass
            elif d["status"] == "finished":
                self.log.emit(f"✔  Processing: {os.path.basename(d['filename'])}")

        # Build format string — ffmpeg available, full quality merging enabled
        if self.quality == "Audio only (MP3)":
            fmt = "bestaudio/best"
            postprocessors = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
        elif self.quality == "1080p":
            fmt = "bestvideo[height<=1080]+bestaudio/best"
            postprocessors = []
        elif self.quality == "720p":
            fmt = "bestvideo[height<=720]+bestaudio/best"
            postprocessors = []
        elif self.quality == "480p":
            fmt = "bestvideo[height<=480]+bestaudio/best"
            postprocessors = []
        else:  # Best
            fmt = "bestvideo+bestaudio/best"
            postprocessors = []

        if not FFMPEG_LOCATION:
            self.error.emit(
                "ffmpeg not found on your system. Make sure ffmpeg is installed "
                "and its bin folder is in your PATH, then restart the app."
            )
            return

        ydl_opts = {
            "format":           fmt,
            "outtmpl":          os.path.join(self.output_dir, "%(title)s.%(ext)s"),
            "progress_hooks":   [hook],
            "postprocessors":   postprocessors,
            "ffmpeg_location":  FFMPEG_LOCATION,
            "quiet":            True,
            "no_warnings":      True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=True)
                title = info.get("title", "video")
                self.finished.emit(title)
        except yt_dlp.utils.DownloadCancelled:
            self.log.emit("⚠  Download cancelled.")
        except Exception as e:
            self.error.emit(str(e))

    def cancel(self):
        self._cancelled = True


# ─── Main Window ──────────────────────────────────────────────────────────────

DARK_BG    = "#1e1e2e"
CARD_BG    = "#2a2a3e"
ACCENT     = "#a855f7"       # purple
ACCENT2    = "#7c3aed"
TEXT_MAIN  = "#e2e8f0"
TEXT_SUB   = "#94a3b8"
SUCCESS    = "#22c55e"
ERROR_COL  = "#ef4444"
BORDER     = "#3f3f5a"

STYLE = f"""
QWidget {{
    background-color: {DARK_BG};
    color: {TEXT_MAIN};
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}}
QLineEdit {{
    background: {CARD_BG};
    border: 1.5px solid {BORDER};
    border-radius: 8px;
    padding: 10px 14px;
    color: {TEXT_MAIN};
    font-size: 13px;
}}
QLineEdit:focus {{
    border: 1.5px solid {ACCENT};
}}
QPushButton {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {ACCENT},stop:1 {ACCENT2});
    color: white;
    border: none;
    border-radius: 8px;
    padding: 10px 22px;
    font-weight: bold;
    font-size: 13px;
}}
QPushButton:hover  {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #b470f8,stop:1 {ACCENT}); }}
QPushButton:pressed {{ background: {ACCENT2}; }}
QPushButton:disabled {{ background: {BORDER}; color: {TEXT_SUB}; }}
QPushButton#cancelBtn {{
    background: transparent;
    border: 1.5px solid {ERROR_COL};
    color: {ERROR_COL};
}}
QPushButton#cancelBtn:hover {{ background: {ERROR_COL}; color: white; }}
QPushButton#browseBtn {{
    background: {CARD_BG};
    border: 1.5px solid {BORDER};
    color: {TEXT_SUB};
    font-weight: normal;
    padding: 10px 14px;
}}
QPushButton#browseBtn:hover {{ border-color: {ACCENT}; color: {TEXT_MAIN}; }}
QComboBox {{
    background: {CARD_BG};
    border: 1.5px solid {BORDER};
    border-radius: 8px;
    padding: 8px 14px;
    color: {TEXT_MAIN};
    min-width: 140px;
}}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox QAbstractItemView {{
    background: {CARD_BG};
    border: 1px solid {BORDER};
    selection-background-color: {ACCENT};
}}
QProgressBar {{
    background: {CARD_BG};
    border: none;
    border-radius: 6px;
    height: 10px;
    text-align: center;
    font-size: 11px;
    color: {TEXT_MAIN};
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {ACCENT},stop:1 {ACCENT2});
    border-radius: 6px;
}}
QTextEdit {{
    background: {CARD_BG};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 8px;
    color: {TEXT_SUB};
    font-family: Consolas, monospace;
    font-size: 12px;
}}
QLabel#title {{
    font-size: 22px;
    font-weight: bold;
    color: {ACCENT};
}}
QLabel#subtitle {{
    font-size: 12px;
    color: {TEXT_SUB};
}}
QLabel#section {{
    font-size: 11px;
    color: {TEXT_SUB};
    text-transform: uppercase;
    letter-spacing: 1px;
}}
"""


class YouTubeDownloader(QWidget):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.thread = None
        self.output_dir = os.path.expanduser("~/Downloads")
        self._build_ui()

    def _build_ui(self):
        self.setWindowTitle("YT Downloader")
        self.setMinimumWidth(560)
        self.setStyleSheet(STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 28)
        root.setSpacing(20)

        # ── Header ──
        hdr = QVBoxLayout()
        hdr.setSpacing(4)
        t = QLabel("⬇  YouTube Downloader")
        t.setObjectName("title")
        s = QLabel("Paste a YouTube link and choose your quality")
        s.setObjectName("subtitle")
        hdr.addWidget(t)
        hdr.addWidget(s)
        root.addLayout(hdr)

        self._divider(root)

        # ── URL row ──
        root.addWidget(self._lbl("VIDEO URL"))
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        root.addWidget(self.url_input)

        # ── Output folder ──
        root.addWidget(self._lbl("SAVE TO"))
        folder_row = QHBoxLayout()
        folder_row.setSpacing(8)
        self.folder_label = QLineEdit(self.output_dir)
        self.folder_label.setReadOnly(True)
        browse_btn = QPushButton("Browse")
        browse_btn.setObjectName("browseBtn")
        browse_btn.setFixedWidth(90)
        browse_btn.clicked.connect(self._browse)
        folder_row.addWidget(self.folder_label)
        folder_row.addWidget(browse_btn)
        root.addLayout(folder_row)

        # ── Quality + Download button ──
        root.addWidget(self._lbl("QUALITY"))
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(10)
        self.quality = QComboBox()
        self.quality.addItems(["Best", "1080p", "720p", "480p", "Audio only (MP3)"])
        self.quality.setCurrentIndex(2)
        self.dl_btn = QPushButton("⬇  Download")
        self.dl_btn.setFixedHeight(42)
        self.dl_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.dl_btn.clicked.connect(self._start)
        self.cancel_btn = QPushButton("✕  Cancel")
        self.cancel_btn.setObjectName("cancelBtn")
        self.cancel_btn.setFixedHeight(42)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._cancel)
        ctrl_row.addWidget(self.quality)
        ctrl_row.addWidget(self.dl_btn)
        ctrl_row.addWidget(self.cancel_btn)
        root.addLayout(ctrl_row)

        # ── Progress ──
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        root.addWidget(self.progress_bar)

        self.status_label = QLabel("")
        self.status_label.setObjectName("subtitle")
        self.status_label.setAlignment(Qt.AlignCenter)
        root.addWidget(self.status_label)

        # ── Log ──
        self._divider(root)
        root.addWidget(self._lbl("LOG"))
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(110)
        root.addWidget(self.log)

        self.setLayout(root)

        # Show ffmpeg status on startup
        if FFMPEG_LOCATION:
            self._append_log(f"✔  ffmpeg found: {FFMPEG_LOCATION}")
        else:
            self._append_log("✕  ffmpeg NOT found — install it and add to PATH, then restart.")

    # ── helpers ──

    def _lbl(self, txt):
        l = QLabel(txt)
        l.setObjectName("section")
        return l

    def _divider(self, layout):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"color: {BORDER}; background: {BORDER}; border: none; height: 1px;")
        line.setFixedHeight(1)
        layout.addWidget(line)

    # ── slots ──

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Choose folder", self.output_dir)
        if d:
            self.output_dir = d
            self.folder_label.setText(d)

    def _start(self):
        url = self.url_input.text().strip()
        if not url:
            self._append_log("⚠  Please paste a YouTube URL first.")
            return

        self.dl_btn.setEnabled(False)
        self.cancel_btn.setVisible(True)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        self.status_label.setText("Starting download…")
        self._append_log(f"▶  {url}")

        self.worker = DownloadWorker(url, self.output_dir, self.quality.currentText())
        self.thread = QThread()
        self.worker.moveToThread(self.thread)

        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_done)
        self.worker.error.connect(self._on_error)
        self.worker.log.connect(self._append_log)
        self.worker.finished.connect(self.thread.quit)
        self.worker.error.connect(self.thread.quit)
        self.thread.finished.connect(self._cleanup)

        self.thread.start()

    def _cancel(self):
        if self.worker:
            self.worker.cancel()
        self.cancel_btn.setEnabled(False)

    def _on_progress(self, pct, info):
        self.progress_bar.setValue(int(pct))
        self.status_label.setText(f"{pct:.1f}%  {info}")

    def _on_done(self, title):
        self.progress_bar.setValue(100)
        self.status_label.setStyleSheet(f"color: {SUCCESS};")
        self.status_label.setText(f"✔  Done — {title}")
        self._append_log(f"✔  Saved to: {self.output_dir}")

    def _on_error(self, msg):
        self.status_label.setStyleSheet(f"color: {ERROR_COL};")
        self.status_label.setText("✕  Error")
        self._append_log(f"✕  {msg}")

    def _cleanup(self):
        self.dl_btn.setEnabled(True)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.setEnabled(True)

    def _append_log(self, txt):
        self.log.append(txt)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())


# ─── Entry ────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = YouTubeDownloader()
    win.show()
    sys.exit(app.exec_())
