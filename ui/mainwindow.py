"""Main window: layout, settings persistence, and worker wiring."""

import os
import csv
import time
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QSettings, QSize
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QFormLayout,
    QLabel,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QDoubleSpinBox,
    QCheckBox,
    QGroupBox,
    QListWidget,
    QSplitter,
    QScrollArea,
    QFileDialog,
    QProgressBar,
    QMessageBox,
    QProgressDialog,
    QSizePolicy,
)

from i18n import tr, set_locale, get_locale, available_locales
from core.registry import Registry
from core.paths import resource_path
from core.backend_base import CaptionRequest, GenParams
from core.worker import DownloadWorker, CaptionWorker
from core.downloader import (
    repo_local_dir,
    resolve_gguf_files,
    estimate_repo_size,
    human_size,
)
from .widgets import DropArea, ThumbnailList, CollapsiblePanel, is_image

# Backend / device combo option keys (stable, locale-independent)
BK_AUTO, BK_HF, BK_GGUF = "auto", "hf", "gguf"
DEV_AUTO, DEV_CUDA, DEV_CPU = "auto", "cuda", "cpu"


def _cuda_available() -> bool:
    try:
        import torch

        return torch.cuda.is_available()
    except Exception:
        return False


def _cuda_name() -> Optional[str]:
    try:
        import torch

        if torch.cuda.is_available():
            return torch.cuda.get_device_name(0)
    except Exception:
        pass
    return None


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("app_title"))
        self.resize(1180, 760)

        self.registry = Registry()
        self.settings = QSettings("ImageGenPrompt", "ImageGenPrompt")
        self._migrate_legacy_settings()

        # apply the saved UI language before any widgets are built
        saved_locale = self.settings.value("locale")
        if saved_locale:
            set_locale(saved_locale)

        self.backend = None                     # active Backend instance
        self._backend_key = None                # (kind, name, device, quant) of loaded backend
        self.captions: Dict[str, str] = {}       # path -> caption (session cache)
        self.caption_worker: Optional[CaptionWorker] = None
        self.download_worker: Optional[DownloadWorker] = None
        self._batch_mode = False

        self._build_ui()
        self._load_settings()
        self._apply_saved_token()   # push saved HF token into the environment
        self._refresh_models()
        self._update_warnings()
        self._update_status_idle()
        self._update_lang_ui()      # sync language toggle/menu to current locale

    # ================================================================= UI build
    def _build_ui(self):
        self._section_labels = []   # (QLabel, key) pairs for retranslation
        self._build_menu()
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._build_left())     # config
        splitter.addWidget(self._build_center())   # source images
        splitter.addWidget(self._build_right())    # prompt output
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([300, 800, 430])
        self.setCentralWidget(splitter)
        self._build_statusbar()

    def _section_label(self, key: str) -> QLabel:
        lbl = QLabel(tr(key))
        lbl.setObjectName("SectionLabel")
        self._section_labels.append((lbl, key))
        return lbl

    def _build_menu(self):
        from PySide6.QtGui import QActionGroup

        self.menu_account = self.menuBar().addMenu(tr("account_menu"))
        self.act_login = self.menu_account.addAction(tr("hf_login_action"))
        self.act_login.triggered.connect(self._hf_login_dialog)
        self.act_logout = self.menu_account.addAction(tr("hf_logout_action"))
        self.act_logout.triggered.connect(self._hf_logout)

        # Language menu with checkable options (acts as the language toggle).
        self.menu_lang = self.menuBar().addMenu(tr("language_menu"))
        self._lang_group = QActionGroup(self)
        self._lang_group.setExclusive(True)
        self._lang_actions = {}
        for code, label in available_locales():
            act = self.menu_lang.addAction(label)
            act.setCheckable(True)
            act.setData(code)
            act.triggered.connect(lambda _checked=False, c=code: self.set_language(c))
            self._lang_group.addAction(act)
            self._lang_actions[code] = act

        # A compact toggle button on the right of the menu bar that flips EN <-> 中文.
        self.btn_lang = QPushButton()
        self.btn_lang.setObjectName("Secondary")
        self.btn_lang.setCursor(Qt.PointingHandCursor)
        self.btn_lang.clicked.connect(self._toggle_language)
        self.menuBar().setCornerWidget(self.btn_lang, Qt.TopRightCorner)

    # =============================================================== language
    def set_language(self, code: str):
        if code == get_locale():
            return
        set_locale(code)
        self.settings.setValue("locale", code)
        self._retranslate()
        self._update_lang_ui()

    def _toggle_language(self):
        codes = [c for c, _ in available_locales()]
        if not codes:
            return
        try:
            nxt = codes[(codes.index(get_locale()) + 1) % len(codes)]
        except ValueError:
            nxt = codes[0]
        self.set_language(nxt)

    def _update_lang_ui(self):
        """Sync the toggle button caption and the menu checkmarks to the locale."""
        current = get_locale()
        # button shows the language it will switch TO
        codes = [c for c, _ in available_locales()]
        labels = dict(available_locales())
        if current in codes and len(codes) > 1:
            nxt = codes[(codes.index(current) + 1) % len(codes)]
            self.btn_lang.setText(f"🌐 {labels.get(nxt, nxt)}")
        else:
            self.btn_lang.setText("🌐")
        for code, act in getattr(self, "_lang_actions", {}).items():
            act.setChecked(code == current)

    def _retranslate(self):
        """Re-apply every user-facing string after a language change."""
        self.setWindowTitle(tr("app_title"))

        # menus
        self.menu_account.setTitle(tr("account_menu"))
        self.act_login.setText(tr("hf_login_action"))
        self.act_logout.setText(tr("hf_logout_action"))
        self.menu_lang.setTitle(tr("language_menu"))

        # section headers
        for lbl, key in getattr(self, "_section_labels", []):
            lbl.setText(tr(key))

        # model / device controls
        self.lbl_quant.setText(tr("quant"))
        self.cmb_backend.setItemText(0, tr("auto"))
        self.cmb_device.setItemText(0, tr("auto"))
        self.cmb_device.setItemText(1, tr("cuda"))
        self.cmb_device.setItemText(2, tr("cpu"))

        # instruction / trigger
        self.lbl_custom.setText(tr("custom_prompt"))
        self.txt_custom.setPlaceholderText(tr("custom_prompt_placeholder"))
        self._trig_form.labelForField(self.txt_trigger).setText(tr("trigger_word"))
        self.txt_trigger.setPlaceholderText(tr("trigger_word_placeholder"))

        # advanced panel
        self.panel_adv.toggle.setText(tr("advanced"))
        self._adv_form.labelForField(self.spin_max_tokens).setText(tr("max_new_tokens"))
        self._adv_form.labelForField(self.spin_temp).setText(tr("temperature"))
        self._adv_form.labelForField(self.spin_top_p).setText(tr("top_p"))
        self._adv_form.labelForField(self.spin_seed).setText(tr("seed"))
        self.chk_keep.setText(tr("keep_loaded"))
        self.chk_thinking.setText(tr("show_thinking"))
        self.chk_csv.setText(tr("csv_export"))
        self.lbl_out_folder.setText(tr("out_folder"))
        self.btn_browse.setText(tr("browse"))

        # primary actions
        self.btn_caption.setText(tr("caption"))
        self.btn_caption_folder.setText(tr("caption_folder"))

        # center + output panes
        self.drop.set_prompt(tr("drop_here"))
        self.btn_add_images.setText(tr("add_images"))
        self.btn_add_folder.setText(tr("add_folder"))
        self.btn_clear.setText(tr("clear_list"))
        self.lbl_caption_output.setText(tr("caption_output"))
        self.txt_output.setPlaceholderText(tr("output_placeholder"))
        self.btn_copy.setText(tr("copy"))
        self.btn_save.setText(tr("save_txt"))

        # status bar + dynamic areas
        self.btn_cancel.setText(tr("cancel"))
        self._refresh_models()          # re-labels "downloaded"/"not downloaded" tags
        self._update_warnings()
        self._update_account_label(self.settings.value("hf_user") or None)
        self._update_status_idle()

    def _build_left(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("SidePanel")
        panel.setMinimumWidth(280)
        panel.setMaximumWidth(360)
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  # never scroll sideways
        content = QWidget()
        content.setObjectName("SidePanel")
        v = QVBoxLayout(content)
        v.setContentsMargins(16, 16, 16, 8)
        v.setSpacing(14)

        # ---- MODEL
        v.addWidget(self._section_label("sec_model"))
        self.cmb_backend = QComboBox()
        self.cmb_backend.addItem(tr("auto"), BK_AUTO)
        self.cmb_backend.addItem("HF / Transformers", BK_HF)
        self.cmb_backend.addItem("GGUF / llama.cpp", BK_GGUF)
        self.cmb_backend.currentIndexChanged.connect(self._on_backend_changed)

        self.cmb_model = QComboBox()
        self.cmb_model.setObjectName("Mono")
        self.cmb_model.currentIndexChanged.connect(self._on_model_changed)

        self.cmb_device = QComboBox()
        self.cmb_device.addItem(tr("auto"), DEV_AUTO)
        self.cmb_device.addItem(tr("cuda"), DEV_CUDA)
        self.cmb_device.addItem(tr("cpu"), DEV_CPU)
        self.cmb_device.currentIndexChanged.connect(lambda _: self._update_warnings())

        self.lbl_device_chip = QLabel("")
        self.lbl_device_chip.setObjectName("DeviceChip")
        self.lbl_device_chip.setAlignment(Qt.AlignCenter)

        dev_row = QHBoxLayout()
        dev_row.setSpacing(6)
        dev_row.addWidget(self.cmb_device, 1)
        dev_row.addWidget(self.lbl_device_chip, 1)

        self.lbl_quant = QLabel(tr("quant"))
        self.lbl_quant.setObjectName("SecondaryText")
        self.cmb_quant = QComboBox()
        quant_row = QHBoxLayout()
        quant_row.setSpacing(6)
        quant_row.addWidget(self.lbl_quant, 0)
        quant_row.addWidget(self.cmb_quant, 1)

        model_box = QVBoxLayout()
        model_box.setSpacing(6)
        model_box.addWidget(self.cmb_backend)
        model_box.addWidget(self.cmb_model)
        model_box.addLayout(dev_row)
        model_box.addLayout(quant_row)
        v.addLayout(model_box)

        # ---- CAPTION TYPE
        v.addWidget(self._section_label("sec_caption_type"))
        self.cmb_caption = QComboBox()
        for p in self.registry.presets:
            self.cmb_caption.addItem(p.label, p.name)
        self.cmb_caption.currentIndexChanged.connect(self._on_caption_type_changed)
        v.addWidget(self.cmb_caption)

        # ---- INSTRUCTION
        v.addWidget(self._section_label("sec_instruction"))
        self.lbl_custom = QLabel(tr("custom_prompt"))  # kept for retranslate refs
        self.lbl_custom.setVisible(False)
        self.txt_custom = QPlainTextEdit()
        self.txt_custom.setPlaceholderText(tr("custom_prompt_placeholder"))
        self.txt_custom.setFixedHeight(70)
        self.txt_custom.setEnabled(False)
        v.addWidget(self.txt_custom)

        self.txt_trigger = QLineEdit()
        self.txt_trigger.setObjectName("Mono")
        self.txt_trigger.setPlaceholderText(tr("trigger_word_placeholder"))
        trig_row = QFormLayout()
        self._trig_form = trig_row
        trig_row.setContentsMargins(0, 0, 0, 0)
        trig_row.addRow(tr("trigger_word"), self.txt_trigger)
        v.addLayout(trig_row)

        # ---- ADVANCED
        v.addWidget(self._build_advanced())
        v.addStretch(1)

        # Let combo boxes shrink to the panel width and elide long text (e.g. model
        # names) instead of forcing the column wider than the viewport.
        for combo in (self.cmb_backend, self.cmb_model, self.cmb_device,
                      self.cmb_quant, self.cmb_caption):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(6)
            combo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        # keep the model dropdown readable even though the closed combo is narrow
        self.cmb_model.view().setMinimumWidth(300)
        self.cmb_caption.view().setMinimumWidth(280)

        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        # ---- bottom actions
        actions = QWidget()
        actions.setObjectName("SidePanel")
        a = QVBoxLayout(actions)
        a.setContentsMargins(16, 12, 16, 16)
        a.setSpacing(8)
        self.btn_caption = QPushButton(tr("caption"))
        self.btn_caption.setObjectName("Primary")
        self.btn_caption.clicked.connect(self.on_caption_single)
        self.btn_caption_folder = QPushButton(tr("caption_folder"))
        self.btn_caption_folder.setObjectName("Secondary")
        self.btn_caption_folder.clicked.connect(self.on_caption_folder)
        a.addWidget(self.btn_caption)
        a.addWidget(self.btn_caption_folder)
        outer.addWidget(actions, 0)
        return panel

    def _build_advanced(self) -> QWidget:
        self.panel_adv = CollapsiblePanel(tr("advanced"))
        form = QFormLayout()
        self._adv_form = form

        self.spin_max_tokens = QSpinBox()
        self.spin_max_tokens.setRange(16, 8192)
        self.spin_max_tokens.setValue(1024)

        self.spin_temp = QDoubleSpinBox()
        self.spin_temp.setRange(0.0, 2.0)
        self.spin_temp.setSingleStep(0.05)
        self.spin_temp.setValue(0.6)

        self.spin_top_p = QDoubleSpinBox()
        self.spin_top_p.setRange(0.0, 1.0)
        self.spin_top_p.setSingleStep(0.05)
        self.spin_top_p.setValue(0.9)

        self.spin_seed = QSpinBox()
        self.spin_seed.setRange(-1, 2_147_483_647)
        self.spin_seed.setValue(-1)

        self.chk_keep = QCheckBox(tr("keep_loaded"))
        self.chk_keep.setChecked(True)

        self.chk_thinking = QCheckBox(tr("show_thinking"))
        self.chk_thinking.setChecked(False)

        form.addRow(tr("max_new_tokens"), self.spin_max_tokens)
        form.addRow(tr("temperature"), self.spin_temp)
        form.addRow(tr("top_p"), self.spin_top_p)
        form.addRow(tr("seed"), self.spin_seed)
        self.panel_adv.add_layout(form)
        self.panel_adv.add_widget(self.chk_keep)
        self.panel_adv.add_widget(self.chk_thinking)

        # batch output options (folded into Advanced, matching the redesign)
        self.chk_csv = QCheckBox(tr("csv_export"))
        self.panel_adv.add_widget(self.chk_csv)
        self.lbl_out_folder = QLabel(tr("out_folder"))
        self.lbl_out_folder.setObjectName("SecondaryText")
        self.lbl_out_folder.setWordWrap(True)
        self.panel_adv.add_widget(self.lbl_out_folder)
        of_row = QHBoxLayout()
        self.txt_out_folder = QLineEdit()
        self.txt_out_folder.setObjectName("Mono")
        self.btn_browse = QPushButton(tr("browse"))
        self.btn_browse.setObjectName("Secondary")
        self.btn_browse.clicked.connect(self._pick_out_folder)
        of_row.addWidget(self.txt_out_folder)
        of_row.addWidget(self.btn_browse)
        self.panel_adv.add_layout(of_row)
        return self.panel_adv

    def _build_center(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("CenterPanel")
        v = QVBoxLayout(panel)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        header = QHBoxLayout()
        header.addWidget(self._section_label("sec_source_image"))
        header.addStretch(1)
        self.btn_add_images = QPushButton(tr("add_images"))
        self.btn_add_images.setObjectName("Ghost")
        self.btn_add_images.clicked.connect(self._pick_images)
        self.btn_add_folder = QPushButton(tr("add_folder"))
        self.btn_add_folder.setObjectName("Secondary")
        self.btn_add_folder.clicked.connect(self._pick_folder)
        self.btn_clear = QPushButton(tr("clear_list"))
        self.btn_clear.setObjectName("Secondary")
        self.btn_clear.clicked.connect(self._clear_list)
        header.addWidget(self.btn_add_images)
        header.addWidget(self.btn_add_folder)
        header.addWidget(self.btn_clear)
        v.addLayout(header)

        self.drop = DropArea(tr("drop_here"))
        self.drop.files_dropped.connect(self._add_paths)
        v.addWidget(self.drop, 1)

        self.thumbs = ThumbnailList()
        self.thumbs.setFlow(QListWidget.LeftToRight)
        self.thumbs.setWrapping(False)
        self.thumbs.setFixedHeight(96)
        self.thumbs.setIconSize(QSize(96, 62))
        self.thumbs.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.thumbs.currentItemChanged.connect(self._on_thumb_selected)
        v.addWidget(self.thumbs, 0)
        return panel

    def _build_right(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("SidePanel")
        panel.setMinimumWidth(340)
        panel.setMaximumWidth(480)
        v = QVBoxLayout(panel)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        v.addWidget(self._section_label("sec_prompt_output"))

        self.lbl_caption_output = QLabel(tr("caption_output"))  # kept for retranslate refs
        self.lbl_caption_output.setVisible(False)

        self.txt_output = QPlainTextEdit()
        self.txt_output.setObjectName("Mono")
        self.txt_output.setPlaceholderText(tr("output_placeholder"))
        v.addWidget(self.txt_output, 1)

        out_row = QHBoxLayout()
        self.btn_copy = QPushButton(tr("copy"))
        self.btn_copy.setObjectName("Accent")
        self.btn_copy.clicked.connect(self._copy_output)
        self.btn_save = QPushButton(tr("save_txt"))
        self.btn_save.setObjectName("Secondary")
        self.btn_save.clicked.connect(self._save_output)
        out_row.addWidget(self.btn_copy)
        out_row.addWidget(self.btn_save)
        out_row.addStretch(1)
        v.addLayout(out_row)

        self.lbl_warn = QLabel("")
        self.lbl_warn.setObjectName("WarnLabel")
        self.lbl_warn.setWordWrap(True)
        v.addWidget(self.lbl_warn)
        return panel

    def _build_statusbar(self):
        sb = self.statusBar()
        self.lbl_status = QLabel(tr("status_ready"))
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(240)
        self.progress.setVisible(False)
        self.btn_cancel = QPushButton(tr("cancel"))
        self.btn_cancel.setObjectName("Secondary")
        self.btn_cancel.setVisible(False)
        self.btn_cancel.clicked.connect(self._cancel_batch)

        self.lbl_account = QLabel(tr("account_logged_out"))
        self.lbl_account.setObjectName("SecondaryText")

        sb.addWidget(self.lbl_status, 1)
        sb.addPermanentWidget(self.lbl_account)
        sb.addPermanentWidget(self.progress)
        sb.addPermanentWidget(self.btn_cancel)

    # ============================================================ resolution
    def _resolved_device(self) -> str:
        choice = self.cmb_device.currentData()
        if choice == DEV_CUDA:
            return "cuda"
        if choice == DEV_CPU:
            return "cpu"
        return "cuda" if _cuda_available() else "cpu"

    def _resolved_backend(self) -> str:
        choice = self.cmb_backend.currentData()
        if choice in (BK_HF, BK_GGUF):
            return choice
        return BK_HF if self._resolved_device() == "cuda" else BK_GGUF

    def _refresh_models(self):
        """Repopulate the model dropdown for the resolved backend.

        Preserves the current model selection across a refresh (e.g. after a
        download completes) so we never silently switch models.
        """
        backend = self._resolved_backend()
        previous = self.cmb_model.currentData()

        self.cmb_model.blockSignals(True)
        self.cmb_model.clear()
        models = self.registry.models_for_backend(backend)
        current_group = None
        for m in models:
            group = m.get("group")
            if group and group != current_group:
                current_group = group
                self._add_group_header(f"—  {group}  —")
            installed = self._is_downloaded(backend, m)
            tag = tr("model_installed") if installed else tr("model_not_installed")
            self.cmb_model.addItem(f"{m['name']}  ·  {tag}", m["name"])
        self.cmb_model.blockSignals(False)

        # 1) keep the previously selected model if it still exists
        idx = self.cmb_model.findData(previous) if previous else -1
        # 2) else fall back to the registry default (HF only)
        if idx < 0 and backend == BK_HF:
            default = self.registry.default_hf()
            if default:
                idx = self.cmb_model.findData(default["name"])
        if idx >= 0:
            self.cmb_model.setCurrentIndex(idx)

        # never leave the selection on a (disabled) group header
        if self.cmb_model.currentData() is None:
            for i in range(self.cmb_model.count()):
                if self.cmb_model.itemData(i) is not None:
                    self.cmb_model.setCurrentIndex(i)
                    break

        is_gguf = backend == BK_GGUF
        self.lbl_quant.setVisible(is_gguf)
        self.cmb_quant.setVisible(is_gguf)
        self._refresh_quants()
        self._update_warnings()

    def _add_group_header(self, text: str):
        """Add a non-selectable section header row to the model dropdown."""
        self.cmb_model.addItem(text, None)
        idx = self.cmb_model.count() - 1
        item = self.cmb_model.model().item(idx)
        if item is not None:
            item.setEnabled(False)
            item.setSelectable(False)

    def _refresh_quants(self):
        self.cmb_quant.clear()
        if self._resolved_backend() != BK_GGUF:
            return
        entry = self._current_model_entry()
        if not entry:
            return
        quants = entry.get("quants", {})
        for q in quants:
            self.cmb_quant.addItem(q, q)
        default_q = entry.get("default_quant")
        if default_q:
            idx = self.cmb_quant.findData(default_q)
            if idx >= 0:
                self.cmb_quant.setCurrentIndex(idx)

    def _current_model_entry(self) -> Optional[Dict]:
        name = self.cmb_model.currentData()
        if not name:
            return None
        backend = self._resolved_backend()
        return (
            self.registry.hf_by_name(name)
            if backend == BK_HF
            else self.registry.gguf_by_name(name)
        )

    # =========================================================== download check
    def _is_downloaded(self, backend: str, entry: Dict) -> bool:
        local = repo_local_dir(entry["repo"])
        if backend == BK_HF:
            return os.path.exists(os.path.join(local, "config.json"))
        # gguf: model + mmproj files must exist
        quant = self.cmb_quant.currentData() or entry.get("default_quant")
        try:
            resolved = resolve_gguf_files(entry, quant)
        except Exception:
            return False
        model_ok = os.path.exists(os.path.join(local, os.path.basename(resolved["model"])))
        mm = resolved.get("mmproj")
        mm_ok = (not mm) or os.path.exists(os.path.join(local, os.path.basename(mm)))
        return model_ok and mm_ok

    # ============================================================= UI callbacks
    def _on_backend_changed(self, _i):
        self._refresh_models()

    def _on_model_changed(self, _i):
        self._refresh_quants()
        self._update_warnings()

    def _on_caption_type_changed(self, _i):
        preset = self._current_preset()
        self.txt_custom.setEnabled(bool(preset and preset.is_custom))

    def _current_preset(self):
        name = self.cmb_caption.currentData()
        return self.registry.preset_by_name(name) if name else None

    def _on_thumb_selected(self, current, _prev):
        if not current:
            return
        path = current.data(Qt.UserRole)
        self.drop.show_image(path)
        self.txt_output.setPlainText(self.captions.get(path, ""))

    # ---------------------------------------------------------------- file ops
    def _pick_images(self):
        start = self.settings.value("last_image_dir", "")
        files, _ = QFileDialog.getOpenFileNames(
            self, tr("select_images_title"), start,
            "Images (*.jpg *.jpeg *.png *.webp *.bmp)",
        )
        if files:
            self.settings.setValue("last_image_dir", os.path.dirname(files[0]))
            self._add_paths(files)

    def _pick_folder(self):
        start = self.settings.value("last_folder", "")
        folder = QFileDialog.getExistingDirectory(self, tr("select_folder_title"), start)
        if folder:
            self.settings.setValue("last_folder", folder)
            paths = [
                os.path.join(root, f)
                for root, _d, files in os.walk(folder)
                for f in files
                if is_image(f)
            ]
            self._add_paths(sorted(paths))

    def _pick_out_folder(self):
        folder = QFileDialog.getExistingDirectory(self, tr("out_folder"), self.txt_out_folder.text())
        if folder:
            self.txt_out_folder.setText(folder)

    def _add_paths(self, paths: List[str]):
        added = self.thumbs.add_paths(paths)
        if added and self.thumbs.currentItem() is None:
            self.thumbs.setCurrentRow(0)

    def _clear_list(self):
        self.thumbs.clear()
        self.captions.clear()
        self.drop.show_prompt()
        self.txt_output.clear()

    # ============================================================ output actions
    def _copy_output(self):
        QGuiApplication.clipboard().setText(self.txt_output.toPlainText())
        self.lbl_status.setText(tr("copied"))

    def _save_output(self):
        item = self.thumbs.currentItem()
        default_name = ""
        if item:
            p = item.data(Qt.UserRole)
            default_name = os.path.splitext(p)[0] + ".txt"
        path, _ = QFileDialog.getSaveFileName(
            self, tr("save_caption_title"), default_name, "Text files (*.txt)"
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.txt_output.toPlainText())
            self.lbl_status.setText(tr("saved_to", path=path))

    # ================================================================ warnings
    def _update_warnings(self):
        msgs = []
        backend = self._resolved_backend()
        device = self._resolved_device()
        entry = self._current_model_entry()

        if backend == BK_HF and device == "cpu":
            msgs.append(tr("warn_hf_cpu"))
        if entry and entry.get("fp8"):
            msgs.append(tr("warn_fp8"))
        if entry and entry.get("gated"):
            msgs.append(tr("warn_gated"))
        if entry and device == "cuda" and entry.get("vram_gb", 0) >= 24:
            msgs.append(tr("warn_big_model", vram=entry.get("vram_gb")))
        self.lbl_warn.setText("\n".join(msgs))
        self._update_device_chip(device)

    def _update_device_chip(self, device: Optional[str] = None):
        if not hasattr(self, "lbl_device_chip"):
            return
        device = device or self._resolved_device()
        self.lbl_device_chip.setText("CUDA" if device == "cuda" else "CPU")

    # ================================================================ captioning
    def _build_request(self) -> CaptionRequest:
        preset = self._current_preset()
        entry = self._current_model_entry()
        if preset and preset.is_custom:
            user_text = self.txt_custom.toPlainText().strip() or "Describe this image."
        else:
            user_text = "Describe this image."
        params = GenParams(
            max_new_tokens=self.spin_max_tokens.value(),
            temperature=self.spin_temp.value(),
            top_p=self.spin_top_p.value(),
            seed=self.spin_seed.value(),
            keep_model_loaded=self.chk_keep.isChecked(),
            show_thinking=self.chk_thinking.isChecked(),
        )
        return CaptionRequest(
            system_prompt=preset.system_prompt if preset else "Describe this image.",
            user_text=user_text,
            is_thinking_model=bool(entry and entry.get("thinking")),
            params=params,
        )

    def on_caption_single(self):
        item = self.thumbs.currentItem()
        if not item:
            self._error(tr("err_no_image"))
            return
        self._start_caption([item.data(Qt.UserRole)], batch=False)

    def on_caption_folder(self):
        paths = self.thumbs.all_paths()
        if not paths:
            self._error(tr("err_no_files"))
            return
        self._start_caption(paths, batch=True)

    def _start_caption(self, paths: List[str], batch: bool):
        if self.caption_worker and self.caption_worker.isRunning():
            return
        entry = self._current_model_entry()
        if not entry:
            self._error(tr("status_no_model"))
            return
        self._pending = (paths, batch)
        self._ensure_downloaded(entry, on_ready=self._run_caption_worker)

    def _run_caption_worker(self):
        paths, batch = self._pending
        self._batch_mode = batch
        backend = self._get_or_create_backend()
        if backend is None:
            return
        request = self._build_request()

        self.thumbs.clear_statuses()
        self._set_busy(True, batch)

        self.caption_worker = CaptionWorker(backend, paths, request)
        self.caption_worker.status.connect(self._on_status)
        self.caption_worker.item_started.connect(self._on_item_started)
        self.caption_worker.item_done.connect(self._on_item_done)
        self.caption_worker.item_error.connect(self._on_item_error)
        self.caption_worker.batch_progress.connect(self._on_batch_progress)
        self.caption_worker.finished_all.connect(self._on_caption_finished)
        self.caption_worker.error.connect(self._on_worker_error)
        self.caption_worker.start()

    def _get_or_create_backend(self):
        entry = self._current_model_entry()
        backend_kind = self._resolved_backend()
        device = self._resolved_device()
        quant = self.cmb_quant.currentData() if backend_kind == BK_GGUF else None
        key = (backend_kind, entry["name"], device, quant)

        if self.backend is not None and self._backend_key == key and self.backend.loaded:
            return self.backend  # reuse warm model

        # switching models: release the old one (frees VRAM)
        if self.backend is not None:
            try:
                self.backend.unload()
            except Exception:
                pass
            self.backend = None

        try:
            if backend_kind == BK_HF:
                from core.backend_hf import HFBackend

                self.backend = HFBackend(entry, device)
            else:
                from core.backend_gguf import GGUFBackend

                self.backend = GGUFBackend(entry, device, quant=quant)
            self._backend_key = key
            return self.backend
        except Exception as e:
            self._error(str(e))
            self._set_busy(False, self._batch_mode)
            return None

    # ------------------------------------------------------------- worker slots
    def _on_status(self, text: str):
        self.lbl_status.setText(text)

    def _on_item_started(self, path: str):
        self.thumbs.set_status(path, tr("batch_pending"))
        if not self._batch_mode:
            self.lbl_status.setText(tr("status_captioning"))

    def _on_item_done(self, path: str, caption: str, elapsed: float):
        self.captions[path] = caption
        self.thumbs.set_status(path, tr("batch_done"))
        cur = self.thumbs.currentItem()
        if cur and cur.data(Qt.UserRole) == path:
            self.txt_output.setPlainText(caption)

        name = self._current_model_entry()["name"] if self._current_model_entry() else "?"
        self.lbl_status.setText(
            f"{tr('status_model_loaded', name=name)}  |  {self._device_label()}  |  {tr('elapsed', sec=elapsed)}"
        )

        if self._batch_mode:
            self._write_sidecar(path, caption)

    def _on_item_error(self, path: str, msg: str):
        self.thumbs.set_status(path, tr("batch_error"))
        self._last_error_detail = msg

    def _on_batch_progress(self, done: int, total: int):
        if self._batch_mode:
            self.progress.setMaximum(total)
            self.progress.setValue(done)
            self.lbl_status.setText(tr("batch_progress", done=done, total=total))

    def _on_caption_finished(self):
        self._set_busy(False, self._batch_mode)
        if self._batch_mode and self.chk_csv.isChecked():
            self._write_csv()
        state = tr("status_cancelled") if getattr(self.caption_worker, "_cancel", False) else tr("status_done")
        name = self._current_model_entry()["name"] if self._current_model_entry() else "?"
        loaded_key = tr("status_model_loaded", name=name) if (self.backend and self.backend.loaded) \
            else tr("status_model_unloaded", name=name)
        self.lbl_status.setText(f"{state}  |  {loaded_key}  |  {self._device_label()}")

    def _on_worker_error(self, msg: str):
        self._set_busy(False, self._batch_mode)
        self._error(msg)

    def _cancel_batch(self):
        if self.caption_worker and self.caption_worker.isRunning():
            self.caption_worker.request_cancel()
            self.lbl_status.setText(tr("status_cancelled"))

    def _device_label(self) -> str:
        if self._resolved_device() == "cuda":
            gpu = _cuda_name() or "GPU"
            return tr("device_cuda_named", gpu=gpu)
        return tr("device_cpu")

    # ---------------------------------------------------------------- batch out
    def _sidecar_path(self, image_path: str) -> str:
        out_dir = self.txt_out_folder.text().strip()
        base = os.path.splitext(os.path.basename(image_path))[0] + ".txt"
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            return os.path.join(out_dir, base)
        return os.path.splitext(image_path)[0] + ".txt"

    def _apply_trigger(self, caption: str) -> str:
        trigger = self.txt_trigger.text().strip()
        if not trigger:
            return caption
        preset = self._current_preset()
        sep = ", " if (preset and preset.is_tags) else ". "
        return f"{trigger}{sep}{caption}"

    def _write_sidecar(self, image_path: str, caption: str):
        text = self._apply_trigger(caption)
        try:
            with open(self._sidecar_path(image_path), "w", encoding="utf-8") as f:
                f.write(text)
        except Exception as e:
            self._on_item_error(image_path, f"write failed: {e}")

    def _write_csv(self):
        out_dir = self.txt_out_folder.text().strip()
        base_dir = out_dir if out_dir else (
            os.path.dirname(self.thumbs.all_paths()[0]) if self.thumbs.count() else "."
        )
        csv_path = os.path.join(base_dir, "captions.csv")
        try:
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["filename", "caption"])
                for p in self.thumbs.all_paths():
                    if p in self.captions:
                        writer.writerow([os.path.basename(p), self._apply_trigger(self.captions[p])])
            self.lbl_status.setText(tr("saved_to", path=csv_path))
        except Exception as e:
            self._error(f"CSV export failed: {e}")

    # =========================================================== HF account
    def _saved_token(self) -> str:
        return (self.settings.value("hf_token", "") or "").strip()

    def _apply_hf_token(self, token: str):
        """Expose the token to huggingface_hub / transformers via the environment.

        Both libraries read HF_TOKEN (and HUGGING_FACE_HUB_TOKEN) automatically,
        so setting it here means every download and model load in this process —
        including work done on the worker threads — can access gated repos.
        """
        token = (token or "").strip()
        if token:
            os.environ["HF_TOKEN"] = token
            os.environ["HUGGING_FACE_HUB_TOKEN"] = token
        else:
            os.environ.pop("HF_TOKEN", None)
            os.environ.pop("HUGGING_FACE_HUB_TOKEN", None)

    def _apply_saved_token(self):
        token = self._saved_token()
        self._apply_hf_token(token)
        user = (self.settings.value("hf_user", "") or None) if token else None
        self._update_account_label(user)

    def _update_account_label(self, user: Optional[str] = None):
        if not hasattr(self, "lbl_account"):
            return
        if self._saved_token():
            self.lbl_account.setText(tr("account_logged_in", user=user or "logged in"))
        else:
            self.lbl_account.setText(tr("account_logged_out"))

    def _validate_token(self, token: str) -> Optional[str]:
        """Return the HF username if the token is valid, else None."""
        try:
            from huggingface_hub import HfApi

            info = HfApi().whoami(token=token)
            return info.get("name") or info.get("fullname") or "user"
        except Exception:
            return None

    def _hf_login_dialog(self) -> bool:
        """Prompt for a token, validate it, and save. Returns True on success."""
        from PySide6.QtWidgets import QInputDialog, QLineEdit

        token, ok = QInputDialog.getText(
            self, tr("hf_login_title"), tr("hf_login_prompt"),
            QLineEdit.Password, self._saved_token(),
        )
        if not ok:
            return False
        token = token.strip()
        if not token:
            return False

        user = self._validate_token(token)
        if user is None:
            self._error(tr("hf_login_invalid"))
            return False

        self.settings.setValue("hf_token", token)
        self.settings.setValue("hf_user", user)
        self._apply_hf_token(token)
        self._update_account_label(user)
        QMessageBox.information(self, tr("hf_login_title"), tr("hf_login_ok", user=user))
        return True

    def _hf_logout(self):
        self.settings.remove("hf_token")
        self.settings.remove("hf_user")
        self._apply_hf_token("")
        self._update_account_label()
        self.lbl_status.setText(tr("hf_logout_done"))

    def _ensure_logged_in_for_gated(self, entry: Dict) -> bool:
        """If the model is gated and no token is set, prompt login. Returns True
        if we may proceed (either not gated, or a token is now present)."""
        if not entry.get("gated"):
            return True
        if self._saved_token():
            return True
        QMessageBox.information(
            self, tr("hf_login_title"), tr("gated_needs_login", name=entry["name"])
        )
        self._hf_login_dialog()
        return bool(self._saved_token())

    # ============================================================== downloading
    def _ensure_downloaded(self, entry: Dict, on_ready):
        backend = self._resolved_backend()
        if self._is_downloaded(backend, entry):
            on_ready()
            return

        # gated models need a valid HF token before we can fetch anything
        if not self._ensure_logged_in_for_gated(entry):
            return

        # estimate size + confirm
        if backend == BK_HF:
            size = estimate_repo_size(entry["repo"])
        else:
            quant = self.cmb_quant.currentData() or entry.get("default_quant")
            resolved = resolve_gguf_files(entry, quant)
            patterns = [os.path.basename(resolved["model"])]
            if resolved.get("mmproj"):
                patterns.append(os.path.basename(resolved["mmproj"]))
            size = estimate_repo_size(entry["repo"], allow_patterns=patterns)

        reply = QMessageBox.question(
            self,
            tr("download_title"),
            tr("download_confirm", name=entry["name"], size=human_size(size)),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if reply != QMessageBox.Yes:
            return

        self._start_download(backend, entry, on_ready)

    def _start_download(self, backend: str, entry: Dict, on_ready):
        quant = self.cmb_quant.currentData() if backend == BK_GGUF else None
        dlg = QProgressDialog(
            tr("status_downloading", name=entry["name"]), tr("cancel"), 0, 100, self
        )
        dlg.setWindowTitle(tr("download_title"))
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumWidth(420)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        dlg.setValue(0)

        worker = DownloadWorker(backend, entry, quant=quant)
        self.download_worker = worker
        state = {"finished": False}

        def finish_dialog():
            # Guard so late cross-thread progress signals can't re-open the dialog.
            state["finished"] = True
            try:
                worker.progress.disconnect(on_progress)
            except (RuntimeError, TypeError):
                pass
            dlg.reset()
            dlg.done(0)

        def on_progress(pct, label):
            if state["finished"]:
                return
            pct = max(0, min(100, int(pct)))
            dlg.setValue(pct)
            dlg.setLabelText(tr("download_progress", file=os.path.basename(str(label))[:48], pct=pct))

        def on_ok(_path):
            if state["finished"]:
                return
            finish_dialog()
            self._refresh_models()
            on_ready()

        def on_err(msg):
            if state["finished"]:
                return
            finish_dialog()
            self._error(msg)

        def on_cancel():
            if state["finished"]:
                return
            if worker.isRunning():
                worker.requestInterruption()
                worker.terminate()
                worker.wait(2000)
            finish_dialog()

        worker.progress.connect(on_progress)
        worker.finished_ok.connect(on_ok)
        worker.error.connect(on_err)
        dlg.canceled.connect(on_cancel)
        worker.start()
        dlg.exec()

    # ================================================================ busy state
    def _set_busy(self, busy: bool, batch: bool):
        self.btn_caption.setEnabled(not busy)
        self.btn_caption_folder.setEnabled(not busy)
        self.progress.setVisible(busy and batch)
        self.btn_cancel.setVisible(busy and batch)
        if busy and batch:
            self.progress.setValue(0)

    def _update_status_idle(self):
        entry = self._current_model_entry()
        name = entry["name"] if entry else "?"
        loaded = bool(self.backend and self.backend.loaded)
        state = tr("status_model_loaded", name=name) if loaded else tr("status_model_unloaded", name=name)
        self.lbl_status.setText(f"{state}  |  {self._device_label()}")

    # ================================================================ dialogs
    def _error(self, message: str):
        self.lbl_status.setText(tr("err_title"))
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Critical)
        box.setWindowTitle(tr("err_title"))
        short = message.strip().splitlines()[0] if message.strip() else tr("err_title")
        box.setText(short[:300])
        box.setDetailedText(message)
        box.exec()

    # ================================================================ settings
    def _migrate_legacy_settings(self):
        """One-time copy of settings saved under the old app name so a rename
        doesn't wipe the user's HF token, language, folders, etc."""
        if self.settings.allKeys():
            return  # already have settings under the new name
        legacy = QSettings("QwenVLCaptionStudio", "QwenVLCaptionStudio")
        keys = legacy.allKeys()
        if not keys:
            return
        for k in keys:
            self.settings.setValue(k, legacy.value(k))
        self.settings.sync()

    def _save_settings(self):
        s = self.settings
        s.setValue("backend", self.cmb_backend.currentData())
        s.setValue("device", self.cmb_device.currentData())
        s.setValue("model", self.cmb_model.currentData())
        s.setValue("quant", self.cmb_quant.currentData())
        s.setValue("caption_type", self.cmb_caption.currentData())
        s.setValue("trigger", self.txt_trigger.text())
        s.setValue("custom_prompt", self.txt_custom.toPlainText())
        s.setValue("max_new_tokens", self.spin_max_tokens.value())
        s.setValue("temperature", self.spin_temp.value())
        s.setValue("top_p", self.spin_top_p.value())
        s.setValue("seed", self.spin_seed.value())
        s.setValue("keep_loaded", self.chk_keep.isChecked())
        s.setValue("show_thinking", self.chk_thinking.isChecked())
        s.setValue("csv", self.chk_csv.isChecked())
        s.setValue("out_folder", self.txt_out_folder.text())
        s.setValue("geometry", self.saveGeometry())

    def _load_settings(self):
        s = self.settings

        def set_combo(combo, value):
            if value is None:
                return
            idx = combo.findData(value)
            if idx >= 0:
                combo.setCurrentIndex(idx)

        set_combo(self.cmb_backend, s.value("backend"))
        set_combo(self.cmb_device, s.value("device"))
        set_combo(self.cmb_caption, s.value("caption_type"))

        self.txt_trigger.setText(s.value("trigger", "") or "")
        self.txt_custom.setPlainText(s.value("custom_prompt", "") or "")
        self.spin_max_tokens.setValue(int(s.value("max_new_tokens", 1024)))
        self.spin_temp.setValue(float(s.value("temperature", 0.6)))
        self.spin_top_p.setValue(float(s.value("top_p", 0.9)))
        self.spin_seed.setValue(int(s.value("seed", -1)))
        self.chk_keep.setChecked(_to_bool(s.value("keep_loaded", True)))
        self.chk_thinking.setChecked(_to_bool(s.value("show_thinking", False)))
        self.chk_csv.setChecked(_to_bool(s.value("csv", False)))
        self.txt_out_folder.setText(s.value("out_folder", "") or "")

        # model is restored after models are populated for the backend
        self._pending_model = s.value("model")

        geo = s.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)

        self._on_caption_type_changed(0)

    def showEvent(self, event):
        super().showEvent(event)
        # restore last model once the combo has been populated
        if getattr(self, "_pending_model", None):
            idx = self.cmb_model.findData(self._pending_model)
            if idx >= 0:
                self.cmb_model.setCurrentIndex(idx)
            quant = self.settings.value("quant")
            if quant:
                qi = self.cmb_quant.findData(quant)
                if qi >= 0:
                    self.cmb_quant.setCurrentIndex(qi)
            self._pending_model = None
        self._update_status_idle()

    def closeEvent(self, event):
        self._save_settings()
        if self.caption_worker and self.caption_worker.isRunning():
            self.caption_worker.request_cancel()
            self.caption_worker.wait(3000)
        if self.backend is not None:
            try:
                self.backend.unload()
            except Exception:
                pass
        super().closeEvent(event)


def _to_bool(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.lower() in ("1", "true", "yes", "on")
    return bool(v)
