"""Centralized, zoom-aware stylesheet handling.

Every widget/window keeps its stylesheet as a plain QSS string written at 100%
zoom. Scaling of all ``px``/``pt`` dimensions happens in one place
(:func:`scale_qss`) and styles are re-applied automatically when the UI zoom
changes, so no component needs to sprinkle ``ui_scale.px``/``ui_scale.pt``
calls through its own code.

:func:`apply_qss` binds a raw QSS to a widget. :class:`StyleSheet` is the base
class for grouping a page/window's QSS fragments (each as a plain attribute),
so each component declares a stylesheet "file" and applies it via
``style.apply(widget, 'fragment_name')``.
"""

import re

from PySide2.QtCore import QObject

from lib.uiscale import ui_scale

_DIM_RE = re.compile(r'(font-size\s*:\s*)?(-?\d+(?:\.\d+)?)(px|pt)')


def scale_qss(qss: str) -> str:
    """Return ``qss`` with every ``px``/``pt`` value scaled.

    ``font-size`` values are scaled with a gentler factor (see
    :attr:`UiScale.font_factor`) so text grows ~1–2px per 25% step instead of
    the full zoom, while widths, paddings and other dimensions use full zoom.
    """
    factor = ui_scale.factor
    if factor == 1.0 or not qss:
        return qss

    font_factor = ui_scale.font_factor

    def _scale(match):
        is_font = match.group(1) is not None
        value = float(match.group(2)) * (font_factor if is_font else factor)
        text = f'{value:.2f}'.rstrip('0').rstrip('.')
        return f'{match.group(1) or ""}{text}{match.group(3)}'

    return _DIM_RE.sub(_scale, qss)


class _StyleBinding(QObject):
    """Re-applies a widget's stylesheet on zoom change.

    Parented to the widget so it is destroyed — and its signal connection
    disconnected — together with the widget.
    """

    def __init__(self, widget, qss):
        super().__init__(widget)
        self._widget = widget
        self._qss = qss
        ui_scale.changed.connect(self._refresh)

    def _refresh(self, percent=None):
        self._widget.setStyleSheet(scale_qss(self._qss))


def apply_qss(widget, qss: str) -> None:
    """Apply a raw (100%) QSS to ``widget``, scaled and kept in sync with zoom."""
    widget.setStyleSheet(scale_qss(qss))
    _StyleBinding(widget, qss)


class _LayoutBinding(QObject):
    """Re-applies zoom-aware layout metrics (spacing/margins) on zoom change.

    QSS has no property for layout spacing or layout margins, so these are
    handled here. Parented to the layout so it is destroyed with it.
    """

    def __init__(self, layout, spacing=None, margins=None):
        super().__init__(layout)
        self._layout = layout
        self._spacing = spacing
        self._margins = margins
        self._refresh()
        ui_scale.changed.connect(self._refresh)

    def _refresh(self, percent=None):
        if self._spacing is not None:
            self._layout.setSpacing(ui_scale.px(self._spacing))
        if self._margins is not None:
            left, top, right, bottom = self._margins
            self._layout.setContentsMargins(
                ui_scale.px(left),
                ui_scale.px(top),
                ui_scale.px(right),
                ui_scale.px(bottom),
            )


def apply_layout(layout, spacing=None, margins=None) -> None:
    """Apply zoom-aware spacing/margins to ``layout`` (declared at 100%)."""
    _LayoutBinding(layout, spacing, margins)


class StyleSheet:
    """Base class for a page/window's QSS fragments.

    Subclasses declare plain (100%) QSS strings as class attributes, then apply
    them to widgets via :meth:`apply`.
    """

    def apply(self, widget, name: str) -> None:
        apply_qss(widget, getattr(self, name))
