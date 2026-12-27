from PySide2.QtCore import Qt
from PySide2.QtWidgets import QComboBox, QLineEdit, QPushButton, QSlider, QSpinBox

from common.win32 import KEYS
from lib.uiscale import ui_scale
from ui.style import scale_qss


def _lineedit_style(min_width, max_width):
    return f"""
        QLineEdit {{
            border: 1px solid #e0e0e0;
            border-radius: 6px;
            padding: 6px 10px;
            background: white;
            min-width: {min_width}px;
            max-width: {max_width}px;
            font-size: 9pt;
        }}
        QLineEdit:hover {{
            border-color: #4a90e2;
        }}
        QLineEdit:focus {{
            border-color: #4a90e2;
            outline: none;
        }}
    """


def _spinbox_style(min_width, max_width):
    return f"""
        QSpinBox {{
            border: 1px solid #e0e0e0;
            border-radius: 6px;
            padding: 6px 10px;
            background: white;
            min-width: {min_width}px;
            max-width: {max_width}px;
            font-size: 9pt;
        }}
        QSpinBox:hover {{
            border-color: #4a90e2;
        }}
        QSpinBox:focus {{
            border-color: #4a90e2;
            outline: none;
        }}
        QSpinBox::up-button, QSpinBox::down-button {{
            background: transparent;
            border: none;
            width: 16px;
        }}
    """


def _combobox_style(min_width, max_width):
    return f"""
        QComboBox {{
            border: 1px solid #e0e0e0;
            border-radius: 6px;
            padding: 6px 10px;
            background: white;
            min-width: {min_width}px;
            max-width: {max_width}px;
            font-size: 9pt;
        }}
        QComboBox:hover {{
            border-color: #4a90e2;
        }}
        QComboBox:focus {{
            border-color: #4a90e2;
            outline: none;
        }}
        QComboBox::drop-down {{
            border: none;
            background: transparent;
        }}
        QComboBox::down-arrow {{
            width: 18px;
            height: 18px;
            image: url(assets/down_arrow.svg);
        }}
    """


def _slider_style():
    return """
        QSlider::groove:horizontal {
            border: none;
            height: 2px;
            background: #a6a6a6;
            border-radius: 1px;
            margin: 0 6px;
        }
        QSlider::sub-page:horizontal {
            background: #0078d7;
            border-radius: 1px;
            height: 2px;
            margin: 0 6px;
        }
        QSlider::add-page:horizontal {
            background: #a6a6a6;
            border-radius: 1px;
            height: 2px;
            margin: 0 6px;
        }
        QSlider::handle:horizontal {
            background: #0078d7;
            border: none;
            width: 12px;
            height: 12px;
            margin: -5px 0;
            border-radius: 6px;
        }
        QSlider::handle:horizontal:hover {
            background: #106ebe;
        }
        QSlider::handle:horizontal:pressed {
            background: #005a9e;
        }
    """


def _button_style():
    return """
        QPushButton {
            border: 1px solid #e0e0e0;
            border-radius: 6px;
            padding: 6px 16px;
            background: white;
            font-size: 9pt;
            color: #333333;
        }
        QPushButton:hover {
            border-color: #4a90e2;
            background: #f5f9ff;
        }
        QPushButton:pressed {
            border-color: #357abd;
            background: #e8f0fc;
        }
    """


class LineEdit(QLineEdit):
    def __init__(self, parent=None, min_width=100, max_width=100):
        super().__init__(parent)
        self._min_width = min_width
        self._max_width = max_width
        self._refresh_style()
        ui_scale.changed.connect(self._refresh_style)

    def _refresh_style(self, percent=None):
        self.setStyleSheet(scale_qss(_lineedit_style(self._min_width, self._max_width)))


class SpinBox(QSpinBox):
    def __init__(self, parent=None, min_width=100, max_width=100):
        super().__init__(parent)
        self._min_width = min_width
        self._max_width = max_width
        self._refresh_style()
        ui_scale.changed.connect(self._refresh_style)
        self.setMinimum(0)
        self.setMaximum(1000000)

    def _refresh_style(self, percent=None):
        self.setStyleSheet(scale_qss(_spinbox_style(self._min_width, self._max_width)))


