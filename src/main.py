import os
import sys
import threading

import psutil
from PySide2 import QtCore, QtWidgets
from PySide2.QtCore import QCoreApplication, QMetaObject, QSize, Qt, Slot
from PySide2.QtGui import QIcon

import i18n
from app import App
from common.axis import AXIS_MIN, AxisPos
from common.config import LANGUAGE_CONFIG
from common.constants import APP_VERSION, EXTENSIONS_PATH
from connect.flight import FlightConnect
from connect.platform import load_modules
from input import InputDevices
from lib.axis import fov
from lib.config import load_all_data, save_all_data
from lib.control import ControlState, run_control_loop
from lib.data import registry
from lib.event import events
from lib.joystick import get_joystick_device
from lib.log import init_logger, logger
from lib.screen import ScreenGeometry
from lib.uiscale import recommend_percent, ui_scale
from lib.win32 import (
    MessageBox,
    get_mouse_speed,
    set_mouse_speed,
)
from plugin import extension_loader
from ui.MainWindow import Ui_MainWindow
from ui.page import ConnectPage, ControlsPage, OptionsPage, TunePage
from ui.screen.CursorGraph import CursorGraph
from ui.screen.HintLabel import HintLabel
from ui.screen.JoyDisplay import JoyDisplay
from ui.window.extension import ExtensionWindow
from ui.window_style import BASE_HEIGHT, BASE_WIDTH, WindowStyle


