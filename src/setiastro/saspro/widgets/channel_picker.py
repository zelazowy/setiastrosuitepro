# src/setiastro/saspro/widgets/channel_picker.py
"""One list of open images per channel, for tools that combine Ha, OIII and SII.

The images are recognized by their FILTER keyword or their name and picked by
themselves; every choice can be changed, taken from a file, or left empty. An
image's tab dropped on a list picks that image.
"""
from __future__ import annotations

import re
import weakref

import numpy as np
from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QFormLayout, QLabel, QWidget

from setiastro.saspro.view_drop import install_combo_view_drop

_FILE = "from-file"             # item data of "From File…"
_LINES = {"Ha": re.compile(r"^(ha|halpha|hα)(\d.*)?$"),
          "OIII": re.compile(r"^(oiii|o3)(\d.*)?$"),
          "SII": re.compile(r"^(sii|s2)(\d.*)?$")}


def _words(text: str) -> list[str]:
    text = re.sub(r"\b(h|o|s)[\s_-]+(alpha|α|iii|ii)\b", r"\1\2", str(text).lower().replace("_", " "))
    return [w for w in re.split(r"[^a-z0-9α]+", text) if w]


def line_of(name: str, filter_name: str = "") -> str | None:
    """"Ha", "OIII" or "SII" when the FILTER keyword, or else the name, says so.
    None when nothing does, or more than one line is named (a dual-band image)."""
    for text in (filter_name, name):
        found = {line for line, pattern in _LINES.items() if any(pattern.match(w) for w in _words(text))}
        if found:
            return found.pop() if len(found) == 1 else None
    return None


def _filter_name(doc) -> str:
    from setiastro.saspro.rgb_combination import RGBCombinationDialogPro
    return RGBCombinationDialogPro._filter_from_doc(doc)


def _image_ref(doc):
    try:
        return weakref.ref(doc.image)
    except TypeError:
        return lambda image=doc.image: image


class _List(QComboBox):
    opening = pyqtSignal()

    def showPopup(self):
        self.opening.emit()              # images renamed since the last look
        super().showPopup()


class ChannelPicker(QWidget):
    """rows: (channel, label, tooltip). list_images() returns [(title, document)]."""

    picked = pyqtSignal(str, object, str)     # channel, document (None: nothing), title
    fileWanted = pyqtSignal(str)              # channel; answer with set_file()

    def __init__(self, rows, list_images, doc_manager=None, parent=None, *, stars_only=False):
        super().__init__(parent)
        self._list_images = list_images
        self._stars_only = stars_only
        self._loaded = {}            # channel -> (document or file item, title, image reference)
        self._chosen = set()         # channels the user decided on; never guessed again
        self.lists: dict[str, _List] = {}
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        for channel, text, tip in rows:
            combo = _List(self)
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(12)
            combo.setToolTip(tip)
            label = QLabel(text, self)
            label.setToolTip(tip)
            form.addRow(label, combo)
            self.lists[channel] = combo
            combo.opening.connect(self.refresh)
            combo.activated.connect(lambda i, c=channel: self._on_activated(c, i))
            install_combo_view_drop(combo, repopulate=self.refresh)
        self.refresh()
        # Images opened or closed join or leave the lists on the next tick,
        # once the main window has added or dropped their windows.
        self._later = QTimer(self)
        self._later.setSingleShot(True)
        self._later.setInterval(0)
        self._later.timeout.connect(self.guess)
        for name in ("documentAdded", "documentRemoved"):
            signal = getattr(doc_manager, name, None)
            if hasattr(signal, "connect"):
                signal.connect(self._on_documents_changed)

    def _on_documents_changed(self, *_):
        self._later.start()

    def refresh(self):
        """Fill the lists with the images open now; the picks stay."""
        images = [(t, d) for t, d in self._list_images() if getattr(d, "image", None) is not None]
        for channel, combo in self.lists.items():
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(self.tr("None"), None)
            for title, doc in images:
                combo.addItem(title, doc)
            source = self._loaded.get(channel)
            if source is not None and self._index(combo, source[0]) < 0:
                combo.addItem(source[1], source[0])       # a file, or an image closed since
            combo.insertSeparator(combo.count())
            combo.addItem(self.tr("From File…"), _FILE)
            combo.setCurrentIndex(max(0, self._index(combo, source[0] if source else None)))
            combo.blockSignals(False)

    @staticmethod
    def _index(combo, data) -> int:
        return next((i for i in range(combo.count()) if combo.itemData(i) is data), -1)

    def _on_activated(self, channel: str, index: int):
        data = self.lists[channel].itemData(index)
        source = self._loaded.get(channel)
        if data is _FILE or data == _FILE:
            self._show(channel)                  # until a file has really been loaded
            self.fileWanted.emit(channel)
            return
        self._chosen.add(channel)
        if data is (source[0] if source else None):
            return
        self._set(channel, data, self.lists[channel].itemText(index))

    def _set(self, channel: str, doc, title: str):
        if doc is None:
            self._loaded.pop(channel, None)
        else:
            self._loaded[channel] = (doc, title, _image_ref(doc))
        self._show(channel)
        self.picked.emit(channel, doc, title)

    def _show(self, channel: str):
        combo, source = self.lists[channel], self._loaded.get(channel)
        combo.setCurrentIndex(max(0, self._index(combo, source[0] if source else None)))

    def set_file(self, channel: str, name: str):
        """The channel was loaded from the file `name`."""
        self._chosen.add(channel)
        self._loaded[channel] = ((_FILE, name), name, None)
        self.refresh()

    def guess(self):
        """Pick the images whose filter or name says which line they are, for
        the channels that are empty and that the user has not decided on."""
        self.refresh()
        for channel, combo in self.lists.items():
            if channel not in _LINES or channel in self._loaded or channel in self._chosen:
                continue
            best = None
            for title, doc in self._list_images():
                shape = np.shape(getattr(doc, "image", None))
                if len(shape) == 3 and shape[2] != 1 or len(shape) < 2:
                    continue                     # a color image is not one line
                if line_of(title, _filter_name(doc)) != channel:
                    continue
                score = self._fit(title)
                if best is None or score > best[0]:
                    best = (score, title, doc)
            if best is not None:
                self._set(channel, best[2], best[1])

    def _fit(self, title: str) -> int:
        """Which of several images of one line suits the tool: with or without its stars."""
        words = set(_words(title))
        if "starless" in words:
            return -1 if self._stars_only else 0
        stars = bool(words & {"stars", "star", "staronly", "starsonly"})
        return int(stars == self._stars_only)

    def update_edited(self):
        """Report the images again that were edited since they were picked."""
        for channel, (doc, title, image) in list(self._loaded.items()):
            now = getattr(doc, "image", None)
            if image is not None and now is not None and image() is not now:
                self._set(channel, doc, title)

    def clear(self):
        self._loaded.clear()
        self._chosen.update(self.lists)          # emptied on purpose
        self.refresh()
