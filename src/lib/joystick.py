from abc import ABC, abstractmethod
from collections import defaultdict
from typing import Any, DefaultDict, Dict, Literal

from loguru import logger

from common.axis import (
    AXIS_CENTER,
    AXIS_MAX,
    AXIS_MIN,
    AXIS_RX,
    AXIS_RY,
    AXIS_RZ,
    AXIS_SL,
    AXIS_SL2,
    AXIS_X,
    AXIS_Y,
    AXIS_Z,
    CONTROL_AXES,
    ControlAxis,
)
from type.filter import Filters

DeviceType = Literal['vjoy', 'xbox']
DEFAULT_SMOOTH_SPEED = int(AXIS_MAX * 0.01)


def get_joystick_device(device: DeviceType, device_id: int = 1):
    if device == 'vjoy':
        return VJoyDevice(device_id)
    elif device == 'xbox':
        return XboxDevice()


class JoystickDevice(ABC):
    def __init__(self):
        self.device: Any = None
        self.init_device()
        self.filters: Filters = {}
        self._curves: DefaultDict[int, int] = defaultdict(lambda: AXIS_CENTER)

        self.axis_mapping = self.get_axis_mapping()
        self.button_mapping = self.get_button_mapping()

    def set_all(self, axis_pos) -> None:
        for control_axis in CONTROL_AXES:
            value = getattr(axis_pos, control_axis, None)
            if value is None:
                continue
            self.set_axis(control_axis, int(value))

    @abstractmethod
    def get_axis_mapping(self) -> Dict[int, Any]:
        pass

    @abstractmethod
    def get_button_mapping(self) -> Dict[int, Any]:
        pass

    @abstractmethod
    def init_device(self) -> None:
        pass

    @abstractmethod
    def convert(self, axis_id: int, value: int) -> Any:
        pass

    @abstractmethod
    def _set_axis(self, axis: Any, value: Any) -> None:
        pass

    @abstractmethod
    def _set_button(self, button: Any, pressed: bool) -> None:
        pass

    @abstractmethod
    def reset(self) -> None:
        pass

    def update_filters(self, filters: Filters) -> None:
        self.filters = filters

    def set_axis(self, control_axis: ControlAxis, raw_value: int) -> bool:
        filter = self.filters.get(control_axis)
        mapped_key = None
        if filter and filter.axis:
            target = filter.axis.lower()
            for key in self.axis_mapping:
                if key.lower() == target:
                    mapped_key = key
                    break

        if mapped_key is None:
            return False

        value = raw_value

        if not filter or (not filter.invert and not filter.curvature):
            value = max(AXIS_MIN, min(AXIS_MAX, value))
            self._apply_axis(mapped_key, value)
            return True

        self._apply_filter(mapped_key, value, filter)
        return True

    def _apply_filter(self, axis_id, value, filter) -> bool:
        if filter.invert:
            value = -value

        if filter.curvature and filter.curvature != 0:
            if value == AXIS_MIN:
                normalized = -1.0
            else:
                normalized = value / AXIS_MAX

            c = filter.curvature
            c_abs = abs(c)
            n = 3
            x = normalized

            if c >= 0:
                cubic = x * (1 - c_abs) + (x**n) * c_abs
                y = cubic * (1 - c_abs) + (cubic**n) * c_abs
            else:
                sign = 1 if x >= 0 else -1
                x_abs = abs(x)
                comp1 = x * (1 - c_abs) + sign * (1 - (1 - x_abs) ** n) * c_abs
                comp1_abs = abs(comp1)
                sign2 = 1 if comp1 >= 0 else -1
                comp2 = sign2 * (1 - (1 - comp1_abs) ** n)
                y = comp1 * (1 - c_abs) + comp2 * c_abs

            normalized = y

            if normalized == -1.0:
                value = AXIS_MIN
            else:
                value = int(normalized * AXIS_MAX)

        self._apply_axis(axis_id, value)

    def _apply_axis(self, axis: int, value: int) -> None:
        try:
            converted_val = self.convert(axis, value)
            mapped_axis = self.axis_mapping[axis]
            self._set_axis(mapped_axis, converted_val)
        except Exception as e:
            logger.error(f'Failed to apply axis {axis} value {value}: {str(e)}')

    def set_button(self, button_id: int, pressed: bool) -> bool:
        if button_id not in self.button_mapping:
            logger.warning(f'Unsupported button ID {button_id} (device type: {self.__class__.__name__})')
            return False

        try:
            target_btn = self.button_mapping[button_id]
            self._set_button(target_btn, pressed)
            return True
        except Exception as e:
            logger.error(f'Failed to set button {button_id}: {str(e)}')
            return False