class MainWindow(QtWidgets.QMainWindow, WindowStyle):
    showCursor = QtCore.Signal(bool)
    showMessage = QtCore.Signal(str, str, int)

    def __init__(self):
        super().__init__()
        self.win = ScreenGeometry(self.winId(), self.screen())

        self.screen_width = self.win.screen_width
        self.screen_height = self.win.screen_height
        self.center_x = self.win.center_x
        self.center_y = self.win.center_y
        self.scale = self.win.scale

        self.input_width = 100

        self.install(self.input_width)

        self.ui = Ui_MainWindow()

        self.main_thread: threading.Thread = None
        self.connector: FlightConnect = None
        self.input: InputDevices = InputDevices()
        self.debug: bool = False
        self.running: bool = False
        self.state: ControlState = ControlState()
        self.process: psutil.Process = psutil.Process(os.getpid())
        self.original_mouse_speed: int = get_mouse_speed()
        self.target_fps: int = 250
        self.frame_interval: float = 1.0 / self.target_fps
        self.axis = AxisPos(0, 0, AXIS_MIN, 0, 0, 0, fov(90))
        self.device = 'vjoy'
        self.device_id = 1
        self.axis_speed = 15
        self.damping_h = 1.0
        self.damping_v = 1.0

        self.config, self.flightdata = load_all_data()

        i18n.set('locale', self.config.get('language'))

        # On first launch (no saved window size) default the zoom to the current
        # system display scale (e.g. 125% on a 125%-scaled display).
        if self.config.get('width') == 0:
            self.config.set('ui_scale', recommend_percent(self.scale))

        self.message_box = MessageBox(self)
        self.display = JoyDisplay()

        self.init_extensions()
        self.init_joystick()

        self.modules = load_modules()
        registry.singleton('modules', self.modules)

        self.init_ui()
        self.create_menu()

        self.retranslate_ui()
        self.update_ui()

        events.on('model_changed', self.on_model_changed)

        self.ui.startButton.clicked.connect(self.on_startButton_clicked)

        self.hintLabel = HintLabel(self)
        self.showMessage.connect(self.hintLabel.show_message)
        self.cursorGraph = CursorGraph(self)
        self.showCursor.connect(self.cursorGraph.show_cursor)

        self.show()
        self.resize_for_scale()

        logger.done(self.show_message)

    def resize_for_scale(self):
        """Resize and center the main window for the current zoom."""
        factor = ui_scale.factor
        width = round((self.config.get('width') or BASE_WIDTH) * factor)
        height = round((self.config.get('height') or BASE_HEIGHT) * factor)

        self.setMinimumWidth(round(BASE_WIDTH * factor))
        self.setMaximumWidth(round(BASE_HEIGHT * factor))
        self.resize(QSize(width, height))
        self.move(self.center_x - width / 2, self.center_y - height / 2)

    def init_ui(self):
        self.ui.setupUi(self)

        self.setWindowFlags(self.windowFlags() & ~Qt.WindowMaximizeButtonHint)
        QMetaObject.connectSlotsByName(self)

        if self.config.get('width') == 0:
            self.config.set('width', BASE_WIDTH)
        if self.config.get('height') == 0:
            self.config.set('height', BASE_HEIGHT)

        ui_scale.apply(self.config.get('ui_scale'))

        self.init_pages()

    def init_pages(self):
        self.connect_page = ConnectPage()
        self.ui.connectPageLayout.addWidget(self.connect_page)

        self.controls_page = ControlsPage()
        self.ui.controlsPageLayout.addWidget(self.controls_page)

        self.options_page = OptionsPage()
        self.ui.optionsPageLayout.addWidget(self.options_page)

        self.tune_page = TunePage()
        self.ui.axisTunePageLayout.addWidget(self.tune_page)

        self.ui.tabWidget.currentChanged.connect(self.on_tab_changed)

        self._pages = [
            self.connect_page,
            self.controls_page,
            self.options_page,
            self.tune_page,
        ]

    def init_joystick(self):
        try:
            self.axis = AxisPos(0, 0, AXIS_MIN, 0, 0, 0, fov(self.flightdata.get('camera_fov')))
            self.joystick = get_joystick_device(self.device, self.device_id)
            registry.singleton('joystick', self.joystick)
        except RuntimeError as e:
            logger.error(str(e))
            self.message_box.error(i18n.t('Error'), i18n.t('DeviceNotFoundMessage'))

    def init_extensions(self):
        registry.singleton('main_window', self)
        registry.singleton('axis', self.axis)
        registry.singleton('input', self.input)
        registry.singleton('display', self.display)
        registry.singleton('message_box', self.message_box)
        registry.singleton('config', self.config)
        registry.singleton('flightdata', self.flightdata)

        extension_loader.load(EXTENSIONS_PATH)
        extension_loader.start_all()

    def create_menu(self):
        self.general_menu = self.menuBar().addMenu('')
        self.language_menu = self.menuBar().addMenu('')

        self.import_action = QtWidgets.QAction('', self)
        self.general_menu.addAction(self.import_action)

        self.extension_action = QtWidgets.QAction('', self)
        self.extension_action.triggered.connect(self.open_extension_window)
        self.general_menu.addAction(self.extension_action)

        self.language_group = QtWidgets.QActionGroup(self)
        self.language_group.setExclusive(True)
        self.language_actions = {}
        for lang in LANGUAGE_CONFIG:
            action = QtWidgets.QAction(lang['display_name'], self)
            action.setCheckable(True)
            action.triggered.connect(lambda *_, code=lang['code']: self.change_language(code))
            self.language_group.addAction(action)
            self.language_menu.addAction(action)
            action.setChecked(self.config.get('language') == lang['code'])
            self.language_actions[lang['code']] = action

    def change_language(self, language_code):
        self.config.set('language', language_code)
        i18n.set('locale', language_code)
        self.retranslate_ui()

    def open_extension_window(self):
        self.extension_window = ExtensionWindow(self)
        self.extension_window.show()

    def retranslate_ui(self):
        self.setWindowTitle(i18n.t('Title', version=f'{APP_VERSION}'))
        self.general_menu.setTitle(i18n.t('General'))
        self.import_action.setText(i18n.t('ImportPreset'))
        self.extension_action.setText(i18n.t('Extensions'))
        self.language_menu.setTitle(i18n.t('Language'))

        self.connect_page.retranslate_ui()
        self.controls_page.retranslate_ui()
        self.options_page.retranslate_ui()
        self.tune_page.retranslate_ui()

        self.ui.startButton.setText(i18n.t('Start') if not self.running else i18n.t('Stop'))
        self.ui.tabWidget.setTabText(0, i18n.t('ConnectPage'))
        self.ui.tabWidget.setTabText(1, i18n.t('ControlsPage'))
        self.ui.tabWidget.setTabText(2, i18n.t('OptionsPage'))
        self.ui.tabWidget.setTabText(3, i18n.t('TunePage'))
        self.ui.statusLabel.setText(i18n.t('StatusStopped') if not self.state.enabled else i18n.t('StatusWorking'))

    @Slot()
    def on_startButton_clicked(self):
        if not self.running:
            self.running = True
            self.start_main_thread()
        else:
            self.running = False
            self.toggle_enabled(False)
            self.stop_main_thread()

        self.update_ui()

    def on_tab_changed(self, index):
        if 0 <= index < len(self._pages):
            self._pages[index].update_ui()

    def on_model_changed(self, model):
        connector = self.connector
        if connector:
            if self.config.get('auto_connect') and not self.running:
                disabled = not model or model == 'Spectator'
                self.ui.startButton.setDisabled(disabled)
            else:
                self.ui.startButton.setDisabled(False)

        modules = registry.get('modules')
        extension_loader.on_model_changed(model, modules)

    def update_ui(self):
        self.ui.startButton.setText(i18n.t('Start') if not self.running else i18n.t('Stop'))
        self.ui.statusLabel.setText(i18n.t('StatusWorking') if self.running else i18n.t('StatusStopped'))

    def start_main_thread(self):
        self.state.stop_thread = False
        self.state.enabled = False

        if self.main_thread and self.main_thread.is_alive():
            return

        if self.config.get('show_indicator'):
            self.display.show_overlay(True)

        self.main_thread = threading.Thread(target=run_control_loop, args=(self, self.state), daemon=True)
        self.main_thread.start()

    def stop_main_thread(self):
        self.state.stop_thread = True
        self.state.enabled = False

        if self.main_thread and self.main_thread.is_alive():
            self.main_thread.join()

        self.display.show_overlay(False)

        self.main_thread = None
        self.showCursor.emit(False)

    def closeEvent(self, event):
        self.state.stop_thread = True

        if self.main_thread:
            self.main_thread.join()

        if self.input:
            self.input.stop_wheel_listener()

        extension_loader.stop_all()

        size = self.size()
        self.config.set('width', round(size.width() / ui_scale.factor))
        self.config.set('height', round(size.height() / ui_scale.factor))
        save_all_data((self.config, self.flightdata))
        event.accept()

    def toggle_enabled(self, flag):
        if not self.running:
            return

        self.state.enabled = flag

        if flag:
            set_mouse_speed(self.config.get('mouse_speed'))
            if self.config.get('show_cursor'):
                self.showCursor.emit(True)
            if self.config.get('show_hint'):
                self.showMessage.emit(i18n.t('Controlled'), 'green', 1000)
        else:
            set_mouse_speed(self.original_mouse_speed)
            self.showCursor.emit(False)
            if self.config.get('show_hint'):
                self.showMessage.emit(i18n.t('NoControl'), 'red', 1000)

    def update_display(self, x, y, throttle, rudder):
        self.display.set_xy_values(x, y)
        self.display.set_throttle_value(throttle)
        self.display.set_rudder_value(rudder)

    def show_message(self, logger):
        logger.opt(colors=True).info(
            f'<green>{i18n.t("ScreenInfo")}: </green> {self.screen_width}x{self.screen_height} | DPI: {self.scale}'
        )
        if self.debug:
            logger.info('')
            logger.opt(colors=True).info(f'<yellow>{i18n.t("DebugEnabled")}</yellow>')


