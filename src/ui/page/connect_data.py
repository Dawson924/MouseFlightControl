"""Static data and small pure helpers for the Connect page."""

from connect.platform import Simulator

SIM_APPS = {
    Simulator.DCS: {'name': Simulator.DCS.full_name, 'image_path': 'assets/Default.jpg'},
    Simulator.FS2020: {'name': Simulator.FS2020.full_name, 'image_path': 'assets/Default.jpg'},
}

JET_PLANE_INPUTS = ['camera_fov', 'thrust_speed', 'throttle_increase', 'throttle_decrease']

HELICOPTER_INPUTS = [
    'camera_fov',
    'thrust_speed',
    'rudder_speed',
    'collective_increase',
    'collective_decrease',
    'rudder_left',
    'rudder_right',
    'rudder_center',
    'collective_minimum',
    'collective_maximum',
]

PISTON_PLANE_INPUTS = [
    'camera_fov',
    'thrust_speed',
    'throttle_increase',
    'throttle_decrease',
    'rudder_left',
    'rudder_right',
]

# Per-module fields written back to a module's manifest. Only camera FOV and
# the numeric speed settings are stored per-module; the keybind fields
# (throttle_*, collective_*, rudder_*) are global and must NOT be written here.
MODULE_CONFIG_FIELDS = {'camera_fov', 'thrust_speed', 'rudder_speed'}


def group_modules(modules, simulator):
    """Group modules by ``(image_path, name)``, merging ids for the same card.

    Multiple module ids can share the same image/name; they are rendered as a
    single card listing every id.
    """
    grouped = {}
    for mod_id, module in modules.items():
        if module['platform'] != simulator:
            continue

        key = (module['image_path'], module['name'])
        if key not in grouped:
            grouped[key] = {'ids': [], 'module': module}
        grouped[key]['ids'].append(mod_id)

    return grouped
