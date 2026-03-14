from PySide6.QtWidgets import QPushButton
from PySide6.QtCore import Qt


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