if __name__ == '__main__':
    try:
        init_logger()

        QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
        QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)

        app = App(sys.argv)

        try:
            app.setWindowIcon(QIcon('assets/icon.ico'))
            logger.info('Window icon set successfully')
        except Exception as e:
            logger.warning(f'Error setting window icon: {e}')

        if not os.path.exists('i18n'):
            error_msg = QtWidgets.QMessageBox()
            error_msg.setIcon(QtWidgets.QMessageBox.Critical)
            error_msg.setText('Missing translation files')
            error_msg.setInformativeText(
                "Cannot find 'i18n' directory. Please verify the program's files are installed correctly."
            )
            error_msg.setWindowTitle('PATH NOT FOUND')
            error_msg.exec_()
            sys.exit(1)

        i18n.load_path.append('i18n')
        i18n.set('available_locales', [lang['code'] for lang in LANGUAGE_CONFIG])
        i18n.set('skip_locale_root_data', True)
        i18n.set('filename_format', '{locale}.{format}')
        i18n.set('locale', 'en_US')
        i18n.set('fallback', 'en_US')
        logger.info('i18n initialized successfully')

        logger.info('Creating MainWindow...')
        window = MainWindow()
        logger.info('Window created successfully')

        logger.info('Starting application event loop...')
        sys.exit(app.exec_())
    except Exception as e:
        logger.critical(f'Critical error during startup: {e}')

        import traceback

        traceback.print_exc()

        error_msg = QtWidgets.QMessageBox()
        error_msg.setIcon(QtWidgets.QMessageBox.Critical)
        error_msg.setText('Critical Error')
        error_msg.setInformativeText(f'An error occurred during startup: {e}')
        error_msg.setWindowTitle('ERROR')
        error_msg.exec_()

        sys.exit(1)
