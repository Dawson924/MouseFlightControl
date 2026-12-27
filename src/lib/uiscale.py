"""User-selectable UI zoom, applied globally the way a browser zooms a page.

The operating-system DPI scale is already handled by Qt itself: ``main.py``
enables ``AA_EnableHighDpiScaling`` before the ``QApplication`` is created, so
fonts, widgets and layout metrics render at the correct physical size without
any manual pixel arithmetic.

On top of the OS scale, this module provides an optional *user* zoom factor
(75%–200%). It is applied with the standard Qt technique of scaling the
application-wide font and re-rendering stylesheets, which rescales the whole UI
and can be hot-applied at runtime.

``ui_scale.changed`` is a Qt signal, so widgets may connect their re-style
handlers to it and Qt will disconnect them automatically when the widget is
destroyed.
"""

from PySide2.QtCore import QObject, Signal
from PySide2.QtGui import QFont
from PySide2.QtWidgets import QApplication

# Base application font size in points (== 100%).
BASE_FONT_PT = 10
FONT_FAMILIES = ['Segoe UI', 'Microsoft YaHei']

# Zoom percentages offered to the user, matching a browser's zoom presets.
SCALE_PRESETS = (75, 100, 125, 150, 175, 200)

# Font sizes scale more gently than other dimensions so text never looks
# oversized: roughly +1–2px per 25% zoom step.
FONT_SCALE_SOFTNESS = 0.4


class UiScale(QObject):
    changed = Signal(int)

    def __init__(self):
        super().__init__()
        self._percent = 100

    @property
    def percent(self) -> int:
        return self._percent

    @property
    def factor(self) -> float:
        return self._percent / 100.0

    @property
    def font_factor(self) -> float:
        """A gentler factor used for font sizes (not full zoom)."""
        return 1.0 + (self.factor - 1.0) * FONT_SCALE_SOFTNESS

    def px(self, value: int) -> int:
        """Return ``value`` (pixels) scaled by the current zoom factor."""
        return round(value * self.factor)

    def pt(self, size: float) -> float:
        """Return ``size`` (points) scaled by the current zoom factor."""
        return round(size * self.factor, 2)

    def apply(self, percent: int) -> None:
        """Apply a new zoom percentage and re-render the UI."""
        self._percent = int(percent)
        self._update_app_font()
        self.changed.emit(self._percent)

    def _update_app_font(self) -> None:
        app = QApplication.instance()
        if app is None:
            return

        font = QFont()
        font.setFamilies(FONT_FAMILIES)
        font.setPointSizeF(BASE_FONT_PT * self.font_factor)
        app.setFont(font)


def recommend_percent(os_scale: float) -> int:
    """Return the current system display scale as a percentage (e.g. 125)."""
    return round(os_scale * 100)


ui_scale = UiScale()
