"""
AI Launcher - LM Studio entegrasyonlu spotlight benzeri uygulama
Gereksinimler: uv add PySide6 lmstudio pydantic attrs rich
"""

from __future__ import annotations

import logging
import subprocess
import threading
import webbrowser
from typing import Optional
from enum import Enum

from attrs import define, field
from pydantic import BaseModel, Field
from rich.console import Console
from rich.logging import RichHandler
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QColor, QPalette, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLineEdit,
    QPushButton, QLabel, QFrame, QGraphicsDropShadowEffect,
    QSizePolicy,
)

# ─── Loglama ─────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    handlers=[RichHandler(rich_tracebacks=True)],
)
log = logging.getLogger("ai_launcher")
console = Console()

# ─── Veri Modelleri (Pydantic) ────────────────────────────────────────────────

class LauncherConfig(BaseModel):
    window_width: int = Field(default=480, ge=300, le=900)
    window_opacity: float = Field(default=0.97, ge=0.5, le=1.0)
    ai_max_tokens: int = Field(default=300, ge=50, le=2000)
    lm_studio_host: str = Field(default="localhost:1234")
    model_id: Optional[str] = Field(default=None)
    theme_bg: str = Field(default="#3c3c3c")
    theme_close: str = Field(default="#e05555")


class SearchResult(BaseModel):
    query: str
    result_type: str
    content: str
    success: bool = True


# ─── Durum (Attrs) ────────────────────────────────────────────────────────────

class AppState(Enum):
    IDLE = "idle"
    THINKING = "thinking"
    RESULT = "result"


@define
class LauncherState:
    query: str = field(default="")
    ai_result: str = field(default="")
    state: AppState = field(default=AppState.IDLE)
    is_connected: bool = field(default=False)


# ─── AI Worker Thread ─────────────────────────────────────────────────────────

class AIWorker(QThread):
    chunk_ready = Signal(str)
    result_ready = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, query: str, config: LauncherConfig):
        super().__init__()
        self.query = query
        self.config = config
        self._full_text = ""

    def run(self):
        try:
            import lmstudio as lms

            log.info(f"[AI] Sorgu: '{self.query}'")
            self._full_text = ""

            # lms.Client() — host belirtmeden de çalışır (localhost:1234 default)
            # host belirtmek için: lms.Client(api_host="localhost:1234")
            with lms.Client() as client:
                if self.config.model_id:
                    model = client.llm.model(self.config.model_id)
                else:
                    model = client.llm.model()

                # respond_stream ile streaming
                for fragment in model.respond_stream(
                    self.query,
                    config={"maxTokens": self.config.ai_max_tokens},
                ):
                    self._full_text += fragment.content
                    self.chunk_ready.emit(self._full_text)

            log.info(f"[AI] Tamamlandı ({len(self._full_text)} karakter)")
            self.result_ready.emit(self._full_text)

        except Exception as e:
            err = str(e)
            log.error(f"[AI] Hata: {err}")
            self.error_occurred.emit(err)


# ─── Özel Buton ───────────────────────────────────────────────────────────────

def make_button(text, bg="#525252", hover="#646464", text_align="left"):
    """CSS :hover ile stil değişen buton — Python event override yok."""
    btn = QPushButton(text)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setStyleSheet(f"""
        QPushButton {{
            background-color: {bg};
            color: #f0f0f0;
            border: none;
            border-radius: 10px;
            padding: 10px 16px;
            font-size: 14px;
            text-align: {text_align};
        }}
        QPushButton:hover {{
            background-color: {hover};
        }}
    """)
    return btn


# ─── AI Sonuç Etiketi ─────────────────────────────────────────────────────────

