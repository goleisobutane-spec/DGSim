"""
Professional Seal Configuration Simulator GUI
Multi-Stage Flow Model
Complete implementation with all features
"""

import sys
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QLineEdit, QComboBox, QPushButton, QGroupBox, QFormLayout, QScrollArea, 
    QFrame, QMessageBox, QDialog, QTableWidget, QTableWidgetItem, QListWidget, 
    QSplitter, QAbstractItemView, QHeaderView, QTextEdit, QCheckBox, QSpinBox,
    QMenuBar, QMenu, QAction, QFileDialog, QStatusBar, QToolBar
)
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtCore import Qt, QTimer, QSize
import json
import numpy as np
from datetime import datetime
try:
    # Try to load obfuscated version (for distribution)
    from dist.seal_simulator import SingleSealSimulator
except ImportError:
    # Fallback to original (for development)
    from seal_simulator import SingleSealSimulator
import matplotlib
matplotlib.use('Qt5Agg')  # Use Qt5 backend
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure


try:
    from thermo import Mixture
    THERMO_AVAILABLE = True
except ImportError:
    THERMO_AVAILABLE = False
    print("Warning: 'thermo' library not available.")

DEFAULT_COMPONENTS = [
    "Methane", "Ethane", "Propane", "n-Butane", "i-Butane", "n-Pentane", 
    "i-Pentane", "n-Hexane", "n-Heptane", "n-Octane", "Nitrogen", "Carbon dioxide",
    "Hydrogen sulfide", "Water", "Helium", "Argon", "Oxygen", "Carbon monoxide",
    "Hydrogen", "Ammonia", "Sulfur dioxide", "Chlorine", "Ethylene", "Propylene"
]

DEFAULT_CONFIG = {
    'process_gas': {
        'components': ['Methane', 'Ethane', 'Nitrogen'],
        'fractions': [0.70, 0.20, 0.10],
        'pressure': 15.0,
        'pressure_unit': 'bar',
        'temperature': 40.0,
        'temperature_unit': '°C'
    },
    'seal_gas': {
        'components': ['Methane', 'Ethane', 'Nitrogen'],
        'fractions': [0.70, 0.20, 0.10],
        'pressure': 15.1,
        'pressure_unit': 'bar',
        'temperature': 40.0,
        'temperature_unit': '°C'
    },
    'volumes': {
        'unit': 'L',
        'seal_cavity_1': 2.0,
        'annulus_1': 1.0,
        'vent_1': 0.5
    },
    'geometry': {
        'seal_1': {
            'gap': 10.0,
            'gap_unit': 'μm',
            'diameter': 150.0,
            'width': 15.0
        }
    },
    'flow_paths': {
        'num_inlet_ports': 1,
        'use_multistage_inlet': True,
        'inlet_stage1': {
            'width': 0.491,
            'width_unit': 'in',
            'length': 0.5,
            'length_unit': 'in',
            'equiv_dia': 0.712
        },
        'inlet_stage2': {
            'num_holes': 18,
            'hole_dia': 0.3346,
            'hole_dia_unit': 'in',
            'hole_depth': 0.25,
            'hole_depth_unit': 'in',
            'Cd': 0.62,
            'equiv_dia': 1.4198
        },
        'lab_shaft_od': 150.0,
        'lab_shaft_od_unit': 'mm',
        'lab_clearance': 0.3,
        'lab_clearance_unit': 'mm',
        'lab_length': 50.0,
        'lab_length_unit': 'mm',
        'lab_teeth': 10,
        'num_vent_orifices': 1,
        'use_multistage_vent': True,
        'vent_stage1': {
            'num_holes': 1,
            'hole_dia': 0.280,
            'hole_dia_unit': 'in',
            'hole_depth': 0.20,
            'hole_depth_unit': 'in',
            'Cd': 0.62,
            'equiv_dia': 0.974
        },
        'vent_stage2': {
            'width': 0.350,
            'width_unit': 'in',
            'length': 0.4,
            'length_unit': 'in',
            'equiv_dia': 0.580
        }
    },
    'initial_conditions': {
        'P_cavity': 10.0,
        'P_cavity_unit': 'bar',
        'T_cavity': 30.0,
        'T_cavity_unit': '°C',
        'P_annulus': 5.0,
        'P_annulus_unit': 'bar',
        'T_annulus': 28.0,
        'T_annulus_unit': '°C',
        'P_vent': 2.0,
        'P_vent_unit': 'bar',
        'T_vent': 25.0,
        'T_vent_unit': '°C'
    },
    'psv_config': {
        'enabled': False
    },
    'valve_config': {
        'enabled': False
    },
    'simulation_params': {
        'unit': 's',
        'dt': '0.0000001',
        'rt': '0.001',
        'tt': '100.0'
    }
}

# ============================================================================
# SETUP DIALOG
# ============================================================================

class SetupDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Simulation Parameters")
        self.setFixedSize(450, 380)  # ← CHANGED: Made taller for fidelity
        
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(20, 20, 20, 20)
        
        title = QLabel("Simulation Parameters")
        title.setStyleSheet("font-size: 14px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)
        
        form = QFormLayout()
        form.setSpacing(10)
        
        self.unit_combo = QComboBox()
        self.unit_combo.addItems(["s", "min", "hr"])
        form.addRow("Time Unit:", self.unit_combo)
        
        self.dt_edit = QLineEdit()
        form.addRow("Δt (Differential Time):", self.dt_edit)
        
        self.rt_edit = QLineEdit()
        form.addRow("RT (Result Time):", self.rt_edit)
        
        self.tt_edit = QLineEdit()
        form.addRow("Total Time:", self.tt_edit)
        
        # 🔥 NEW: Fidelity Setting (mgole1031 - 2025-10-19 11:42:45 UTC)
        self.fidelity_combo = QComboBox()
        self.fidelity_combo.addItems(['High', 'Optimal High', 'Optimal', 'Very Low'])
        self.fidelity_combo.setCurrentText('Optimal')  # Default
        self.fidelity_combo.setToolTip(
            "High: Every step (slow, 100% accurate)\n"
            "Optimal High: Every 50 steps (moderate, more accurate)\n"
            "Low: Every 100 steps (fast, accurate) ✓ RECOMMENDED\n"
            "Very Low: Every 500 steps (very fast, Less accurate)"
        )
        self.fidelity_combo.currentTextChanged.connect(self.on_fidelity_changed)
        form.addRow("Fidelity:", self.fidelity_combo)
        
        layout.addLayout(form)
        
        # 🔥 NEW: Fidelity info label
        self.fidelity_info = QLabel()
        self.fidelity_info.setWordWrap(True)
        self.fidelity_info.setStyleSheet(
            "background-color: #f0f0f0; "
            "padding: 8px; "
            "border-radius: 3px; "
            "font-size: 9pt; "
            "color: #555;"
        )
        layout.addWidget(self.fidelity_info)
        
        layout.addSpacing(10)
        
        btn_layout = QHBoxLayout()
        ok_btn = QPushButton("Apply")
        ok_btn.clicked.connect(self.accept_with_warning)  # ← CHANGED: Added warning
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)
        
        self.setLayout(layout)
        
        # Initialize fidelity info
        self.on_fidelity_changed('Low')
    
    # 🔥 NEW: Fidelity change handler
    def on_fidelity_changed(self, fidelity):
        """Update info when fidelity changes"""
        info_text = {
            'High': "⚠️ Updates every step. Perfect accuracy but VERY SLOW (~100 steps/s).",
            'Medium': "✓ Updates every 50 steps. Excellent accuracy, moderate speed (~3,500 steps/s).",
            'Low': "✓ Updates every 100 steps. Great accuracy, fast speed (~7,000 steps/s). RECOMMENDED",
            'Very Low': "⚠️ Updates every 500 steps. Good for quick screening (~12,000 steps/s)."
        }
        
        self.fidelity_info.setText(info_text.get(fidelity, ''))
    
    def accept_with_warning(self):
        """Show warnings for extreme fidelities (PROPERLY FIXED!)"""
        from PyQt5.QtWidgets import QMessageBox
        
        fidelity = self.fidelity_combo.currentText()
        
        # Validate inputs FIRST
        try:
            dt_val = float(self.dt_edit.text())
            rt_val = float(self.rt_edit.text())
            tt_val = float(self.tt_edit.text())
        except ValueError:
            QMessageBox.critical(self, "Invalid Input", "Please enter valid numeric values.")
            return  # Keep dialog open
        
        # Check for High fidelity warning
        if fidelity == 'High':
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowTitle("High Fidelity Warning")
            msg.setText("<b>High fidelity will be VERY SLOW!</b>")
            msg.setInformativeText(
                "Your simulation may take 100x longer.<br>"
                "For 100s simulation with dt=0.01s:<br>"
                "• High: ~2 hours<br>"
                "• Low: ~1 minute<br><br>"
                "Continue with High fidelity?"
            )
            msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            msg.setDefaultButton(QMessageBox.No)
            
            # Show warning and wait for response
            result = msg.exec_()
            
            if result == QMessageBox.No:
                # User cancelled - stay on dialog
                return
            # User said Yes - continue below
        
        # Check for Very Low fidelity warning
        elif fidelity == 'Very Low':
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowTitle("Very Low Fidelity Warning")
            msg.setText("<b>Very low fidelity reduces accuracy!</b>")
            msg.setInformativeText(
                "Results may differ by ~2% from high fidelity.<br>"
                "Use only for preliminary studies!<br><br>"
                "Continue with Very Low fidelity?"
            )
            msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            msg.setDefaultButton(QMessageBox.No)
            
            # Show warning and wait for response
            result = msg.exec_()
            
            if result == QMessageBox.No:
                # User cancelled - stay on dialog
                return
            # User said Yes - continue below
        
        # 🔥 ALL VALIDATIONS PASSED - ACCEPT THE DIALOG!
        print(f"[DEBUG mgole1031] Accepting dialog with fidelity = {fidelity}")
        super().accept()  # Use super() to ensure proper dialog closing
    def get_values(self):
        return {
            "unit": self.unit_combo.currentText(),
            "dt": self.dt_edit.text(),
            "rt": self.rt_edit.text(),
            "tt": self.tt_edit.text(),
            "fidelity": self.fidelity_combo.currentText()  # ← ADDED: Fidelity value
        }
# ============================================================================
# GAS MIXTURE WIDGET
# ============================================================================

