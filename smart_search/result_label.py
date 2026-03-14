from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QSizePolicy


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
