from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QToolBar,
    QVBoxLayout,
    QWidget,
    QCheckBox,
)

from .canvas_widget import CanvasWidget
from .types import Tool


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Colin's Power Goo")
        self.resize(1280, 820)

        self.canvas = CanvasWidget(self)

        self._build_actions()
        self._build_menu()
        self._build_toolbar()
        self._build_layout()
        self._connect_signals()
        self._apply_style()
        self._sync_action_state(can_undo=False, can_redo=False)
        self._sync_image_state(has_image=False)

    def _build_actions(self) -> None:
        self.open_action = QAction("Open", self)
        self.open_action.setShortcut("Ctrl+O")
        self.open_action.triggered.connect(self.open_image)

        self.export_action = QAction("Export", self)
        self.export_action.setShortcut("Ctrl+E")
        self.export_action.triggered.connect(self.export_image)

        self.undo_action = QAction("Undo", self)
        self.undo_action.setShortcut("Ctrl+Z")
        self.undo_action.triggered.connect(self.canvas.undo)

        self.redo_action = QAction("Redo", self)
        self.redo_action.setShortcut("Ctrl+Shift+Z")
        self.redo_action.triggered.connect(self.canvas.redo)

        self.reset_action = QAction("Reset", self)
        self.reset_action.setShortcut("Ctrl+R")
        self.reset_action.triggered.connect(self.canvas.reset_mesh)

        self.about_action = QAction("About", self)
        self.about_action.triggered.connect(self.show_about)

        self.exit_action = QAction("Exit", self)
        self.exit_action.setShortcut("Ctrl+Q")
        self.exit_action.triggered.connect(self.close)

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("File")
        file_menu.addAction(self.about_action)
        file_menu.addSeparator()
        file_menu.addAction(self.open_action)
        file_menu.addAction(self.export_action)
        file_menu.addSeparator()
        file_menu.addAction(self.exit_action)

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Main", self)
        toolbar.setMovable(False)
        toolbar.addAction(self.open_action)
        toolbar.addAction(self.export_action)
        toolbar.addSeparator()
        toolbar.addAction(self.undo_action)
        toolbar.addAction(self.redo_action)
        toolbar.addAction(self.reset_action)
        self.addToolBar(toolbar)

    def _build_layout(self) -> None:
        root = QWidget(self)
        self.setCentralWidget(root)

        layout = QHBoxLayout(root)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        left_panel = self._build_left_panel()
        right_panel = self._build_right_panel()

        canvas_frame = QFrame()
        canvas_layout = QVBoxLayout(canvas_frame)
        canvas_layout.setContentsMargins(0, 0, 0, 0)
        canvas_layout.addWidget(self.canvas)

        layout.addWidget(left_panel)
        layout.addWidget(canvas_frame, stretch=1)
        layout.addWidget(right_panel)

    def _build_left_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("toolPanel")
        panel.setFixedWidth(190)

        vbox = QVBoxLayout(panel)
        vbox.setContentsMargins(10, 14, 10, 14)
        vbox.setSpacing(10)

        title = QLabel("GOO TOOLS")
        title.setObjectName("panelTitle")
        vbox.addWidget(title)

        self.tool_group = QButtonGroup(self)
        self.tool_group.setExclusive(True)

        tool_specs = [
            ("Pull", Tool.PULL, "#ff6b6b", "#121826", "1"),
            ("Push", Tool.PUSH, "#f8961e", "#121826", "2"),
            ("Twirl", Tool.TWIRL, "#f9c74f", "#121826", "3"),
            ("Pinch", Tool.PINCH, "#43aa8b", "#ffffff", "4"),
            ("Bulge", Tool.BULGE, "#4d9de0", "#ffffff", "5"),
            ("Freeze", Tool.FREEZE, "#7b61ff", "#ffffff", "6"),
        ]

        self.tool_buttons: dict[Tool, QPushButton] = {}

        for label, tool, color, text_color, shortcut in tool_specs:
            btn = QPushButton(f"{label}  [{shortcut}]")
            btn.setCheckable(True)
            btn.setMinimumHeight(54)
            btn.setStyleSheet(
                "QPushButton {"
                f"background: {color};"
                "border: none;"
                "border-radius: 16px;"
                "font: 700 18px 'Avenir Next';"
                "padding: 8px;"
                f"color: {text_color};"
                "}"
                "QPushButton:checked {"
                "border: 3px solid #17212f;"
                "padding-top: 6px;"
                "padding-bottom: 6px;"
                "}"
            )
            btn.setShortcut(shortcut)
            btn.clicked.connect(lambda checked=False, t=tool: self.select_tool(t))
            self.tool_group.addButton(btn)
            self.tool_buttons[tool] = btn
            vbox.addWidget(btn)

        self.tool_buttons[Tool.PULL].setChecked(True)
        vbox.addStretch(1)
        return panel

    def _build_right_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("controlPanel")
        panel.setFixedWidth(250)

        vbox = QVBoxLayout(panel)
        vbox.setContentsMargins(12, 14, 12, 14)
        vbox.setSpacing(14)

        title = QLabel("BRUSH CONTROLS")
        title.setObjectName("panelTitle")
        vbox.addWidget(title)

        self.size_label = QLabel("Size: 70")
        self.size_slider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(8, 220)
        self.size_slider.setValue(70)
        self.size_slider.valueChanged.connect(self._on_size_changed)

        self.strength_label = QLabel("Strength: 55%")
        self.strength_slider = QSlider(Qt.Orientation.Horizontal)
        self.strength_slider.setRange(1, 100)
        self.strength_slider.setValue(55)
        self.strength_slider.valueChanged.connect(self._on_strength_changed)

        self.show_grid_checkbox = QCheckBox("Show Grid")
        self.show_grid_checkbox.toggled.connect(self.canvas.set_show_grid)

        self.grid_edit_checkbox = QCheckBox("Grid Edit Mode")
        self.grid_edit_checkbox.toggled.connect(self._on_grid_edit_toggled)

        self.twirl_direction_checkbox = QCheckBox("Twirl Counter-Clockwise")
        self.twirl_direction_checkbox.setChecked(True)
        self.twirl_direction_checkbox.toggled.connect(self.canvas.set_twirl_ccw)

        clear_freeze_button = QPushButton("Clear Frozen Points")
        clear_freeze_button.clicked.connect(self.canvas.clear_frozen_points)

        for widget in [
            self.size_label,
            self.size_slider,
            self.strength_label,
            self.strength_slider,
            self.show_grid_checkbox,
            self.grid_edit_checkbox,
            self.twirl_direction_checkbox,
            clear_freeze_button,
        ]:
            vbox.addWidget(widget)

        vbox.addStretch(1)
        return panel

    def _connect_signals(self) -> None:
        self.canvas.history_state_changed.connect(self._sync_action_state)
        self.canvas.image_state_changed.connect(self._sync_image_state)

    def _sync_action_state(self, can_undo: bool, can_redo: bool) -> None:
        self.undo_action.setEnabled(can_undo)
        self.redo_action.setEnabled(can_redo)

    def _sync_image_state(self, has_image: bool) -> None:
        self.export_action.setEnabled(has_image)
        self.reset_action.setEnabled(has_image)

    def _on_size_changed(self, value: int) -> None:
        self.size_label.setText(f"Size: {value}")
        self.canvas.set_brush_size(value)

    def _on_strength_changed(self, value: int) -> None:
        self.strength_label.setText(f"Strength: {value}%")
        self.canvas.set_brush_strength(value)

    def _on_grid_edit_toggled(self, enabled: bool) -> None:
        self.canvas.set_grid_edit_mode(enabled)
        if enabled:
            self.show_grid_checkbox.setChecked(True)

    def select_tool(self, tool: Tool) -> None:
        self.canvas.set_tool(tool)
        self.statusBar().showMessage(f"Selected tool: {tool.value.capitalize()}", 1500)

    def show_about(self) -> None:
        QMessageBox.information(
            self,
            "About Colin's Power Goo",
            "Colin's Power Goo\n\n"
            "Playful image warping app using a deformable mesh engine.\n"
            "MVP: pull, push, twirl, pinch, bulge, freeze, grid editing, and export.",
        )

    def open_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Image",
            "",
            "Images (*.png *.jpg *.jpeg *.bmp)",
        )
        if not path:
            return

        if not self.canvas.load_image(path):
            QMessageBox.warning(self, "Open Failed", "Could not open selected image.")
            return

        self.statusBar().showMessage(f"Loaded: {Path(path).name}", 3000)

    def export_image(self) -> None:
        if not self.canvas.has_image:
            return

        resolution, ok = QInputDialog.getItem(
            self,
            "Export Resolution",
            "Choose export resolution:",
            ["Original resolution", "Canvas resolution"],
            0,
            False,
        )
        if not ok:
            return

        path, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export Image",
            "goo-export.png",
            "PNG (*.png);;JPEG (*.jpg *.jpeg)",
        )
        if not path:
            return

        suffix = Path(path).suffix.lower()
        if "PNG" in selected_filter and suffix == "":
            path += ".png"
        elif "JPEG" in selected_filter and suffix == "":
            path += ".jpg"

        use_original = resolution.startswith("Original")
        success = self.canvas.export_image(path, use_original_resolution=use_original)
        if success:
            self.statusBar().showMessage(f"Exported: {Path(path).name}", 3500)
        else:
            QMessageBox.warning(self, "Export Failed", "Could not export image.")

    def _apply_style(self) -> None:
        self.setStyleSheet(
            "QMainWindow { background: #edf2ff; }"
            "QMenuBar { background: #dce7ff; font: 600 15px 'Avenir Next'; }"
            "QToolBar { background: #cadcff; border: none; spacing: 8px; }"
            "QToolButton { font: 700 14px 'Avenir Next'; padding: 8px; }"
            "QFrame#toolPanel, QFrame#controlPanel {"
            "background: #fff8e8;"
            "border: 2px solid #ffd166;"
            "border-radius: 18px;"
            "}"
            "QLabel#panelTitle { font: 800 16px 'Avenir Next'; color: #1d3557; }"
            "QLabel { font: 600 14px 'Avenir Next'; color: #25364f; }"
            "QCheckBox { font: 600 14px 'Avenir Next'; color: #223; }"
            "QSlider::groove:horizontal { height: 8px; background: #d7dff2; border-radius: 4px; }"
            "QSlider::handle:horizontal { width: 16px; margin: -5px 0; border-radius: 8px; background: #1d7ddc; }"
            "QPushButton {"
            "font: 700 14px 'Avenir Next';"
            "padding: 8px 10px;"
            "border-radius: 12px;"
            "border: none;"
            "background: #ffd166;"
            "color: #1e1e2f;"
            "}"
            "QPushButton:hover { background: #ffbf3f; }"
        )
