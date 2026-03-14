import subprocess
import webbrowser
import threading

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QLineEdit,
    QPushButton,
    QLabel,
    QFrame,
    QSizePolicy,
    QGraphicsDropShadowEffect,
)

from smart_search.config import LauncherConfig
from smart_search.state import AppState, LauncherState
from smart_search.worker import AIWorker
from smart_search.result_label import AIResultLabel
from smart_search.log import log
from smart_search.create_button import make_button
from typing import Optional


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
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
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
            ("🌐  İnternette ara", self._search_web),
            ("📁  Dosyalarda ara", self._search_files),
            ("📦  Flatpak'ta ara", self._search_flatpak),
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
        self._close_btn = make_button(
            "Kapat", bg=self.config.theme_close, hover="#ff6666", text_align="center"
        )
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
        for cmd in [
            ["nautilus", "search", q],
            ["dolphin", "search", q],
            ["thunar", q],
        ]:
            try:
                subprocess.Popen(
                    cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
                log.info(f"[Dosya] {cmd[0]}: {q}")
                return
            except FileNotFoundError:
                continue
        log.warning("[Dosya] Desteklenen dosya yöneticisi bulunamadı")

    def _search_flatpak(self):
        q = self.state.query
        if not q:
            return
        for term in [
            ["xterm", "-e", f"flatpak search '{q}'; read"],
            ["gnome-terminal", "--", "bash", "-c", f"flatpak search '{q}'; read"],
        ]:
            try:
                subprocess.Popen(
                    term, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
                log.info(f"[Flatpak] {q}")
                return
            except FileNotFoundError:
                continue
        log.warning("[Flatpak] Terminal bulunamadı")

    # ── Sürükleme ──────────────────────────────────────────────────────────

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )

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