class AIResultLabel(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setMinimumHeight(46)
        self.setMaximumHeight(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setStyleSheet("""
            QLabel {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #1a6bbf, stop:1 #2288dd);
                color: white;
                border-radius: 10px;
                padding: 10px 14px;
                font-size: 14px;
            }
        """)


# ─── Ana Pencere ──────────────────────────────────────────────────────────────

class LauncherWindow(QWidget):
    def __init__(self, config: LauncherConfig):
        super().__init__()
        self.config = config
        self.state = LauncherState()
        self._worker: Optional[AIWorker] = None

        # Nokta animasyonu
        self._dot_count = 0
        self._dot_timer = QTimer(self)
        self._dot_timer.timeout.connect(self._tick_dots)

        self._init_window()
        self._build_ui()
        self._check_connection()

    # ── Pencere ────────────────────────────────────────────────────────────

    def _init_window(self):
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(self.config.window_width)
        self.setWindowOpacity(self.config.window_opacity)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(30)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(0, 0, 0, 150))
        self.setGraphicsEffect(shadow)

        screen = QApplication.primaryScreen().geometry()
        self.move(
            (screen.width() - self.config.window_width) // 2,
            screen.height() // 3,
        )

    # ── UI ─────────────────────────────────────────────────────────────────

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)

        card = QFrame(self)
        card.setObjectName("card")
        card.setStyleSheet(f"""
            #card {{
                background-color: {self.config.theme_bg};
                border-radius: 14px;
            }}
        """)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        # Arama kutusu
        self._search = QLineEdit()
        self._search.setPlaceholderText("Ara veya bir şey sor…")
        self._search.setFixedHeight(52)
        self._search.setStyleSheet("""
            QLineEdit {
                background-color: #484848;
                color: #f0f0f0;
                border: none;
                border-radius: 10px;
                padding: 12px 16px;
                font-size: 16px;
            }
            QLineEdit:focus { background-color: #525252; }
        """)
        self._search.textChanged.connect(self._on_text_changed)
        self._search.returnPressed.connect(self._on_enter)
        layout.addWidget(self._search)

        # AI sonuç alanı
        self._ai_label = AIResultLabel()
        self._ai_label.setText("= …")
        self._ai_label.hide()
        layout.addWidget(self._ai_label)

        # Eylem butonları
        actions = [
            ("🌐  İnternette ara",  self._search_web),
            ("📁  Dosyalarda ara",   self._search_files),
            ("📦  Flatpak'ta ara",   self._search_flatpak),
        ]
        self._action_btns: list[QPushButton] = []
        for label, slot in actions:
            btn = make_button(label)
            btn.setFixedHeight(46)
            btn.clicked.connect(slot)
            btn.hide()
            layout.addWidget(btn)
            self._action_btns.append(btn)

        # Kapat butonu
        self._close_btn = make_button("Kapat", bg=self.config.theme_close, hover="#ff6666", text_align="center")
        self._close_btn.setFixedHeight(46)
        self._close_btn.clicked.connect(self.hide)
        self._close_btn.hide()
        layout.addWidget(self._close_btn)

        outer.addWidget(card)
        self.adjustSize()

        # ESC kısayolu
        QShortcut(QKeySequence("Escape"), self).activated.connect(self.hide)

    # ── Bağlantı kontrolü ──────────────────────────────────────────────────

    def _check_connection(self):
        def _check():
            try:
                import lmstudio as lms
                with lms.Client() as client:
                    client.llm.list_loaded()
                self.state.is_connected = True
                log.info("[Bağlantı] ✅ LM Studio bağlı")
            except Exception as e:
                self.state.is_connected = False
                log.warning(f"[Bağlantı] ⚠️  {e}")

        threading.Thread(target=_check, daemon=True).start()

    # ── Olaylar ────────────────────────────────────────────────────────────

    def _on_text_changed(self, text: str):
        self.state.query = text.strip()
        has = bool(self.state.query)
        for btn in self._action_btns:
            btn.setVisible(has)
        self._close_btn.setVisible(has)
        if not has:
            self._ai_label.hide()
            self._dot_timer.stop()
        # Kısa gecikme: Qt widget gizleme işlemini bitirsin, sonra boyutu hesapla
        QTimer.singleShot(0, self._fit_size)

    def _fit_size(self):
        self.adjustSize()
        # adjustSize bazen yüksekliği tam küçültmez, layout'u zorla yenile
        self.layout().activate()
        self.adjustSize()

    def _on_enter(self):
        q = self.state.query
        if not q:
            return

        # Önceki işi durdur
        if self._worker and self._worker.isRunning():
            self._worker.terminate()
            self._worker.wait(200)

        self._ai_label.show()
        self._ai_label.setText("= Düşünüyor…")
        self._dot_count = 0
        self._dot_timer.start(400)
        self.adjustSize()

        self._worker = AIWorker(q, self.config)
        self._worker.chunk_ready.connect(self._on_chunk)
        self._worker.result_ready.connect(self._on_result)
        self._worker.error_occurred.connect(self._on_error)
        self._worker.start()

    def _on_chunk(self, partial: str):
        self._dot_timer.stop()
        display = partial[:400] + ("…" if len(partial) > 400 else "")
        self._ai_label.setText(f"= {display}")
        self.adjustSize()

    def _on_result(self, result: str):
        self._dot_timer.stop()
        self.state.ai_result = result
        display = result[:400] + ("…" if len(result) > 400 else "")
        self._ai_label.setText(f"= {display}")
        log.info("[UI] Yanıt gösterildi")
        self.adjustSize()

    def _on_error(self, err: str):
        self._dot_timer.stop()
        self._ai_label.setText(f"= ⚠️  {err[:150]}")
        log.error(f"[UI] {err[:80]}")
        self.adjustSize()

    def _tick_dots(self):
        self._dot_count = (self._dot_count + 1) % 4
        self._ai_label.setText("= Düşünüyor" + "." * self._dot_count)

    # ── Aramalar ───────────────────────────────────────────────────────────

    def _search_web(self):
        q = self.state.query
        if q:
            webbrowser.open(f"https://www.google.com/search?q={q.replace(' ', '+')}")
            log.info(f"[Web] {q}")

    def _search_files(self):
        q = self.state.query
        if not q:
            return
        for cmd in [["nautilus", "--search", q], ["dolphin", "--search", q], ["thunar", q]]:
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                log.info(f"[Dosya] {cmd[0]}: {q}")
                return
            except FileNotFoundError:
                continue
        log.warning("[Dosya] Desteklenen dosya yöneticisi bulunamadı")

    def _search_flatpak(self):
        q = self.state.query
        if not q:
            return
        for term in [["xterm", "-e", f"flatpak search '{q}'; read"], ["gnome-terminal", "--", "bash", "-c", f"flatpak search '{q}'; read"]]:
            try:
                subprocess.Popen(term, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                log.info(f"[Flatpak] {q}")
                return
            except FileNotFoundError:
                continue
        log.warning("[Flatpak] Terminal bulunamadı")

    # ── Sürükleme ──────────────────────────────────────────────────────────

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton and hasattr(self, "_drag_pos"):
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def showEvent(self, event):
        super().showEvent(event)
        self._search.setFocus()
        self._search.clear()
        self._ai_label.hide()
        self._close_btn.hide()
        for btn in self._action_btns:
            btn.hide()
        self.adjustSize()


# ─── Başlat ───────────────────────────────────────────────────────────────────

def main():
    import sys

    console.print("[bold cyan]🚀 AI Launcher başlatılıyor…[/bold cyan]")

    config = LauncherConfig()
    app = QApplication(sys.argv)
    app.setApplicationName("AI Launcher")
    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(44, 44, 44))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(240, 240, 240))
    palette.setColor(QPalette.ColorRole.Base, QColor(52, 52, 52))
    palette.setColor(QPalette.ColorRole.Text, QColor(240, 240, 240))
    palette.setColor(QPalette.ColorRole.Button, QColor(60, 60, 60))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(240, 240, 240))
    app.setPalette(palette)

    window = LauncherWindow(config)
    window.show()

    console.print("[green]✅ Pencere açık — ESC veya 'kapat' ile gizle[/green]")
    console.print(f"[yellow]⚙️  LM Studio host: {config.lm_studio_host}[/yellow]")
    console.print("[dim]Enter'a basarak AI'ya sor[/dim]")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()