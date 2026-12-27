"""The Connect page: simulator/module selection and per-module flight options.

UI widgets (:class:`~ui.page.connect_widgets.ImagePixmap`,
:class:`~ui.page.connect_widgets.ImageCard`) and static data
(:mod:`ui.page.connect_data`) live in sibling modules, so this class focuses on
the page's behaviour.

Naming convention: methods with a leading underscore are internal helpers; the
only public API (called from ``MainWindow`` / the page framework) is
``retranslate_ui``, ``update_ui`` and ``set_flight_data``.
"""

import os

from loguru import logger
from PySide2.QtCore import Qt, QTimer
from PySide2.QtGui import QPixmap
from PySide2.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

import i18n
from connect.DCS import DCSConnect
from connect.flight import FlightConnect
from connect.installer import install, is_installed
from connect.MSFS import MSFSConnect
from connect.platform import LocalModules, Simulator, save_module_data
from data.flight import FlightData
from lib.data import registry
from lib.event import events
from plugin import extension_loader
from ui.factory import WidgetFactory
from ui.page.abstract import AbstractPage
from ui.page.connect_data import (
    HELICOPTER_INPUTS,
    JET_PLANE_INPUTS,
    MODULE_CONFIG_FIELDS,
    PISTON_PLANE_INPUTS,
    SIM_APPS,
    group_modules,
)
from ui.page.connect_style import connect_style
from ui.page.connect_widgets import ImageCard, ImagePixmap
from ui.style import apply_layout
from ui.widgets import ComboBox

# Maximum option rows rendered on one page before splitting into another page.
MAX_FIELDS_PER_PAGE = 4


