"""Reusable image widgets for the Connect page."""

from PySide2.QtCore import QSize, Qt, QTimer, Signal
from PySide2.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide2.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ui.style import apply_qss


class ImagePixmap(QLabel):
    def __init__(self, parent=None, radius=4, opacity=1, gradient=0):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self._pixmap = QPixmap()
        self._radius = radius
        self._opacity = opacity
        self._alpha = gradient

    def setPixmap(self, pixmap):
        self._pixmap = pixmap
        self.update()

    def setGradientAlpha(self, alpha):
        self._alpha = alpha
        self.update()

    def paintEvent(self, event):
        if self._pixmap.isNull():
            super().paintEvent(event)
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = self.contentsRect()

        scaled_pixmap = self._pixmap.scaled(rect.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)

        x = (rect.width() - scaled_pixmap.width()) // 2
        y = (rect.height() - scaled_pixmap.height()) // 2

        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)
        painter.setClipPath(path)

        painter.drawPixmap(x, y, scaled_pixmap)

        # Background overlay
        overlay_path = QPainterPath()
        overlay_path.addRoundedRect(rect, self._radius, self._radius)
        painter.fillPath(overlay_path, QColor(0, 0, 0, 255 * (1 - self._opacity)))

        # Background gradient
        gradient = QLinearGradient(0, 0, 0, rect.height())
        gradient.setColorAt(0, QColor(0, 0, 0, 0))
        gradient.setColorAt(1, QColor(0, 0, 0, self._alpha))
        painter.fillPath(overlay_path, gradient)


class ImageCard(QFrame):
    clicked = Signal(str)

    def __init__(self, id, text, parent=None):
        super().__init__(parent)
        self.id = id
        self.text = text

        apply_qss(
            self,
            """
            ImageCard {
                background-color: #f8f9fa;
                min-height: 130px;
            }
            ImageCard:hover {
                background-color: #eef2f7;
            }
            #imageContainer {
                min-height: 130px;
            }
            #bgImageLabel {
                min-height: 130px;
            }
            """,
        )

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.image_container = QWidget(self)
        self.image_container.setObjectName('imageContainer')
        self.image_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        container_layout = QVBoxLayout(self.image_container)
        container_layout.setContentsMargins(0, 0, 0, 0)

        self.bg_image_label = ImagePixmap(self.image_container, radius=8, opacity=1, gradient=100)
        self.bg_image_label.setObjectName('bgImageLabel')
        container_layout.addWidget(self.bg_image_label)

        self.name_label = QLabel(text, self.image_container)
        self.name_label.setObjectName('nameLabel')
        self.name_label.setAlignment(Qt.AlignLeft | Qt.AlignBottom)

        layout.addWidget(self.image_container)

        self.setCursor(Qt.PointingHandCursor)

        self._has_image = False
        self._current_alpha = 100
        self._target_alpha = 150
        self._transition_timer = QTimer(self)
        self._transition_timer.setInterval(16)
        self._transition_timer.timeout.connect(self._on_transition_tick)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = self.image_container.width()
        h = self.name_label.sizeHint().height()
        container_h = self.image_container.height()
        self.name_label.setGeometry(0, container_h - h, w, h)

    def _start_transition(self, target_alpha):
        self._target_alpha = target_alpha
        if not self._transition_timer.isActive():
            self._transition_timer.start()

    def _on_transition_tick(self):
        step = 8
        if self._current_alpha < self._target_alpha:
            self._current_alpha = min(self._current_alpha + step, self._target_alpha)
        elif self._current_alpha > self._target_alpha:
            self._current_alpha = max(self._current_alpha - step, self._target_alpha)
        self.bg_image_label.setGradientAlpha(self._current_alpha)
        if self._current_alpha == self._target_alpha:
            self._transition_timer.stop()

    def enterEvent(self, event):
        if self._has_image:
            self._start_transition(150)
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._has_image:
            self._start_transition(100)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.id)
        super().mousePressEvent(event)

    def set_background_image(self, image_path):
        pixmap = QPixmap(image_path)
        if not pixmap.isNull():
            scaled_pixmap = pixmap.scaled(QSize(200, 260), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            self.bg_image_label.setPixmap(scaled_pixmap)

            self._has_image = True
        else:
            self._has_image = False
            apply_qss(
                self.bg_image_label,
                """
                ImageCard #bgImageLabel {
                    background-color: #121212;
                    border-radius: 8px;
                }
                """,
            )

        apply_qss(
            self.name_label,
            """
            ImageCard #nameLabel {
                font-size: 10pt;
                font-weight: 500;
                color: #d0d0d0;
                background-color: transparent;
                padding: 18px 8px 6px 8px;
            }
            """,
        )