class GasMixtureWidget(QWidget):
    def __init__(self, components, name, parent=None):
        super().__init__(parent)
        self.all_components = components
        self.name = name
        self.selected_components = []
        self.initUI()

    def initUI(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)
        
        title = QLabel(f"{self.name} Composition")
        title.setStyleSheet("font-size: 13px; font-weight: bold; color: #2c3e50;")
        main_layout.addWidget(title)
        
        splitter = QSplitter(Qt.Horizontal)
        
        left_panel = QWidget()
        left_layout = QVBoxLayout()
        left_layout.addWidget(QLabel("Selected Components"))
        self.selected_table = QTableWidget()
        self.selected_table.setColumnCount(2)
        self.selected_table.setHorizontalHeaderLabels(["Component", "Mole Fraction"])
        self.selected_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.selected_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.selected_table.setMinimumHeight(150)
        left_layout.addWidget(self.selected_table)
        
        remove_btn = QPushButton("Remove Component")
        remove_btn.clicked.connect(self.remove_component)
        left_layout.addWidget(remove_btn)
        left_panel.setLayout(left_layout)
        splitter.addWidget(left_panel)
        
        right_panel = QWidget()
        right_layout = QVBoxLayout()
        right_layout.addWidget(QLabel("Available Components"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search...")
        self.search_input.textChanged.connect(self.filter_components)
        right_layout.addWidget(self.search_input)
        self.available_list = QListWidget()
        self.available_list.addItems(self.all_components)
        self.available_list.setMinimumHeight(150)
        right_layout.addWidget(self.available_list)
        
        add_btn = QPushButton("Add Component")
        add_btn.clicked.connect(self.add_component)
        right_layout.addWidget(add_btn)
        right_panel.setLayout(right_layout)
        splitter.addWidget(right_panel)
        
        splitter.setSizes([400, 250])
        main_layout.addWidget(splitter)
        
        pt_frame = QFrame()
        pt_layout = QHBoxLayout(pt_frame)
        
        pt_layout.addWidget(QLabel("Pressure:"))
        self.pressure_input = QLineEdit()
        pt_layout.addWidget(self.pressure_input)
        
        self.press_unit = QComboBox()
        self.press_unit.addItems(["bar", "kPa", "MPa", "psi"])
        pt_layout.addWidget(self.press_unit)
        
        pt_layout.addWidget(QLabel("Temperature:"))
        self.temp_input = QLineEdit()
        pt_layout.addWidget(self.temp_input)
        
        self.temp_unit = QComboBox()
        self.temp_unit.addItems(["°C", "K", "°F"])
        pt_layout.addWidget(self.temp_unit)
        
        if THERMO_AVAILABLE:
            prop_btn = QPushButton("Calculate Properties")
            prop_btn.clicked.connect(self.show_properties)
            pt_layout.addWidget(prop_btn)
        
        main_layout.addWidget(pt_frame)
        
        if THERMO_AVAILABLE:
            self.prop_frame = QFrame()
            self.prop_layout = QVBoxLayout(self.prop_frame)
            self.prop_label = QLabel("<i>Calculate properties to see results</i>")
            self.prop_label.setAlignment(Qt.AlignCenter)
            self.prop_layout.addWidget(self.prop_label)
            main_layout.addWidget(self.prop_frame)
        
        self.setLayout(main_layout)

    def filter_components(self):
        search_text = self.search_input.text().lower()
        self.available_list.clear()
        for comp in self.all_components:
            if search_text in comp.lower() and comp not in self.selected_components:
                self.available_list.addItem(comp)

    def add_component(self):
        selected_item = self.available_list.currentItem()
        if not selected_item:
            return
        comp = selected_item.text()
        if comp in self.selected_components:
            return
        
        self.selected_components.append(comp)
        row_position = self.selected_table.rowCount()
        self.selected_table.insertRow(row_position)
        name_item = QTableWidgetItem(comp)
        name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
        fraction_item = QTableWidgetItem("0.0")
        self.selected_table.setItem(row_position, 0, name_item)
        self.selected_table.setItem(row_position, 1, fraction_item)
        self.filter_components()

    def remove_component(self):
        selected_row = self.selected_table.currentRow()
        if selected_row < 0:
            return
        comp = self.selected_table.item(selected_row, 0).text()
        self.selected_components.remove(comp)
        self.selected_table.removeRow(selected_row)
        self.filter_components()

    def get_composition(self):
        comps, fractions = [], []
        for row in range(self.selected_table.rowCount()):
            try:
                comps.append(self.selected_table.item(row, 0).text())
                fractions.append(float(self.selected_table.item(row, 1).text()))
            except (ValueError, AttributeError):
                return None, None
        return comps, fractions

    def get_PT(self):
        try:
            P = float(self.pressure_input.text())
            T = float(self.temp_input.text())
            P_unit = self.press_unit.currentText()
            T_unit = self.temp_unit.currentText()
            return P, T, P_unit, T_unit
        except (ValueError, TypeError):
            return None, None, None, None

    def show_properties(self):
        if not THERMO_AVAILABLE:
            return
        comps, fractions = self.get_composition()
        if not comps or None in fractions:
            QMessageBox.warning(self, "Input Error", "Please add components and enter valid mole fractions.")
            return
        P, T, P_unit, T_unit = self.get_PT()
        if P is None or T is None:
            QMessageBox.warning(self, "Input Error", "Please enter valid pressure and temperature.")
            return
        pressure_map = {"bar": 1e5, "kPa": 1e3, "MPa": 1e6, "psi": 6894.76}
        P_SI = P * pressure_map.get(P_unit, 1.0)
        if T_unit == "°C":
            T_SI = T + 273.15
        elif T_unit == "°F":
            T_SI = (T - 32) * 5/9 + 273.15
        else:
            T_SI = T
        try:
            mix = Mixture(comps, zs=fractions, T=T_SI, P=P_SI)
            for i in reversed(range(self.prop_layout.count())):
                self.prop_layout.itemAt(i).widget().setParent(None)
            props_text = f"Viscosity: {mix.mu:.4e} Pa·s | Density: {mix.rho:.2f} kg/m³ | Z: {mix.Z:.4f} | MW: {mix.MW:.2f} g/mol"
            result_label = QLabel(props_text)
            result_label.setStyleSheet("color: #2e7d32; font-size: 11px;")
            self.prop_layout.addWidget(result_label)
        except Exception as e:
            QMessageBox.critical(self, "Calculation Error", f"Could not calculate properties:\n{str(e)}")
    
    def get_data(self):
        comps, fractions = self.get_composition()
        P, T, P_unit, T_unit = self.get_PT()
        return {
            "name": self.name,
            "components": comps,
            "mole_fractions": fractions,
            "pressure": P,
            "pressure_unit": P_unit,
            "temperature": T,
            "temperature_unit": T_unit
        }

# ============================================================================
# MAIN WINDOW
# ============================================================================

class SealConfigWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Seal Configuration Simulator - Professional Multi-Stage Edition")
        self.setMinimumSize(1400, 900)
        
        self.seal_type = "Single"
        self.setup_values = DEFAULT_CONFIG['simulation_params'].copy()
        self.current_scenario = "Healthy"
        self.baseline_data = None
        self.baseline_available = False
        self.last_result = None
        
        self.simulation_data = {
            "seal_type": "Single",
            "gas_compositions": {},
            "volumes": {},
            "geometries": {},
            "flow_paths": {},
            "initial_conditions": {},
            "simulation_params": self.setup_values,
            "psv_config": {},
            "valve_config": {},
            "logs": [],
            "results": []
        }
        
        self.simulator = SingleSealSimulator()
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_from_simulation)
        self.update_timer.setInterval(100)
        
        self.volume_inputs = {}
        self.geometry_inputs = {}
        self.flow_inputs = {}
        self.init_inputs = {}
        self.psv_inputs = {}
        self.valve_inputs = {}
        
        # Multi-stage calculation storage
        self.inlet_stage1_equiv_dia = 0.0
        self.inlet_stage2_equiv_dia = 0.0
        self.inlet_overall_equiv_dia = 0.0
        self.vent_stage1_equiv_dia = 0.0
        self.vent_stage2_equiv_dia = 0.0
        self.vent_overall_equiv_dia = 0.0
        
        self.initUI()
        self.apply_professional_styles()
        
        QTimer.singleShot(100, self.load_default_values)

    def initUI(self):
        # Menu Bar
        menubar = self.menuBar()
        
        file_menu = menubar.addMenu("File")
        
        new_action = QAction("New Configuration", self)
        new_action.setShortcut("Ctrl+N")
        new_action.triggered.connect(self.new_configuration)
        file_menu.addAction(new_action)
        
        open_action = QAction("Open Configuration...", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.open_configuration)
        file_menu.addAction(open_action)
        
        save_action = QAction("Save Configuration", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self.save_configuration)
        file_menu.addAction(save_action)
        
        save_as_action = QAction("Save Configuration As...", self)
        save_as_action.setShortcut("Ctrl+Shift+S")
        save_as_action.triggered.connect(self.save_configuration_as)
        file_menu.addAction(save_as_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("Exit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        edit_menu = menubar.addMenu("Edit")
        view_menu = menubar.addMenu("View")
        
        start_menu = menubar.addMenu("Start")
        
        init_action = QAction("Initialize", self)
        init_action.triggered.connect(self.initialize_system)
        start_menu.addAction(init_action)
        
        start_action = QAction("Start Simulation", self)
        start_action.triggered.connect(self.start_simulation)
        start_menu.addAction(start_action)
        
        stop_action = QAction("Stop Simulation", self)
        stop_action.triggered.connect(self.stop_simulation)
        start_menu.addAction(stop_action)
        
        reset_action = QAction("Reset", self)
        reset_action.triggered.connect(self.reset_simulation)
        start_menu.addAction(reset_action)
        
        results_menu = menubar.addMenu("Results")
        
        export_csv_action = QAction("Export to CSV...", self)
        export_csv_action.triggered.connect(self.export_results_csv)
        results_menu.addAction(export_csv_action)
        
        load_last_action = QAction("Load Last as Initial Conditions", self)
        load_last_action.triggered.connect(self.load_last_results)
        results_menu.addAction(load_last_action)
        
        window_menu = menubar.addMenu("Window")
        help_menu = menubar.addMenu("Help")
        
        about_action = QAction("About", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)
        
        # Toolbar
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(32, 32))
        self.addToolBar(toolbar)
        
        start_btn = QPushButton("▶ Start")
        start_btn.setFixedSize(80, 50)
        start_btn.clicked.connect(self.start_simulation)
        toolbar.addWidget(start_btn)
        
        stop_btn = QPushButton("■ Stop")
        stop_btn.setFixedSize(80, 50)
        stop_btn.clicked.connect(self.stop_simulation)
        toolbar.addWidget(stop_btn)
        
        pause_btn = QPushButton("⏸ Pause")
        pause_btn.setFixedSize(80, 50)
        toolbar.addWidget(pause_btn)
        
        reset_btn = QPushButton("↻ Reset")
        reset_btn.setFixedSize(80, 50)
        reset_btn.clicked.connect(self.reset_simulation)
        toolbar.addWidget(reset_btn)
        
        toolbar.addSeparator()
        
        init_btn = QPushButton("⚡ Init")
        init_btn.setFixedSize(80, 50)
        init_btn.clicked.connect(self.initialize_system)
        toolbar.addWidget(init_btn)
        
        setup_btn = QPushButton("⚙ Setup")
        setup_btn.setFixedSize(80, 50)
        setup_btn.clicked.connect(self.show_setup_dialog)
        toolbar.addWidget(setup_btn)
        
        toolbar.addSeparator()
        
        toolbar.addWidget(QLabel("  Scenario:"))
        self.scenario_combo = QComboBox()
        self.scenario_combo.addItems(["Healthy Operation", "Seal Failure", "Vent Blockage"])
        self.scenario_combo.setFixedWidth(150)
        self.scenario_combo.currentIndexChanged.connect(self.on_scenario_changed)
        toolbar.addWidget(self.scenario_combo)
        
        self.scenario_indicator = QLabel("  Mode: HEALTHY  ")
        self.scenario_indicator.setStyleSheet("background: #4caf50; color: white; padding: 5px 10px; border-radius: 3px; font-weight: bold;")
        toolbar.addWidget(self.scenario_indicator)
        
        toolbar.addWidget(QLabel("  "))
        self.baseline_indicator = QLabel("Baseline: Not Available")
        self.baseline_indicator.setStyleSheet("background: #ff9800; color: white; padding: 5px 10px; border-radius: 3px;")
        toolbar.addWidget(self.baseline_indicator)
        
        # Central Widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # Left Navigation Panel
        nav_panel = QFrame()
        nav_panel.setFrameShape(QFrame.StyledPanel)
        nav_panel.setFixedWidth(150)
        nav_panel.setStyleSheet("background: #f5f5f5; border-right: 1px solid #ddd;")
        
        nav_layout = QVBoxLayout(nav_panel)
        nav_layout.setContentsMargins(5, 10, 5, 10)
        nav_layout.setSpacing(2)
        
        nav_title = QLabel("Navigation")
        nav_title.setStyleSheet("font-weight: bold; color: #555; padding: 5px;")
        nav_layout.addWidget(nav_title)
        
        self.tab_names = ["Seal Type", "Gas Compositions", "Volumes", "Seal Geometry", "Flow Paths", "Vent Properties", "Initial Conditions", "Simulation", "Logs", "Results", "Graphs"]
        self.tab_buttons = []
        
        for i, name in enumerate(self.tab_names):
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.setMinimumHeight(35)
            btn.setStyleSheet("""
                QPushButton {
                    text-align: left;
                    padding-left: 10px;
                    border: none;
                    background: transparent;
                }
                QPushButton:hover {
                    background: #e0e0e0;
                }
                QPushButton:checked {
                    background: #1976d2;
                    color: white;
                    font-weight: bold;
                }
            """)
            btn.clicked.connect(lambda checked, idx=i: self.show_tab(idx))
            self.tab_buttons.append(btn)
            nav_layout.addWidget(btn)
        
        nav_layout.addStretch()
        main_layout.addWidget(nav_panel)
        
        # Main Content Area
        self.sections = [
            self.build_seal_type_section(),
            self.build_gas_compositions_section(),
            self.build_volumes_section(),
            self.build_geometry_section(),
            self.build_flow_section(),
            self.build_vent_properties_section(),
            self.build_init_section(),
            self.build_sim_section(),
            self.build_logs_section(),
            self.build_results_section(),
            self.build_graphs_section()
        ]
        
        self.section_container = QVBoxLayout()
        self.section_container.setContentsMargins(0, 0, 0, 0)
        self.section_container.addWidget(self.sections[0])
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll_content = QWidget()
        scroll_content.setLayout(self.section_container)
        scroll.setWidget(scroll_content)
        
        main_layout.addWidget(scroll, 1)
        
        # Status Bar
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        self.statusBar.showMessage("Ready - Multi-Stage Flow Model Active")
        
        self.tab_buttons[0].setChecked(True)

    def apply_professional_styles(self):
        self.setStyleSheet("""
            QMainWindow {
                background: white;
            }
            QWidget {
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 11px;
            }
            QGroupBox {
                border: 1px solid #ddd;
                border-radius: 4px;
                margin-top: 10px;
                padding-top: 10px;
                background: white;
                font-weight: bold;
                color: #333;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QLabel {
                color: #333;
            }
            QLineEdit, QComboBox, QSpinBox {
                border: 1px solid #ccc;
                border-radius: 3px;
                padding: 4px 6px;
                background: white;
            }
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
                border: 1px solid #1976d2;
            }
            QPushButton {
                background: #f5f5f5;
                border: 1px solid #ccc;
                border-radius: 3px;
                padding: 5px 15px;
                color: #333;
            }
            QPushButton:hover {
                background: #e0e0e0;
                border: 1px solid #999;
            }
            QPushButton:pressed {
                background: #d0d0d0;
            }
            QTableWidget {
                border: 1px solid #ddd;
                gridline-color: #e0e0e0;
                background: white;
            }
            QHeaderView::section {
                background: #f0f0f0;
                border: none;
                border-right: 1px solid #ddd;
                border-bottom: 1px solid #ddd;
                padding: 4px;
                font-weight: bold;
            }
            QTextEdit {
                border: 1px solid #ddd;
                background: white;
                font-family: 'Courier New', monospace;
            }
            QMenuBar {
                background: #f5f5f5;
                border-bottom: 1px solid #ddd;
            }
            QMenuBar::item {
                padding: 4px 10px;
            }
            QMenuBar::item:selected {
                background: #e0e0e0;
            }
            QToolBar {
                background: #f5f5f5;
                border-bottom: 1px solid #ddd;
                spacing: 5px;
                padding: 5px;
            }
            QStatusBar {
                background: #f5f5f5;
                border-top: 1px solid #ddd;
            }
        """)

    def show_tab(self, idx):
        """
        Switch tabs and optimize rendering
        Author: mgole1031
        Date: 2025-10-19 14:30:19 UTC
        """
        
        # Hide current section
        for i in reversed(range(self.section_container.count())):
            widget = self.section_container.itemAt(i).widget()
            if widget:
                self.section_container.removeWidget(widget)
                widget.setParent(None)
        
        # Show new section
        self.section_container.addWidget(self.sections[idx])
        
        # ===== OPTIMIZE: Only update graph when Graphs tab is visible =====
        if idx == 10 and hasattr(self, 'graph_canvas'):  # Assuming Graphs is tab index 10
            # Refresh graph info when switching to Graphs tab
            if hasattr(self, 'results_table') and self.results_table.rowCount() > 0:
                self.graph_info_label.setText("Graph ready! Select property and location to plot.")
                self.graph_info_label.setStyleSheet("color: #2196f3; font-weight: bold;")
            else:
                self.graph_info_label.setText("No data available. Run a simulation first.")
                self.graph_info_label.setStyleSheet("color: #666; font-style: italic;")
    # ========================================================================
    # FILE OPERATIONS
    # ========================================================================
    
    def new_configuration(self):
        reply = QMessageBox.question(self, "New Configuration",
            "Create new configuration? Unsaved changes will be lost.",
            QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.load_default_values()
            self.statusBar.showMessage("New configuration created")
    
    def open_configuration(self):
        """Open configuration from .dgss file"""
        filename, _ = QFileDialog.getOpenFileName(
            self, 
            "Open Configuration", 
            "",
            "Dry Gas Seal Simulator Files (*.dgss);;All Files (*)"  # .dgss filter
        )
        
        if filename:
            try:
                with open(filename, 'r') as f:
                    config = json.load(f)
                
                # Verify it's a DGSS file
                if config.get('file_format') != 'DGSS':
                    reply = QMessageBox.question(
                        self, 
                        "Unknown Format",
                        "This file may not be a valid DGSS configuration.\n\nLoad anyway?",
                        QMessageBox.Yes | QMessageBox.No
                    )
                    if reply == QMessageBox.No:
                        return
                
                # Load the configuration
                self.load_configuration_from_dict(config)
                self.current_file = filename
                self.statusBar.showMessage(f"Opened: {filename}")
                self.add_log(f"✓ Configuration loaded from {filename}")
                
            except Exception as e:
                QMessageBox.critical(self, "Open Error", 
                    f"Failed to open file:\n\n{str(e)}")
                self.add_log(f"✗ ERROR opening file: {e}")
    
    def save_configuration(self):
        if not hasattr(self, 'current_file') or not self.current_file:
            self.save_configuration_as()
        else:
            self.save_config_to_file(self.current_file)
    
    def save_configuration_as(self):
        """Save configuration with .dgss extension"""
        filename, _ = QFileDialog.getSaveFileName(
            self, 
            "Save Configuration", 
            "untitled.dgss",  # Default filename
            "Dry Gas Seal Simulator Files (*.dgss);;All Files (*)"  # .dgss filter
        )
        
        if filename:
            self.current_file = filename
            self.save_config_to_file(filename)

    def save_config_to_file(self, filename):
        """
        Save COMPLETE configuration to .dgss file
        Author: mgole1031
        Date: 2025-10-19 13:50:57 UTC
        Extension: .dgss (Dry Gas Seal Simulator)
        """
        try:
            # Ensure .dgss extension
            if not filename.endswith('.dgss'):
                filename = filename.rsplit('.', 1)[0] + '.dgss'
            
            self.add_log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            self.add_log(f"💾 Saving configuration to: {filename}")
            
            # Save current gas compositions
            self.save_gas_compositions()
            
            # Build COMPLETE configuration
            config = {
                # ===== METADATA =====
                'file_format': 'DGSS',
                'version': '1.0',
                'created_by': 'mgole1031',
                'created_date': datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                'application': 'Dry Gas Seal Simulator',
                
                # ===== SEAL CONFIGURATION =====
                'seal_type': self.seal_type,
                
                # ===== GAS COMPOSITIONS =====
                'gas_compositions': self.simulation_data.get('gas_compositions', {}),
                
                # ===== VOLUMES =====
                'volumes': self.collect_volumes(),
                
                # ===== GEOMETRY =====
                'geometry': self.collect_geometry(),
                
                # ===== FLOW PATHS (COMPLETE) =====
                'flow_paths': self.collect_flow_paths(),
                
                # ===== INITIAL CONDITIONS =====
                'initial_conditions': self.collect_initial_conditions(),
                
                # ===== SIMULATION PARAMETERS (dt, rt, tt, fidelity) =====
                'simulation_params': {
                    'unit': self.setup_params.get('simulation_params', {}).get('unit', 's') if hasattr(self, 'setup_params') else self.setup_values.get('unit', 's'),
                    'dt': self.setup_params.get('simulation_params', {}).get('dt', '0.01') if hasattr(self, 'setup_params') else self.setup_values.get('dt', '0.01'),
                    'rt': self.setup_params.get('simulation_params', {}).get('rt', '0.1') if hasattr(self, 'setup_params') else self.setup_values.get('rt', '0.1'),
                    'tt': self.setup_params.get('simulation_params', {}).get('tt', '100.0') if hasattr(self, 'setup_params') else self.setup_values.get('tt', '100.0'),
                },
                'fidelity': self.setup_params.get('fidelity', 'Low') if hasattr(self, 'setup_params') else 'Low',
                
                # ===== PSV CONFIGURATION (COMPLETE) =====
                'psv_config': self.collect_psv_config(),
                
                # ===== VALVE CONFIGURATION (COMPLETE) =====
                'valve_config': self.collect_valve_config(),
                
                # ===== SCENARIO =====
                'scenario': self.current_scenario,
                
                # ===== BASELINE DATA =====
                'baseline_data': self.baseline_data if hasattr(self, 'baseline_data') else None,
                'baseline_available': self.baseline_available if hasattr(self, 'baseline_available') else False,
            }
            
            # Save to file with pretty formatting
            with open(filename, 'w') as f:
                json.dump(config, f, indent=2)
            
            # Log what was saved
            self.add_log("✓ Configuration saved successfully!")
            self.add_log(f"  File: {filename}")
            self.add_log(f"  Seal Type: {config['seal_type']}")
            self.add_log(f"  Fidelity: {config['fidelity']}")
            self.add_log(f"  dt={config['simulation_params']['dt']}, rt={config['simulation_params']['rt']}, tt={config['simulation_params']['tt']}")
            self.add_log(f"  PSV Enabled: {config['psv_config'].get('enabled', False)}")
            self.add_log(f"  Valve Enabled: {config['valve_config'].get('enabled', False)}")
            if config['valve_config'].get('enabled'):
                self.add_log(f"  Valve Type: {config['valve_config'].get('type', 'None')}")
            self.add_log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            
            self.statusBar.showMessage(f"Configuration saved: {filename}")
            
            QMessageBox.information(self, "Saved", 
                f"Configuration saved successfully!\n\n"
                f"File: {filename}\n"
                f"Format: .dgss (Dry Gas Seal Simulator)\n\n"
                f"Includes:\n"
                f"✓ All parameters\n"
                f"✓ PSV settings\n"
                f"✓ Valve configuration\n"
                f"✓ Fidelity: {config['fidelity']}\n"
                f"✓ Simulation: dt={config['simulation_params']['dt']}s")
            
        except Exception as e:
            self.add_log(f"✗ ERROR saving configuration: {e}")
            import traceback
            self.add_log(traceback.format_exc())
            QMessageBox.critical(self, "Save Error", 
                f"Failed to save configuration:\n\n{str(e)}")


    def load_configuration_from_dict(self, config):
        """
        Load configuration from dictionary and populate ALL fields
        Author: mgole1031
        Date: 2025-10-19 13:44:20 UTC
        """
        
        self.add_log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        self.add_log("📂 Loading configuration from file...")
        
        try:
            # ===== 1. LOAD SEAL TYPE =====
            if 'seal_type' in config:
                self.seal_type = config['seal_type']
                if hasattr(self, 'seal_type_combo'):
                    self.seal_type_combo.setCurrentText(config['seal_type'])
                self.add_log(f"✓ Seal Type: {config['seal_type']}")
            
            # ===== 2. LOAD GAS COMPOSITIONS =====
            if 'gas_compositions' in config:
                gas_data = config['gas_compositions']
                
                # Load Process Gas
                if 'process_gas' in gas_data and hasattr(self, 'process_gas_widget'):
                    self._load_gas_widget(self.process_gas_widget, gas_data['process_gas'])
                    self.add_log("✓ Process Gas composition loaded")
                
                # Load Seal Gas
                if 'seal_gas' in gas_data and hasattr(self, 'seal_gas_widget'):
                    self._load_gas_widget(self.seal_gas_widget, gas_data['seal_gas'])
                    self.add_log("✓ Seal Gas composition loaded")
            
            # ===== 3. LOAD VOLUMES =====
            if 'volumes' in config:
                vols = config['volumes']
                
                if 'unit' in vols and hasattr(self, 'vol_unit'):
                    self.vol_unit.setCurrentText(vols['unit'])
                
                if hasattr(self, 'volume_inputs'):
                    for key, value in vols.items():
                        if key != 'unit' and key in self.volume_inputs:
                            self.volume_inputs[key].setText(str(value))
                
                self.add_log("✓ Volumes loaded")
            
            # ===== 4. LOAD GEOMETRY =====
            if 'geometry' in config:
                geom = config['geometry']
                
                if hasattr(self, 'geometry_inputs'):
                    if 'gap' in geom:
                        self.geometry_inputs['seal_1_gap'].setText(str(geom['gap']))
                    if 'gap_unit' in geom:
                        self.geometry_inputs['seal_1_gap_unit'].setCurrentText(geom['gap_unit'])
                    if 'diameter' in geom:
                        self.geometry_inputs['seal_1_diameter'].setText(str(geom['diameter']))
                    if 'width' in geom:
                        self.geometry_inputs['seal_1_width'].setText(str(geom['width']))
                
                self.add_log("✓ Geometry loaded")
            
            # ===== 5. LOAD FLOW PATHS =====
            if 'flow_paths' in config:
                flow = config['flow_paths']
                
                if hasattr(self, 'flow_inputs'):
                    # Inlet ports
                    if 'num_inlet_ports' in flow and hasattr(self, 'num_inlet_ports_spin'):
                        self.num_inlet_ports_spin.setValue(flow['num_inlet_ports'])
                    
                    # Inlet Stage 1
                    if 'inlet_stage1' in flow:
                        s1 = flow['inlet_stage1']
                        if 'width' in s1:
                            self.flow_inputs['inlet_stage1_width'].setText(str(s1['width']))
                        if 'width_unit' in s1:
                            self.flow_inputs['inlet_stage1_width_unit'].setCurrentText(s1['width_unit'])
                        if 'length' in s1:
                            self.flow_inputs['inlet_stage1_length'].setText(str(s1['length']))
                        if 'length_unit' in s1:
                            self.flow_inputs['inlet_stage1_length_unit'].setCurrentText(s1['length_unit'])
                    
                    # Inlet Stage 2
                    if 'inlet_stage2' in flow:
                        s2 = flow['inlet_stage2']
                        if 'num_holes' in s2:
                            self.flow_inputs['inlet_stage2_num_holes'].setValue(s2['num_holes'])
                        if 'hole_dia' in s2:
                            self.flow_inputs['inlet_stage2_hole_dia'].setText(str(s2['hole_dia']))
                        if 'hole_dia_unit' in s2:
                            self.flow_inputs['inlet_stage2_hole_dia_unit'].setCurrentText(s2['hole_dia_unit'])
                        if 'hole_depth' in s2:
                            self.flow_inputs['inlet_stage2_hole_depth'].setText(str(s2['hole_depth']))
                        if 'hole_depth_unit' in s2:
                            self.flow_inputs['inlet_stage2_hole_depth_unit'].setCurrentText(s2['hole_depth_unit'])
                        if 'Cd' in s2:
                            self.flow_inputs['inlet_stage2_cd'].setText(str(s2['Cd']))
                    
                    # Labyrinth
                    if 'lab_shaft_od' in flow:
                        self.flow_inputs['labyrinth_1_shaft_od'].setText(str(flow['lab_shaft_od']))
                    if 'lab_shaft_od_unit' in flow:
                        self.flow_inputs['labyrinth_1_shaft_od_unit'].setCurrentText(flow['lab_shaft_od_unit'])
                    if 'lab_clearance' in flow:
                        self.flow_inputs['labyrinth_1_clearance'].setText(str(flow['lab_clearance']))
                    if 'lab_clearance_unit' in flow:
                        self.flow_inputs['labyrinth_1_clearance_unit'].setCurrentText(flow['lab_clearance_unit'])
                    if 'lab_length' in flow:
                        self.flow_inputs['labyrinth_1_length'].setText(str(flow['lab_length']))
                    if 'lab_length_unit' in flow:
                        self.flow_inputs['labyrinth_1_length_unit'].setCurrentText(flow['lab_length_unit'])
                    if 'lab_teeth' in flow:
                        self.flow_inputs['labyrinth_1_teeth'].setText(str(flow['lab_teeth']))
                    
                    # Vent
                    if 'num_vent_orifices' in flow and hasattr(self, 'num_vent_orifices_spin'):
                        self.num_vent_orifices_spin.setValue(flow['num_vent_orifices'])
                    
                    # Vent Stage 1
                    if 'vent_stage1' in flow:
                        v1 = flow['vent_stage1']
                        if 'num_holes' in v1:
                            self.flow_inputs['vent_stage1_num_holes'].setValue(v1['num_holes'])
                        if 'hole_dia' in v1:
                            self.flow_inputs['vent_stage1_hole_dia'].setText(str(v1['hole_dia']))
                        if 'hole_dia_unit' in v1:
                            self.flow_inputs['vent_stage1_hole_dia_unit'].setCurrentText(v1['hole_dia_unit'])
                        if 'hole_depth' in v1:
                            self.flow_inputs['vent_stage1_hole_depth'].setText(str(v1['hole_depth']))
                        if 'hole_depth_unit' in v1:
                            self.flow_inputs['vent_stage1_hole_depth_unit'].setCurrentText(v1['hole_depth_unit'])
                        if 'Cd' in v1:
                            self.flow_inputs['vent_stage1_cd'].setText(str(v1['Cd']))
                    
                    # Vent Stage 2
                    if 'vent_stage2' in flow:
                        v2 = flow['vent_stage2']
                        if 'width' in v2:
                            self.flow_inputs['vent_stage2_width'].setText(str(v2['width']))
                        if 'width_unit' in v2:
                            self.flow_inputs['vent_stage2_width_unit'].setCurrentText(v2['width_unit'])
                        if 'length' in v2:
                            self.flow_inputs['vent_stage2_length'].setText(str(v2['length']))
                        if 'length_unit' in v2:
                            self.flow_inputs['vent_stage2_length_unit'].setCurrentText(v2['length_unit'])
                
                self.add_log("✓ Flow paths loaded")
            
            # ===== 6. LOAD INITIAL CONDITIONS =====
            if 'initial_conditions' in config:
                init = config['initial_conditions']
                
                if hasattr(self, 'p_unit') and 'P_cavity_unit' in init:
                    self.p_unit.setCurrentText(init['P_cavity_unit'])
                if hasattr(self, 't_unit') and 'T_cavity_unit' in init:
                    self.t_unit.setCurrentText(init['T_cavity_unit'])
                
                if hasattr(self, 'init_inputs'):
                    if 'P_cavity' in init:
                        self.init_inputs['seal_cavity_1_pressure'].setText(str(init['P_cavity']))
                    if 'T_cavity' in init:
                        self.init_inputs['seal_cavity_1_temperature'].setText(str(init['T_cavity']))
                    if 'P_annulus' in init:
                        self.init_inputs['annulus_1_pressure'].setText(str(init['P_annulus']))
                    if 'T_annulus' in init:
                        self.init_inputs['annulus_1_temperature'].setText(str(init['T_annulus']))
                    if 'P_vent' in init:
                        self.init_inputs['vent_1_pressure'].setText(str(init['P_vent']))
                    if 'T_vent' in init:
                        self.init_inputs['vent_1_temperature'].setText(str(init['T_vent']))
                
                self.add_log("✓ Initial conditions loaded")
            
            # ===== 7. LOAD SIMULATION PARAMETERS =====
            # ===== 7. LOAD SIMULATION PARAMETERS =====
            if 'simulation_params' in config:
                self.setup_params = {
                    'simulation_params': config['simulation_params'],
                    'fidelity': config.get('fidelity', 'Low')
                }
                self.setup_values = config['simulation_params']
                self.add_log(f"✓ Simulation params loaded (Fidelity: {config.get('fidelity', 'Low')})")
            
            # ===== 7A. LOAD PSV CONFIGURATION ===== ← ADD THIS ENTIRE SECTION
            if 'psv_config' in config:
                psv = config['psv_config']
                
                if hasattr(self, 'psv_inputs') and self.psv_inputs:
                    # Enable checkbox
                    if 'enabled' in psv and 'enabled' in self.psv_inputs:
                        self.psv_inputs['enabled'].setChecked(bool(psv['enabled']))
                    
                    # Load parameters if enabled
                    if psv.get('enabled', False):
                        if 'set_pressure' in psv and 'set_pressure' in self.psv_inputs:
                            self.psv_inputs['set_pressure'].setText(str(psv['set_pressure']))
                        if 'set_pressure_unit' in psv and 'set_pressure_unit' in self.psv_inputs:
                            self.psv_inputs['set_pressure_unit'].setCurrentText(psv['set_pressure_unit'])
                        if 'orifice_area' in psv and 'orifice_area' in self.psv_inputs:
                            self.psv_inputs['orifice_area'].setText(str(psv['orifice_area']))
                        if 'back_pressure' in psv and 'back_pressure' in self.psv_inputs:
                            self.psv_inputs['back_pressure'].setText(str(psv['back_pressure']))
                        if 'back_pressure_unit' in psv and 'back_pressure_unit' in self.psv_inputs:
                            self.psv_inputs['back_pressure_unit'].setCurrentText(psv['back_pressure_unit'])
                
                self.add_log(f"✓ PSV config loaded (Enabled: {psv.get('enabled', False)})")
            
            # ===== 7B. LOAD VALVE CONFIGURATION ===== ← ADD THIS ENTIRE SECTION
            if 'valve_config' in config:
                valve = config['valve_config']
                
                if hasattr(self, 'valve_inputs') and self.valve_inputs:
                    # Enable checkbox
                    if 'enabled' in valve and 'enabled' in self.valve_inputs:
                        self.valve_inputs['enabled'].setChecked(bool(valve['enabled']))
                    
                    # Load valve type and parameters if enabled
                    if valve.get('enabled', False):
                        # Set valve type FIRST
                        if 'type' in valve and 'type' in self.valve_inputs:
                            valve_type_map = {
                                'PCV': 'Set Pressure Valve (PCV)',
                                'BPV': 'Back Pressure Valve (BPV)',
                                'None': 'None'
                            }
                            valve_text = valve_type_map.get(valve['type'], valve['type'])
                            self.valve_inputs['type'].setCurrentText(valve_text)
                            
                            # Update fields
                            if hasattr(self, 'update_valve_fields'):
                                self.update_valve_fields()
                        
                        # Process events to let UI update
                        QApplication.processEvents()
                        
                        # Load Cv
                        if 'cv' in valve and 'cv' in self.valve_inputs:
                            self.valve_inputs['cv'].setText(str(valve['cv']))
                        
                        # Load type-specific parameters
                        if valve.get('type') == 'PCV':
                            if 'set_pressure' in valve and 'set_pressure' in self.valve_inputs:
                                self.valve_inputs['set_pressure'].setText(str(valve['set_pressure']))
                            if 'set_pressure_unit' in valve and 'set_pressure_unit' in self.valve_inputs:
                                self.valve_inputs['set_pressure_unit'].setCurrentText(valve['set_pressure_unit'])
                        
                        elif valve.get('type') == 'BPV':
                            if 'flare_pressure' in valve and 'flare_pressure' in self.valve_inputs:
                                self.valve_inputs['flare_pressure'].setText(str(valve['flare_pressure']))
                            if 'flare_pressure_unit' in valve and 'flare_pressure_unit' in self.valve_inputs:
                                self.valve_inputs['flare_pressure_unit'].setCurrentText(valve['flare_pressure_unit'])
                            if 'set_pressure' in valve and 'set_pressure' in self.valve_inputs:
                                self.valve_inputs['set_pressure'].setText(str(valve['set_pressure']))
                            if 'set_pressure_unit' in valve and 'set_pressure_unit' in self.valve_inputs:
                                self.valve_inputs['set_pressure_unit'].setCurrentText(valve['set_pressure_unit'])
                
                self.add_log(f"✓ Valve config loaded (Type: {valve.get('type', 'None')}, Enabled: {valve.get('enabled', False)})")
            
            
            # ===== 8. LOAD SCENARIO =====
            if 'scenario' in config and hasattr(self, 'scenario_combo'):
                scenario_map = {
                    'Healthy': 'Healthy Operation',
                    'Seal Failure': 'Seal Failure',
                    'Vent Blockage': 'Vent Blockage'
                }
                scenario_text = scenario_map.get(config['scenario'], config['scenario'])
                self.scenario_combo.setCurrentText(scenario_text)
                self.add_log(f"✓ Scenario: {config['scenario']}")
            
            # ===== 9. LOAD BASELINE =====
            if 'baseline_data' in config and config['baseline_data']:
                self.baseline_data = config['baseline_data']
                self.baseline_available = True
                self.baseline_indicator.setText(f"Baseline: Available (Loaded from file)")
                self.baseline_indicator.setStyleSheet("background: #4caf50; color: white; padding: 5px 10px; border-radius: 3px;")
                self.add_log("✓ Baseline data loaded")
            
            # ===== SUCCESS! =====
            self.add_log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            self.add_log("✓ CONFIGURATION LOADED SUCCESSFULLY!")
            self.add_log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            
            self.statusBar.showMessage("Configuration loaded successfully")
            
            QMessageBox.information(self, "Success", 
                "Configuration loaded successfully!\n\n"
                "All fields have been populated.\n"
                "Review the values and click 'Init' to initialize.")
            
        except Exception as e:
            self.add_log(f"✗ ERROR loading configuration: {e}")
            import traceback
            self.add_log(traceback.format_exc())
            QMessageBox.critical(self, "Load Error", 
                f"Failed to load configuration:\n\n{str(e)}")


    def _load_gas_widget(self, widget, gas_config):
        """Helper method to load gas composition into widget"""
        try:
            # Clear existing
            widget.selected_table.setRowCount(0)
            widget.selected_components.clear()
            
            # Load components
            if 'components' in gas_config and 'mole_fractions' in gas_config:
                for comp, frac in zip(gas_config['components'], gas_config['mole_fractions']):
                    if comp in widget.all_components:
                        widget.selected_components.append(comp)
                        row_pos = widget.selected_table.rowCount()
                        widget.selected_table.insertRow(row_pos)
                        
                        name_item = QTableWidgetItem(comp)
                        name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
                        fraction_item = QTableWidgetItem(str(frac))
                        
                        widget.selected_table.setItem(row_pos, 0, name_item)
                        widget.selected_table.setItem(row_pos, 1, fraction_item)
            
            # Load pressure/temperature
            if 'pressure' in gas_config:
                widget.pressure_input.setText(str(gas_config['pressure']))
            if 'pressure_unit' in gas_config:
                widget.press_unit.setCurrentText(gas_config['pressure_unit'])
            if 'temperature' in gas_config:
                widget.temp_input.setText(str(gas_config['temperature']))
            if 'temperature_unit' in gas_config:
                widget.temp_unit.setCurrentText(gas_config['temperature_unit'])
            
            widget.filter_components()
            
        except Exception as e:
            self.add_log(f"✗ Error loading gas widget: {e}")

    # ========================================================================
    # SCENARIO MANAGEMENT
    # ========================================================================
    
    def on_scenario_changed(self):
        scenario_text = self.scenario_combo.currentText()
        
        if "Healthy" in scenario_text:
            self.current_scenario = "Healthy"
            self.scenario_indicator.setText("  Mode: HEALTHY  ")
            self.scenario_indicator.setStyleSheet("background: #4caf50; color: white; padding: 5px 10px; border-radius: 3px; font-weight: bold;")
            self.add_log("Scenario: HEALTHY mode selected")
            
        elif "Seal Failure" in scenario_text:
            self.current_scenario = "Seal Failure"
            self.scenario_indicator.setText("  Mode: SEAL FAILURE  ")
            self.scenario_indicator.setStyleSheet("background: #f44336; color: white; padding: 5px 10px; border-radius: 3px; font-weight: bold;")
            
            if not self.baseline_available:
                QMessageBox.warning(self, "No Baseline",
                    "No healthy baseline found!\n\n"
                    "Recommended: Run 'Healthy Operation' mode first to establish baseline.\n"
                    "Then switch to failure mode to simulate from steady-state.\n\n"
                    "You can continue, but ensure initial conditions are correct.")
            else:
                reply = QMessageBox.question(self, "Load Baseline?",
                    "Load healthy baseline as initial conditions?",
                    QMessageBox.Yes | QMessageBox.No)
                if reply == QMessageBox.Yes:
                    self.load_baseline_as_initial()
            
            self.add_log("Scenario: SEAL FAILURE mode selected - NO automatic parameter changes")
            
        elif "Vent Blockage" in scenario_text:
            self.current_scenario = "Vent Blockage"
            self.scenario_indicator.setText("  Mode: VENT BLOCKAGE  ")
            self.scenario_indicator.setStyleSheet("background: #ff9800; color: white; padding: 5px 10px; border-radius: 3px; font-weight: bold;")
            
            if not self.baseline_available:
                QMessageBox.warning(self, "No Baseline",
                    "No healthy baseline found!\n"
                    "Please run Healthy mode first or ensure initial conditions are correct.")
            else:
                reply = QMessageBox.question(self, "Load Baseline?",
                    "Load healthy baseline as initial conditions?",
                    QMessageBox.Yes | QMessageBox.No)
                if reply == QMessageBox.Yes:
                    self.load_baseline_as_initial()
            
            self.add_log("Scenario: VENT BLOCKAGE mode selected - NO automatic parameter changes")
    
    # ========================================================================
    # BASELINE MANAGEMENT
    # ========================================================================
    
    def save_baseline(self):
        if not self.last_result:
            return
        
        self.baseline_data = {
            'P_cavity': self.last_result['P_cavity'],
            'T_cavity': self.last_result['T_cavity'],
            'P_annulus': self.last_result['P_annulus'],
            'T_annulus': self.last_result['T_annulus'],
            'P_vent': self.last_result['P_vent'],
            'T_vent': self.last_result['T_vent'],
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        self.baseline_available = True
        self.baseline_indicator.setText(f"Baseline: Available ({self.baseline_data['timestamp']})")
        self.baseline_indicator.setStyleSheet("background: #4caf50; color: white; padding: 5px 10px; border-radius: 3px;")
        
        self.add_log("✅ Healthy baseline saved:")
        self.add_log(f"   Cavity:  P={self.baseline_data['P_cavity']:.4f} bar, T={self.baseline_data['T_cavity']:.2f}°C")
        self.add_log(f"   Annulus: P={self.baseline_data['P_annulus']:.4f} bar, T={self.baseline_data['T_annulus']:.2f}°C")
        self.add_log(f"   Vent:    P={self.baseline_data['P_vent']:.4f} bar, T={self.baseline_data['T_vent']:.2f}°C")
        
        QMessageBox.information(self, "Baseline Saved",
            "Healthy baseline saved successfully!\n\n"
            f"Cavity:  {self.baseline_data['P_cavity']:.4f} bar, {self.baseline_data['T_cavity']:.2f}°C\n"
            f"Annulus: {self.baseline_data['P_annulus']:.4f} bar, {self.baseline_data['T_annulus']:.2f}°C\n"
            f"Vent:    {self.baseline_data['P_vent']:.4f} bar, {self.baseline_data['T_vent']:.2f}°C\n\n"
            "You can now switch to failure modes.")
    
    def load_baseline_as_initial(self):
        if not self.baseline_available or not self.baseline_data:
            return
        
        try:
            if hasattr(self, 'init_inputs'):
                if 'seal_cavity_1_pressure' in self.init_inputs:
                    self.init_inputs['seal_cavity_1_pressure'].setText(f"{self.baseline_data['P_cavity']:.4f}")
                if 'seal_cavity_1_temperature' in self.init_inputs:
                    self.init_inputs['seal_cavity_1_temperature'].setText(f"{self.baseline_data['T_cavity']:.2f}")
                if 'annulus_1_pressure' in self.init_inputs:
                    self.init_inputs['annulus_1_pressure'].setText(f"{self.baseline_data['P_annulus']:.4f}")
                if 'annulus_1_temperature' in self.init_inputs:
                    self.init_inputs['annulus_1_temperature'].setText(f"{self.baseline_data['T_annulus']:.2f}")
                if 'vent_1_pressure' in self.init_inputs:
                    self.init_inputs['vent_1_pressure'].setText(f"{self.baseline_data['P_vent']:.4f}")
                if 'vent_1_temperature' in self.init_inputs:
                    self.init_inputs['vent_1_temperature'].setText(f"{self.baseline_data['T_vent']:.2f}")
            
            self.add_log("📥 Baseline loaded as initial conditions")
            self.show_tab(6)
            
        except Exception as e:
            self.add_log(f"✗ ERROR loading baseline: {e}")
    
    def load_last_results(self):
        if not self.last_result:
            QMessageBox.warning(self, "No Results",
                "No simulation results available.\nRun a simulation first.")
            return
        
        try:
            reply = QMessageBox.question(self, "Load Last Results?",
                f"Load final simulation state as new initial conditions?\n\n"
                f"• Cavity:  P = {self.last_result['P_cavity']:.4f} bar, T = {self.last_result['T_cavity']:.2f} °C\n"
                f"• Annulus: P = {self.last_result['P_annulus']:.4f} bar, T = {self.last_result['T_annulus']:.2f} °C\n"
                f"• Vent:    P = {self.last_result['P_vent']:.4f} bar, T = {self.last_result['T_vent']:.2f} °C\n\n"
                f"Continue?",
                QMessageBox.Yes | QMessageBox.No)
            
            if reply == QMessageBox.No:
                return
            
            if hasattr(self, 'init_inputs'):
                if 'seal_cavity_1_pressure' in self.init_inputs:
                    self.init_inputs['seal_cavity_1_pressure'].setText(f"{self.last_result['P_cavity']:.4f}")
                if 'seal_cavity_1_temperature' in self.init_inputs:
                    self.init_inputs['seal_cavity_1_temperature'].setText(f"{self.last_result['T_cavity']:.2f}")
                if 'annulus_1_pressure' in self.init_inputs:
                    self.init_inputs['annulus_1_pressure'].setText(f"{self.last_result['P_annulus']:.4f}")
                if 'annulus_1_temperature' in self.init_inputs:
                    self.init_inputs['annulus_1_temperature'].setText(f"{self.last_result['T_annulus']:.2f}")
                if 'vent_1_pressure' in self.init_inputs:
                    self.init_inputs['vent_1_pressure'].setText(f"{self.last_result['P_vent']:.4f}")
                if 'vent_1_temperature' in self.init_inputs:
                    self.init_inputs['vent_1_temperature'].setText(f"{self.last_result['T_vent']:.2f}")
            
            self.add_log("🔄 Last results loaded as initial conditions")
            self.show_tab(6)
            QMessageBox.information(self, "Results Loaded",
                "Last simulation results loaded!\n\n"
                "You can now modify parameters and re-simulate.")
            
        except Exception as e:
            QMessageBox.critical(self, "Load Error", f"Failed:\n{str(e)}")
    
    # ========================================================================
    # SIMULATION CONTROL
    # ========================================================================
    def update_from_simulation(self):
        """
        Update GUI with simulation results
        Original working code by mgole1031
        Added auto-graph update - 2025-10-19 14:42:03 UTC
        """
        
        if not self.simulator.is_running:
            return
        
        results = self.simulator.get_results()
        logs = self.simulator.get_logs()
        
        # Update logs
        for log in logs:
            if hasattr(self, 'log_text'):
                self.log_text.append(log)
        
        # Update results table
        for result in results:
            if hasattr(self, 'results_table'):
                row_pos = self.results_table.rowCount()
                self.results_table.insertRow(row_pos)
                
                # Time
                self.results_table.setItem(row_pos, 0, QTableWidgetItem(f"{result['time']:.4f}"))
                
                # Pressures
                self.results_table.setItem(row_pos, 1, QTableWidgetItem(f"{result['P_cavity']:.4f}"))
                self.results_table.setItem(row_pos, 2, QTableWidgetItem(f"{result['P_annulus']:.4f}"))
                self.results_table.setItem(row_pos, 3, QTableWidgetItem(f"{result['P_vent']:.4f}"))
                
                # Temperatures
                self.results_table.setItem(row_pos, 4, QTableWidgetItem(f"{result['T_cavity']:.2f}"))
                self.results_table.setItem(row_pos, 5, QTableWidgetItem(f"{result['T_annulus']:.2f}"))
                self.results_table.setItem(row_pos, 6, QTableWidgetItem(f"{result['T_vent']:.2f}"))
                
                # Flows
                self.results_table.setItem(row_pos, 7, QTableWidgetItem(f"{result.get('mdot_inlet', 0.0):.6f}"))
                self.results_table.setItem(row_pos, 8, QTableWidgetItem(f"{result.get('mdot_lab', 0.0):.6f}"))
                self.results_table.setItem(row_pos, 9, QTableWidgetItem(f"{result.get('mdot_seal_leak', 0.0):.6f}"))
                self.results_table.setItem(row_pos, 10, QTableWidgetItem(f"{result.get('mdot_vent_orifice', 0.0):.6f}"))
                self.results_table.setItem(row_pos, 11, QTableWidgetItem(f"{result.get('mdot_valve', 0.0):.6f}"))
                self.results_table.setItem(row_pos, 12, QTableWidgetItem(f"{result.get('mdot_psv', 0.0):.6f}"))
                
                # Status
                self.results_table.setItem(row_pos, 13, QTableWidgetItem(result.get('valve_status', 'N/A')))
                self.results_table.setItem(row_pos, 14, QTableWidgetItem(result.get('psv_status', 'N/A')))
                
                self.results_table.scrollToBottom()
            
            self.last_result = result
        
        # ===== AUTO-UPDATE GRAPH (NEW!) ===== ← ONLY ADDITION!
        if results and hasattr(self, 'graph_canvas') and hasattr(self, 'graph_property_combo'):
            # Only update if graph is visible
            if self.graph_canvas.isVisible():
                try:
                    self.auto_update_graph()
                except Exception as e:
                    pass  # Silently fail if graph update has issues

    def initialize_system(self):
        try:
            self.add_log("="*60)
            self.add_log("INITIALIZING SYSTEM")
            
            gas_data = self.save_gas_compositions()
            
            errors = []
            for gas_name, gas_info in gas_data.items():
                if not gas_info['components']:
                    errors.append(f"{gas_name}: No components")
                # ===== REMOVED: Mole fraction validation (thermo auto-normalizes) =====
                # Info message only (not an error)
                elif abs(sum(gas_info['mole_fractions']) - 1.0) > 0.01:
                    fraction_sum = sum(gas_info['mole_fractions'])
                    self.add_log(f"ℹ️ {gas_name}: Mole fractions sum to {fraction_sum:.4f} (thermo will auto-normalize)")
        # =====================================================================
            
            if errors:
                QMessageBox.warning(self, "Validation Error", "\n".join(errors))
                return
            
            config = {
                'seal_type': self.seal_type,
                'gas_compositions': gas_data,
                'volumes': self.collect_volumes(),
                'geometry': self.collect_geometry(),
                'flow_paths': self.collect_flow_paths(),
                'psv_config': self.collect_psv_config(),
                'valve_config': self.collect_valve_config(),
                'initial_conditions': self.collect_initial_conditions(),
                'simulation_params': self.setup_values
            }
            # 🔥 ADD THESE 2 LINES RIGHT AFTER THE CLOSING }:
            if hasattr(self, 'setup_params') and 'fidelity' in self.setup_params:
                config['fidelity'] = self.setup_params['fidelity']
                self.add_log(f"✓ Using fidelity: {self.setup_params['fidelity']}")
            else:
                config['fidelity'] = 'Low'  # Default
                self.add_log("✓ Using default fidelity: Low")
            
            self.simulation_data.update(config)
            success = self.simulator.initialize(config)
            
            if success:
                logs = self.simulator.get_logs()
                for log in logs:
                    if hasattr(self, 'log_text'):
                        self.log_text.append(log)
                self.add_log("✓ SYSTEM READY")
                self.statusBar.showMessage("System initialized - Ready to start")
                QMessageBox.information(self, "Ready", "System initialized!\nClick START to begin.")
            else:
                QMessageBox.critical(self, "Failed", "Initialization failed. Check logs.")
        except Exception as e:
            self.add_log(f"✗ ERROR: {str(e)}")
            QMessageBox.critical(self, "Error", str(e))

        def show_simulation_setup(self):
            """Show simulation setup dialog with fidelity control"""
            # Get current config (if any)
            current_config = getattr(self, 'simulation_config', {})
            
            # Show dialog
            dialog = SimulationSetupDialog(self, current_config)
            
            if dialog.exec_() == QDialog.Accepted:
                # Get new config
                new_config = dialog.get_config()
                
                if new_config:
                    # Merge with existing config
                    if hasattr(self, 'simulation_config'):
                        self.simulation_config.update(new_config)
                    else:
                        self.simulation_config = {**self.get_full_config(), **new_config}
                    
                    # Log
                    print(f"[{datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}] mgole1031 - Fidelity: {new_config['fidelity']}")
                    print(f"[{datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}] mgole1031 - dt: {new_config['simulation_params']['dt']}s")
                    
                    # Reinitialize simulator
                    if hasattr(self, 'simulator'):
                        self.simulator.initialize(self.simulation_config)

    def start_simulation(self):
        """Start simulation with auto-calculation of flow paths"""
        
        if not self.simulator.is_initialized:
            QMessageBox.warning(self, "Not Initialized", "Click Init first!")
            return
        if self.simulator.is_running:
            return
        
        # 🔥 AUTO-CALCULATE INLET & VENT (mgole1031 - 2025-10-19 11:58:04 UTC)
        self.add_log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        self.add_log("📐 Calculating flow path configurations...")
        
        try:
            # Calculate inlet stages
            self.add_log("  → Calculating Inlet Stage 1 (Supply Head)...")
            self.calculate_inlet_stage1()
            
            self.add_log("  → Calculating Inlet Stage 2 (Cartridge Holes)...")
            self.calculate_inlet_stage2()
            
            self.add_log("  → Calculating Overall Inlet Equivalent...")
            self.calculate_inlet_overall()
            
            # Calculate vent stages
            self.add_log("  → Calculating Vent Stage 1 (Cartridge Exit)...")
            self.calculate_vent_stage1()
            
            self.add_log("  → Calculating Vent Stage 2 (Vent Head)...")
            self.calculate_vent_stage2()
            
            self.add_log("  → Calculating Overall Vent Equivalent...")
            self.calculate_vent_overall()
            
            self.add_log("✓ Flow path calculations complete!")
            self.add_log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            
        except Exception as e:
            self.add_log(f"✗ Flow path calculation error: {e}")
            QMessageBox.critical(
                self, 
                "Calculation Error", 
                f"Failed to calculate flow paths:\n{str(e)}\n\nPlease check your input values."
            )
            return
        
        # Start simulation
        if self.simulator.start():
            self.add_log("▶ SIMULATION STARTED")
            self.statusBar.showMessage("Simulation running...")
            self.update_timer.start()

    def stop_simulation(self):
        if not self.simulator.is_running:
            return
        self.simulator.stop()
        self.update_timer.stop()
        logs = self.simulator.get_logs()
        for log in logs:
            if hasattr(self, 'log_text'):
                self.log_text.append(log)
        self.add_log("■ STOPPED")
        self.statusBar.showMessage("Simulation stopped")

    def reset_simulation(self):
        if self.simulator.is_running:
            reply = QMessageBox.question(self, "Confirm", "Stop and reset?", 
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.No:
                return
        self.simulator.reset()
        self.update_timer.stop()
        self.last_result = None
        if hasattr(self, 'results_table'):
            self.results_table.setRowCount(0)
        self.add_log("↻ RESET")
        self.statusBar.showMessage("System reset")

    def show_setup_dialog(self):
        """Show simulation parameters dialog"""
        
        # Get current values (if they exist)
        if hasattr(self, 'setup_params'):
            current_dt = self.setup_params['simulation_params'].get('dt', '0.000001')
            current_rt = self.setup_params['simulation_params'].get('rt', '0.001')
            current_tt = self.setup_params['simulation_params'].get('tt', '100.0')
            current_unit = self.setup_params['simulation_params'].get('unit', 's')
            current_fidelity = self.setup_params.get('fidelity', 'Optimal')
        else:
            current_dt = '0.000001'
            current_rt = '0.001'
            current_tt = '100.0'
            current_unit = 's'
            current_fidelity = 'Optimal'
        
        # Create dialog
        dialog = SetupDialog(self)
        
        # 🔥 SET VALUES BEFORE SHOWING
        dialog.dt_edit.setText(current_dt)
        dialog.rt_edit.setText(current_rt)
        dialog.tt_edit.setText(current_tt)
        dialog.unit_combo.setCurrentText(current_unit)
        dialog.fidelity_combo.setCurrentText(current_fidelity)
        
        # Show dialog
        if dialog.exec_() == QDialog.Accepted:
            values = dialog.get_values()
            
            # Store all values
            self.setup_params = {
                'simulation_params': {
                    'unit': values['unit'],
                    'dt': values['dt'],
                    'rt': values['rt'],
                    'tt': values['tt']
                },
                'fidelity': values['fidelity']
            }
            
            self.setup_values = values
            
            self.add_log(f"⚙️ Setup: dt={values['dt']}, rt={values['rt']}, tt={values['tt']}, Fidelity={values['fidelity']}")
            self.add_log("Click 'Init' to apply")

    def show_about(self):
        QMessageBox.about(self, "About",
            "Seal Configuration Simulator\n"
            "Professional Multi-Stage Edition\n\n"
            "Version 3.0\n"
            "© 2025\n\n"
            "Features:\n"
            "• Multi-stage inlet/vent modeling\n"
            "• Real gas properties (THERMO)\n"
            "• Dynamic gamma calculation\n"
            "• Valve and PSV control\n"
            "• Scenario-based simulation")

    def add_log(self, message):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        
        if "logs" not in self.simulation_data:
            self.simulation_data["logs"] = []
        
        self.simulation_data["logs"].append(log_entry)
        
        if hasattr(self, 'log_text'):
            self.log_text.append(log_entry)

    # ========================================================================
    # DATA COLLECTION METHODS
    # ========================================================================
    
    def save_gas_compositions(self):
        gas_data = {}
        if hasattr(self, 'process_gas_widget'):
            gas_data['process_gas'] = self.process_gas_widget.get_data()
        if hasattr(self, 'seal_gas_widget'):
            gas_data['seal_gas'] = self.seal_gas_widget.get_data()
        if hasattr(self, 'secondary_gas_widget'):
            gas_data['secondary_gas'] = self.secondary_gas_widget.get_data()
        if hasattr(self, 'buffer_gas_widget'):
            gas_data['buffer_gas'] = self.buffer_gas_widget.get_data()
        self.simulation_data['gas_compositions'] = gas_data
        return gas_data

    def collect_volumes(self):
        try:
            return {
                'unit': self.vol_unit.currentText() if hasattr(self, 'vol_unit') else 'L',
                'seal_cavity_1': float(self.volume_inputs.get('seal_cavity_1', QLineEdit()).text() or 2.0),
                'annulus_1': float(self.volume_inputs.get('annulus_1', QLineEdit()).text() or 1.0),
                'vent_1': float(self.volume_inputs.get('vent_1', QLineEdit()).text() or 0.5)
            }
        except:
            return DEFAULT_CONFIG['volumes']

    def collect_geometry(self):
        try:
            return {
                'gap': float(self.geometry_inputs.get('seal_1_gap', QLineEdit()).text() or 10.0),
                'gap_unit': self.geometry_inputs.get('seal_1_gap_unit', QComboBox()).currentText() if hasattr(self.geometry_inputs.get('seal_1_gap_unit', QComboBox()), 'currentText') else 'μm',
                'diameter': float(self.geometry_inputs.get('seal_1_diameter', QLineEdit()).text() or 150.0),
                'width': float(self.geometry_inputs.get('seal_1_width', QLineEdit()).text() or 15.0)
            }
        except:
            return DEFAULT_CONFIG['geometry']['seal_1']

    def collect_flow_paths(self):
        """Collect flow path data including multi-stage configurations"""
        try:
            data = {}
            
            # Number of inlet ports
            num_inlet = self.num_inlet_ports_spin.value() if hasattr(self, 'num_inlet_ports_spin') else 1
            data['num_inlet_ports'] = num_inlet
            
            # ===== MULTI-STAGE INLET =====
            data['use_multistage_inlet'] = True  # Always enabled by default
            
            # Stage 1: Head/Annulus
            stage1_width = self.flow_inputs.get('inlet_stage1_width', QLineEdit()).text()
            stage1_width_unit = self.flow_inputs.get('inlet_stage1_width_unit', QComboBox()).currentText() if hasattr(self.flow_inputs.get('inlet_stage1_width_unit'), 'currentText') else 'in'
            stage1_length = self.flow_inputs.get('inlet_stage1_length', QLineEdit()).text()
            stage1_length_unit = self.flow_inputs.get('inlet_stage1_length_unit', QComboBox()).currentText() if hasattr(self.flow_inputs.get('inlet_stage1_length_unit'), 'currentText') else 'in'
            
            data['inlet_stage1'] = {
                'width': float(stage1_width) if stage1_width else 0.491,
                'width_unit': stage1_width_unit,
                'length': float(stage1_length) if stage1_length else 0.5,
                'length_unit': stage1_length_unit,
                'equiv_dia': self.inlet_stage1_equiv_dia if self.inlet_stage1_equiv_dia > 0 else 0.712
            }
            
            # Stage 2: Cartridge/Holes
            stage2_num_holes = self.flow_inputs.get('inlet_stage2_num_holes', QSpinBox()).value() if hasattr(self.flow_inputs.get('inlet_stage2_num_holes'), 'value') else 18
            stage2_hole_dia = self.flow_inputs.get('inlet_stage2_hole_dia', QLineEdit()).text()
            stage2_hole_dia_unit = self.flow_inputs.get('inlet_stage2_hole_dia_unit', QComboBox()).currentText() if hasattr(self.flow_inputs.get('inlet_stage2_hole_dia_unit'), 'currentText') else 'in'
            stage2_hole_depth = self.flow_inputs.get('inlet_stage2_hole_depth', QLineEdit()).text()
            stage2_hole_depth_unit = self.flow_inputs.get('inlet_stage2_hole_depth_unit', QComboBox()).currentText() if hasattr(self.flow_inputs.get('inlet_stage2_hole_depth_unit'), 'currentText') else 'in'
            stage2_cd = self.flow_inputs.get('inlet_stage2_cd', QLineEdit()).text()
            
            data['inlet_stage2'] = {
                'num_holes': stage2_num_holes,
                'hole_dia': float(stage2_hole_dia) if stage2_hole_dia else 0.3346,
                'hole_dia_unit': stage2_hole_dia_unit,
                'hole_depth': float(stage2_hole_depth) if stage2_hole_depth else 0.25,
                'hole_depth_unit': stage2_hole_depth_unit,
                'Cd': float(stage2_cd) if stage2_cd else 0.62,
                'equiv_dia': self.inlet_stage2_equiv_dia if self.inlet_stage2_equiv_dia > 0 else 1.4198
            }
            
            # ===== LABYRINTH =====
            data['lab_shaft_od'] = float(self.flow_inputs.get('labyrinth_1_shaft_od', QLineEdit()).text() or 150.0)
            data['lab_shaft_od_unit'] = self.flow_inputs.get('labyrinth_1_shaft_od_unit', QComboBox()).currentText() or 'mm'
            data['lab_clearance'] = float(self.flow_inputs.get('labyrinth_1_clearance', QLineEdit()).text() or 0.3)
            data['lab_clearance_unit'] = self.flow_inputs.get('labyrinth_1_clearance_unit', QComboBox()).currentText() or 'mm'
            data['lab_length'] = float(self.flow_inputs.get('labyrinth_1_length', QLineEdit()).text() or 50.0)
            data['lab_length_unit'] = self.flow_inputs.get('labyrinth_1_length_unit', QComboBox()).currentText() or 'mm'
            data['lab_teeth'] = int(self.flow_inputs.get('labyrinth_1_teeth', QLineEdit()).text() or 10)
            
            # ===== MULTI-STAGE VENT =====
            num_vent = self.num_vent_orifices_spin.value() if hasattr(self, 'num_vent_orifices_spin') else 1
            data['num_vent_orifices'] = num_vent
            
            data['use_multistage_vent'] = True  # Always enabled by default
            
            # Vent Stage 1: Cartridge exit holes
            vstage1_num_holes = self.flow_inputs.get('vent_stage1_num_holes', QSpinBox()).value() if hasattr(self.flow_inputs.get('vent_stage1_num_holes'), 'value') else 12
            vstage1_hole_dia = self.flow_inputs.get('vent_stage1_hole_dia', QLineEdit()).text()
            vstage1_hole_dia_unit = self.flow_inputs.get('vent_stage1_hole_dia_unit', QComboBox()).currentText() if hasattr(self.flow_inputs.get('vent_stage1_hole_dia_unit'), 'currentText') else 'in'
            vstage1_hole_depth = self.flow_inputs.get('vent_stage1_hole_depth', QLineEdit()).text()
            vstage1_hole_depth_unit = self.flow_inputs.get('vent_stage1_hole_depth_unit', QComboBox()).currentText() if hasattr(self.flow_inputs.get('vent_stage1_hole_depth_unit'), 'currentText') else 'in'
            vstage1_cd = self.flow_inputs.get('vent_stage1_cd', QLineEdit()).text()
            
            data['vent_stage1'] = {
                'num_holes': vstage1_num_holes,
                'hole_dia': float(vstage1_hole_dia) if vstage1_hole_dia else 0.280,
                'hole_dia_unit': vstage1_hole_dia_unit,
                'hole_depth': float(vstage1_hole_depth) if vstage1_hole_depth else 0.20,
                'hole_depth_unit': vstage1_hole_depth_unit,
                'Cd': float(vstage1_cd) if vstage1_cd else 0.62,
                'equiv_dia': self.vent_stage1_equiv_dia if self.vent_stage1_equiv_dia > 0 else 0.974
            }
            
            # Vent Stage 2: Vent head annulus
            vstage2_width = self.flow_inputs.get('vent_stage2_width', QLineEdit()).text()
            vstage2_width_unit = self.flow_inputs.get('vent_stage2_width_unit', QComboBox()).currentText() if hasattr(self.flow_inputs.get('vent_stage2_width_unit'), 'currentText') else 'in'
            vstage2_length = self.flow_inputs.get('vent_stage2_length', QLineEdit()).text()
            vstage2_length_unit = self.flow_inputs.get('vent_stage2_length_unit', QComboBox()).currentText() if hasattr(self.flow_inputs.get('vent_stage2_length_unit'), 'currentText') else 'in'
            
            data['vent_stage2'] = {
                'width': float(vstage2_width) if vstage2_width else 0.350,
                'width_unit': vstage2_width_unit,
                'length': float(vstage2_length) if vstage2_length else 0.4,
                'length_unit': vstage2_length_unit,
                'equiv_dia': self.vent_stage2_equiv_dia if self.vent_stage2_equiv_dia > 0 else 0.580
            }
            
            return data
            
        except Exception as e:
            self.add_log(f"Error collecting flow paths: {e}")
            return DEFAULT_CONFIG['flow_paths']

    def collect_psv_config(self):
        try:
            enabled = self.psv_inputs.get('enabled', QCheckBox()).isChecked()
            if not enabled:
                return {'enabled': False}
            set_press = self.psv_inputs.get('set_pressure', QLineEdit()).text()
            orifice_area = self.psv_inputs.get('orifice_area', QLineEdit()).text()
            back_press = self.psv_inputs.get('back_pressure', QLineEdit()).text()
            if not set_press or not orifice_area or not back_press:
                return {'enabled': False}
            return {
                'enabled': True,
                'set_pressure': float(set_press),
                'set_pressure_unit': self.psv_inputs.get('set_pressure_unit', QComboBox()).currentText(),
                'orifice_area': float(orifice_area),
                'back_pressure': float(back_press),
                'back_pressure_unit': self.psv_inputs.get('back_pressure_unit', QComboBox()).currentText()
            }
        except:
            return {'enabled': False}

    def collect_valve_config(self):
        try:
            enabled = self.valve_inputs.get('enabled', QCheckBox()).isChecked()
            if not enabled:
                return {'enabled': False}
            valve_type_text = self.valve_inputs.get('type', QComboBox()).currentText()
            if "PCV" in valve_type_text or "Set Pressure" in valve_type_text:
                valve_type = "PCV"
            elif "BPV" in valve_type_text or "Back Pressure" in valve_type_text:
                valve_type = "BPV"
            else:
                valve_type = "None"
            cv_text = self.valve_inputs.get('cv', QLineEdit()).text()
            if not cv_text:
                return {'enabled': False}
            config = {
                'enabled': True,
                'type': valve_type,
                'cv': float(cv_text)
            }
            if valve_type == "PCV":
                set_press = self.valve_inputs.get('set_pressure', QLineEdit()).text()
                if not set_press:
                    return {'enabled': False}
                config['set_pressure'] = float(set_press)
                config['set_pressure_unit'] = self.valve_inputs.get('set_pressure_unit', QComboBox()).currentText()
            elif valve_type == "BPV":
                flare_press = self.valve_inputs.get('flare_pressure', QLineEdit()).text()
                set_press = self.valve_inputs.get('set_pressure', QLineEdit()).text()
                if not flare_press or not set_press:
                    return {'enabled': False}
                config['flare_pressure'] = float(flare_press)
                config['flare_pressure_unit'] = self.valve_inputs.get('flare_pressure_unit', QComboBox()).currentText()
                config['set_pressure'] = float(set_press)
                config['set_pressure_unit'] = self.valve_inputs.get('set_pressure_unit', QComboBox()).currentText()
            return config
        except:
            return {'enabled': False}

    def collect_initial_conditions(self):
        try:
            return {
                'P_cavity': float(self.init_inputs.get('seal_cavity_1_pressure', QLineEdit()).text() or 10.0),
                'P_cavity_unit': self.p_unit.currentText() if hasattr(self, 'p_unit') else 'bar',
                'T_cavity': float(self.init_inputs.get('seal_cavity_1_temperature', QLineEdit()).text() or 30.0),
                'T_cavity_unit': self.t_unit.currentText() if hasattr(self, 't_unit') else '°C',
                'P_annulus': float(self.init_inputs.get('annulus_1_pressure', QLineEdit()).text() or 5.0),
                'P_annulus_unit': self.p_unit.currentText() if hasattr(self, 'p_unit') else 'bar',
                'T_annulus': float(self.init_inputs.get('annulus_1_temperature', QLineEdit()).text() or 28.0),
                'T_annulus_unit': self.t_unit.currentText() if hasattr(self, 't_unit') else '°C',
                'P_vent': float(self.init_inputs.get('vent_1_pressure', QLineEdit()).text() or 2.0),
                'P_vent_unit': self.p_unit.currentText() if hasattr(self, 'p_unit') else 'bar',
                'T_vent': float(self.init_inputs.get('vent_1_temperature', QLineEdit()).text() or 25.0),
                'T_vent_unit': self.t_unit.currentText() if hasattr(self, 't_unit') else '°C',
            }
        except:
            return DEFAULT_CONFIG['initial_conditions']

    # ========================================================================
    # MULTI-STAGE CALCULATION FUNCTIONS
    # ========================================================================
    
    def calculate_inlet_stage1(self):
        """Calculate Stage 1 (Head/Annulus) equivalent diameter"""
        try:
            width = float(self.flow_inputs['inlet_stage1_width'].text() or 0)
            width_unit = self.flow_inputs['inlet_stage1_width_unit'].currentText()
            
            # Convert to inches
            if width_unit == "mm":
                width_in = width / 25.4
            else:
                width_in = width
            
            # Using your data: width = 0.491 in → Area = 0.3987 in²
            # Scale proportionally
            area_in2 = (width_in / 0.491) * 0.3987
            
            # Equivalent diameter
            equiv_dia_in = np.sqrt(4 * area_in2 / np.pi)
            equiv_dia_mm = equiv_dia_in * 25.4
            
            self.inlet_stage1_equiv_dia = equiv_dia_in
            self.inlet_stage1_equiv_dia_label.setText(
                f"✓ Equiv Dia: {equiv_dia_in:.4f} in ({equiv_dia_mm:.2f} mm)\n"
                f"  Area: {area_in2:.4f} in²"
            )
            self.inlet_stage1_equiv_dia_label.setStyleSheet("color: #2e7d32; font-weight: bold;")
            self.add_log(f"Inlet Stage 1: width={width_in:.3f}in → equiv_dia={equiv_dia_in:.4f}in")
            
        except Exception as e:
            pass

    def calculate_inlet_stage2(self):
        """Calculate Stage 2 (Cartridge holes) equivalent diameter"""
        try:
            num_holes = self.flow_inputs['inlet_stage2_num_holes'].value()
            hole_dia = float(self.flow_inputs['inlet_stage2_hole_dia'].text() or 0)
            hole_dia_unit = self.flow_inputs['inlet_stage2_hole_dia_unit'].currentText()
            
            # Convert to inches
            if hole_dia_unit == "mm":
                hole_dia_in = hole_dia / 25.4
            else:
                hole_dia_in = hole_dia
            
            # Total area
            area_per_hole = np.pi * (hole_dia_in / 2)**2
            total_area = num_holes * area_per_hole
            
            # Equivalent diameter
            equiv_dia_in = np.sqrt(4 * total_area / np.pi)
            equiv_dia_mm = equiv_dia_in * 25.4
            
            self.inlet_stage2_equiv_dia = equiv_dia_in
            self.inlet_stage2_equiv_dia_label.setText(
                f"✓ Equiv Dia: {equiv_dia_in:.4f} in ({equiv_dia_mm:.2f} mm)\n"
                f"  Total Area: {total_area:.4f} in² ({num_holes} holes)"
            )
            self.inlet_stage2_equiv_dia_label.setStyleSheet("color: #2e7d32; font-weight: bold;")
            self.add_log(f"Inlet Stage 2: {num_holes} holes × {hole_dia_in:.4f}in → equiv_dia={equiv_dia_in:.4f}in")
            
        except Exception as e:
            pass

    def calculate_inlet_overall(self):
        """Calculate overall equivalent diameter (series combination)"""
        try:
            if self.inlet_stage1_equiv_dia <= 0 or self.inlet_stage2_equiv_dia <= 0:
                QMessageBox.warning(self, "Missing Data", 
                    "Please calculate both Stage 1 and Stage 2 first!")
                return
            
            d1 = self.inlet_stage1_equiv_dia  # inches
            d2 = self.inlet_stage2_equiv_dia  # inches
            
            # Area calculation
            a1 = np.pi * (d1/2)**2
            a2 = np.pi * (d2/2)**2
            
            # Series combination (pressure drop addition)
            # 1/A_eq² = 1/A1² + 1/A2²
            a_eq_inv_sq = 1/(a1**2) + 1/(a2**2)
            a_eq = np.sqrt(1 / a_eq_inv_sq)
            
            # Equivalent diameter
            d_eq_in = np.sqrt(4 * a_eq / np.pi)
            d_eq_mm = d_eq_in * 25.4
            
            # Determine governing stage
            if d1 < d2:
                governing = "Stage 1 (Head/Annulus)"
                restriction_ratio = d1 / d2
            else:
                governing = "Stage 2 (Cartridge)"
                restriction_ratio = d2 / d1
            
            self.inlet_overall_equiv_dia = d_eq_in
            self.inlet_overall_equiv_dia_label.setText(
                f"✓ Combined Equiv Dia: {d_eq_in:.4f} in ({d_eq_mm:.2f} mm)\n"
                f"  Governing Stage: {governing}\n"
                f"  Restriction Ratio: {restriction_ratio:.3f}"
            )
            self.inlet_overall_equiv_dia_label.setStyleSheet("color: #1565c0; font-weight: bold; font-size: 12px;")
            
            self.add_log(f"Inlet Overall: D_eq={d_eq_in:.4f}in (Stage1={d1:.4f}in, Stage2={d2:.4f}in)")
            self.add_log(f"  Governing: {governing}, Ratio={restriction_ratio:.3f}")
            
            QMessageBox.information(self, "Calculation Complete",
                f"Overall Equivalent Diameter: {d_eq_in:.4f} in\n\n"
                f"Stage 1: {d1:.4f} in\n"
                f"Stage 2: {d2:.4f} in\n"
                f"Governing: {governing}\n\n"
                f"This multi-stage model will be used in simulation\n"
                f"for accurate pressure drop calculation.")
            
        except Exception as e:
            pass

    def calculate_vent_stage1(self):
        """Calculate Vent Stage 1 (Cartridge exit holes) equivalent diameter"""
        try:
            num_holes = self.flow_inputs['vent_stage1_num_holes'].value()
            hole_dia = float(self.flow_inputs['vent_stage1_hole_dia'].text() or 0)
            hole_dia_unit = self.flow_inputs['vent_stage1_hole_dia_unit'].currentText()
            
            # Convert to inches
            if hole_dia_unit == "mm":
                hole_dia_in = hole_dia / 25.4
            else:
                hole_dia_in = hole_dia
            
            # Total area
            area_per_hole = np.pi * (hole_dia_in / 2)**2
            total_area = num_holes * area_per_hole
            
            # Equivalent diameter
            equiv_dia_in = np.sqrt(4 * total_area / np.pi)
            equiv_dia_mm = equiv_dia_in * 25.4
            
            self.vent_stage1_equiv_dia = equiv_dia_in
            self.vent_stage1_equiv_dia_label.setText(
                f"✓ Equiv Dia: {equiv_dia_in:.4f} in ({equiv_dia_mm:.2f} mm)\n"
                f"  Total Area: {total_area:.4f} in² ({num_holes} holes)"
            )
            self.vent_stage1_equiv_dia_label.setStyleSheet("color: #2e7d32; font-weight: bold;")
            self.add_log(f"Vent Stage 1: {num_holes} holes × {hole_dia_in:.4f}in → equiv_dia={equiv_dia_in:.4f}in")
            
        except Exception as e:
            pass

    def calculate_vent_stage2(self):
        """Calculate Vent Stage 2 (Vent head annulus) equivalent diameter"""
        try:
            width = float(self.flow_inputs['vent_stage2_width'].text() or 0)
            width_unit = self.flow_inputs['vent_stage2_width_unit'].currentText()
            
            # Convert to inches
            if width_unit == "mm":
                width_in = width / 25.4
            else:
                width_in = width
            
            # Estimate area (proportional scaling)
            # Assume similar to inlet: width = 0.350 in → Area ≈ 0.28 in² (scaled)
            area_in2 = (width_in / 0.350) * 0.28
            
            # Equivalent diameter
            equiv_dia_in = np.sqrt(4 * area_in2 / np.pi)
            equiv_dia_mm = equiv_dia_in * 25.4
            
            self.vent_stage2_equiv_dia = equiv_dia_in
            self.vent_stage2_equiv_dia_label.setText(
                f"✓ Equiv Dia: {equiv_dia_in:.4f} in ({equiv_dia_mm:.2f} mm)\n"
                f"  Area: {area_in2:.4f} in²"
            )
            self.vent_stage2_equiv_dia_label.setStyleSheet("color: #2e7d32; font-weight: bold;")
            self.add_log(f"Vent Stage 2: width={width_in:.3f}in → equiv_dia={equiv_dia_in:.4f}in")
            
        except Exception as e:
            pass

    def calculate_vent_overall(self):
        """Calculate vent overall equivalent diameter (series combination)"""
        try:
            if self.vent_stage1_equiv_dia <= 0 or self.vent_stage2_equiv_dia <= 0:
                QMessageBox.warning(self, "Missing Data", 
                    "Please calculate both Vent Stage 1 and Stage 2 first!")
                return
            
            d1 = self.vent_stage1_equiv_dia
            d2 = self.vent_stage2_equiv_dia
            
            a1 = np.pi * (d1/2)**2
            a2 = np.pi * (d2/2)**2
            
            a_eq_inv_sq = 1/(a1**2) + 1/(a2**2)
            a_eq = np.sqrt(1 / a_eq_inv_sq)
            
            d_eq_in = np.sqrt(4 * a_eq / np.pi)
            d_eq_mm = d_eq_in * 25.4
            
            if d1 < d2:
                governing = "Stage 1 (Cartridge)"
                restriction_ratio = d1 / d2
            else:
                governing = "Stage 2 (Head/Annulus)"
                restriction_ratio = d2 / d1
            
            self.vent_overall_equiv_dia = d_eq_in
            self.vent_overall_equiv_dia_label.setText(
                f"✓ Combined Equiv Dia: {d_eq_in:.4f} in ({d_eq_mm:.2f} mm)\n"
                f"  Governing Stage: {governing}\n"
                f"  Restriction Ratio: {restriction_ratio:.3f}"
            )
            self.vent_overall_equiv_dia_label.setStyleSheet("color: #1565c0; font-weight: bold; font-size: 12px;")
            
            self.add_log(f"Vent Overall: D_eq={d_eq_in:.4f}in (Stage1={d1:.4f}in, Stage2={d2:.4f}in)")
            
            QMessageBox.information(self, "Calculation Complete",
                f"Vent Overall Equivalent Diameter: {d_eq_in:.4f} in\n\n"
                f"Stage 1: {d1:.4f} in\n"
                f"Stage 2: {d2:.4f} in\n"
                f"Governing: {governing}")
            
        except Exception as e:
            pass

    # ========================================================================
    # PREFILL METHODS
    # ========================================================================
    
    def load_default_values(self):
        """Load default configuration with multi-stage values"""
        self.prefill_gas_compositions()
        self.prefill_volumes()
        self.prefill_geometry()
        self.prefill_flow_paths()
        self.prefill_initial_conditions()
        self.add_log("✓ Default multi-stage configuration loaded")

    def prefill_gas_compositions(self):
        if hasattr(self, 'process_gas_widget'):
            self._fill_gas_widget(self.process_gas_widget, DEFAULT_CONFIG['process_gas'])
        if hasattr(self, 'seal_gas_widget'):
            self._fill_gas_widget(self.seal_gas_widget, DEFAULT_CONFIG['seal_gas'])

    def _fill_gas_widget(self, widget, gas_config):
        widget.selected_table.setRowCount(0)
        widget.selected_components.clear()
        for comp, frac in zip(gas_config['components'], gas_config['fractions']):
            if comp in widget.all_components:
                widget.selected_components.append(comp)
                row_pos = widget.selected_table.rowCount()
                widget.selected_table.insertRow(row_pos)
                name_item = QTableWidgetItem(comp)
                name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
                fraction_item = QTableWidgetItem(str(frac))
                widget.selected_table.setItem(row_pos, 0, name_item)
                widget.selected_table.setItem(row_pos, 1, fraction_item)
        widget.pressure_input.setText(str(gas_config['pressure']))
        widget.temp_input.setText(str(gas_config['temperature']))
        widget.press_unit.setCurrentText(gas_config['pressure_unit'])
        widget.temp_unit.setCurrentText(gas_config['temperature_unit'])
        widget.filter_components()

    def prefill_volumes(self):
        if hasattr(self, 'vol_unit'):
            self.vol_unit.setCurrentText(DEFAULT_CONFIG['volumes']['unit'])
        if hasattr(self, 'volume_inputs'):
            for key, value in DEFAULT_CONFIG['volumes'].items():
                if key != 'unit' and key in self.volume_inputs:
                    self.volume_inputs[key].setText(str(value))

    def prefill_geometry(self):
        if hasattr(self, 'geometry_inputs'):
            config = DEFAULT_CONFIG['geometry']['seal_1']
            if 'seal_1_gap' in self.geometry_inputs:
                self.geometry_inputs['seal_1_gap'].setText(str(config['gap']))
            if 'seal_1_gap_unit' in self.geometry_inputs:
                self.geometry_inputs['seal_1_gap_unit'].setCurrentText(config['gap_unit'])
            if 'seal_1_diameter' in self.geometry_inputs:
                self.geometry_inputs['seal_1_diameter'].setText(str(config['diameter']))
            if 'seal_1_width' in self.geometry_inputs:
                self.geometry_inputs['seal_1_width'].setText(str(config['width']))

    def prefill_flow_paths(self):
        """Prefill flow paths including multi-stage values"""
        if not hasattr(self, 'flow_inputs'):
            return
        
        config = DEFAULT_CONFIG['flow_paths']
        
        # Inlet ports count
        if hasattr(self, 'num_inlet_ports_spin'):
            self.num_inlet_ports_spin.setValue(config['num_inlet_ports'])
        
        # ===== INLET STAGE 1 =====
        stage1 = config['inlet_stage1']
        if 'inlet_stage1_width' in self.flow_inputs:
            self.flow_inputs['inlet_stage1_width'].setText(str(stage1['width']))
        if 'inlet_stage1_width_unit' in self.flow_inputs:
            self.flow_inputs['inlet_stage1_width_unit'].setCurrentText(stage1['width_unit'])
        if 'inlet_stage1_length' in self.flow_inputs:
            self.flow_inputs['inlet_stage1_length'].setText(str(stage1['length']))
        if 'inlet_stage1_length_unit' in self.flow_inputs:
            self.flow_inputs['inlet_stage1_length_unit'].setCurrentText(stage1['length_unit'])
        
        self.inlet_stage1_equiv_dia = stage1['equiv_dia']
        
        # ===== INLET STAGE 2 =====
        stage2 = config['inlet_stage2']
        if 'inlet_stage2_num_holes' in self.flow_inputs:
            self.flow_inputs['inlet_stage2_num_holes'].setValue(stage2['num_holes'])
        if 'inlet_stage2_hole_dia' in self.flow_inputs:
            self.flow_inputs['inlet_stage2_hole_dia'].setText(str(stage2['hole_dia']))
        if 'inlet_stage2_hole_dia_unit' in self.flow_inputs:
            self.flow_inputs['inlet_stage2_hole_dia_unit'].setCurrentText(stage2['hole_dia_unit'])
        if 'inlet_stage2_hole_depth' in self.flow_inputs:
            self.flow_inputs['inlet_stage2_hole_depth'].setText(str(stage2['hole_depth']))
        if 'inlet_stage2_hole_depth_unit' in self.flow_inputs:
            self.flow_inputs['inlet_stage2_hole_depth_unit'].setCurrentText(stage2['hole_depth_unit'])
        if 'inlet_stage2_cd' in self.flow_inputs:
            self.flow_inputs['inlet_stage2_cd'].setText(str(stage2['Cd']))
        
        self.inlet_stage2_equiv_dia = stage2['equiv_dia']
        
        # Labyrinth
        if 'labyrinth_1_shaft_od' in self.flow_inputs:
            self.flow_inputs['labyrinth_1_shaft_od'].setText(str(config['lab_shaft_od']))
        if 'labyrinth_1_shaft_od_unit' in self.flow_inputs:
            self.flow_inputs['labyrinth_1_shaft_od_unit'].setCurrentText(config['lab_shaft_od_unit'])
        if 'labyrinth_1_clearance' in self.flow_inputs:
            self.flow_inputs['labyrinth_1_clearance'].setText(str(config['lab_clearance']))
        if 'labyrinth_1_clearance_unit' in self.flow_inputs:
            self.flow_inputs['labyrinth_1_clearance_unit'].setCurrentText(config['lab_clearance_unit'])
        if 'labyrinth_1_length' in self.flow_inputs:
            self.flow_inputs['labyrinth_1_length'].setText(str(config['lab_length']))
        if 'labyrinth_1_length_unit' in self.flow_inputs:
            self.flow_inputs['labyrinth_1_length_unit'].setCurrentText(config['lab_length_unit'])
        if 'labyrinth_1_teeth' in self.flow_inputs:
            self.flow_inputs['labyrinth_1_teeth'].setText(str(config['lab_teeth']))
        
        # Vent orifices count
        if hasattr(self, 'num_vent_orifices_spin'):
            self.num_vent_orifices_spin.setValue(config['num_vent_orifices'])
        
        # ===== VENT STAGE 1 =====
        vstage1 = config['vent_stage1']
        if 'vent_stage1_num_holes' in self.flow_inputs:
            self.flow_inputs['vent_stage1_num_holes'].setValue(vstage1['num_holes'])
        if 'vent_stage1_hole_dia' in self.flow_inputs:
            self.flow_inputs['vent_stage1_hole_dia'].setText(str(vstage1['hole_dia']))
        if 'vent_stage1_hole_dia_unit' in self.flow_inputs:
            self.flow_inputs['vent_stage1_hole_dia_unit'].setCurrentText(vstage1['hole_dia_unit'])
        if 'vent_stage1_hole_depth' in self.flow_inputs:
            self.flow_inputs['vent_stage1_hole_depth'].setText(str(vstage1['hole_depth']))
        if 'vent_stage1_hole_depth_unit' in self.flow_inputs:
            self.flow_inputs['vent_stage1_hole_depth_unit'].setCurrentText(vstage1['hole_depth_unit'])
        if 'vent_stage1_cd' in self.flow_inputs:
            self.flow_inputs['vent_stage1_cd'].setText(str(vstage1['Cd']))
        
        self.vent_stage1_equiv_dia = vstage1['equiv_dia']
        
        # ===== VENT STAGE 2 =====
        vstage2 = config['vent_stage2']
        if 'vent_stage2_width' in self.flow_inputs:
            self.flow_inputs['vent_stage2_width'].setText(str(vstage2['width']))
        if 'vent_stage2_width_unit' in self.flow_inputs:
            self.flow_inputs['vent_stage2_width_unit'].setCurrentText(vstage2['width_unit'])
        if 'vent_stage2_length' in self.flow_inputs:
            self.flow_inputs['vent_stage2_length'].setText(str(vstage2['length']))
        if 'vent_stage2_length_unit' in self.flow_inputs:
            self.flow_inputs['vent_stage2_length_unit'].setCurrentText(vstage2['length_unit'])
        
        self.vent_stage2_equiv_dia = vstage2['equiv_dia']
        
        # Auto-calculate and display
        QTimer.singleShot(200, self.auto_calculate_all_stages)

    def auto_calculate_all_stages(self):
        """Automatically calculate all multi-stage values on load"""
        if hasattr(self, 'calculate_inlet_stage1'):
            self.calculate_inlet_stage1()
        if hasattr(self, 'calculate_inlet_stage2'):
            self.calculate_inlet_stage2()
        if hasattr(self, 'calculate_inlet_overall'):
            self.calculate_inlet_overall()
        if hasattr(self, 'calculate_vent_stage1'):
            self.calculate_vent_stage1()
        if hasattr(self, 'calculate_vent_stage2'):
            self.calculate_vent_stage2()
        if hasattr(self, 'calculate_vent_overall'):
            self.calculate_vent_overall()

    def prefill_initial_conditions(self):
        if hasattr(self, 'p_unit'):
            self.p_unit.setCurrentText(DEFAULT_CONFIG['initial_conditions']['P_cavity_unit'])
        if hasattr(self, 't_unit'):
            self.t_unit.setCurrentText(DEFAULT_CONFIG['initial_conditions']['T_cavity_unit'])
        if hasattr(self, 'init_inputs'):
            config = DEFAULT_CONFIG['initial_conditions']
            if 'seal_cavity_1_pressure' in self.init_inputs:
                self.init_inputs['seal_cavity_1_pressure'].setText(str(config['P_cavity']))
            if 'seal_cavity_1_temperature' in self.init_inputs:
                self.init_inputs['seal_cavity_1_temperature'].setText(str(config['T_cavity']))
            if 'annulus_1_pressure' in self.init_inputs:
                self.init_inputs['annulus_1_pressure'].setText(str(config['P_annulus']))
            if 'annulus_1_temperature' in self.init_inputs:
                self.init_inputs['annulus_1_temperature'].setText(str(config['T_annulus']))
            if 'vent_1_pressure' in self.init_inputs:
                self.init_inputs['vent_1_pressure'].setText(str(config['P_vent']))
            if 'vent_1_temperature' in self.init_inputs:
                self.init_inputs['vent_1_temperature'].setText(str(config['T_vent']))
    # ========================================================================
    # SECTION BUILDERS
    # ========================================================================
    
    def create_field_group(self, title, fields):
        """Helper to create a field group with title"""
        group = QFrame()
        layout = QFormLayout(group)
        layout.setSpacing(10)
        layout.setHorizontalSpacing(15)
        
        if title:
            title_label = QLabel(title)
            title_label.setStyleSheet("font-weight: bold; color: #1976d2; padding-bottom: 5px;")
            layout.addRow(title_label)
        
        for label_text, widget in fields:
            label = QLabel(label_text)
            layout.addRow(label, widget)
        
        return group

    def build_seal_type_section(self):
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        title = QLabel("Seal Configuration Type")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)
        
        type_layout = QHBoxLayout()
        type_label = QLabel("Seal Type:")
        self.seal_type_combo = QComboBox()
        self.seal_type_combo.addItems(["Single", "Double", "Tandem"])
        self.seal_type_combo.setFixedWidth(200)
        type_layout.addWidget(type_label)
        type_layout.addWidget(self.seal_type_combo)
        type_layout.addStretch()
        layout.addLayout(type_layout)
        
        info_frame = QFrame()
        info_frame.setStyleSheet("background: #f5f5f5; border: 1px solid #ddd; border-radius: 4px; padding: 15px;")
        info_layout = QVBoxLayout(info_frame)
        
        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        self.update_info_text()
        info_layout.addWidget(self.info_label)
        layout.addWidget(info_frame)
        
        layout.addStretch()
        widget.setLayout(layout)
        return widget
    
    def update_info_text(self):
        info_texts = {
            "Single": "Single Seal: Process Gas + Seal Gas | 1 Cavity, 1 Annulus, 1 Vent | Multi-Stage Flow Model Active",
            "Double": "Double Seal: 3 Gas Streams | 2 Cavities, 2 Annuli, 2 Vents",
            "Tandem": "Tandem Seal: 4 Gas Streams | 3 Cavities, 2 Annuli, 2 Vents"
        }
        if hasattr(self, 'info_label'):
            self.info_label.setText(info_texts.get(self.seal_type, ""))

    def build_gas_compositions_section(self):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        title = QLabel("Gas Composition Configuration")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)
        
        self.process_gas_widget = GasMixtureWidget(DEFAULT_COMPONENTS, "Process Gas")
        process_box = QGroupBox("Process Gas")
        process_layout = QVBoxLayout()
        process_layout.addWidget(self.process_gas_widget)
        process_box.setLayout(process_layout)
        layout.addWidget(process_box)
        
        copy_btn = QPushButton("Copy Process Gas → Seal Gas")
        copy_btn.clicked.connect(self.copy_process_to_seal)
        layout.addWidget(copy_btn)
        
        self.seal_gas_widget = GasMixtureWidget(DEFAULT_COMPONENTS, "Seal Gas")
        seal_box = QGroupBox("Seal Gas")
        seal_layout = QVBoxLayout()
        seal_layout.addWidget(self.seal_gas_widget)
        seal_box.setLayout(seal_layout)
        layout.addWidget(seal_box)
        
        layout.addStretch()
        return container

    def copy_process_to_seal(self):
        src = self.process_gas_widget
        dst = self.seal_gas_widget
        dst.selected_table.setRowCount(0)
        dst.selected_components.clear()
        src_comps, src_fractions = src.get_composition()
        if src_comps and src_fractions:
            for comp, fraction in zip(src_comps, src_fractions):
                dst.selected_components.append(comp)
                row_pos = dst.selected_table.rowCount()
                dst.selected_table.insertRow(row_pos)
                name_item = QTableWidgetItem(comp)
                name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
                fraction_item = QTableWidgetItem(str(fraction))
                dst.selected_table.setItem(row_pos, 0, name_item)
                dst.selected_table.setItem(row_pos, 1, fraction_item)
        dst.pressure_input.setText(src.pressure_input.text())
        dst.temp_input.setText(src.temp_input.text())
        dst.press_unit.setCurrentText(src.press_unit.currentText())
        dst.temp_unit.setCurrentText(src.temp_unit.currentText())
        dst.filter_components()
        self.add_log("Process Gas copied to Seal Gas")

    def build_volumes_section(self):
        box = QGroupBox("Volume Configuration")
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        unit_layout = QHBoxLayout()
        unit_label = QLabel("Volume Unit:")
        self.vol_unit = QComboBox()
        self.vol_unit.addItems(["L", "m³", "cm³"])
        self.vol_unit.setFixedWidth(100)
        unit_layout.addWidget(unit_label)
        unit_layout.addWidget(self.vol_unit)
        unit_layout.addStretch()
        main_layout.addLayout(unit_layout)
        
        seal_fields = []
        field = QLineEdit()
        field.setFixedWidth(200)
        seal_fields.append(("Seal Cavity Volume:", field))
        self.volume_inputs['seal_cavity_1'] = field
        main_layout.addWidget(self.create_field_group("Seal Cavity", seal_fields))
        
        annular_fields = []
        field = QLineEdit()
        field.setFixedWidth(200)
        annular_fields.append(("Annular Volume:", field))
        self.volume_inputs['annulus_1'] = field
        main_layout.addWidget(self.create_field_group("Annulus", annular_fields))
        
        vent_fields = []
        field = QLineEdit()
        field.setFixedWidth(200)
        vent_fields.append(("Vent Line Volume:", field))
        self.volume_inputs['vent_1'] = field
        main_layout.addWidget(self.create_field_group("Vent Line", vent_fields))

        main_layout.addStretch()
        box.setLayout(main_layout)
        return box

    def build_geometry_section(self):
        box = QGroupBox("Seal Geometry")
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        fields = []
        
        gap_field = QLineEdit()
        gap_field.setFixedWidth(150)
        gap_unit = QComboBox()
        gap_unit.addItems(["μm", "mm"])
        gap_unit.setFixedWidth(80)
        gap_row = QHBoxLayout()
        gap_row.addWidget(gap_field)
        gap_row.addWidget(gap_unit)
        gap_row.addStretch()
        gap_widget = QWidget()
        gap_widget.setLayout(gap_row)
        fields.append(("Seal Face Gap:", gap_widget))
        self.geometry_inputs['seal_1_gap'] = gap_field
        self.geometry_inputs['seal_1_gap_unit'] = gap_unit

        dia_field = QLineEdit()
        dia_field.setFixedWidth(150)
        fields.append(("Seal Face Diameter (mm):", dia_field))
        self.geometry_inputs['seal_1_diameter'] = dia_field

        width_field = QLineEdit()
        width_field.setFixedWidth(150)
        fields.append(("Seal Face Width (mm):", width_field))
        self.geometry_inputs['seal_1_width'] = width_field

        main_layout.addWidget(self.create_field_group("Seal Geometry", fields))
        main_layout.addStretch()
        box.setLayout(main_layout)
        return box

    def build_flow_section(self):
        """Build flow paths section with multi-stage inlet configuration (AUTO-CALCULATE VERSION)"""
        box = QGroupBox("Flow Path Configuration - Multi-Stage Model")
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # Info banner
        info_banner = QFrame()
        info_banner.setStyleSheet("background: #e3f2fd; border: 1px solid #90caf9; border-radius: 4px; padding: 10px;")
        info_layout = QVBoxLayout(info_banner)
        info_label = QLabel("🔬 <b>Multi-Stage Flow Model Active</b><br>"
                        "Inlet: Head Annulus → Cartridge Holes<br>"
                        "Accurate pressure drop calculation through each stage<br>"
                        "✅ <b>Auto-calculated when simulation starts</b>")  # ← MODIFIED
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: #1565c0; font-size: 12px; background: transparent;")
        info_layout.addWidget(info_label)
        main_layout.addWidget(info_banner)
        
        # ===== INLET CONFIGURATION =====
        inlet_title = QLabel("━━━ INLET PORT CONFIGURATION ━━━")
        inlet_title.setStyleSheet("font-weight: bold; font-size: 14px; color: #1976d2; margin-top: 10px;")
        main_layout.addWidget(inlet_title)
        
        inlet_count_layout = QHBoxLayout()
        inlet_count_label = QLabel("Number of Inlet Ports:")
        self.num_inlet_ports_spin = QSpinBox()
        self.num_inlet_ports_spin.setMinimum(1)
        self.num_inlet_ports_spin.setMaximum(20)
        self.num_inlet_ports_spin.setValue(1)
        self.num_inlet_ports_spin.setFixedWidth(80)
        inlet_count_layout.addWidget(inlet_count_label)
        inlet_count_layout.addWidget(self.num_inlet_ports_spin)
        inlet_count_layout.addStretch()
        main_layout.addLayout(inlet_count_layout)
        
        # INLET STAGE 1: Head/Annulus
        stage1_group = QGroupBox("Stage 1: Supply Head (Annular Passage)")
        stage1_group.setStyleSheet("QGroupBox { background: #f0f4f8; }")
        stage1_layout = QFormLayout()
        
        annulus_width = QLineEdit()
        annulus_width.setFixedWidth(120)
        annulus_width.setPlaceholderText("0.491")
        annulus_width_unit = QComboBox()
        annulus_width_unit.addItems(["in", "mm"])
        annulus_width_unit.setFixedWidth(60)
        annulus_width_row = QHBoxLayout()
        annulus_width_row.addWidget(annulus_width)
        annulus_width_row.addWidget(annulus_width_unit)
        annulus_width_row.addStretch()
        annulus_width_container = QWidget()
        annulus_width_container.setLayout(annulus_width_row)
        stage1_layout.addRow("Annulus Width:", annulus_width_container)
        self.flow_inputs['inlet_stage1_width'] = annulus_width
        self.flow_inputs['inlet_stage1_width_unit'] = annulus_width_unit
        
        stage1_length = QLineEdit()
        stage1_length.setFixedWidth(120)
        stage1_length.setPlaceholderText("0.5")
        stage1_length_unit = QComboBox()
        stage1_length_unit.addItems(["in", "mm"])
        stage1_length_unit.setFixedWidth(60)
        stage1_length_row = QHBoxLayout()
        stage1_length_row.addWidget(stage1_length)
        stage1_length_row.addWidget(stage1_length_unit)
        stage1_length_row.addStretch()
        stage1_length_container = QWidget()
        stage1_length_container.setLayout(stage1_length_row)
        stage1_layout.addRow("Axial Length:", stage1_length_container)
        self.flow_inputs['inlet_stage1_length'] = stage1_length
        self.flow_inputs['inlet_stage1_length_unit'] = stage1_length_unit
        
        # REMOVED: Equiv Dia label (mgole1031 - 2025-10-19 11:55:47 UTC)
        # REMOVED: Calculate Stage 1 button (auto-calculated on Start)
        
        stage1_group.setLayout(stage1_layout)
        main_layout.addWidget(stage1_group)
        
        # INLET STAGE 2: Cartridge/Holes
        stage2_group = QGroupBox("Stage 2: Cartridge (Multiple Inlet Holes)")
        stage2_group.setStyleSheet("QGroupBox { background: #f0f8f4; }")
        stage2_layout = QFormLayout()
        
        num_holes = QSpinBox()
        num_holes.setMinimum(1)
        num_holes.setMaximum(100)
        num_holes.setValue(18)
        num_holes.setFixedWidth(80)
        stage2_layout.addRow("Number of Holes:", num_holes)
        self.flow_inputs['inlet_stage2_num_holes'] = num_holes
        
        hole_dia = QLineEdit()
        hole_dia.setFixedWidth(120)
        hole_dia.setPlaceholderText("0.3346")
        hole_dia_unit = QComboBox()
        hole_dia_unit.addItems(["in", "mm"])
        hole_dia_unit.setFixedWidth(60)
        hole_dia_row = QHBoxLayout()
        hole_dia_row.addWidget(hole_dia)
        hole_dia_row.addWidget(hole_dia_unit)
        hole_dia_row.addStretch()
        hole_dia_container = QWidget()
        hole_dia_container.setLayout(hole_dia_row)
        stage2_layout.addRow("Hole Diameter:", hole_dia_container)
        self.flow_inputs['inlet_stage2_hole_dia'] = hole_dia
        self.flow_inputs['inlet_stage2_hole_dia_unit'] = hole_dia_unit
        
        hole_depth = QLineEdit()
        hole_depth.setFixedWidth(120)
        hole_depth.setPlaceholderText("0.25")
        hole_depth_unit = QComboBox()
        hole_depth_unit.addItems(["in", "mm"])
        hole_depth_unit.setFixedWidth(60)
        hole_depth_row = QHBoxLayout()
        hole_depth_row.addWidget(hole_depth)
        hole_depth_row.addWidget(hole_depth_unit)
        hole_depth_row.addStretch()
        hole_depth_container = QWidget()
        hole_depth_container.setLayout(hole_depth_row)
        stage2_layout.addRow("Hole Depth:", hole_depth_container)
        self.flow_inputs['inlet_stage2_hole_depth'] = hole_depth
        self.flow_inputs['inlet_stage2_hole_depth_unit'] = hole_depth_unit
        
        cd_field = QLineEdit()
        cd_field.setText("0.62")
        cd_field.setFixedWidth(80)
        stage2_layout.addRow("Discharge Coeff (Cd):", cd_field)
        self.flow_inputs['inlet_stage2_cd'] = cd_field
        
        # REMOVED: Equiv Dia label (mgole1031 - 2025-10-19 11:55:47 UTC)
        # REMOVED: Calculate Stage 2 button (auto-calculated on Start)
        
        stage2_group.setLayout(stage2_layout)
        main_layout.addWidget(stage2_group)
        
        # REMOVED: Overall Inlet Equivalent section (mgole1031 - 2025-10-19 11:55:47 UTC)
        # Auto-calculated on Start, no UI display needed
        
        # ===== LABYRINTH =====
        lab_title = QLabel("━━━ LABYRINTH SEAL ━━━")
        lab_title.setStyleSheet("font-weight: bold; font-size: 14px; color: #1976d2; margin-top: 15px;")
        main_layout.addWidget(lab_title)
        
        lab_fields = []
        
        shaft_dia_field = QLineEdit()
        shaft_dia_field.setFixedWidth(120)
        shaft_dia_unit = QComboBox()
        shaft_dia_unit.addItems(["mm", "cm", "m"])
        shaft_dia_unit.setFixedWidth(60)
        shaft_dia_row = QHBoxLayout()
        shaft_dia_row.addWidget(shaft_dia_field)
        shaft_dia_row.addWidget(shaft_dia_unit)
        shaft_dia_row.addStretch()
        shaft_dia_widget = QWidget()
        shaft_dia_widget.setLayout(shaft_dia_row)
        lab_fields.append(("Shaft OD:", shaft_dia_widget))
        self.flow_inputs['labyrinth_1_shaft_od'] = shaft_dia_field
        self.flow_inputs['labyrinth_1_shaft_od_unit'] = shaft_dia_unit

        clearance_field = QLineEdit()
        clearance_field.setFixedWidth(120)
        clearance_unit = QComboBox()
        clearance_unit.addItems(["mm", "μm"])
        clearance_unit.setFixedWidth(60)
        clearance_row = QHBoxLayout()
        clearance_row.addWidget(clearance_field)
        clearance_row.addWidget(clearance_unit)
        clearance_row.addStretch()
        clearance_widget = QWidget()
        clearance_widget.setLayout(clearance_row)
        lab_fields.append(("Radial Clearance:", clearance_widget))
        self.flow_inputs['labyrinth_1_clearance'] = clearance_field
        self.flow_inputs['labyrinth_1_clearance_unit'] = clearance_unit

        length_field = QLineEdit()
        length_field.setFixedWidth(120)
        length_unit = QComboBox()
        length_unit.addItems(["mm", "cm", "m"])
        length_unit.setFixedWidth(60)
        length_row = QHBoxLayout()
        length_row.addWidget(length_field)
        length_row.addWidget(length_unit)
        length_row.addStretch()
        length_widget = QWidget()
        length_widget.setLayout(length_row)
        lab_fields.append(("Axial Length:", length_widget))
        self.flow_inputs['labyrinth_1_length'] = length_field
        self.flow_inputs['labyrinth_1_length_unit'] = length_unit

        teeth_field = QLineEdit()
        teeth_field.setFixedWidth(120)
        lab_fields.append(("Number of Teeth:", teeth_field))
        self.flow_inputs['labyrinth_1_teeth'] = teeth_field

        main_layout.addWidget(self.create_field_group(None, lab_fields))
        
        main_layout.addStretch()
        box.setLayout(main_layout)
        return box
        
    def build_vent_properties_section(self):
        """Build vent properties section with multi-stage vent configuration"""
        box = QGroupBox("Vent Properties - Multi-Stage Model")
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # Info banner
        info_banner = QFrame()
        info_banner.setStyleSheet("background: #fff3e0; border: 1px solid #ffb74d; border-radius: 4px; padding: 10px;")
        info_layout = QVBoxLayout(info_banner)
        info_label = QLabel("🔬 <b>Multi-Stage Vent Model Active</b><br>"
                           "Vent: Cartridge Exit Holes → Vent Head Annulus<br>"
                           "Accurate pressure drop calculation through each stage")
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: #e65100; font-size: 12px; background: transparent;")
        info_layout.addWidget(info_label)
        main_layout.addWidget(info_banner)
        
        # ===== VENT CONFIGURATION =====
        vent_title = QLabel("━━━ VENT PORT CONFIGURATION ━━━")
        vent_title.setStyleSheet("font-weight: bold; font-size: 14px; color: #1976d2; margin-top: 10px;")
        main_layout.addWidget(vent_title)
        
        vent_count_layout = QHBoxLayout()
        vent_count_label = QLabel("Number of Vent Orifices:")
        self.num_vent_orifices_spin = QSpinBox()
        self.num_vent_orifices_spin.setMinimum(1)
        self.num_vent_orifices_spin.setMaximum(20)
        self.num_vent_orifices_spin.setValue(1)
        self.num_vent_orifices_spin.setFixedWidth(80)
        vent_count_layout.addWidget(vent_count_label)
        vent_count_layout.addWidget(self.num_vent_orifices_spin)
        vent_count_layout.addStretch()
        main_layout.addLayout(vent_count_layout)
        
        # VENT STAGE 1: Cartridge Exit Holes
        vstage1_group = QGroupBox("Stage 1: Cartridge Exit (Multiple Holes)")
        vstage1_group.setStyleSheet("QGroupBox { background: #f0f8f4; }")
        vstage1_layout = QFormLayout()
        
        vnum_holes = QSpinBox()
        vnum_holes.setMinimum(1)
        vnum_holes.setMaximum(100)
        vnum_holes.setValue(12)
        vnum_holes.setFixedWidth(80)
        vstage1_layout.addRow("Number of Holes:", vnum_holes)
        self.flow_inputs['vent_stage1_num_holes'] = vnum_holes
        
        vhole_dia = QLineEdit()
        vhole_dia.setFixedWidth(120)
        vhole_dia.setPlaceholderText("0.280")
        vhole_dia_unit = QComboBox()
        vhole_dia_unit.addItems(["in", "mm"])
        vhole_dia_unit.setFixedWidth(60)
        vhole_dia_row = QHBoxLayout()
        vhole_dia_row.addWidget(vhole_dia)
        vhole_dia_row.addWidget(vhole_dia_unit)
        vhole_dia_row.addStretch()
        vhole_dia_container = QWidget()
        vhole_dia_container.setLayout(vhole_dia_row)
        vstage1_layout.addRow("Hole Diameter:", vhole_dia_container)
        self.flow_inputs['vent_stage1_hole_dia'] = vhole_dia
        self.flow_inputs['vent_stage1_hole_dia_unit'] = vhole_dia_unit
        
        vhole_depth = QLineEdit()
        vhole_depth.setFixedWidth(120)
        vhole_depth.setPlaceholderText("0.20")
        vhole_depth_unit = QComboBox()
        vhole_depth_unit.addItems(["in", "mm"])
        vhole_depth_unit.setFixedWidth(60)
        vhole_depth_row = QHBoxLayout()
        vhole_depth_row.addWidget(vhole_depth)
        vhole_depth_row.addWidget(vhole_depth_unit)
        vhole_depth_row.addStretch()
        vhole_depth_container = QWidget()
        vhole_depth_container.setLayout(vhole_depth_row)
        vstage1_layout.addRow("Hole Depth:", vhole_depth_container)
        self.flow_inputs['vent_stage1_hole_depth'] = vhole_depth
        self.flow_inputs['vent_stage1_hole_depth_unit'] = vhole_depth_unit
        
        vcd_field = QLineEdit()
        vcd_field.setText("0.62")
        vcd_field.setFixedWidth(80)
        vstage1_layout.addRow("Discharge Coeff (Cd):", vcd_field)
        self.flow_inputs['vent_stage1_cd'] = vcd_field
        


        
        vstage1_group.setLayout(vstage1_layout)
        main_layout.addWidget(vstage1_group)
        
        # VENT STAGE 2: Vent Head Annulus
        vstage2_group = QGroupBox("Stage 2: Vent Head (Annular Passage)")
        vstage2_group.setStyleSheet("QGroupBox { background: #f0f4f8; }")
        vstage2_layout = QFormLayout()
        
        vannulus_width = QLineEdit()
        vannulus_width.setFixedWidth(120)
        vannulus_width.setPlaceholderText("0.350")
        vannulus_width_unit = QComboBox()
        vannulus_width_unit.addItems(["in", "mm"])
        vannulus_width_unit.setFixedWidth(60)
        vannulus_width_row = QHBoxLayout()
        vannulus_width_row.addWidget(vannulus_width)
        vannulus_width_row.addWidget(vannulus_width_unit)
        vannulus_width_row.addStretch()
        vannulus_width_container = QWidget()
        vannulus_width_container.setLayout(vannulus_width_row)
        vstage2_layout.addRow("Annulus Width:", vannulus_width_container)
        self.flow_inputs['vent_stage2_width'] = vannulus_width
        self.flow_inputs['vent_stage2_width_unit'] = vannulus_width_unit
        
        vstage2_length = QLineEdit()
        vstage2_length.setFixedWidth(120)
        vstage2_length.setPlaceholderText("0.4")
        vstage2_length_unit = QComboBox()
        vstage2_length_unit.addItems(["in", "mm"])
        vstage2_length_unit.setFixedWidth(60)
        vstage2_length_row = QHBoxLayout()
        vstage2_length_row.addWidget(vstage2_length)
        vstage2_length_row.addWidget(vstage2_length_unit)
        vstage2_length_row.addStretch()
        vstage2_length_container = QWidget()
        vstage2_length_container.setLayout(vstage2_length_row)
        vstage2_layout.addRow("Axial Length:", vstage2_length_container)
        self.flow_inputs['vent_stage2_length'] = vstage2_length
        self.flow_inputs['vent_stage2_length_unit'] = vstage2_length_unit
        

        

        
        vstage2_group.setLayout(vstage2_layout)
        main_layout.addWidget(vstage2_group)
        
        # VENT OVERALL

        
        # ===== VALVE CONTROL =====
        valve_frame = QFrame()
        valve_frame.setStyleSheet("background: #f5f5f5; border: 1px solid #ddd; border-radius: 4px; padding: 15px; margin-top: 15px;")
        valve_layout = QVBoxLayout(valve_frame)
        
        valve_title = QLabel("Pressure Control Valve (Optional)")
        valve_title.setStyleSheet("font-weight: bold; font-size: 13px; color: #1976d2;")
        valve_layout.addWidget(valve_title)
        
        valve_enable = QCheckBox("Enable Valve")
        valve_layout.addWidget(valve_enable)
        self.valve_inputs['enabled'] = valve_enable
        
        valve_type_layout = QHBoxLayout()
        valve_type_label = QLabel("Valve Type:")
        valve_type_combo = QComboBox()
        valve_type_combo.addItems(["None", "Set Pressure Valve (PCV)", "Back Pressure Valve (BPV)"])
        valve_type_combo.setFixedWidth(220)
        valve_type_layout.addWidget(valve_type_label)
        valve_type_layout.addWidget(valve_type_combo)
        valve_type_layout.addStretch()
        valve_layout.addLayout(valve_type_layout)
        self.valve_inputs['type'] = valve_type_combo
        
        self.valve_fields_container = QWidget()
        self.valve_fields_layout = QFormLayout(self.valve_fields_container)
        self.valve_fields_layout.setSpacing(10)
        valve_type_combo.currentIndexChanged.connect(self.update_valve_fields)
        valve_layout.addWidget(self.valve_fields_container)
        self.update_valve_fields()
        
        main_layout.addWidget(valve_frame)
        
        # ===== PSV =====
        psv_frame = QFrame()
        psv_frame.setStyleSheet("background: #f5f5f5; border: 1px solid #ddd; border-radius: 4px; padding: 15px;")
        psv_layout = QVBoxLayout(psv_frame)
        
        psv_title = QLabel("Pressure Safety Valve (Optional)")
        psv_title.setStyleSheet("font-weight: bold; font-size: 13px; color: #1976d2;")
        psv_layout.addWidget(psv_title)
        
        psv_enable = QCheckBox("Enable PSV")
        psv_layout.addWidget(psv_enable)
        self.psv_inputs['enabled'] = psv_enable
        
        psv_fields_widget = QWidget()
        psv_fields_layout = QFormLayout(psv_fields_widget)
        psv_fields_layout.setSpacing(10)
        
        set_press_row = QHBoxLayout()
        set_press_field = QLineEdit()
        set_press_field.setFixedWidth(100)
        set_press_unit = QComboBox()
        set_press_unit.addItems(["bar", "kPa", "MPa", "psi"])
        set_press_unit.setFixedWidth(60)
        set_press_row.addWidget(set_press_field)
        set_press_row.addWidget(set_press_unit)
        set_press_row.addStretch()
        psv_fields_layout.addRow("Set Pressure:", set_press_row)
        self.psv_inputs['set_pressure'] = set_press_field
        self.psv_inputs['set_pressure_unit'] = set_press_unit
        
        orifice_area_field = QLineEdit()
        orifice_area_field.setFixedWidth(100)
        psv_fields_layout.addRow("Orifice Area (m²):", orifice_area_field)
        self.psv_inputs['orifice_area'] = orifice_area_field
        
        back_press_row = QHBoxLayout()
        back_press_field = QLineEdit()
        back_press_field.setFixedWidth(100)
        back_press_unit = QComboBox()
        back_press_unit.addItems(["bar", "kPa", "MPa", "psi"])
        back_press_unit.setFixedWidth(60)
        back_press_row.addWidget(back_press_field)
        back_press_row.addWidget(back_press_unit)
        back_press_row.addStretch()
        psv_fields_layout.addRow("Back Pressure:", back_press_row)
        self.psv_inputs['back_pressure'] = back_press_field
        self.psv_inputs['back_pressure_unit'] = back_press_unit
        
        psv_layout.addWidget(psv_fields_widget)
        main_layout.addWidget(psv_frame)
        
        main_layout.addStretch()
        box.setLayout(main_layout)
        return box

    def update_valve_fields(self):
        """Dynamically update valve input fields based on selected type"""
        while self.valve_fields_layout.count():
            child = self.valve_fields_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        
        valve_type = self.valve_inputs['type'].currentText()
        
        if "Set Pressure" in valve_type or "PCV" in valve_type:
            cv_field = QLineEdit()
            cv_field.setFixedWidth(100)
            self.valve_fields_layout.addRow("Valve Cv:", cv_field)
            self.valve_inputs['cv'] = cv_field
            
            set_press_row = QHBoxLayout()
            set_press_field = QLineEdit()
            set_press_field.setFixedWidth(100)
            set_press_unit = QComboBox()
            set_press_unit.addItems(["bar", "kPa", "MPa", "psi"])
            set_press_unit.setFixedWidth(60)
            set_press_row.addWidget(set_press_field)
            set_press_row.addWidget(set_press_unit)
            set_press_row.addStretch()
            set_press_container = QWidget()
            set_press_container.setLayout(set_press_row)
            self.valve_fields_layout.addRow("Set Pressure (P_vent):", set_press_container)
            self.valve_inputs['set_pressure'] = set_press_field
            self.valve_inputs['set_pressure_unit'] = set_press_unit
            
        elif "Back Pressure" in valve_type or "BPV" in valve_type:
            cv_field = QLineEdit()
            cv_field.setFixedWidth(100)
            self.valve_fields_layout.addRow("Valve Cv:", cv_field)
            self.valve_inputs['cv'] = cv_field
            
            flare_press_row = QHBoxLayout()
            flare_press_field = QLineEdit()
            flare_press_field.setPlaceholderText("1.013")
            flare_press_field.setFixedWidth(100)
            flare_press_unit = QComboBox()
            flare_press_unit.addItems(["bar", "kPa", "MPa", "psi"])
            flare_press_unit.setFixedWidth(60)
            flare_press_row.addWidget(flare_press_field)
            flare_press_row.addWidget(flare_press_unit)
            flare_press_row.addStretch()
            flare_press_container = QWidget()
            flare_press_container.setLayout(flare_press_row)
            self.valve_fields_layout.addRow("Flare Pressure (Downstream):", flare_press_container)
            self.valve_inputs['flare_pressure'] = flare_press_field
            self.valve_inputs['flare_pressure_unit'] = flare_press_unit
            
            back_press_row = QHBoxLayout()
            back_press_field = QLineEdit()
            back_press_field.setPlaceholderText("2.0")
            back_press_field.setFixedWidth(100)
            back_press_unit = QComboBox()
            back_press_unit.addItems(["bar", "kPa", "MPa", "psi"])
            back_press_unit.setFixedWidth(60)
            back_press_row.addWidget(back_press_field)
            back_press_row.addWidget(back_press_unit)
            back_press_row.addStretch()
            back_press_container = QWidget()
            back_press_container.setLayout(back_press_row)
            self.valve_fields_layout.addRow("Set Pressure (Setpoint):", back_press_container)
            self.valve_inputs['set_pressure'] = back_press_field
            self.valve_inputs['set_pressure_unit'] = back_press_unit

    def build_init_section(self):
        box = QGroupBox("Initial Conditions")
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        units_layout = QHBoxLayout()
        p_label = QLabel("Pressure Unit:")
        self.p_unit = QComboBox()
        self.p_unit.addItems(["bar", "kPa", "MPa"])
        self.p_unit.setFixedWidth(100)
        units_layout.addWidget(p_label)
        units_layout.addWidget(self.p_unit)
        units_layout.addSpacing(20)
        t_label = QLabel("Temperature Unit:")
        self.t_unit = QComboBox()
        self.t_unit.addItems(["°C", "K"])
        self.t_unit.setFixedWidth(100)
        units_layout.addWidget(t_label)
        units_layout.addWidget(self.t_unit)
        units_layout.addStretch()
        main_layout.addLayout(units_layout)
        
        cavity_fields = []
        p_field = QLineEdit()
        p_field.setFixedWidth(150)
        cavity_fields.append(("Pressure:", p_field))
        self.init_inputs['seal_cavity_1_pressure'] = p_field
        t_field = QLineEdit()
        t_field.setFixedWidth(150)
        cavity_fields.append(("Temperature:", t_field))
        self.init_inputs['seal_cavity_1_temperature'] = t_field
        main_layout.addWidget(self.create_field_group("Seal Cavity", cavity_fields))
        
        annulus_fields = []
        p_field = QLineEdit()
        p_field.setFixedWidth(150)
        annulus_fields.append(("Pressure:", p_field))
        self.init_inputs['annulus_1_pressure'] = p_field
        t_field = QLineEdit()
        t_field.setFixedWidth(150)
        annulus_fields.append(("Temperature:", t_field))
        self.init_inputs['annulus_1_temperature'] = t_field
        main_layout.addWidget(self.create_field_group("Annulus", annulus_fields))
        
        vent_fields = []
        p_field = QLineEdit()
        p_field.setFixedWidth(150)
        vent_fields.append(("Pressure:", p_field))
        self.init_inputs['vent_1_pressure'] = p_field
        t_field = QLineEdit()
        t_field.setFixedWidth(150)
        vent_fields.append(("Temperature:", t_field))
        self.init_inputs['vent_1_temperature'] = t_field
        main_layout.addWidget(self.create_field_group("Vent Line", vent_fields))

        main_layout.addStretch()
        box.setLayout(main_layout)
        return box

    def build_sim_section(self):
        box = QGroupBox("Simulation Control")
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        info = QLabel("Use toolbar buttons or menu to control simulation.\n"
                     "Click Setup to configure time parameters.\n\n"
                     "Multi-Stage Flow Model is active by default.")
        info.setWordWrap(True)
        layout.addWidget(info)
        
        layout.addStretch()
        box.setLayout(layout)
        return box

    def build_logs_section(self):
        box = QGroupBox("System Logs")
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(20, 20, 20, 20)
        
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMinimumHeight(500)
        layout.addWidget(self.log_text)
        
        btn_layout = QHBoxLayout()
        clear_btn = QPushButton("Clear Logs")
        clear_btn.clicked.connect(self.clear_logs)
        btn_layout.addWidget(clear_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
        box.setLayout(layout)
        return box
    
    def clear_logs(self):
        self.log_text.clear()
        self.simulation_data["logs"].clear()
        self.add_log("Logs cleared")

    def build_results_section(self):
        """Build results section with grouped columns"""
        box = QGroupBox("Simulation Results")
        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(20, 20, 20, 20)
        
        info_frame = QFrame()
        info_frame.setStyleSheet("background: #e3f2fd; border: 1px solid #90caf9; border-radius: 4px; padding: 8px;")
        info_layout = QHBoxLayout(info_frame)
        info_label = QLabel("📊 Real-time results grouped by measurement type: Time | Pressures | Temperatures | Flow Rates | Status")
        info_label.setStyleSheet("color: #1565c0; font-size: 11px; font-weight: bold;")
        info_layout.addWidget(info_label)
        layout.addWidget(info_frame)
        
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(15)
        
        headers = [
            "Time (s)",
            "Cavity Pressure (bar)", "Annulus Pressure (bar)", "Vent Line Pressure (bar)",
            "Cavity Temperature (°C)", "Annulus Temperature (°C)", "Vent Line Temperature (°C)",
            "Inlet Flow Rate (kg/s)", "Labyrinth Flow Rate (kg/s)", "Seal Leak Flow Rate (kg/s)",
            "Vent Orifice Flow Rate (kg/s)", "Valve Flow Rate (kg/s)", "PSV Flow Rate (kg/s)",
            "Valve Status", "PSV Status"
        ]
        
        self.results_table.setHorizontalHeaderLabels(headers)
        
        header = self.results_table.horizontalHeader()
        for i in range(15):
            header.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        
        self.results_table.setMinimumHeight(500)
        
        # Color-coded headers
        self.results_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd;
                gridline-color: #e0e0e0;
                background: white;
            }
            QTableWidget::item {
                padding: 5px;
                border-bottom: 1px solid #f0f0f0;
            }
            QHeaderView::section {
                background: #f5f5f5;
                border: none;
                border-right: 1px solid #ddd;
                border-bottom: 2px solid #999;
                padding: 8px 6px;
                font-weight: bold;
                font-size: 10px;
                color: #333;
            }
            QHeaderView::section:nth-child(1) {
                background: #e3f2fd;
                color: #0d47a1;
                border-bottom: 3px solid #1976d2;
            }
            QHeaderView::section:nth-child(2),
            QHeaderView::section:nth-child(3),
            QHeaderView::section:nth-child(4) {
                background: #bbdefb;
                color: #1565c0;
                border-bottom: 3px solid #1976d2;
            }
            QHeaderView::section:nth-child(5),
            QHeaderView::section:nth-child(6),
            QHeaderView::section:nth-child(7) {
                background: #ffe0b2;
                color: #e65100;
                border-bottom: 3px solid #ff9800;
            }
            QHeaderView::section:nth-child(8),
            QHeaderView::section:nth-child(9),
            QHeaderView::section:nth-child(10),
            QHeaderView::section:nth-child(11),
            QHeaderView::section:nth-child(12),
            QHeaderView::section:nth-child(13) {
                background: #c8e6c9;
                color: #2e7d32;
                border-bottom: 3px solid #4caf50;
            }
            QHeaderView::section:nth-child(14),
            QHeaderView::section:nth-child(15) {
                background: #e0e0e0;
                color: #424242;
                border-bottom: 3px solid #757575;
            }
        """)
        
        layout.addWidget(self.results_table)
        
        btn_layout = QHBoxLayout()
        
        clear_btn = QPushButton("Clear Results")
        clear_btn.clicked.connect(lambda: self.results_table.setRowCount(0))
        btn_layout.addWidget(clear_btn)
        
        export_btn = QPushButton("Export to CSV")
        export_btn.clicked.connect(self.export_results_csv)
        btn_layout.addWidget(export_btn)
        
        load_last_btn = QPushButton("Load Last as Initial Conditions")
        load_last_btn.clicked.connect(self.load_last_results)
        btn_layout.addWidget(load_last_btn)
        
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
        box.setLayout(layout)
        return box
    
    def export_results_csv(self):
        filename, _ = QFileDialog.getSaveFileName(self, "Export Results", "", "CSV Files (*.csv)")
        if filename:
            if not filename.endswith('.csv'):
                filename += '.csv'
            try:
                with open(filename, 'w') as f:
                    headers = []
                    for col in range(self.results_table.columnCount()):
                        headers.append(self.results_table.horizontalHeaderItem(col).text())
                    f.write(','.join(headers) + '\n')
                    for row in range(self.results_table.rowCount()):
                        row_data = []
                        for col in range(self.results_table.columnCount()):
                            item = self.results_table.item(row, col)
                            row_data.append(item.text() if item else '')
                        f.write(','.join(row_data) + '\n')
                self.statusBar.showMessage(f"Results exported to {filename}")
                self.add_log(f"Results exported to {filename}")
                QMessageBox.information(self, "Exported", f"Results exported to:\n{filename}")
            except Exception as e:
                QMessageBox.critical(self, "Export Error", f"Failed:\n{str(e)}")

    def update_location_labels(self):
        """
        Update checkbox labels based on selected property
        
        Author: mgole1031
        Date: 2025-10-19 14:51:53 UTC
        
        For Flow Rate:
        - Cavity → Inlet Flow
        - Annulus → Labyrinth Flow
        - Vent → Vent Orifice Flow
        - Seal → Seal Leakage Flow  ← NEW!
        """
        
        property_type = self.graph_property_combo.currentText()
        
        if property_type == "Flow Rate":
            # Change labels for flow rate
            self.graph_cb_cavity.setText("Inlet Flow")
            self.graph_cb_annulus.setText("Labyrinth Flow")
            self.graph_cb_vent.setText("Vent Orifice Flow")
            self.graph_cb_seal.setText("Seal Leakage")  # ← NEW!
            self.loc_label.setText("Flow Types:")
        else:
            # Default labels for Pressure/Temperature
            self.graph_cb_cavity.setText("Cavity")
            self.graph_cb_annulus.setText("Annulus")
            self.graph_cb_vent.setText("Vent")
            #self.graph_cb_seal.setText("Seal")  # ← NEW!
            self.loc_label.setText("Locations:")

    def build_graphs_section(self):
        """
        Build interactive graphs section with multi-location plotting
        
        Author: mgole1031
        Date: 2025-10-19 14:46:00 UTC
        
        Features:
        - Select ONE property (Pressure/Temperature/Flow)
        - Select MULTIPLE locations (checkboxes!)
        - All selected locations plotted together
        - Auto-updates as simulation runs
        """
        
        box = QGroupBox("Dynamic Simulation Plots")
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # ===== CONTROL PANEL =====
        control_frame = QFrame()
        control_frame.setStyleSheet("""
            QFrame {
                background: white;
                border: 2px solid #1976d2;
                border-radius: 6px;
                padding: 15px;
            }
        """)
        control_layout = QVBoxLayout(control_frame)
        control_layout.setSpacing(15)
        
        # ===== ROW 1: PROPERTY SELECTION =====
        prop_row = QHBoxLayout()
        prop_row.setSpacing(15)
        
        prop_label = QLabel("Property:")
        prop_label.setStyleSheet("font-weight: bold; font-size: 11pt; color: #333; border: none;")
        prop_row.addWidget(prop_label)
        
        self.graph_property_combo = QComboBox()
        self.graph_property_combo.addItems(["Pressure", "Temperature", "Flow Rate"])
        self.graph_property_combo.setStyleSheet("""
            QComboBox {
                border: 2px solid #ddd;
                border-radius: 4px;
                padding: 6px 10px;
                font-size: 10pt;
                min-width: 180px;
                background: white;
            }
            QComboBox:hover {
                border: 2px solid #1976d2;
            }
        """)
        self.graph_property_combo.currentTextChanged.connect(self.auto_update_graph)
        prop_row.addWidget(self.graph_property_combo)
        
        prop_row.addStretch()
        
        # Clear button
        clear_btn = QPushButton("🗑 Clear")
        clear_btn.setStyleSheet("""
            QPushButton {
                background: #f44336;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-weight: bold;
                font-size: 10pt;
            }
            QPushButton:hover {
                background: #d32f2f;
            }
        """)
        clear_btn.setFixedWidth(100)
        clear_btn.clicked.connect(self.clear_graph)
        prop_row.addWidget(clear_btn)
        
        control_layout.addLayout(prop_row)
        
        # ===== ROW 2: LOCATION CHECKBOXES =====
        self.loc_row = QHBoxLayout()
        self.loc_row.setSpacing(20)
            
        self.loc_label = QLabel("Locations:")
        self.loc_label.setStyleSheet("font-weight: bold; font-size: 11pt; color: #333; border: none;")
        self.loc_row.addWidget(self.loc_label)

        # Cavity checkbox (Blue)
        self.graph_cb_cavity = QCheckBox("Cavity")
        self.graph_cb_cavity.setChecked(True)
        self.graph_cb_cavity.setStyleSheet("""
            QCheckBox {
                font-size: 10pt;
                font-weight: bold;
                color: #1976d2;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 20px;
                height: 20px;
                border: 2px solid #1976d2;
                border-radius: 4px;
            }
            QCheckBox::indicator:checked {
                background: #1976d2;
            }
        """)
        self.graph_cb_cavity.stateChanged.connect(self.auto_update_graph)
        self.loc_row.addWidget(self.graph_cb_cavity)

        # Annulus checkbox (Red)
        self.graph_cb_annulus = QCheckBox("Annulus")
        self.graph_cb_annulus.setChecked(True)
        self.graph_cb_annulus.setStyleSheet("""
            QCheckBox {
                font-size: 10pt;
                font-weight: bold;
                color: #f44336;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 20px;
                height: 20px;
                border: 2px solid #f44336;
                border-radius: 4px;
            }
            QCheckBox::indicator:checked {
                background: #f44336;
            }
        """)
        self.graph_cb_annulus.stateChanged.connect(self.auto_update_graph)
        self.loc_row.addWidget(self.graph_cb_annulus)

        # Vent checkbox (Green)
        self.graph_cb_vent = QCheckBox("Vent")
        self.graph_cb_vent.setChecked(True)
        self.graph_cb_vent.setStyleSheet("""
            QCheckBox {
                font-size: 10pt;
                font-weight: bold;
                color: #4caf50;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 20px;
                height: 20px;
                border: 2px solid #4caf50;
                border-radius: 4px;
            }
            QCheckBox::indicator:checked {
                background: #4caf50;
            }
        """)
        self.graph_cb_vent.stateChanged.connect(self.auto_update_graph)
        self.loc_row.addWidget(self.graph_cb_vent)

        # ===== NEW: SEAL LEAKAGE CHECKBOX (Orange) ===== ← ADD THIS!
        self.graph_cb_seal = QCheckBox("Seal")
        self.graph_cb_seal.setChecked(True)
        self.graph_cb_seal.setStyleSheet("""
            QCheckBox {
                font-size: 10pt;
                font-weight: bold;
                color: #ff9800;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 20px;
                height: 20px;
                border: 2px solid #ff9800;
                border-radius: 4px;
            }
            QCheckBox::indicator:checked {
                background: #ff9800;
            }
        """)
        self.graph_cb_seal.stateChanged.connect(self.auto_update_graph)
        self.loc_row.addWidget(self.graph_cb_seal)
        # ================================================

        # Store checkboxes for easy access
        self.graph_location_checkboxes = {
            'Cavity': self.graph_cb_cavity,
            'Annulus': self.graph_cb_annulus,
            'Vent': self.graph_cb_vent,
            'Seal': self.graph_cb_seal  # ← ADD THIS!
        }

        self.loc_row.addStretch()

        # Info label
        self.graph_info_label = QLabel("✓ Ready to plot")
        self.graph_info_label.setStyleSheet("""
            color: #4caf50;
            font-weight: bold;
            font-size: 10pt;
            border: none;
            padding: 5px;
        """)
        self.loc_row.addWidget(self.graph_info_label)

        control_layout.addLayout(self.loc_row)

        # Connect property change to update checkbox labels
        self.graph_property_combo.currentTextChanged.connect(self.update_location_labels)
        
        main_layout.addWidget(control_frame)
        
        # ===== MATPLOTLIB CANVAS =====
        self.graph_figure = Figure(figsize=(14, 7), dpi=100)
        self.graph_canvas = FigureCanvas(self.graph_figure)
        self.graph_canvas.setMinimumHeight(550)
        self.graph_canvas.setStyleSheet("background: white; border: 2px solid #e0e0e0; border-radius: 4px;")
        
        # Create axes
        self.graph_ax = self.graph_figure.add_subplot(111)
        self.graph_ax.set_xlabel('Time (s)', fontsize=13, fontweight='bold')
        self.graph_ax.set_ylabel('Value', fontsize=13, fontweight='bold')
        self.graph_ax.set_title('Simulation Results - Select Data to Plot', fontsize=15, fontweight='bold')
        self.graph_ax.grid(True, alpha=0.3, linestyle='--', linewidth=0.8)
        self.graph_ax.set_facecolor('#fafafa')
        
        self.graph_figure.tight_layout()
        
        main_layout.addWidget(self.graph_canvas)
        
        # ===== STATISTICS PANEL =====
        stats_frame = QFrame()
        stats_frame.setStyleSheet("""
            QFrame {
                background: #e3f2fd;
                border: 2px solid #1976d2;
                border-radius: 6px;
                padding: 10px;
            }
        """)
        stats_layout = QHBoxLayout(stats_frame)
        
        self.graph_stats_label = QLabel("📊 Statistics: No data plotted")
        self.graph_stats_label.setStyleSheet("""
            color: #1565c0;
            font-weight: bold;
            font-size: 10pt;
            border: none;
        """)
        stats_layout.addWidget(self.graph_stats_label)
        
        main_layout.addWidget(stats_frame)
        
        box.setLayout(main_layout)
        return box

    def auto_update_graph(self):
        """
        Auto-update graph with MULTIPLE locations for ONE property
        
        Author: mgole1031
        Date: 2025-10-19 14:46:00 UTC
        """
        
        # Get selected property
        property_type = self.graph_property_combo.currentText()
        
        # Get selected locations (checked checkboxes)
        selected_locations = []
        for loc_name, checkbox in self.graph_location_checkboxes.items():
            if checkbox.isChecked():
                selected_locations.append(loc_name)
        
        # Check if any location is selected
        if not selected_locations:
            self.graph_info_label.setText("⚠ Select at least one location")
            self.graph_info_label.setStyleSheet("color: #ff9800; font-weight: bold; font-size: 10pt; border: none;")
            return
        
        # Check if results table has data
        if not hasattr(self, 'results_table') or self.results_table.rowCount() == 0:
            self.graph_info_label.setText("⚠ No simulation data available")
            self.graph_info_label.setStyleSheet("color: #ff9800; font-weight: bold; font-size: 10pt; border: none;")
            return
        
        try:
            # Map property + location to table columns
            column_map = {
                ('Pressure', 'Cavity'): 1,
                ('Pressure', 'Annulus'): 2,
                ('Pressure', 'Vent'): 3,
                ('Pressure', 'Seal'): None,      # No seal pressure
                ('Temperature', 'Cavity'): 4,
                ('Temperature', 'Annulus'): 5,
                ('Temperature', 'Vent'): 6,
                ('Temperature', 'Seal'): None,   # No seal temperature
                ('Flow Rate', 'Cavity'): 7,      # Inlet flow (mdot_inlet)
                ('Flow Rate', 'Annulus'): 8,     # Labyrinth flow (mdot_lab)
                ('Flow Rate', 'Vent'): 10,       # Vent orifice flow (mdot_vent_orifice)
                ('Flow Rate', 'Seal'): 9,        # ← NEW! Seal leak flow (mdot_seal_leak) - COLUMN 9
            }
            
            # Display names for flow rate
            display_name_map = {}
            if property_type == "Flow Rate":
                display_name_map = {
                    'Cavity': 'Inlet Flow',
                    'Annulus': 'Labyrinth Flow',
                    'Vent': 'Vent Orifice Flow',
                    'Seal': 'Seal Leakage'  # ← NEW!
                }
            
            # Color map for each location
            color_map = {
                'Cavity': '#1976d2',    # Blue
                'Annulus': '#f44336',   # Red
                'Vent': '#4caf50'       # Green
            }
            
            # Clear graph
            self.graph_ax.clear()
            
            # Plot each selected location
            plot_count = 0
            stats_data = []
            
            for location in selected_locations:
                column_index = column_map.get((property_type, location))
                
                if column_index is None:
                    continue
                
                # Extract data
                time_data = []
                value_data = []
                
                for row in range(self.results_table.rowCount()):
                    time_item = self.results_table.item(row, 0)
                    value_item = self.results_table.item(row, column_index)
                    
                    if time_item and value_item:
                        try:
                            time_data.append(float(time_item.text()))
                            value_data.append(float(value_item.text()))
                        except ValueError:
                            continue
                
                if not time_data:
                    continue
                
                # Plot this location
                color = color_map.get(location, '#333')
                self.graph_ax.plot(time_data, value_data,
                                linewidth=2.5,
                                color=color,
                                marker='o',
                                markersize=3,
                                markerfacecolor='white',
                                markeredgecolor=color,
                                markeredgewidth=1.5,
                                label=f'{location}',
                                alpha=0.9)
                
                plot_count += 1
                
                # Store stats
                stats_data.append({
                    'location': location,
                    'min': min(value_data),
                    'max': max(value_data),
                    'avg': sum(value_data) / len(value_data),
                    'final': value_data[-1],
                    'points': len(value_data)
                })
            
            if plot_count == 0:
                self.graph_info_label.setText("⚠ No valid data to plot")
                return
            
            # Labels and title
            self.graph_ax.set_xlabel('Time (s)', fontsize=13, fontweight='bold', color='#333')
            
            ylabel_map = {
                'Pressure': 'Pressure (bar)',
                'Temperature': 'Temperature (°C)',
                'Flow Rate': 'Flow Rate (kg/s)'
            }
            self.graph_ax.set_ylabel(ylabel_map.get(property_type, 'Value'), fontsize=13, fontweight='bold', color='#333')
            
            self.graph_ax.set_title(f'{property_type} vs Time - {", ".join(selected_locations)}',
                                fontsize=15, fontweight='bold', color='#1976d2', pad=15)
            
            # Grid and legend
            self.graph_ax.grid(True, alpha=0.3, linestyle='--', linewidth=0.8, color='#999')
            self.graph_ax.set_facecolor('#fafafa')
            self.graph_ax.legend(loc='best', fontsize=11, framealpha=0.95, edgecolor='#1976d2', fancybox=True)
            
            self.graph_figure.tight_layout()
            self.graph_canvas.draw()
            
            # Update statistics (show all locations)
            stats_lines = []
            for stat in stats_data:
                stats_lines.append(f"{stat['location']}: Min={stat['min']:.4f}, Max={stat['max']:.4f}, Avg={stat['avg']:.4f}, Final={stat['final']:.4f}")
            
            stats_text = "📊 " + " | ".join(stats_lines)
            self.graph_stats_label.setText(stats_text)
            
            # Update info
            self.graph_info_label.setText(f"✓ Plotted: {property_type} at {len(selected_locations)} location(s)")
            self.graph_info_label.setStyleSheet("color: #4caf50; font-weight: bold; font-size: 10pt; border: none;")
            
        except Exception as e:
            self.graph_info_label.setText(f"✗ Error: {str(e)}")
            self.graph_info_label.setStyleSheet("color: #f44336; font-weight: bold; font-size: 10pt; border: none;")

    def clear_graph(self):
        """Clear the graph"""
        self.graph_ax.clear()
        self.graph_ax.set_xlabel('Time (s)', fontsize=13, fontweight='bold')
        self.graph_ax.set_ylabel('Value', fontsize=13, fontweight='bold')
        self.graph_ax.set_title('Simulation Results - Select Data to Plot', fontsize=15, fontweight='bold')
        self.graph_ax.grid(True, alpha=0.3, linestyle='--')
        self.graph_ax.set_facecolor('#fafafa')
        self.graph_figure.tight_layout()
        self.graph_canvas.draw()
        
        self.graph_stats_label.setText("📊 Statistics: No data plotted")
        self.graph_info_label.setText("Select property and location to plot")
        self.graph_info_label.setStyleSheet("color: #666; font-size: 10pt; border: none;")
        
        self.add_log("📊 Graph cleared")


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    font = QFont("Segoe UI", 9)
    app.setFont(font)
    
    window = SealConfigWindow()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()