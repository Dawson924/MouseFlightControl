# Changelog

### Fixed

- Fix frame drops in DCS/MSFS while the joystick overlay is visible: `JoyDisplay` is now sized to its square instead of the full screen and repaints at 60 Hz only on value change (was 250 Hz), avoiding fullscreen DWM composition. `1e5b89c`
- Fix connect page crash on language switch (`RuntimeError: Internal C++ object already deleted`) by clearing stale `{field}`/`{field}Label` attributes when option rows are re-rendered. `d583afd`
- Fix option rows shifting left when the scrollbar appears by always reserving scrollbar space and hiding the handle when not scrollable. `d583afd`
- Stop writing keybinds into module manifests: `MODULE_CONFIG_FIELDS` is now only `camera_fov`, `thrust_speed`, `rudder_speed`. `d583afd`

### Added

- Add user-selectable UI scale: `Options.ui_scale` (50–500, default 100, presets 75/100/125/150/175/200%), first-launch default from the system DPI, applied via `ui.style.scale_qss`/`apply_layout` and `ui.window_style.WindowStyle`. `d5c1af0`
- Split connect page options into per-module (`LocalSettings`) and global (`GlobalSettings`) pages, with prev/next arrows in the header and up to 5 rows per page in a scrollable area. `d583afd`
- Add a save button to the flight config panel, shown only when per-module fields differ from their baseline. `65e5af7`

### Changed

- Rename `IndicatorWindow` → `JoyDisplay` (registry key `indicator` → `display`) and remove `ScriptWindow`. `d5c1af0`
- Shorten Russian strings and English tab labels. `d583afd`
- Reduce default window height from 550 to 520. `d583afd`
- Consolidate numeric helpers into `lib.num`, remove `lib/script.py` and `utils.py`, add `clear-pycache.ps1`. `51c499d`
- Update OH-58D rudder speed. `418dc76`
