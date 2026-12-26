from PySide2.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

import i18n
from data.config import Config
from lib.uiscale import SCALE_PRESETS, ui_scale
from ui.factory import WidgetFactory
from ui.page import AbstractPage
from ui.widgets import ComboBox


class OptionsPage(AbstractPage):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.options_layout = QVBoxLayout()
        self.options_layout.setSpacing(8)
        self.page_layout.addLayout(self.options_layout)

        self._widgets = WidgetFactory.populate_from_spec(
            self.options_layout, Config.SPEC['Options'], self.set_config, self
        )

        for field_name in self._widgets:
            self.ui_elements.update({field_name: [Config.SPEC['Options'][field_name]['type']]})

        self._setup_ui_scale()

        WidgetFactory.add_stretch(self.options_layout)

        self.update_states()
        self.retranslate_ui()

    def _setup_ui_scale(self):
        scale_layout = QHBoxLayout()
        scale_layout.setSpacing(10)

        self.ui_scale_label = QLabel()
        scale_layout.addWidget(self.ui_scale_label)
        scale_layout.addStretch()

        self.ui_scale = ComboBox()
        current = self.config.get('ui_scale', 100)
        presets = list(SCALE_PRESETS)
        if current not in presets:
            presets.append(current)
            presets.sort()
        for percent in presets:
            self.ui_scale.addItem(f'{percent}%', percent)

        index = self.ui_scale.findData(current)
        if index >= 0:
            self.ui_scale.setCurrentIndex(index)

        self.ui_scale.currentIndexChanged.connect(self._on_ui_scale_changed)
        scale_layout.addWidget(self.ui_scale)

        self.options_layout.addLayout(scale_layout)

    def _on_ui_scale_changed(self, index):
        percent = self.ui_scale.itemData(index)
        if percent is None:
            return
        self.config.set('ui_scale', percent)
        ui_scale.apply(percent)

    def retranslate_ui(self):
        WidgetFactory.retranslate_from_spec(Config.SPEC['Options'], self)
        self.ui_scale_label.setText(i18n.t('UiScale'))

    def update_ui(self):
        self.update_states()
        index = self.ui_scale.findData(self.config.get('ui_scale', 100))
        if index >= 0:
            self.ui_scale.blockSignals(True)
            self.ui_scale.setCurrentIndex(index)
            self.ui_scale.blockSignals(False)
