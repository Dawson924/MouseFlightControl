import os
import shutil
from abc import ABC, abstractmethod
from typing import List, Optional

from loguru import logger

from connect.platform import Simulator

try:
    import ctypes
    from ctypes import wintypes

    _has_ctypes = True

    class GUID(ctypes.Structure):
        _fields_ = [
            ('Data1', wintypes.DWORD),
            ('Data2', wintypes.WORD),
            ('Data3', wintypes.WORD),
            ('Data4', wintypes.BYTE * 8),
        ]

    HRESULT = ctypes.c_long
except ImportError:
    _has_ctypes = False
    GUID = None


class AbstractInstaller(ABC):
    def __init__(self, platform: Simulator):
        self.platform = platform

    @abstractmethod
    def get_paths(self) -> List[str]:
        pass

    @abstractmethod
    def is_installed(self, install_path: str) -> bool:
        pass

    @abstractmethod
    def install(self, install_path: str) -> bool:
        pass


class DCSInstaller(AbstractInstaller):
    DCS_FOLDERS = ['DCS', 'DCS.openbeta']
    EXPORT_DIRECTORY = 'FlightConnect'
    LIB_ENTRY_LUA = 'connect.lua'
    EXPORT_FILE = 'Export.lua'
    TEMPLATE_DIRECTORY = 'DCS'
    SCRIPTS_DIRECTORY = 'Scripts'

    SAVED_GAMES_FOLDER_ID = '{4C5C32FF-BB9D-43B0-B5B4-2D72E54EAAA4}'
    SHELL_FOLDERS_KEYS = [
        r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders',
        r'Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders',
    ]
    FOLDERID_SavedGames = (
        GUID(0x4C5C32FF, 0xBB9D, 0x43B0, (0xB5, 0xB4, 0x2D, 0x72, 0xE5, 0x4E, 0xAA, 0xA4)) if _has_ctypes else None
    )

    def __init__(self):
        super().__init__(Simulator.DCS)

    @staticmethod
    def _known_folder_api(guid) -> Optional[str]:
        if not _has_ctypes or guid is None:
            return None
        try:
            shell32 = ctypes.WinDLL('shell32.dll')
            ole32 = ctypes.WinDLL('ole32.dll')

            SHGetKnownFolderPath = shell32.SHGetKnownFolderPath
            SHGetKnownFolderPath.argtypes = [
                ctypes.POINTER(GUID),
                wintypes.DWORD,
                wintypes.HANDLE,
                ctypes.POINTER(ctypes.c_void_p),
            ]
            SHGetKnownFolderPath.restype = HRESULT

            CoTaskMemFree = ole32.CoTaskMemFree
            CoTaskMemFree.argtypes = [ctypes.c_void_p]
            CoTaskMemFree.restype = None

            path_ptr = ctypes.c_void_p()
            hr = SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(path_ptr))
            if hr != 0:
                logger.warning(f'SHGetKnownFolderPath failed with HRESULT 0x{hr & 0xFFFFFFFF:08X}')
                return None

            if not path_ptr.value:
                return None

            try:
                return ctypes.wstring_at(path_ptr.value) or None
            finally:
                CoTaskMemFree(path_ptr)
        except Exception as e:
            logger.error(f'Failed to resolve known folder via Windows API: {e}')
        return None

    @staticmethod
    def _known_folder_registry(folder_id: str) -> Optional[str]:
        try:
            import winreg
        except ImportError:
            return None

        for key_path in DCSInstaller.SHELL_FOLDERS_KEYS:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                    value, _ = winreg.QueryValueEx(key, folder_id)
            except OSError:
                continue

            if not isinstance(value, str) or not value:
                continue

            path = os.path.expandvars(value)
            if path:
                return path

        return None

    @classmethod
    def get_known_folder_path(cls, folder_id: str, guid=None) -> Optional[str]:
        path = cls._known_folder_api(guid)
        if path:
            return path

        return cls._known_folder_registry(folder_id)

    @classmethod
    def get_saved_games_path(cls) -> Optional[str]:
        path = cls.get_known_folder_path(cls.SAVED_GAMES_FOLDER_ID, cls.FOLDERID_SavedGames)
        if not path:
            logger.warning('Saved Games folder could not be resolved')

        return path

    def get_paths(self) -> List[str]:
        paths = self._find_dcs_folders()
        if not paths:
            logger.warning('Saved Games folder not found')
        return paths

    def _find_dcs_folders(self) -> List[str]:
        paths = []

        saved_games = self.get_saved_games_path()
        if saved_games:
            for folder in self.DCS_FOLDERS:
                candidate = os.path.join(saved_games, folder)
                if os.path.isdir(candidate) and candidate not in paths:
                    paths.append(candidate)

        if paths:
            return paths

        for candidate in self._scan_profile_for_dcs():
            if candidate not in paths:
                paths.append(candidate)

        return paths

    def _scan_profile_for_dcs(self) -> List[str]:
        user_dir = os.path.expanduser('~')
        if not user_dir or not os.path.isdir(user_dir):
            return []

        found = []

        try:
            for root, dirs, _ in os.walk(user_dir):
                relative = os.path.relpath(root, user_dir)
                depth = 0 if relative == os.curdir else len(relative.split(os.sep))

                if depth >= 1:
                    dirs[:] = []

                for folder in self.DCS_FOLDERS:
                    candidate = os.path.join(root, folder)
                    if os.path.isdir(candidate) and candidate not in found:
                        found.append(candidate)
        except OSError as e:
            logger.error(f'Failed to scan user profile directory: {e}')

        return found

    def _get_connect_lua_template(self) -> str:
        return os.path.join(os.path.dirname(__file__), 'DCS', self.LIB_ENTRY_LUA)

    def _get_export_lua_template(self) -> str:
        return os.path.join(os.path.dirname(__file__), 'DCS', self.EXPORT_FILE)

    def _install_connect_lua(self, install_path: str) -> bool:
        try:
            scripts_dir = os.path.join(install_path, self.SCRIPTS_DIRECTORY)
            flight_connect_dir = os.path.join(scripts_dir, self.EXPORT_DIRECTORY)

            os.makedirs(flight_connect_dir, exist_ok=True)

            source_path = self._get_connect_lua_template()
            target_path = os.path.join(flight_connect_dir, self.LIB_ENTRY_LUA)

            shutil.copy2(source_path, target_path)
            logger.info(f'FLIGHTCONNECT: {self.LIB_ENTRY_LUA} added to {target_path}')
            return True
        except Exception as e:
            logger.error(f'FLIGHTCONNECT: Failed to install {self.LIB_ENTRY_LUA}: {e}')
            return False

    def _has_entry(self, export_lua_path: str) -> bool:
        try:
            if not os.path.exists(export_lua_path):
                return False

            with open(export_lua_path, 'r', encoding='utf-8') as f:
                content = f.read()
                return self.EXPORT_DIRECTORY in content or self.LIB_ENTRY_LUA in content
        except Exception as e:
            logger.error(f'Failed to check {self.EXPORT_FILE}: {e}')
            return False

    def _install_export_entry(self, install_path: str) -> bool:
        try:
            export_lua_path = os.path.join(install_path, self.SCRIPTS_DIRECTORY, self.EXPORT_FILE)
            template_path = self._get_export_lua_template()

            if self._has_entry(export_lua_path):
                logger.info(f'FLIGHTCONNECT: entry already exists in {self.EXPORT_FILE}')
                return True

            with open(template_path, 'r', encoding='utf-8') as f:
                export_entry = f.read().strip()

            if os.path.exists(export_lua_path):
                with open(export_lua_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                if content and not content.endswith('\n'):
                    content += '\n'

                content += export_entry + '\n'

                with open(export_lua_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                logger.info(f'FLIGHTCONNECT: entry added to existing {self.EXPORT_FILE}')
            else:
                shutil.copy2(template_path, export_lua_path)
                logger.info(f'FLIGHTCONNECT: {self.EXPORT_FILE} added to {export_lua_path}')

            return True

        except Exception as e:
            logger.error(f'Failed to update {self.EXPORT_FILE}: {e}')
            return False

    def is_installed(self, install_path: str) -> bool:
        connect_path = os.path.join(install_path, self.SCRIPTS_DIRECTORY, self.EXPORT_DIRECTORY, self.LIB_ENTRY_LUA)
        export_path = os.path.join(install_path, self.SCRIPTS_DIRECTORY, self.EXPORT_FILE)

        if not os.path.exists(connect_path):
            return False

        if not self._has_entry(export_path):
            return False

        return True

    def install(self, install_path: str) -> bool:
        if not self._install_connect_lua(install_path):
            return False

        if not self._install_export_entry(install_path):
            return False

        logger.info('FLIGHTCONNECT: Installation completed successfully')
        return True


class MSFSInstaller(AbstractInstaller):
    MSFS_PATHS = [
        r'C:\Program Files\WindowsApps\Microsoft.FlightSimulator_1*',
        r'C:\Program Files (x86)\Steam\steamapps\common\Microsoft Flight Simulator',
    ]

    def __init__(self):
        super().__init__(Simulator.FS2020)

    def get_paths(self) -> List[str]:
        paths = []
        for pattern in self.MSFS_PATHS:
            if '*' in pattern:
                parent = os.path.dirname(pattern)
                prefix = os.path.basename(pattern).rstrip('*')
                if os.path.isdir(parent):
                    for folder in os.listdir(parent):
                        if folder.startswith(prefix):
                            paths.append(os.path.join(parent, folder))
            else:
                if os.path.isdir(pattern):
                    paths.append(pattern)
        return paths

    def is_installed(self, install_path: str) -> bool:
        if not install_path or not os.path.isdir(install_path):
            return False

        exe_path = os.path.join(install_path, 'FlightSimulator.exe')
        return os.path.isfile(exe_path)

    def install(self, install_path: str) -> bool:
        return True


def get_installer(platform: Simulator) -> AbstractInstaller:
    installers = {
        Simulator.DCS: DCSInstaller,
        Simulator.FS2020: MSFSInstaller,
    }

    installer_class = installers.get(platform)
    if not installer_class:
        raise ValueError(f'Unsupported platform: {platform}')

    return installer_class()


def is_installed(platform: Simulator) -> bool:
    installer = get_installer(platform)
    paths = installer.get_paths()

    for path in paths:
        if installer.is_installed(path):
            return True

    return False


def install(platform: Simulator) -> Optional[str]:
    installer = get_installer(platform)
    paths = installer.get_paths()

    if not paths:
        logger.warning(f'No {platform.full_name} UserData path found')
        return None

    for path in paths:
        if installer.install(path):
            return path

    return None


def get_install_paths(platform: Simulator) -> List[str]:
    installer = get_installer(platform)
    return installer.get_paths()
