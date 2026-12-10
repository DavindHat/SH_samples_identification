"""Редактор конфигурации: автогенерация формы из pydantic-модели Config.

* ``ConfigEditorDialog`` — модальный диалог (вкладка со всеми полями + YAML);
* ``InlineConfigPanel``  — компактная панель для вкладки «Анализ» (масштаб, образцы).

Значения собираются обратно в dict и валидируются через ``Config.model_validate``,
что гарантирует корректность типов и ограничений.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import yaml
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..contracts.config import Config

SECTIONS = [
    ("scale", "Масштаб"),
    ("samples", "Образцы"),
    ("spots", "Пятна (зоны СВ)"),
    ("halo", "Ореолы (halo)"),
    ("ruler", "Линейка (автокалибровка)"),
    ("frame", "Система координат"),
    ("output", "Вывод"),
    ("perf", "Производительность"),
]


def _field_info(model_cls, name):
    f = model_cls.model_fields[name]
    ann = f.annotation
    return getattr(f, "description", None), ann


def _make_widget(annotation: Any, default: Any) -> QWidget | None:
    """Создать виджет по аннотации типа; None — поле пропустить (tick_units_mm)."""
    if annotation is bool or (isinstance(annotation, str) and annotation == "bool"):
        w = QCheckBox()
        w.setChecked(bool(default))
        return w
    if annotation is int:
        w = QSpinBox()
        w.setRange(-1_000_000, 1_000_000)
        w.setValue(int(default) if default is not None else 0)
        return w
    if annotation is float:
        w = QDoubleSpinBox()
        w.setDecimals(4)
        w.setRange(-1_000_000.0, 1_000_000.0)
        w.setValue(float(default) if default is not None else 0.0)
        return w
    if annotation is str:
        w = QLineEdit(str(default or ""))
        return w
    return None


class _OptionalField(QWidget):
    """Поле `float | None` / `int | None`: чекбокс «Задано» + спинбокс."""

    def __init__(self, kind: str, default: Any, parent=None):
        super().__init__(parent)
        self._kind = kind
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.check = QCheckBox("задано")
        self.check.setChecked(default is not None)
        lay.addWidget(self.check)
        if kind == "float":
            self.spin: QDoubleSpinBox | QSpinBox = QDoubleSpinBox()
            self.spin.setDecimals(6)
            self.spin.setRange(0.000001, 10000.0)
            self.spin.setValue(float(default) if default is not None else 0.0254)
        else:
            self.spin = QSpinBox()
            self.spin.setRange(1, 1000)
            self.spin.setValue(int(default) if default is not None else 4)
        self.spin.setEnabled(self.check.isChecked())
        self.check.toggled.connect(self.spin.setEnabled)
        lay.addWidget(self.spin, 1)

    def value(self) -> Any:
        return self.spin.value() if self.check.isChecked() else None

    def set_value(self, v: Any) -> None:
        self.check.setChecked(v is not None)
        if v is not None:
            self.spin.setValue(v)


class ConfigForm(QWidget):
    """Форма со всеми полями Config, сгруппированными по секциям."""

    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self._widgets: dict[str, QWidget] = {}
        outer = QVBoxLayout(self)
        grid_scroll = QScrollArea()
        grid_scroll.setWidgetResizable(True)
        grid_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        inner = QWidget()
        ilay = QVBoxLayout(inner)

        for sec_attr, sec_title in SECTIONS:
            model: Config = cfg
            sub = getattr(model, sec_attr)
            box = QGroupBox(sec_title)
            form = QFormLayout(box)
            form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            form.setHorizontalSpacing(14)
            for name, f in type(sub).model_fields.items():
                key = f"{sec_attr}.{name}"
                desc, ann = _field_info(type(sub), name)
                val = getattr(sub, name)
                w = self._widget_for(key, ann, val, desc)
                if w is None:
                    continue
                label = desc or name
                form.addRow(label + ":", w)
                self._widgets[key] = w
            ilay.addWidget(box)
        ilay.addStretch(1)
        grid_scroll.setWidget(inner)
        outer.addWidget(grid_scroll)

    def _widget_for(self, key: str, ann: Any, val: Any, desc: str | None) -> QWidget | None:
        origin = getattr(ann, "__origin__", None)
        args = getattr(ann, "__args__", ()) or ()
        # Literal (combo)
        if origin is not None and str(origin) == "typing.Literal":
            w = QComboBox()
            w.addItems([str(a) for a in args])
            w.setCurrentText(str(val))
            return w
        # Optional[float] / Optional[int]
        if origin is not None and type(None) in args:
            non_none = [a for a in args if a is not type(None)]
            if len(non_none) == 1 and non_none[0] in (float, int):
                return _OptionalField("float" if non_none[0] is float else "int", val)
            return None
        if ann is tuple or (origin in (tuple, list)):
            return None  # tick_units_mm — только через YAML
        return _make_widget(ann, val)

    # ----- сбор/установка значений -----

    def collect(self) -> dict:
        data: dict[str, dict] = {}
        for key, w in self._widgets.items():
            sec, name = key.split(".", 1)
            d = data.setdefault(sec, {})
            if isinstance(w, _OptionalField):
                d[name] = w.value()
            elif isinstance(w, QCheckBox):
                d[name] = w.isChecked()
            elif isinstance(w, QComboBox):
                d[name] = w.currentText()
            elif isinstance(w, (QSpinBox, QDoubleSpinBox)):
                d[name] = w.value()
            elif isinstance(w, QLineEdit):
                d[name] = w.text()
        return data

    def apply_to(self, cfg: Config) -> Config:
        merged = cfg.model_dump()
        for sec, vals in self.collect().items():
            merged[sec].update(vals)
        return Config.model_validate(merged)


class ConfigEditorDialog(QDialog):
    """Диалог редактирования конфига: форма + YAML, кнопки ОК/Отмена/Загрузить/Сохранить."""

    def __init__(self, cfg: Config, parent=None, config_path: Path | None = None):
        super().__init__(parent)
        self.setWindowTitle("Редактор конфигурации")
        self.resize(760, 680)
        self.config_path = config_path
        self.result_cfg: Config | None = None

        base = cfg.model_copy(deep=True)
        self.tabs = QTabWidget()
        self.form = ConfigForm(base, self)
        self.yaml_edit = QPlainTextEdit()
        self.yaml_edit.setPlaceholderText("YAML конфигурации")
        self.yaml_edit.setPlainText(yaml.safe_dump(base.model_dump(), allow_unicode=True,
                                                   sort_keys=False))
        self.tabs.addTab(self._wrap_scroll(self.form), "Параметры")
        self.tabs.addTab(self.yaml_edit, "YAML")

        btn_load = QPushButton("Загрузить из файла…")
        btn_save = QPushButton("Сохранить в файл…")
        btn_reset = QPushButton("Сбросить к значениям по умолчанию")
        btn_load.clicked.connect(self._load_from_file)
        btn_save.clicked.connect(self._save_to_file)
        btn_reset.clicked.connect(self._reset_defaults)

        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)

        bottom = QHBoxLayout()
        bottom.addWidget(btn_load)
        bottom.addWidget(btn_save)
        bottom.addWidget(btn_reset)
        bottom.addStretch(1)
        bottom.addWidget(bb)

        lay = QVBoxLayout(self)
        lay.addWidget(self.tabs)
        lay.addLayout(bottom)

    @staticmethod
    def _wrap_scroll(w: QWidget) -> QScrollArea:
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(w)
        return sa

    def _sync_form_to_yaml(self) -> None:
        try:
            data = self.form.apply_to(Config()).model_dump()
            self.yaml_edit.setPlainText(yaml.safe_dump(data, allow_unicode=True, sort_keys=False))
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Ошибка формы", str(e))

    def current_config(self) -> Config:
        """Собрать Config из активной вкладки."""
        if self.tabs.currentIndex() == 1:
            raw = yaml.safe_load(self.yaml_edit.toPlainText()) or {}
            return Config.model_validate(raw)
        return self.form.apply_to(Config())

    def _accept(self) -> None:
        try:
            self.result_cfg = self.current_config()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Ошибка конфигурации",
                                 f"Конфиг некорректен:\n\n{e}")
            return
        self.accept()

    def _load_from_file(self) -> None:
        start = str(self.config_path) if self.config_path and Path(self.config_path).exists() else "."
        fn, _ = QFileDialog_getOpenFileName(self, "Выберите YAML-конфиг", start,
                                           "Конфиги YAML (*.yaml *.yml);;Все файлы (*)")
        if not fn:
            return
        try:
            cfg = Config.from_yaml(fn)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Ошибка чтения", str(e))
            return
        self.config_path = Path(fn)
        self.tabs.removeTab(0)
        self.form = ConfigForm(cfg, self)
        self.tabs.insertTab(0, self._wrap_scroll(self.form), "Параметры")
        self.tabs.setCurrentIndex(0)
        self.yaml_edit.setPlainText(yaml.safe_dump(cfg.model_dump(), allow_unicode=True,
                                                   sort_keys=False))

    def _save_to_file(self) -> None:
        fn, _ = QFileDialog_getSaveFileName(self, "Сохранить конфиг",
                                            str(self.config_path or "config/custom.yaml"),
                                            "Конфиги YAML (*.yaml *.yml)")
        if not fn:
            return
        try:
            cfg = self.current_config()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Ошибка конфигурации", str(e))
            return
        cfg.to_yaml(fn)
        self.config_path = Path(fn)
        QMessageBox.information(self, "Сохранено", f"Конфиг сохранён:\n{fn}")

    def _reset_defaults(self) -> None:
        cfg = Config()
        self.tabs.removeTab(0)
        self.form = ConfigForm(cfg, self)
        self.tabs.insertTab(0, self._wrap_scroll(self.form), "Параметры")
        self.tabs.setCurrentIndex(0)
        self.yaml_edit.setPlainText(yaml.safe_dump(cfg.model_dump(), allow_unicode=True,
                                                   sort_keys=False))


# Лёнивая обёртка, чтобы QFileDialog не импортировался на уровне модуля дважды
def QFileDialog_getOpenFileName(parent, title, start, flt):
    from PySide6.QtWidgets import QFileDialog

    return QFileDialog.getOpenFileName(parent, title, start, flt)


def QFileDialog_getSaveFileName(parent, title, start, flt):
    from PySide6.QtWidgets import QFileDialog

    return QFileDialog.getSaveFileName(parent, title, start, flt)


class InlineConfigPanel(QWidget):
    """Компактные частые настройки для вкладки «Анализ»."""

    def __init__(self, cfg: Config, on_open_editor: Callable[[], None], parent=None):
        super().__init__(parent)
        lay = QFormLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        self.dpi = QDoubleSpinBox()
        self.dpi.setDecimals(1)
        self.dpi.setRange(30.0, 5000.0)
        self.dpi.setValue(cfg.scale.dpi)
        self.dpi.setSuffix(" dpi")

        self.mm_per_px = _OptionalField("float", cfg.scale.mm_per_px)

        self.auto_ruler = QCheckBox("Автокалибровка по линейке на скане")
        self.auto_ruler.setChecked(cfg.scale.auto_ruler)

        self.expected = _OptionalField("int", cfg.samples.expected)
        self.expected.setToolTip("Ожидаемое количество образцов (null — определять автоматически)")

        self.debug_masks = QCheckBox("Сохранять отладочные маски")
        self.debug_masks.setChecked(cfg.output.save_debug_masks)

        lay.addRow("DPI сканера:", self.dpi)
        lay.addRow("Масштаб мм/px:", self.mm_per_px)
        lay.addRow("", self.auto_ruler)
        lay.addRow("Ожид. образцов:", self.expected)
        lay.addRow("", self.debug_masks)

        btn = QPushButton("Полный редактор конфигурации…")
        btn.clicked.connect(on_open_editor)
        lay.addRow(btn)

    def apply(self, cfg: Config) -> Config:
        cfg = cfg.model_copy(deep=True)
        cfg.scale.dpi = self.dpi.value()
        cfg.scale.mm_per_px = self.mm_per_px.value()
        cfg.scale.auto_ruler = self.auto_ruler.isChecked()
        cfg.samples.expected = self.expected.value()
        cfg.output.save_debug_masks = self.debug_masks.isChecked()
        return cfg

    def load(self, cfg: Config) -> None:
        self.dpi.setValue(cfg.scale.dpi)
        self.mm_per_px.set_value(cfg.scale.mm_per_px)
        self.auto_ruler.setChecked(cfg.scale.auto_ruler)
        self.expected.set_value(cfg.samples.expected)
        self.debug_masks.setChecked(cfg.output.save_debug_masks)

