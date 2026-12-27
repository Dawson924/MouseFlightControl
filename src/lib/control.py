"""The mouse -> joystick control loop, separated from the UI window.

This module owns the hot loop that reads mouse input and writes to the virtual
joystick. It runs on a background thread started by the main window and shares
mutable state (``enabled`` / ``stop_thread``) with the UI through a small
:class:`ControlState` object, avoiding module-level globals.
"""

import time
from types import SimpleNamespace

import i18n
from common.axis import AXIS_LENGTH, AXIS_MAX, AXIS_MIN
from connect.controller import controllers
from input import InputDevices
from lib.axis import axis2fov, fov
from lib.log import logger
from lib.num import check_overflow, wheel_step
from lib.win32 import set_mouse_speed
from plugin import extension_loader


class ControlState:
    """Shared mutable state between the UI thread and the control loop."""

    def __init__(self):
        self.enabled = False
        self.stop_thread = False


def run_control_loop(window, state: ControlState):
    """Run the control loop until ``state.stop_thread`` is set.

    ``window`` is the ``MainWindow`` instance that owns the input devices, the
    virtual joystick and the axis state; the loop reads/writes through it.
    """
    delta_x = 0
    delta_y = 0

    try:
        if not window.input:
            window.input = InputDevices()

        window.joystick.update_filters(window.flightdata.get_filters())
        controllers.refresh_fields()

        config = window.config
        flight = window.flightdata

        window.input.set_mouse_position(window.center_x, window.center_y)

        def map_to_percentage(value, reverse=False):
            clamped = max(AXIS_MIN, min(AXIS_MAX, value))
            return (clamped + AXIS_MAX) / AXIS_LENGTH if not reverse else 1 - (clamped + AXIS_MAX) / AXIS_LENGTH

        curr_x, curr_y = window.center_x, window.center_y
        prev_x, prev_y = window.center_x, window.center_y
        stick_pos = [window.center_x, window.center_y]
        cam_pos = [window.center_x, window.center_y]
        freecam_on = False
        ground_taxi = False
        jump = False

        if window.debug:
            _loop_count = 0
            _frame_count = 0
            fps = None
            debug_start_time = time.perf_counter()

        last_frame_time = time.perf_counter()

        while not state.stop_thread:
            current_frame_time = time.perf_counter()
            target_end_time = last_frame_time + window.frame_interval
            sleep_time = target_end_time - current_frame_time
            delta_time = window.frame_interval
            if sleep_time > 0:
                time.sleep(sleep_time)

            last_frame_time = target_end_time

            if window.debug:
                _frame_count += 1
                if current_frame_time - debug_start_time >= 1.0:
                    fps = _frame_count / (current_frame_time - debug_start_time)
                    _frame_count = 0
                    debug_start_time = current_frame_time

                _loop_count += 1
                if _loop_count % 500 == 0 and fps:
                    cpu_usage = window.process.cpu_percent()
                    memory_usage = window.process.memory_info().rss / 1024 / 1024
                    logger.debug(f'FPS: {fps:.1f} | CPU: {cpu_usage:.1f}% | Memory: {memory_usage:.2f}MB')

            window.input.update()

            if window.input.is_hotkey_pressed(config['key_toggle']):
                _flag = not state.enabled
                window.toggle_enabled(_flag)
                if config['memorize_axis_pos']:
                    if not _flag:
                        stick_pos[0], stick_pos[1] = prev_x, prev_y
                    elif stick_pos[0] is not None and stick_pos[1] is not None:
                        prev_x, prev_y = stick_pos[0], stick_pos[1]
                        jump = True

            if state.enabled and window.input.is_hotkey_pressed(config['key_taxi']):
                ground_taxi = not ground_taxi
                window.axis.Rudder = 0
                if ground_taxi:
                    if config['show_hint']:
                        window.showMessage.emit(i18n.t('TaxiModeOn'), 'green', 1000)
                else:
                    if config['show_hint']:
                        window.showMessage.emit(i18n.t('TaxiModeOff'), 'red', 1000)

            if state.enabled and window.input.is_hotkey_pressed(config['key_center']):
                prev_x, prev_y = window.center_x, window.center_y
                jump = True

            if state.enabled and window.input.is_hotkey_pressed(config['key_view_center']):
                window.axis.ZoomView = fov(flight['Input']['camera_fov'])
                if not freecam_on:
                    window.axis.CamX, window.axis.CamY = 0, 0
                    cam_pos[0], cam_pos[1] = window.center_x, window.center_y

            if state.enabled and config['button_mapping'] and not freecam_on:
                if window.input.is_pressing('LMB'):
                    window.joystick.set_button(1, True)
                else:
                    window.joystick.set_button(1, False)
                if window.input.is_pressing('RMB'):
                    window.joystick.set_button(2, True)
                else:
                    window.joystick.set_button(2, False)
                if window.input.is_pressing('MMB'):
                    window.joystick.set_button(3, True)
                else:
                    window.joystick.set_button(3, False)
                if window.input.is_pressing('XMB1'):
                    window.joystick.set_button(4, True)
                else:
                    window.joystick.set_button(4, False)
                if window.input.is_pressing('XMB2'):
                    window.joystick.set_button(5, True)
                else:
                    window.joystick.set_button(5, False)

            if state.enabled:
                if window.input.is_pressed(config['key_freecam']):
                    freecam_on = True
                    stick_pos[0], stick_pos[1] = prev_x, prev_y
                    if config['freecam_auto_center']:
                        window.axis.CamX, window.axis.CamY = 0, 0
                        prev_x, prev_y = window.center_x, window.center_y
                        jump = True
                    else:
                        prev_x, prev_y = cam_pos[0], cam_pos[1]
                        jump = True
                if window.input.is_released(config['key_freecam']):
                    freecam_on = False
                    cam_pos[0], cam_pos[1] = prev_x, prev_y
                    if config['freecam_auto_center']:
                        window.axis.CamX, window.axis.CamY = 0, 0
                    prev_x, prev_y = stick_pos[0], stick_pos[1]
                    jump = True

                if jump:
                    window.input.set_mouse_position(prev_x, prev_y)
                    jump = False

                curr_x, curr_y = window.input.get_mouse_position()
                delta_x = curr_x - prev_x
                delta_y = curr_y - prev_y

                if freecam_on:
                    window.axis.CamX += delta_x * window.axis_speed * window.damping_h
                    window.axis.CamY += delta_y * window.axis_speed * window.damping_v

                    x_percent = window.axis.CamX / AXIS_MAX
                    y_percent = window.axis.CamY / AXIS_MAX
                    screen_x = window.center_x + x_percent * (window.screen_width / 2)
                    screen_y = window.center_y + y_percent * (window.screen_height / 2)
                    prev_x, prev_y = screen_x, screen_y

                    window.axis.ZoomView += wheel_step(fov(10, abs=False), window.input.get_wheel_delta())
                else:
                    window.axis.Roll += delta_x * window.axis_speed * window.damping_h
                    window.axis.Pitch += delta_y * window.axis_speed * window.damping_v

                    x_percent = window.axis.Roll / AXIS_MAX
                    y_percent = window.axis.Pitch / AXIS_MAX
                    screen_x = window.center_x + x_percent * (window.screen_width / 2)
                    screen_y = window.center_y + y_percent * (window.screen_height / 2)
                    prev_x, prev_y = screen_x, screen_y

            controller = controllers.update(flight)
            if controller:
                controller.update(
                    window.axis,
                    window.input,
                    SimpleNamespace(enabled=state.enabled, dt=delta_time, taxiing=ground_taxi),
                )

            ctx = extension_loader.current_context
            if ctx:
                ctx.set('mouse_pos', (prev_x, prev_y))
                ctx.set('mouse_delta', (delta_x, delta_y))
                ctx.set('control_active', state.enabled and not freecam_on)
                ctx.set('control_steering', state.enabled and not freecam_on and ground_taxi)
                ctx.set('camera_active', state.enabled and freecam_on)
                ctx.set('camera_fov', axis2fov(window.axis.ZoomView))

            extension_loader.tick(delta_time)

            if state.enabled:
                window.axis.Roll = check_overflow(window.axis.Roll, AXIS_MIN, AXIS_MAX)
                window.axis.Pitch = check_overflow(window.axis.Pitch, AXIS_MIN, AXIS_MAX)
                window.axis.Throttle = check_overflow(window.axis.Throttle, AXIS_MIN, AXIS_MAX)
                window.axis.Rudder = check_overflow(window.axis.Rudder, AXIS_MIN, AXIS_MAX)
                window.axis.CamX = check_overflow(window.axis.CamX, AXIS_MIN, AXIS_MAX)
                window.axis.CamY = check_overflow(window.axis.CamY, AXIS_MIN, AXIS_MAX)
                window.axis.ZoomView = check_overflow(window.axis.ZoomView, AXIS_MIN, AXIS_MAX)
                window.joystick.set_all(window.axis)

            if config['show_indicator']:
                x_val = map_to_percentage(window.axis.Roll)
                y_val = map_to_percentage(window.axis.Pitch)
                throttle_val = map_to_percentage(window.axis.Throttle)
                rudder_val = map_to_percentage(window.axis.Rudder)
                window.update_display(x_val, y_val, throttle_val, rudder_val)

            window.input.reset_wheel_delta()

    except KeyboardInterrupt as e:
        logger.warning(f'Keyboard interrupt: {e}')
    except Exception as e:
        logger.error(f'Main thread exception: {e}')
        import traceback

        traceback.print_exc()
    finally:
        set_mouse_speed(window.original_mouse_speed)
        window.joystick.reset()