class ComboBox(QComboBox):
    def __init__(self, parent=None, min_width=100, max_width=100):
        super().__init__(parent)
        self._min_width = min_width
        self._max_width = max_width
        self._refresh_style()
        ui_scale.changed.connect(self._refresh_style)

    def _refresh_style(self, percent=None):
        self.setStyleSheet(scale_qss(_combobox_style(self._min_width, self._max_width)))


class KeybindEdit(QLineEdit):
    def __init__(self, parent=None, min_width=100, max_width=100):
        super().__init__(parent)
        self._min_width = min_width
        self._max_width = max_width
        self._refresh_style()
        ui_scale.changed.connect(self._refresh_style)
        self.is_recording = False
        self.setText('Press key...')
        self.setReadOnly(True)
        self._pressed_modifiers = []

    def _refresh_style(self, percent=None):
        self.setStyleSheet(scale_qss(_lineedit_style(self._min_width, self._max_width)))

    def keyPressEvent(self, event):
        if not self.is_recording:
            super().keyPressEvent(event)
            return

        key_event = event.key()
        key_name = self.keyToString(key_event)

        special_keys = [Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta]

        if key_event in special_keys:
            if key_event == Qt.Key_Control:
                mod_name = 'Ctrl'
            elif key_event == Qt.Key_Shift:
                mod_name = 'Shift'
            elif key_event == Qt.Key_Alt:
                mod_name = 'Alt'
            elif key_event == Qt.Key_Meta:
                mod_name = 'Win'

            if mod_name not in self._pressed_modifiers:
                self._pressed_modifiers.append(mod_name)
            event.accept()
            return

        if key_name:
            key = key_name
        else:
            if key_event >= Qt.Key_A and key_event <= Qt.Key_Z:
                key = chr(key_event).upper()
            else:
                key = event.text()
                if key:
                    key = key.upper()

        modifiers = []
        if event.modifiers() & Qt.ControlModifier:
            modifiers.append('Ctrl')
        if event.modifiers() & Qt.ShiftModifier:
            modifiers.append('Shift')
        if event.modifiers() & Qt.AltModifier:
            modifiers.append('Alt')
        if event.modifiers() & Qt.MetaModifier:
            modifiers.append('Win')

        if key:
            if modifiers:
                keybind = '+'.join(modifiers) + '+' + key
            else:
                keybind = key
            self.setText(keybind)
            self.is_recording = False
            self._pressed_modifiers = []
        event.accept()

    def keyReleaseEvent(self, event):
        if not self.is_recording:
            super().keyReleaseEvent(event)
            return

        key_event = event.key()

        mod_name = None
        if key_event == Qt.Key_Control:
            mod_name = 'Ctrl'
        elif key_event == Qt.Key_Shift:
            mod_name = 'Shift'
        elif key_event == Qt.Key_Alt:
            mod_name = 'Alt'
        elif key_event == Qt.Key_Meta:
            mod_name = 'Win'

        if mod_name and mod_name in self._pressed_modifiers:
            self._pressed_modifiers.remove(mod_name)

            if not self._pressed_modifiers:
                self.setText(mod_name)
                self.is_recording = False

        event.accept()

    def keyToString(self, key):
        return KEYS.get(key, '')

    def mousePressEvent(self, event):
        self.is_recording = True
        self._pressed_modifiers = []
        self.setText('Recording...')

    def event(self, event):
        if event.type() == event.KeyPress:
            self.keyPressEvent(event)
            return True
        elif event.type() == event.KeyRelease:
            self.keyReleaseEvent(event)
            return True
        return super().event(event)


class Slider(QSlider):
    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self._refresh_style()
        ui_scale.changed.connect(self._refresh_style)

    def _refresh_style(self, percent=None):
        self.setStyleSheet(scale_qss(_slider_style()))


class Button(QPushButton):
    def __init__(self, text='', parent=None):
        super().__init__(text, parent)
        self._refresh_style()
        ui_scale.changed.connect(self._refresh_style)

    def _refresh_style(self, percent=None):
        self.setStyleSheet(scale_qss(_button_style()))