class VJoyDevice(JoystickDevice):
    def __init__(self, device_id: int):
        self.device_id = device_id
        try:
            import pyvjoy
            from pyvjoy import vJoyException

            self._pyvjoy = pyvjoy
            self._exception = vJoyException
        except ImportError as e:
            raise RuntimeError(f'Failed to import pyvjoy module: {e}') from e
        super().__init__()

    def get_axis_mapping(self) -> Dict[int, Any]:
        return {
            AXIS_X: self._pyvjoy.HID_USAGE_X,
            AXIS_Y: self._pyvjoy.HID_USAGE_Y,
            AXIS_Z: self._pyvjoy.HID_USAGE_Z,
            AXIS_RX: self._pyvjoy.HID_USAGE_RX,
            AXIS_RY: self._pyvjoy.HID_USAGE_RY,
            AXIS_RZ: self._pyvjoy.HID_USAGE_RZ,
            AXIS_SL: self._pyvjoy.HID_USAGE_SL0,
            AXIS_SL2: self._pyvjoy.HID_USAGE_WHL,
        }

    def get_button_mapping(self) -> Dict[int, int]:
        return {i: i for i in range(1, 129)}

    def init_device(self) -> None:
        if self.device is not None:
            return
        try:
            self.device = self._pyvjoy.VJoyDevice(self.device_id)
        except self._exception as e:
            name = type(e).__name__
            if name == 'vJoyNotEnabledException':
                raise RuntimeError(
                    f'vjoy device initialization failed (ID: {self.device_id}): vJoy device is not enabled'
                ) from e
            elif name == 'vJoyFailedToAcquireException':
                raise RuntimeError(
                    f'vjoy device initialization failed (ID: {self.device_id}): Failed to acquire vJoy device'
                ) from e
        except Exception as e:
            raise RuntimeError(
                f'vjoy device initialization failed (ID: {self.device_id}): {str(e) or type(e).__name__}'
            ) from e

    def convert(self, axis_id: int, value: int) -> int:
        val_clamped = max(AXIS_MIN, min(AXIS_MAX, value))
        if AXIS_MAX == AXIS_MIN:
            return 1
        ratio = (val_clamped - AXIS_MIN) / (AXIS_MAX - AXIS_MIN)
        return int(ratio * AXIS_MAX) + 1

    def _set_axis(self, axis: Any, value: int) -> None:
        self.device.set_axis(axis, value)

    def _set_button(self, target_btn: int, pressed: bool) -> None:
        self.device.set_button(target_btn, pressed)

    def reset(self) -> None:
        try:
            self.init_device()
            self.device.reset()
            self.device.reset_buttons()
            self._curves.clear()
        except Exception as e:
            logger.error(f'Failed to reset device: {str(e)}')


class XboxDevice(JoystickDevice):
    def __init__(self):
        try:
            from vgamepad import XUSB_BUTTON, VX360Gamepad

            self._vgamepad_cls = VX360Gamepad
            self._xusb_button = XUSB_BUTTON
        except ImportError as e:
            raise RuntimeError(f'Failed to import vgamepad module: {e}') from e
        super().__init__()
        self.left_joystick = [AXIS_CENTER, AXIS_CENTER]
        self.right_joystick = [AXIS_CENTER, AXIS_CENTER]

    def get_axis_mapping(self) -> Dict[int, str]:
        return {
            AXIS_X: ('left_joystick', 'x'),
            AXIS_Y: ('left_joystick', 'y'),
            AXIS_Z: ('right_joystick', 'y'),
            AXIS_RZ: ('right_joystick', 'x'),
        }

    def get_button_mapping(self) -> Dict[int, Any]:
        return {
            1: self._xusb_button.XUSB_GAMEPAD_A,
            2: self._xusb_button.XUSB_GAMEPAD_B,
            3: self._xusb_button.XUSB_GAMEPAD_X,
            4: self._xusb_button.XUSB_GAMEPAD_Y,
            5: self._xusb_button.XUSB_GAMEPAD_LEFT_SHOULDER,
            6: self._xusb_button.XUSB_GAMEPAD_RIGHT_SHOULDER,
            7: self._xusb_button.XUSB_GAMEPAD_BACK,
            8: self._xusb_button.XUSB_GAMEPAD_START,
            9: self._xusb_button.XUSB_GAMEPAD_LEFT_THUMB,
            10: self._xusb_button.XUSB_GAMEPAD_RIGHT_THUMB,
        }

    def init_device(self) -> None:
        if self.device is not None:
            return
        try:
            self.device = self._vgamepad_cls()
        except Exception as e:
            raise RuntimeError(
                f'Xbox controller initialization failed (ViGEmBus driver not installed): {str(e)}\n'
                'Solution: Install ViGEmBus driver (https://github.com/ViGEm/ViGEmBus/releases) and restart'
            ) from e

    def convert(self, _: int, value: int) -> float:
        clamped = max(AXIS_MIN, min(AXIS_MAX, value))
        return clamped

    def _set_axis(self, axis: str, value: float) -> None:
        axis_type, dir = axis
        if axis_type == 'left_joystick':
            self.left_joystick[0 if dir == 'x' else 1] = value if dir == 'x' else -value
            self.device.left_joystick(self.left_joystick[0], self.left_joystick[1])
        elif axis_type == 'right_joystick':
            self.right_joystick[0 if dir == 'x' else 1] = value if dir == 'x' else -value
            self.device.right_joystick(self.right_joystick[0], self.right_joystick[1])

        self.device.update()

    def _set_button(self, target_btn: Any, pressed: bool) -> None:
        if pressed:
            self.device.press_button(target_btn)
        else:
            self.device.release_button(target_btn)
        self.device.update()

    def reset(self) -> None:
        try:
            self.init_device()
            self.device.reset()
            self.device.update()
            self._curves.clear()
            self.left_joystick = [AXIS_CENTER, AXIS_CENTER]
            self.right_joystick = [AXIS_CENTER, AXIS_CENTER]
        except Exception as e:
            logger.error(f'Failed to reset device: {str(e)}')
