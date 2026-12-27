"""Stylesheet fragments for the Connect page (written at 100% zoom).

Scaling is applied centrally by :class:`ui.style.StyleSheet`, so these strings
keep plain ``px``/``pt`` values.
"""

from ui.style import StyleSheet


class ConnectStyle(StyleSheet):
    simulator_label = """
        QLabel {
            font-size: 10pt;
            font-weight: 600;
        }
    """

    module_list = """
        QScrollArea {
            border: none;
            background-color: transparent;
        }
        QScrollBar:vertical {
            background-color: transparent;
            width: 6px;
            margin: 0px 0px 0px 0px;
        }
        QScrollBar::handle:vertical {
            background-color: #c0c4cc;
            border-radius: 3px;
            min-height: 20px;
        }
        QScrollBar::handle:vertical:hover {
            background-color: #909399;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px;
        }
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
            background-color: transparent;
        }
    """

    title_container = """
        #titleContainer {
            background-color: transparent;
            min-height: 50px;
            max-height: 50px;
        }
    """

    image_label = """
        QLabel {
            min-height: 80px;
            max-height: 120px;
        }
    """

    sim_label = """
        QLabel {
            font-size: 10pt;
            font-weight: 600;
            color: #ffffff;
            background: transparent;
        }
    """

    module_label = """
        QLabel {
            font-size: 8pt;
            font-weight: 500;
            color: #d4d4d4;
            background: transparent;
        }
    """

    flight_panel = """
        #flightPanel {
            border: 1px solid #e9ecef;
            border-radius: 8px;
        }
        QWidget {
            background-color: #f8f9fa;
        }
    """

    return_label = """
        #returnLabel {
            font-size: 8pt;
            font-weight: 400;
            color: dimgray;
            background-color: transparent;
            border-radius: 4px;
            padding: 6px 8px;
        }
        #returnLabel:hover {
            background-color: #e0e0e0;
        }
    """

    save_button = """
        #saveButton {
            font-size: 8pt;
            font-weight: 400;
            color: dimgray;
            background-color: transparent;
            border: none;
            padding: 4px 12px;
        }
        #saveButton:hover {
            color: #409EFF;
            background-color: #e0e0e0;
            border-radius: 4px;
        }
        #saveButton:pressed {
            color: #357abd;
        }
    """

    page_button = """
        QLabel {
            font-size: 10pt;
            font-weight: 600;
            color: #606266;
            min-width: 24px;
            padding: 4px 8px;
        }
        QLabel:hover {
            color: #409EFF;
        }
        QLabel:disabled {
            color: #c0c4cc;
        }
    """

    empty_options = """
        QLabel {
            font-size: 8pt;
            font-weight: 400;
            color: #888888;
        }
    """

    option_header = """
        QLabel {
            font-size: 9pt;
            font-weight: 600;
            color: #606266;
            margin-top: 10px;
            margin-bottom: 10px;
        }
    """

    options_scroll = """
        QScrollArea {
            border: none;
            background-color: transparent;
        }
        QScrollBar:vertical {
            background-color: transparent;
            width: 6px;
            margin: 0px 0px 0px 0px;
        }
        QScrollBar::handle:vertical {
            background-color: #c0c4cc;
            border-radius: 3px;
            min-height: 20px;
        }
        QScrollBar::handle:vertical:hover {
            background-color: #909399;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px;
        }
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
            background-color: transparent;
        }
    """

    options_container = """
        QWidget {
            background-color: transparent;
        }
    """

    # Layout metrics (100%): QSS has no property for layout spacing or layout
    # margins, so these are applied via ``ui.style.apply_layout`` and scaled on
    # zoom. Margins are (left, top, right, bottom).
    page_spacing = 10
    header_spacing = 8
    list_spacing = 8
    list_margins = (0, 0, 4, 0)
    panel_spacing = 8
    panel_margins = (0, 0, 4, 0)
    image_spacing = 0
    image_margins = (0, 0, 0, 0)
    title_spacing = 0
    title_margins = (8, 6, 6, 6)
    flight_margins = (10, 10, 10, 10)


connect_style = ConnectStyle()
