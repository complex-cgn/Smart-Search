"""
AI Launcher - LM Studio entegrasyonlu spotlight benzeri uygulama
Gereksinimler: uv add PySide6 lmstudio pydantic attrs rich
"""

from __future__ import annotations

from smart_search.log import console
from smart_search.config import LauncherConfig
from smart_search.main_window import LauncherWindow

from pydantic import BaseModel
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QApplication,
)


class SearchResult(BaseModel):
    query: str
    result_type: str
    content: str
    success: bool = True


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