class ConnectPage(AbstractPage):
    def __init__(self, parent=None):
        super().__init__(parent)

        self._image_cache = {}
        self._last_image_path = None
        self._no_data = False
        self._in_spectator = False
        self._current_page = 1
        self._current_mode = 0
        self._total_pages = 1
        self._baseline_inputs = {}

        self.modules: LocalModules = registry.get('modules')
        self.connector: FlightConnect = registry.get('connector')
        self.msg_box = registry.get('message_box')

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_connect)
        self.timer.start(300)

        self.pageLayout = self.page_layout
        apply_layout(self.pageLayout, spacing=connect_style.page_spacing)

        # SIMULATOR DROPDOWN
        self.headerLayout = QHBoxLayout()
        apply_layout(self.headerLayout, spacing=connect_style.header_spacing)
        self.simulatorLabel = QLabel()
        connect_style.apply(self.simulatorLabel, 'simulator_label')
        self.headerLayout.addWidget(self.simulatorLabel)
        self.simulatorDropdown = ComboBox(max_width=150)
        self.simulatorDropdown.currentIndexChanged.connect(self._on_simulator_changed)
        self.headerLayout.addWidget(self.simulatorDropdown)
        self.pageLayout.addLayout(self.headerLayout)

        # MODULE LIST PANEL
        self.module_list = QScrollArea(self)
        self.module_list.setWidgetResizable(True)
        connect_style.apply(self.module_list, 'module_list')

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        apply_layout(self.list_layout, spacing=connect_style.list_spacing, margins=connect_style.list_margins)
        self.list_layout.setAlignment(Qt.AlignTop)

        # MODULE CONFIGURATION PANEL
        self.module_panel = QWidget()
        self.module_panel_layout = QVBoxLayout(self.module_panel)
        apply_layout(self.module_panel_layout, spacing=connect_style.panel_spacing, margins=connect_style.panel_margins)
        self.module_panel_layout.setAlignment(Qt.AlignTop)

        image_section = QWidget()
        image_layout = QGridLayout(image_section)
        apply_layout(image_layout, spacing=connect_style.image_spacing, margins=connect_style.image_margins)

        self.image_label = ImagePixmap(radius=8, opacity=0.8)
        connect_style.apply(self.image_label, 'image_label')
        image_layout.addWidget(self.image_label, 0, 0)

        self.title_container = QWidget()
        self.title_container.setObjectName('titleContainer')
        connect_style.apply(self.title_container, 'title_container')
        self.title_layout = QVBoxLayout(self.title_container)
        apply_layout(self.title_layout, spacing=connect_style.title_spacing, margins=connect_style.title_margins)

        self.sim_label = QLabel()
        connect_style.apply(self.sim_label, 'sim_label')
        self.title_layout.addWidget(self.sim_label)

        self.module_label = QLabel()
        connect_style.apply(self.module_label, 'module_label')
        self.title_layout.addWidget(self.module_label)

        image_layout.addWidget(self.title_container, 0, 0, Qt.AlignTop | Qt.AlignLeft)

        flight_panel = QWidget()
        flight_panel.setObjectName('flightPanel')
        connect_style.apply(flight_panel, 'flight_panel')
        self.flight_layout = QVBoxLayout(flight_panel)
        apply_layout(self.flight_layout, margins=connect_style.flight_margins)

        # Pagination header: prev arrow (left) + title (center) + next arrow (right)
        self.prev_button = QLabel('<')
        self.prev_button.setAlignment(Qt.AlignCenter)
        connect_style.apply(self.prev_button, 'page_button')
        self.prev_button.setCursor(Qt.PointingHandCursor)
        self.prev_button.mousePressEvent = self._prev_page

        self.next_button = QLabel('>')
        self.next_button.setAlignment(Qt.AlignCenter)
        connect_style.apply(self.next_button, 'page_button')
        self.next_button.setCursor(Qt.PointingHandCursor)
        self.next_button.mousePressEvent = self._next_page

        self._option_header_label = QLabel()
        self._option_header_key = ''
        connect_style.apply(self._option_header_label, 'option_header')

        self.header_layout = QHBoxLayout()
        self.header_layout.addWidget(self.prev_button)
        self.header_layout.addStretch()
        self.header_layout.addWidget(self._option_header_label)
        self.header_layout.addStretch()
        self.header_layout.addWidget(self.next_button)

        # Scrollable option rows
        self.options_scroll = QScrollArea()
        self.options_scroll.setWidgetResizable(True)
        self.options_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        connect_style.apply(self.options_scroll, 'options_scroll')
        self.options_container = QWidget()
        connect_style.apply(self.options_container, 'options_container')
        self.options_layout = QVBoxLayout(self.options_container)
        apply_layout(self.options_layout, spacing=connect_style.panel_spacing)
        self.options_scroll.setWidget(self.options_container)
        self.options_scroll.verticalScrollBar().rangeChanged.connect(self._update_scrollbar_state)
        self._update_scrollbar_state(0, 0)

        self.returnLabel = QLabel()
        self.returnLabel.setText(i18n.t('BackToModules'))
        self.returnLabel.setObjectName('returnLabel')
        self.returnLabel.setAlignment(Qt.AlignCenter)
        connect_style.apply(self.returnLabel, 'return_label')
        size_policy = self.returnLabel.sizePolicy()
        size_policy.setHorizontalPolicy(QSizePolicy.Minimum)
        self.returnLabel.setSizePolicy(size_policy)
        self.returnLabel.adjustSize()
        self.returnLabel.setCursor(Qt.PointingHandCursor)
        self.returnLabel.mousePressEvent = self._label_clicked

        self.save_button = QPushButton(i18n.t('SaveChanges'))
        self.save_button.setObjectName('saveButton')
        self.save_button.setCursor(Qt.PointingHandCursor)
        self.save_button.setFlat(True)
        connect_style.apply(self.save_button, 'save_button')
        self.save_button.clicked.connect(self._save_changes)
        self.save_button.hide()

        self.flight_layout.addLayout(self.header_layout)
        self.flight_layout.addWidget(self.options_scroll, 1)
        self.flight_layout.addWidget(self.save_button, 0, Qt.AlignHCenter)

        self.module_panel_layout.addWidget(image_section)
        self.module_panel_layout.addWidget(flight_panel, 1)
        self.module_panel_layout.addWidget(self.returnLabel, 0, Qt.AlignCenter)

        self.module_list.setWidget(self.list_container)
        self.module_list.hide()

        self.pageLayout.addWidget(self.module_list)
        self.pageLayout.addWidget(self.module_panel)

        self._module_list = {}

        self._init()
        self._init_connect()
        self._init_ui()
        self.retranslate_ui()

    # ------------------------------------------------------------------ setup

    def _create_module_cards(self, simulator):
        for (image_path, name), data in group_modules(self.modules, simulator).items():
            ids = data['ids']

            display_name = f'{name} ({len(ids)})' if len(ids) > 1 else name
            primary_id = ids[0]

            if primary_id not in self._module_list:
                card = ImageCard(primary_id, display_name)
                card.clicked.connect(lambda key=primary_id: self._on_module_clicked(key))
                self._module_list[primary_id] = card
                self.list_layout.addWidget(card)
                card._image_path = image_path
                card.set_background_image(image_path)
                card._model_ids = ids

    def _init(self):
        """Resolve the current simulator from config/flight data."""
        self.model = self.flight['Connect']['model']
        self.simulator = None

        _sim = self.flight['Connect'].get('simulator')
        if _sim:
            self.simulator = Simulator(_sim)
        elif self.model:
            self.simulator = self._get_platform(self.model)
        else:
            self.simulator = Simulator.DCS

        self._capture_baseline()

        for _sim in SIM_APPS.keys():
            self._create_module_cards(_sim)

    def _init_connect(self):
        """Create and connect the simulator-specific FlightConnect client."""
        try:
            logger.info('Initializing FlightConnect connection...')

            if self.connector:
                self.connector.disconnect()
                self.connector = None

            _sim = self.simulator
            if _sim == Simulator.DCS:
                self.connector = DCSConnect()
            elif _sim == Simulator.FS2020:
                self.connector = MSFSConnect()
            else:
                return

            registry.set('connector', self.connector)
            self.connector.connect()

        except Exception as e:
            logger.exception(str(e))

    def _init_ui(self):
        self._ui_simulators()

        if self.config['auto_connect'] and self.model:
            self._set_model(None)

        self._ui_modules(self.simulator)
        self.update_ui()

    def _ui_simulators(self):
        self.simulatorDropdown.blockSignals(True)
        self.simulatorDropdown.clear()
        _sims = [(simid, detail['name']) for simid, detail in SIM_APPS.items()]
        for simid, name in _sims:
            self.simulatorDropdown.addItem(name, simid)
        self.simulatorDropdown.blockSignals(False)

    def _ui_modules(self, simulator):
        visible_ids = set()
        for (image_path, name), data in group_modules(self.modules, simulator).items():
            ids = data['ids']

            display_name = f'{name} ({len(ids)})' if len(ids) > 1 else name
            primary_id = ids[0]
            visible_ids.add(primary_id)

            if primary_id in self._module_list:
                card = self._module_list[primary_id]
                card.text = display_name
                card._model_ids = ids
                card.name_label.setText(display_name)

        for card_id, card in self._module_list.items():
            card.setVisible(card_id in visible_ids)

        self.simulator = simulator

    def _check_dependencies(self):
        simulator = self.simulator

        if simulator is None:
            return

        if simulator not in SIM_APPS:
            logger.warning(f'Unknown simulator: {simulator}')
            return

        if is_installed(simulator):
            logger.info(f'FlightConnect installed for {simulator.full_name}')
            return

        result = self.msg_box.question(
            title=i18n.t('InstallationRequired'),
            text=i18n.t('FlightConnectNotInstalled'),
            detail=i18n.t('InstallFlightConnectPrompt', simulator=simulator.full_name),
            buttons=QMessageBox.Yes | QMessageBox.No,
            default_button=QMessageBox.Yes,
        )

        if result == QMessageBox.Yes:
            installed_path = install(simulator)

            if installed_path:
                self.msg_box.info(
                    title=i18n.t('InstallationComplete'),
                    text=i18n.t('InstallationSuccess'),
                    detail=f'{installed_path}',
                )
            else:
                self.msg_box.error(
                    title=i18n.t('InstallationFailed'),
                    text=i18n.t('NoUserDataPathFound', simulator=simulator.full_name),
                )

        elif result == QMessageBox.No:
            self.config['auto_connect'] = False

    # ------------------------------------------------------------- model state

    def _set_model(self, mod_id=None):
        if not mod_id:
            self.flight['Connect']['model'] = ''
            self.flight['Input']['flight_mode'] = 0
            self.model = None
            logger.debug('MODEL: None')
            return

        module = self.modules.get(mod_id)
        if not module:
            logger.warning(f'{mod_id} NOT FOUND')
            return

        self.flight['Connect']['model'] = mod_id
        self.flight['Connect']['simulator'] = module['platform'].value
        self.flight['Input'] = {
            k: module['data'][k] if k in module['data'] else v for k, v in self.flight['Input'].items()
        }

        self.model = mod_id
        self.simulator = module['platform']

        logger.debug(f'MODEL: {mod_id}')

    def _set_model_label(self, text):
        self.module_label.setText(text)
        self.module_label.style().unpolish(self.module_label)
        self.module_label.style().polish(self.module_label)

    def _set_model_image(self, image_path):
        if not image_path or not os.path.exists(image_path):
            image_path = self._get_default_image()

        if image_path == self._last_image_path:
            return

        self._last_image_path = image_path

        cache_key = image_path

        if cache_key in self._image_cache:
            scaled_pixmap = self._image_cache[cache_key]
        else:
            pixmap = QPixmap(image_path)
            if pixmap.isNull():
                self.image_label.setPixmap(None)
                return

            width = self.image_label.width()
            height = self.image_label.height()
            scaled_pixmap = pixmap.scaled(
                width,
                height,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )

            self._image_cache[cache_key] = scaled_pixmap

        self.image_label.setPixmap(scaled_pixmap)
        self.image_label.setScaledContents(True)

    def _set_module_content(self, mod_id, connecting=False):
        if self.simulator:
            self.sim_label.setText(SIM_APPS[self.simulator]['name'])

        if connecting:
            self._toggle_panel(True)
            self._set_model_label(i18n.t('AwaitingData') + '. . .')
            self._set_model_image(None)
            self._render_options(0)
            return

        module = self.modules.get(mod_id)
        if module:
            display_name = module['name'] if not module['is_grouped'] else mod_id
            self._set_model_label(display_name)
            image_path = module.get('image_path')
            self._set_model_image(image_path)
            self._toggle_panel(True)
        else:
            self._toggle_panel(False)

    # --------------------------------------------------------- option rendering

    def _get_field_groups(self, mode):
        """Group flight options into per-page groups.

        ``camera_fov``/speed fields are local (per-module) settings; keybinds
        are global settings. Each group is split into pages of at most
        ``MAX_FIELDS_PER_PAGE`` fields.
        """
        input_spec = FlightData.SPEC['Input']
        local = []
        global_ = []
        for field_name in self._get_flight_options(mode):
            if field_name not in input_spec:
                continue
            field_spec = input_spec[field_name]
            if 'widget' not in field_spec:
                continue
            (local if field_name in MODULE_CONFIG_FIELDS else global_).append((field_name, field_spec))

        groups = []
        for header_key, fields in (('LocalSettings', local), ('GlobalSettings', global_)):
            for i in range(0, len(fields), MAX_FIELDS_PER_PAGE):
                groups.append((header_key, fields[i : i + MAX_FIELDS_PER_PAGE]))
        return groups

    def _update_scrollbar_state(self, min_val, max_val):
        bar = self.options_scroll.verticalScrollBar()
        if max_val > min_val:
            bar.setStyleSheet('')
        else:
            bar.setStyleSheet('QScrollBar::handle:vertical { background-color: transparent; }')

    def _set_pagination_visible(self, visible):
        self.prev_button.setVisible(visible)
        self.next_button.setVisible(visible)
        self._option_header_label.setVisible(visible)

    def _add_option_header(self, header_key):
        self._option_header_key = header_key
        self._option_header_label.setText(i18n.t(header_key))

    def _render_page(self, group):
        header_key, fields = group
        self._add_option_header(header_key)

        spec_group = dict(fields)
        WidgetFactory.populate_from_spec(self.options_layout, spec_group, self.set_flight_data, self)
        for field_name, field_spec in spec_group.items():
            self.ui_elements.update({field_name: [field_spec['type']]})
        WidgetFactory.retranslate_from_spec(spec_group, self)
        WidgetFactory.add_stretch(self.options_layout)

    def _render_options(self, mode):
        self._current_page = 1
        self._current_mode = mode
        self._clear_options()

        groups = self._get_field_groups(mode)

        if not groups:
            self._set_pagination_visible(False)
            label = QLabel(
                'NO MODULE SELECTED' if not self.config['auto_connect'] else i18n.t('AwaitingData') + '. . .'
            )
            label.setAlignment(Qt.AlignCenter)
            connect_style.apply(label, 'empty_options')
            self.options_layout.addWidget(label)
            return

        self._set_pagination_visible(True)
        self._total_pages = len(groups)
        self._update_pagination()

        self._render_page(groups[self._current_page - 1])

    def _update_pagination(self):
        self.prev_button.setEnabled(self._current_page > 1)
        self.next_button.setEnabled(self._current_page < self._total_pages)

    def _prev_page(self, event=None):
        if self._current_page > 1:
            self._current_page -= 1
            self._render_current_page()

    def _next_page(self, event=None):
        if self._current_page < self._total_pages:
            self._current_page += 1
            self._render_current_page()

    def _render_current_page(self):
        mode = getattr(self, '_current_mode', 0)
        groups = self._get_field_groups(mode)

        if not groups:
            return

        self._clear_option_widgets()
        self._render_page(groups[self._current_page - 1])
        self._update_pagination()
        self.update_states()

    def _clear_field_attrs(self):
        for field_name in list(self.ui_elements):
            for attr in (field_name, f'{field_name}Label'):
                if hasattr(self, attr):
                    delattr(self, attr)

    def _clear_option_widgets(self):
        self._clear_field_attrs()

        while self.options_layout.count():
            item = self.options_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._delete_layout(item.layout())

        self.ui_elements.clear()

    def _clear_options(self):
        self._clear_field_attrs()

        while self.options_layout.count():
            item = self.options_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._delete_layout(item.layout())

        self.ui_elements.clear()

    def _delete_layout(self, layout):
        if layout is None:
            return

        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._delete_layout(item.layout())

        layout.deleteLater()

    def _get_default_image(self) -> str:
        if self.simulator:
            return SIM_APPS[self.simulator]['image_path']
        return 'assets/Default.jpg'

    def _get_flight_options(self, flight_mode):
        if flight_mode == 1:
            return JET_PLANE_INPUTS
        elif flight_mode == 2:
            return HELICOPTER_INPUTS
        elif flight_mode == 3:
            return PISTON_PLANE_INPUTS
        return []

    def _set_module(self, mod_id):
        self._set_model(mod_id)
        self._set_module_content(mod_id, self.config['auto_connect'] and mod_id is None)
        self._capture_baseline()
        self._update_save_button()
        events.emit('model_changed', mod_id)

    # ------------------------------------------------------- save / dirty state

    def set_flight_data(self, key, value):
        super().set_flight_data(key, value)
        if key in MODULE_CONFIG_FIELDS:
            self._update_save_button()

    def _capture_baseline(self):
        self._baseline_inputs = {field: self.flight.get(field) for field in MODULE_CONFIG_FIELDS}

    def _has_unsaved_changes(self):
        for field in MODULE_CONFIG_FIELDS:
            if self.flight.get(field) != self._baseline_inputs.get(field):
                return True
        return False

    def _update_save_button(self):
        self.save_button.setVisible(bool(self.model) and self._has_unsaved_changes())

    def _save_changes(self):
        module = self.modules.get(self.model)
        if not module:
            return

        changes = {}
        for field in MODULE_CONFIG_FIELDS:
            current = self.flight.get(field)
            if current != self._baseline_inputs.get(field):
                changes[field] = current

        if not changes:
            self._update_save_button()
            return

        if save_module_data(module, changes):
            for field, value in changes.items():
                module['data'][field] = value
            self._capture_baseline()
            self._update_save_button()
            logger.info(f'Saved module configuration for {self.model}')

    # ------------------------------------------------------------ event handling

    def _toggle_panel(self, visible: bool = True):
        if visible:
            self.simulatorLabel.hide()
            self.simulatorDropdown.hide()
            self.module_list.hide()
            self.module_panel.show()
        else:
            self.simulatorLabel.show()
            self.simulatorDropdown.show()
            self.module_list.show()
            self.module_panel.hide()

    def _update_connect(self):
        """Poll the FlightConnect client and react to model changes."""
        if not self.config['auto_connect'] or self.connector is None:
            return

        data = self.connector.get_data()
        if not data:
            if self._no_data:
                return

            logger.debug('FLIGHTCONNECT: No data received from connector')
            self._set_module(None)
            self._no_data = True
            return

        elif data.model == 'Spectator':
            if self._in_spectator:
                return

            self._set_module(None)
            self._in_spectator = True
            return

        elif data.model != self.model:
            logger.debug(f'FLIGHTCONNECT: {data.model} received from {self.simulator}')
            self._set_module(data.model)
            self._toggle_panel(True)

            module = self.modules.get(data.model)
            if module:
                self._render_options(module.get('aircraft_type', 0))
            else:
                self._render_options(0)

            self.update_states()

        self._no_data = False
        self._in_spectator = False

    def _on_simulator_changed(self):
        simulator = self.simulatorDropdown.currentData()
        if simulator is not None:
            self.simulator = simulator
            self.flight['Connect']['simulator'] = simulator
            extension_loader.emit_event('simulator_changed', simulator)
            self._init_connect()
            self._ui_modules(simulator)
            self._toggle_panel(False)

        logger.debug(f'SIMULATOR: {simulator}')

    def _on_module_clicked(self, mod_id):
        self._set_module(mod_id)
        self.update_ui()

    def _label_clicked(self, _):
        self.config['auto_connect'] = False
        self._no_data = False
        self._set_module(None)

    def _get_platform(self, module_id) -> Simulator:
        module = self.modules.get(module_id)
        return module['platform'] if module else None

    # ------------------------------------------------------------------ public

    def update_ui(self):
        model = self.model
        simulator = self.simulator

        if self.config['auto_connect']:
            self._no_data = False
            self._in_spectator = False
            self._toggle_panel(True)
            self._check_dependencies()

        elif model:
            if not simulator:
                simulator = self._get_platform(model)

            self._set_module_content(model)
            module = self.modules.get(model)
            if module:
                self._render_options(module.get('aircraft_type', 0))
            else:
                self._render_options(0)

            self.update_states()

        else:
            self._toggle_panel(False)

        self.simulatorDropdown.blockSignals(True)
        if simulator:
            index = self.simulatorDropdown.findData(Simulator(simulator))
            if index >= 0:
                self.simulatorDropdown.setCurrentIndex(index)
        self.simulatorDropdown.blockSignals(False)

    def retranslate_ui(self):
        self.simulatorLabel.setText(i18n.t('FlightSim'))
        self.returnLabel.setText(i18n.t('BackToModules'))
        self.save_button.setText(i18n.t('SaveChanges'))

        if self._option_header_key:
            self._option_header_label.setText(i18n.t(self._option_header_key))

        flight_mode = self.flight.get('flight_mode', 0)
        option_fields = self._get_flight_options(flight_mode)

        if not option_fields:
            return

        spec_group = {}
        input_spec = FlightData.SPEC['Input']

        for option_name in option_fields:
            if option_name in input_spec and 'i18n' in input_spec[option_name]:
                spec_group[option_name] = {'i18n': input_spec[option_name]['i18n']}

        WidgetFactory.retranslate_from_spec(spec_group, self)
