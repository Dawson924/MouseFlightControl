"""Global application stylesheet, written at 100% zoom.

Scaling is applied by :func:`ui.style.scale_qss` when the stylesheet is used,
so this file keeps plain ``px``/``pt`` values.
"""

import os

from lib.uiscale import ui_scale
from ui.style import scale_qss

# Base (100%) window size in logical pixels; scaled by the UI zoom factor.
BASE_WIDTH = 350
BASE_HEIGHT = 520


def build_stylesheet(edit_width: int) -> str:
    assets_dir = 'assets/'
    if not os.path.exists(assets_dir):
        raise FileExistsError(
            "Cannot find 'assets' directory. Please verify the program's files are installed correctly."
        )

    return f"""
        QMainWindow {{
            background-color: #F0F0F0;
            font-size: 9pt;
        }}
        QWidget {{
            background-color: #F0F0F0;
        }}
        QLabel {{
            color: #000000;
        }}
        QPushButton#startButton {{
            background-color: #E1E1E1;
            border: 1px solid #A0A0A0;
            border-radius: 3px;
            padding: 5px;
            min-width: 80px;
        }}
        QPushButton#startButton:hover {{
            background-color: #D0D0D0;
        }}
        QPushButton#startButton:pressed {{
            background-color: #C0C0C0;
            border: 1px solid #707070;
        }}
        QPushButton {{
            font-family: "Segoe UI", "Microsoft YaHei", Arial;
            font-size: 9pt;
            padding: 1px 5px;
            min-height: 25px;
            min-width: 35px;
            background-color: #F0F0F0;
            border: 1px solid #B0B0B0;
            border-radius: 3px;
            color: #000000;
        }}
        QPushButton:hover {{
            background-color: #E5E5E5;
            border-color: #909090;
        }}
        QPushButton:disabled {{
            background-color: #F8F8F8;
            border-color: #D0D0D0;
            color: #A0A0A0;
        }}
        QSlider::groove:horizontal {{
            border: 1px solid #A0A0A0;
            height: 6px;
            background: #D0D0D0;
            margin: 2px 0;
        }}
        QSlider::handle:horizontal {{
            background: #E1E1E1;
            border: 1px solid #707070;
            width: 16px;
            margin: -4px 0;
            border-radius: 3px;
        }}
        QSlider::handle:horizontal:hover {{
            background: #F0F0F0;
        }}
        QSlider::add-page:horizontal {{
            background: #B0B0B0;
        }}
        QSlider::sub-page:horizontal {{
            background: #0078D7;
        }}
        QLineEdit {{
            border: 1px solid #A0A0A0;
            border-radius: 3px;
            padding: 4px;
            background: white;
            min-width: {edit_width}px;
            max-width: {edit_width}px;
        }}
        QSpinBox {{
            border: 1px solid #A0A0A0;
            border-radius: 3px;
            padding: 4px;
            background: white;
            min-width: {edit_width}px;
            max-width: {edit_width}px;
        }}
        QSpinBox::up-button, QSpinBox::down-button {{
            background: transparent;
            border: none;
            width: 16px;
        }}
        QSpinBox::up-arrow {{
            image: url({os.path.join(assets_dir, 'up_arrow.svg')});
            width: 16px;
            height: 16px;
        }}
        QSpinBox::down-arrow {{
            image: url({os.path.join(assets_dir, 'down_arrow.svg')});
            width: 16px;
            height: 16px;
        }}
        QComboBox {{
            border: 1px solid #A0A0A0;
            border-radius: 3px;
            padding: 4px;
            background: white;
            min-width: 120px;
        }}
        QComboBox::drop-down {{
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 20px;
            border-left-width: 1px;
            border-left-color: #A0A0A0;
            border-left-style: solid;
            border-top-right-radius: 3px;
            border-bottom-right-radius: 3px;
        }}
        QComboBox::down-arrow {{
            image: url({os.path.join(assets_dir, 'down_arrow.svg')});
            width: 16px;
            height: 16px;
        }}
        QComboBox QAbstractItemView {{
            border: 1px solid #A0A0A0;
            background: white;
            selection-background-color: #E1E1E1;
        }}
        #controlsTitleLabel, #optionsTitleLabel {{
            font-size: 14pt;
            font-weight: bold;
            color: #000000;
        }}
        #speedValueLabel {{
            color: #505050;
            font-size: 9pt;
            min-width: 30px;
        }}
    """


class WindowStyle:
    """Base for top-level windows that use the global stylesheet.

    Subclasses call :meth:`install` once; the global stylesheet is applied
    (scaled) and re-applied on every zoom change, then :meth:`resize_for_scale`
    is invoked so the window can resize itself for the new zoom.
    """

    def install(self, edit_width: int = 100) -> None:
        self.edit_width = edit_width
        self.apply_stylesheet()
        self._base_size = self.size()
        ui_scale.changed.connect(self._on_scale_changed)

    def stylesheet(self) -> str:
        return build_stylesheet(self.edit_width)

    def apply_stylesheet(self) -> None:
        self.setStyleSheet(scale_qss(self.stylesheet()))

    def resize_for_scale(self) -> None:
        """Generic zoom scaling for non-main windows.

        Scales the window from the size captured at :meth:`install` by the
        current zoom factor. Fixed-size windows (``setFixedSize``) are resized
        via ``setFixedSize``; the main window overrides this method.
        """
        base = getattr(self, '_base_size', None) or self.size()
        if base.width() <= 0:
            return

        factor = ui_scale.factor
        width = max(1, round(base.width() * factor))
        height = max(1, round(base.height() * factor))

        if self.minimumWidth() == self.maximumWidth() and self.minimumWidth() > 0:
            self.setFixedSize(width, height)
        else:
            self.resize(width, height)

    def _on_scale_changed(self, percent) -> None:
        self.apply_stylesheet()
        self.resize_for_scale()
