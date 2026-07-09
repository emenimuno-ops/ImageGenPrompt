"""Reusable widgets: drag-and-drop preview, thumbnail file list, collapsible panel."""

import os
from typing import List

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import (
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
    QToolButton,
    QFrame,
    QSizePolicy,
)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def is_image(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in IMAGE_EXTS


# ------------------------------------------------------------------ drop area
class DropArea(QLabel):
    """Image preview that also accepts drag & dropped image files/folders."""

    files_dropped = Signal(list)

    def __init__(self, prompt_text: str, parent=None):
        super().__init__(parent)
        self.setObjectName("DropArea")
        self.setAcceptDrops(True)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(300)
        self.setWordWrap(True)
        self._prompt = prompt_text
        self._pixmap = None
        self.setText(prompt_text)
        self.setProperty("dragActive", False)

    # ------- preview
    def show_prompt(self):
        self._pixmap = None
        self.setText(self._prompt)

    def set_prompt(self, text: str):
        """Update the placeholder text (used when the UI language changes)."""
        self._prompt = text
        if self._pixmap is None:
            self.setText(text)

    def show_image(self, path: str):
        pm = QPixmap(path)
        if pm.isNull():
            self.setText("Cannot preview this image.")
            self._pixmap = None
            return
        self._pixmap = pm
        self.setText("")
        self._rescale()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale()

    def _rescale(self):
        if self._pixmap is not None:
            scaled = self._pixmap.scaled(
                self.size() * 0.98,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
            self.setPixmap(scaled)

    # ------- drag & drop
    def _set_active(self, active: bool):
        self.setProperty("dragActive", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._set_active(True)

    def dragLeaveEvent(self, event):
        self._set_active(False)

    def dropEvent(self, event):
        self._set_active(False)
        paths: List[str] = []
        for url in event.mimeData().urls():
            local = url.toLocalFile()
            if not local:
                continue
            if os.path.isdir(local):
                for root, _dirs, files in os.walk(local):
                    for f in files:
                        if is_image(f):
                            paths.append(os.path.join(root, f))
            elif is_image(local):
                paths.append(local)
        if paths:
            self.files_dropped.emit(paths)


# --------------------------------------------------------------- thumbnail list
class ThumbnailList(QListWidget):
    """File list with thumbnails and a per-item batch status marker."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setIconSize(QSize(56, 56))
        self.setUniformItemSizes(False)
        self.setSelectionMode(QListWidget.SingleSelection)

    def add_paths(self, paths: List[str]) -> int:
        existing = {self.item(i).data(Qt.UserRole) for i in range(self.count())}
        added = 0
        for p in paths:
            if p in existing:
                continue
            item = QListWidgetItem(os.path.basename(p))
            item.setData(Qt.UserRole, p)
            item.setToolTip(p)
            pm = QPixmap(p)
            if not pm.isNull():
                item.setIcon(QIcon(pm.scaled(56, 56, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            self.addItem(item)
            existing.add(p)
            added += 1
        return added

    def all_paths(self) -> List[str]:
        return [self.item(i).data(Qt.UserRole) for i in range(self.count())]

    def item_for_path(self, path: str):
        for i in range(self.count()):
            if self.item(i).data(Qt.UserRole) == path:
                return self.item(i)
        return None

    def set_status(self, path: str, marker: str):
        item = self.item_for_path(path)
        if item:
            base = os.path.basename(path)
            item.setText(f"{marker} {base}" if marker else base)

    def clear_statuses(self):
        for i in range(self.count()):
            item = self.item(i)
            item.setText(os.path.basename(item.data(Qt.UserRole)))


# ------------------------------------------------------------- collapsible panel
class CollapsiblePanel(QWidget):
    """A header button that toggles the visibility of a content widget."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.toggle = QToolButton()
        self.toggle.setObjectName("Collapser")
        self.toggle.setText(title)
        self.toggle.setCheckable(True)
        self.toggle.setChecked(False)
        self.toggle.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.toggle.setArrowType(Qt.NoArrow)
        self.toggle.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.toggle.clicked.connect(self._on_toggle)

        self.content = QFrame()
        self.content.setObjectName("Card")
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(10, 8, 10, 8)
        self.content.setVisible(False)

        layout.addWidget(self.toggle)
        layout.addWidget(self.content)

    def _on_toggle(self, checked: bool):
        self.content.setVisible(checked)

    def set_expanded(self, expanded: bool):
        self.toggle.setChecked(expanded)
        self._on_toggle(expanded)

    def add_widget(self, w: QWidget):
        self.content_layout.addWidget(w)

    def add_layout(self, l):
        self.content_layout.addLayout(l)
