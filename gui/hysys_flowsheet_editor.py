"""
HYSYS-Style Flowsheet Editor - PRODUCTION VERSION
Complete with automatic flow detection and topology analysis

Features:
- Drag-and-drop component palette
- Named streams with visual connections
- Gas composition editor for boundary conditions
- Automatic flow restriction detection
- Component property editors
- Save/load flowsheet
- Integration with real physics simulator

Author: mgole1031
Date: 2025-12-23
"""

import sys
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsRectItem,
    QGraphicsLineItem, QGraphicsTextItem, QGraphicsEllipseItem,
    QListWidget, QListWidgetItem, QPushButton, QDialog, QFormLayout,
    QLineEdit, QComboBox, QLabel, QMessageBox, QSplitter, QToolBar,
    QAction, QFileDialog, QDialogButtonBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QGroupBox, QCheckBox
)
from PyQt5.QtCore import Qt, QPointF, QRectF, QLineF, QTimer, pyqtSignal
from PyQt5.QtGui import QPen, QBrush, QColor, QPainter, QFont, QIcon, QPainterPath
import json
from pathlib import Path


# Available gas components (from THERMO library)
DEFAULT_COMPONENTS = [
    "Methane", "Ethane", "Propane", "n-Butane", "i-Butane", "n-Pentane",
    "i-Pentane", "n-Hexane", "n-Heptane", "n-Octane", "Nitrogen",
    "Carbon dioxide", "Hydrogen sulfide", "Water", "Helium", "Argon",
    "Oxygen", "Carbon monoxide", "Hydrogen", "Ammonia", "Sulfur dioxide"
]


# ============================================================================
# STREAM (CONNECTION) WITH NAME
# ============================================================================

class StreamLine(QGraphicsLineItem):
    """Named stream connection between components"""
    
    def __init__(self, from_item, to_item, stream_name:  str = None):
        super().__init__()
        
        self.from_item = from_item
        self.to_item = to_item
        
        if stream_name is None:
            stream_name = f"S-{id(self) % 1000:03d}"
        self.stream_name = stream_name
        
        # Appearance
        pen = QPen(Qt.black, 4)
        pen.setStyle(Qt.SolidLine)
        self.setPen(pen)
        self.setZValue(-1)
        
        # Enable selection and hover
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setAcceptHoverEvents(True)
        
        # Stream label
        self.label = QGraphicsTextItem(stream_name, self)
        self.label.setDefaultTextColor(QColor(0, 0, 139))
        font = QFont("Arial", 9, QFont.Bold)
        self.label.setFont(font)
        
        # Stream properties (for simulation results)
        self.flow_rate = 0.0
        self.pressure = 0.0
        self.temperature = 0.0
        self.velocity = 0.0
        self.density = 0.0
        
        # Add to connections
        from_item.connections_out.append(self)
        to_item.connections_in.append(self)
        
        self.update_position()
    
    def update_position(self):
        """Update line and label positions"""
        start = self.from_item.get_outlet_pos()
        end = self.to_item.get_inlet_pos()
        self.setLine(QLineF(start, end))
        
        # Position label at midpoint
        mid_x = (start.x() + end.x()) / 2
        mid_y = (start.y() + end.y()) / 2
        self.label.setPos(mid_x - 20, mid_y - 20)
    
    def update_properties(self, flow:  float, pressure: float, temperature:  float,
                         velocity: float = 0.0, density: float = 0.0):
        """Update stream properties from simulation"""
        self.flow_rate = flow
        self.pressure = pressure
        self.temperature = temperature
        self.velocity = velocity
        self.density = density
    
    def hoverEnterEvent(self, event):
        """Highlight stream on hover"""
        pen = QPen(QColor(255, 165, 0), 6)  # Orange, thicker
        self.setPen(pen)
        super().hoverEnterEvent(event)
    
    def hoverLeaveEvent(self, event):
        """Remove highlight"""
        pen = QPen(Qt.black, 4)
        self.setPen(pen)
        super().hoverLeaveEvent(event)
    
    def mouseDoubleClickEvent(self, event):
        """Double-click to show stream details"""
        dialog = StreamDetailsDialog(self)
        dialog.exec_()
        event.accept()


# ============================================================================
# COMPONENT GRAPHICS ITEMS
# ============================================================================

class ComponentItem(QGraphicsRectItem):
    """Graphical representation of a component"""
    
    def __init__(self, component_type: str, name: str, x: float, y: float, editor=None):
        super().__init__(0, 0, 120, 80)
        
        self.component_type = component_type
        self.component_name = name
        self.config = {}
        self.editor = editor
        
        # Position
        self.setPos(x, y)
        
        # Make it movable and selectable
        self.setFlag(QGraphicsItem.ItemIsMovable)
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges)
        
        # Appearance
        self.update_appearance()
        
        # Labels
        self.type_label = QGraphicsTextItem(component_type, self)
        self.type_label.setPos(10, 5)
        self.type_label.setDefaultTextColor(Qt.white)
        font = QFont("Arial", 9, QFont.Bold)
        self.type_label.setFont(font)
        
        self.name_label = QGraphicsTextItem(name, self)
        self.name_label.setPos(10, 25)
        self.name_label.setDefaultTextColor(Qt.white)
        font2 = QFont("Arial", 8)
        self.name_label.setFont(font2)
        
        self.status_label = QGraphicsTextItem("", self)
        self.status_label.setPos(10, 45)
        self.status_label.setDefaultTextColor(QColor(255, 255, 200))
        font3 = QFont("Arial", 7)
        self.status_label.setFont(font3)
        
        # Connection ports
        self.inlet_port = None
        self.outlet_port = None
        self.create_ports()
        
        # Connected lines
        self.connections_in = []
        self.connections_out = []
    
    def update_appearance(self):
        """Set color based on component type"""
        colors = {
            'Volume': QColor(65, 105, 225),
            'BoundaryCondition': QColor(34, 139, 34),
            'SealFace': QColor(255, 0, 255),
            'Orifice': QColor(255, 140, 0),
            'Labyrinth': QColor(138, 43, 226),
            'Pipe': QColor(105, 105, 105),
            'Valve': QColor(220, 20, 60),
            'PSV': QColor(255, 0, 0),
            'Mixer': QColor(0, 191, 255),
            'Splitter': QColor(255, 215, 0),
        }
        
        color = colors.get(self.component_type, QColor(128, 128, 128))
        self.setBrush(QBrush(color))
        self.setPen(QPen(Qt.black, 3))
    
    def create_ports(self):
        """Create visual connection ports"""
        self.inlet_port = QGraphicsEllipseItem(-8, 32, 16, 16, self)
        self.inlet_port.setBrush(QBrush(QColor(100, 255, 100)))
        self.inlet_port.setPen(QPen(Qt.black, 2))
        
        self.outlet_port = QGraphicsEllipseItem(112, 32, 16, 16, self)
        self.outlet_port.setBrush(QBrush(QColor(255, 100, 100)))
        self.outlet_port.setPen(QPen(Qt.black, 2))
    
    def get_inlet_pos(self) -> QPointF:
        """Get inlet port center in scene coordinates"""
        return self.mapToScene(QPointF(0, 40))
    
    def get_outlet_pos(self) -> QPointF:
        """Get outlet port center in scene coordinates"""
        return self.mapToScene(QPointF(120, 40))
    
    def mouseDoubleClickEvent(self, event):
        """Double-click to edit properties"""
        if self.editor:
            self.editor.edit_component_properties(self)
        event.accept()
    
    def itemChange(self, change, value):
        """Update connections when moved"""
        if change == QGraphicsItem.ItemPositionHasChanged:
            for line in self.connections_out + self.connections_in:
                line.update_position()
        return super().itemChange(change, value)
    
    def update_status(self, text: str):
        """Update status text"""
        self.status_label.setPlainText(text)


# ============================================================================
# GAS COMPOSITION EDITOR
# ============================================================================

class GasCompositionEditor(QWidget):
    """Widget to edit gas composition"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected_components = []
        self.init_ui()
    
    def init_ui(self):
        """Build UI"""
        layout = QVBoxLayout()
        
        # Title
        title = QLabel("<b>Gas Composition</b>")
        title.setStyleSheet("font-size: 12px; color: #1976d2;")
        layout.addWidget(title)
        
        # Table for selected components
        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(["Component", "Mole Fraction"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setMinimumHeight(150)
        layout.addWidget(self.table)
        
        # Buttons
        btn_layout = QHBoxLayout()
        
        add_btn = QPushButton("+ Add Component")
        add_btn.clicked.connect(self.add_component)
        btn_layout.addWidget(add_btn)
        
        remove_btn = QPushButton("- Remove")
        remove_btn.clicked.connect(self.remove_component)
        btn_layout.addWidget(remove_btn)
        
        normalize_btn = QPushButton("Normalize")
        normalize_btn.clicked.connect(self.normalize_fractions)
        btn_layout.addWidget(normalize_btn)
        
        layout.addLayout(btn_layout)
        
        self.setLayout(layout)
    
    def add_component(self):
        """Add a component to the list"""
        from PyQt5.QtWidgets import QInputDialog
        
        # Show component selector
        component, ok = QInputDialog.getItem(
            self, "Select Component",
            "Choose gas component:",
            DEFAULT_COMPONENTS,
            0, False
        )
        
        if ok and component:
            # Check if already added
            if component in self.selected_components:
                QMessageBox.warning(self, "Duplicate", f"{component} already added!")
                return
            
            # Add to table
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            name_item = QTableWidgetItem(component)
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 0, name_item)
            
            fraction_item = QTableWidgetItem("0.0")
            self.table.setItem(row, 1, fraction_item)
            
            self.selected_components.append(component)
    
    def remove_component(self):
        """Remove selected component"""
        row = self.table.currentRow()
        if row >= 0:
            comp = self.table.item(row, 0).text()
            self.selected_components.remove(comp)
            self.table.removeRow(row)
    
    def normalize_fractions(self):
        """Normalize mole fractions to sum to 1.0"""
        total = 0.0
        fractions = []
        
        for row in range(self.table.rowCount()):
            try:
                frac = float(self.table.item(row, 1).text())
                fractions.append(frac)
                total += frac
            except:
                fractions.append(0.0)
        
        if total > 0:
            for row, frac in enumerate(fractions):
                normalized = frac / total
                self.table.item(row, 1).setText(f"{normalized:.4f}")
    
    def get_composition(self):
        """Get composition as dict"""
        components = []
        fractions = []
        
        for row in range(self.table.rowCount()):
            try:
                comp = self.table.item(row, 0).text()
                frac = float(self.table.item(row, 1).text())
                components.append(comp)
                fractions.append(frac)
            except: 
                pass
        
        return {
            'components': components,
            'mole_fractions': fractions
        }
    
    def set_composition(self, composition: dict):
        """Load composition into editor"""
        self.table.setRowCount(0)
        self.selected_components.clear()
        
        components = composition.get('components', [])
        fractions = composition.get('mole_fractions', [])
        
        for comp, frac in zip(components, fractions):
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            name_item = QTableWidgetItem(comp)
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row, 0, name_item)
            
            fraction_item = QTableWidgetItem(f"{frac:.4f}")
            self.table.setItem(row, 1, fraction_item)
            
            self.selected_components.append(comp)


# ============================================================================
# PROPERTY EDITOR DIALOG
# ============================================================================

class PropertyEditorDialog(QDialog):
    """Property editor with unit conversion (bar, °C, mm, etc.)"""
    
    def __init__(self, component_item:  ComponentItem, editor, parent=None):
        super().__init__(parent)
        
        self.component_item = component_item
        self.editor = editor
        self.setWindowTitle(f"Edit {component_item.component_name}")
        self.setModal(True)
        self.setMinimumWidth(500)
        self.setMinimumHeight(600)
        
        self.init_ui()
    
    def init_ui(self):
        """Build property editor UI"""
        layout = QVBoxLayout()
        
        # Title
        title = QLabel(f"<b>{self.component_item.component_type}:  {self.component_item.component_name}</b>")
        title.setStyleSheet("font-size: 16px; color: #1976d2; padding: 10px;")
        layout.addWidget(title)
        
        # Form
        form = QFormLayout()
        form.setSpacing(15)
        form.setContentsMargins(20, 20, 20, 20)
        self.fields = {}
        
        # === BOUNDARY CONDITION ===
        if self.component_item.component_type == 'BoundaryCondition':
            self.add_field(form, 'pressure', 'Pressure [bar]:', '15.0')
            self.add_field(form, 'temperature', 'Temperature [°C]:', '40.0')
            
            # Copy from existing boundary
            existing_boundaries = [
                c for c in self.editor.components
                if c.component_type == 'BoundaryCondition' and c != self.component_item
            ]
            
            if existing_boundaries:
                copy_group = QGroupBox("Copy Composition From:")
                copy_layout = QVBoxLayout()
                
                copy_combo = QComboBox()
                copy_combo.addItem("-- Don't Copy --")
                for bc in existing_boundaries:
                    copy_combo.addItem(bc.component_name)
                copy_layout.addWidget(copy_combo)
                
                copy_btn = QPushButton("Copy")
                copy_btn.clicked.connect(lambda: self.copy_composition(copy_combo, existing_boundaries))
                copy_layout.addWidget(copy_btn)
                
                copy_group.setLayout(copy_layout)
                layout.addWidget(copy_group)
            
            # Gas composition editor
            self.gas_editor = GasCompositionEditor()
            
            # Load existing composition if available
            if 'composition' in self.component_item.config:
                self.gas_editor.set_composition(self.component_item.config['composition'])
            
            layout.addWidget(self.gas_editor)
        
        # === VOLUME ===
        elif self.component_item.component_type == 'Volume':
            self.add_field(form, 'volume', 'Volume [L]:', '2.0')
        
        # === ORIFICE ===
        elif self.component_item.component_type == 'Orifice': 
            self.add_field(form, 'diameter', 'Diameter [mm]:', '5.0')
            self.add_field(form, 'discharge_coeff', 'Discharge Coeff (Cd):', '0.62')
        
        # === LABYRINTH ===
        elif self.component_item.component_type == 'Labyrinth':
            self.add_field(form, 'shaft_od', 'Shaft OD [mm]:', '150.0')
            self.add_field(form, 'radial_clearance', 'Clearance [mm]:', '0.3')
            self.add_field(form, 'length', 'Length [mm]:', '50.0')
            self.add_field(form, 'num_teeth', 'Teeth:', '10')
        
        # === SEAL FACE ===
        elif self.component_item.component_type == 'SealFace': 
            self.add_field(form, 'inner_diameter', 'Inner Diameter [mm]:', '100.0')
            self.add_field(form, 'outer_diameter', 'Outer Diameter [mm]:', '150.0')
            self.add_field(form, 'static_gap', 'Static Gap [μm]:', '3.0')
            self.add_field(form, 'dynamic_gap', 'Dynamic Gap [μm]:', '3.0')
            
            groove_pattern = QComboBox()
            groove_pattern.addItems(['spiral', 'radial', 'twave', 'none'])
            form.addRow('Groove Pattern:', groove_pattern)
            self.fields['groove_pattern'] = groove_pattern
            
            self.add_field(form, 'groove_depth', 'Groove Depth [μm]:', '10.0')
            self.add_field(form, 'groove_density', 'Groove Density (0-1):', '0.30')
            self.add_field(form, 'pressure_balance_ratio', 'Balance Ratio:', '0.75')
            self.add_field(form, 'coning_factor', 'Coning Factor [μm/°C]:', '0.1')
        
        # === PIPE ===
        elif self.component_item.component_type == 'Pipe':
            self.add_field(form, 'diameter', 'Diameter [mm]:', '10.0')
            self.add_field(form, 'length', 'Length [m]:', '1.0')
            self.add_field(form, 'roughness', 'Roughness [mm]:', '0.045')
        
        # === VALVE ===
        elif self.component_item.component_type == 'Valve':
            valve_type = QComboBox()
            valve_type.addItems(['PCV', 'BPV'])
            form.addRow('Valve Type:', valve_type)
            self.fields['valve_type'] = valve_type
            
            self.add_field(form, 'Cv', 'Cv:', '1.0')
            self.add_field(form, 'set_pressure', 'Set Pressure [bar]:', '12.0')
        
        # === PSV ===
        elif self.component_item.component_type == 'PSV':
            self.add_field(form, 'set_pressure', 'Set Pressure [bar]:', '13.0')
            self.add_field(form, 'orifice_area', 'Orifice Area [cm²]:', '1.0')
            self.add_field(form, 'Cd', 'Discharge Coeff:', '0.975')
        
        # === MIXER ===
        elif self.component_item.component_type == 'Mixer':
            self.add_field(form, 'num_inlets', 'Number of Inlets:', '2')
        
        # === SPLITTER ===
        elif self.component_item.component_type == 'Splitter':
            self.add_field(form, 'num_outlets', 'Number of Outlets:', '2')
        
        if form.rowCount() > 0:
            layout.addLayout(form)
        
        # Buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
        self.setLayout(layout)
        
        # Load existing values
        self.load_values()
    
    def add_field(self, form: QFormLayout, key: str, label: str, default: str):
        """Add a text field"""
        field = QLineEdit()
        field.setText(default)
        field.setMinimumHeight(30)
        form.addRow(label, field)
        self.fields[key] = field
    
    def copy_composition(self, combo: QComboBox, boundaries: list):
        """Copy composition from another boundary"""
        idx = combo.currentIndex() - 1
        if idx >= 0:
            source_bc = boundaries[idx]
            if 'composition' in source_bc.config:
                self.gas_editor.set_composition(source_bc.config['composition'])
                QMessageBox.information(self, "Copied", 
                    f"Composition copied from {source_bc.component_name}")
    
    def load_values(self):
        """Load existing values"""
        for key, widget in self.fields.items():
            if key in self.component_item.config:
                if isinstance(widget, QLineEdit):
                    widget.setText(str(self.component_item.config[key]))
                elif isinstance(widget, QComboBox):
                    widget.setCurrentText(str(self.component_item.config[key]))

    def accept(self):
        """Save values WITHOUT unit conversion - store as-is"""
        import math
        
        for key, widget in self.fields.items():
            if isinstance(widget, QLineEdit):
                try:
                    value = float(widget.text())
                    
                    # Special case:  Orifice diameter → area
                    if key == 'diameter' and self.component_item.component_type == 'Orifice':
                        # Store diameter in mm (will convert in component)
                        self.component_item.config['diameter'] = value
                    else:
                        # Store all values as-is (in display units)
                        self.component_item.config[key] = value
                        
                except ValueError:
                    # Store as string if not a number
                    self.component_item.config[key] = widget.text()
                    
            elif isinstance(widget, QComboBox):
                self.component_item.config[key] = widget.currentText()
        
        # Save gas composition for boundary conditions
        if self.component_item.component_type == 'BoundaryCondition': 
            composition = self.gas_editor.get_composition()
            self.component_item.config['composition'] = composition
        
        self.component_item.update_status("Configured")
        super().accept()

# ============================================================================
# STREAM DETAILS DIALOG
# ============================================================================

class StreamDetailsDialog(QDialog):
    """Dialog to show/edit stream details"""
    
    def __init__(self, stream_line: StreamLine, parent=None):
        super().__init__(parent)
        
        self.stream_line = stream_line
        self.setWindowTitle(f"Stream:  {stream_line.stream_name}")
        self.setModal(True)
        self.setMinimumWidth(500)
        self.setMinimumHeight(450)
        
        self.init_ui()
    
    def init_ui(self):
        """Build UI"""
        layout = QVBoxLayout()
        
        # Header
        header = QLabel(f"<b>Stream Details:  {self.stream_line.stream_name}</b>")
        header.setStyleSheet("font-size: 18px; color: #1976d2; padding: 10px;")
        layout.addWidget(header)
        
        # Connection info
        conn_group = QGroupBox("Connection")
        conn_layout = QFormLayout()
        
        from_label = QLabel(f"<b>{self.stream_line.from_item.component_name}</b>")
        conn_layout.addRow("From:", from_label)
        
        to_label = QLabel(f"<b>{self.stream_line.to_item.component_name}</b>")
        conn_layout.addRow("To:", to_label)
        
        conn_group.setLayout(conn_layout)
        layout.addWidget(conn_group)
        
        # Stream properties
        props_group = QGroupBox("Stream Properties")
        props_layout = QFormLayout()
        props_layout.setSpacing(12)
        
        if hasattr(self.stream_line, 'flow_rate') and self.stream_line.flow_rate > 0:
            flow_label = QLabel(f"<b>{self.stream_line.flow_rate*1000:.6f} g/s</b>")
            props_layout.addRow("Mass Flow:", flow_label)
            
            pressure_label = QLabel(f"<b>{self.stream_line.pressure/1e5:.4f} bar</b>")
            props_layout.addRow("Pressure:", pressure_label)
            
            temp_label = QLabel(f"<b>{self.stream_line.temperature-273.15:.2f} °C</b>")
            props_layout.addRow("Temperature:", temp_label)
        else:
            no_data = QLabel("<i>No simulation data available</i>")
            no_data.setStyleSheet("color: #666; padding: 10px;")
            props_layout.addRow(no_data)
        
        props_group.setLayout(props_layout)
        layout.addWidget(props_group)
        
        # Rename section
        rename_group = QGroupBox("Rename Stream")
        rename_layout = QHBoxLayout()
        
        self.name_field = QLineEdit()
        self.name_field.setText(self.stream_line.stream_name)
        self.name_field.setPlaceholderText("Enter new stream name...")
        rename_layout.addWidget(self.name_field)
        
        rename_btn = QPushButton("Rename")
        rename_btn.clicked.connect(self.rename_stream)
        rename_btn.setStyleSheet("background-color: #2196f3; color: white; padding: 8px;")
        rename_layout.addWidget(rename_btn)
        
        rename_group.setLayout(rename_layout)
        layout.addWidget(rename_group)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        delete_btn = QPushButton("🗑️ Delete Stream")
        delete_btn.clicked.connect(self.delete_stream)
        delete_btn.setStyleSheet("background-color: #f44336; color: white; padding: 10px;")
        button_layout.addWidget(delete_btn)
        
        button_layout.addStretch()
        
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        close_btn.setStyleSheet("padding: 10px;")
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def rename_stream(self):
        """Rename the stream"""
        new_name = self.name_field.text().strip()
        
        if new_name:
            self.stream_line.stream_name = new_name
            self.stream_line.label.setPlainText(new_name)
            self.setWindowTitle(f"Stream: {new_name}")
            QMessageBox.information(self, "Renamed", f"Stream renamed to '{new_name}'")
        else:
            QMessageBox.warning(self, "Invalid Name", "Stream name cannot be empty!")
    
    def delete_stream(self):
        """Delete the stream"""
        reply = QMessageBox.question(
            self, "Delete Stream",
            f"Delete stream '{self.stream_line.stream_name}'?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            if hasattr(self.stream_line, 'scene') and self.stream_line.scene():
                editor = self.stream_line.scene().views()[0].editor
                if self.stream_line in editor.connections:
                    editor.connections.remove(self.stream_line)
            
            if self.stream_line in self.stream_line.from_item.connections_out:
                self.stream_line.from_item.connections_out.remove(self.stream_line)
            if self.stream_line in self.stream_line.to_item.connections_in:
                self.stream_line.to_item.connections_in.remove(self.stream_line)
            
            if self.stream_line.scene():
                self.stream_line.scene().removeItem(self.stream_line)
            
            QMessageBox.information(self, "Deleted", "Stream deleted successfully")
            self.accept()


# ============================================================================
# CUSTOM GRAPHICS VIEW
# ============================================================================

class FlowsheetCanvas(QGraphicsView):
    """Custom graphics view with connection mode support"""
    
    def __init__(self, scene, editor):
        super().__init__(scene)
        self.editor = editor
        
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setBackgroundBrush(QBrush(QColor(245, 245, 245)))
        self.setMouseTracking(True)
    
    def mousePressEvent(self, event):
        """Handle connection mode clicks"""
        if self.editor.connection_mode and event.button() == Qt.LeftButton:
            pos = self.mapToScene(event.pos())
            items = self.scene().items(pos)
            
            comp_items = [item for item in items if isinstance(item, ComponentItem)]
            
            if comp_items:
                comp = comp_items[0]
                
                if self.editor.connection_start is None:
                    self.editor.connection_start = comp
                    self.editor.statusBar().showMessage(
                        f"✓ Source: {comp.component_name}.Now click destination."
                    )
                    comp.setPen(QPen(QColor(255, 255, 0), 5))
                else:
                    dest = comp
                    if dest != self.editor.connection_start:
                        from PyQt5.QtWidgets import QInputDialog
                        stream_name, ok = QInputDialog.getText(
                            self, "Name Stream",
                            "Enter stream name:",
                            QLineEdit.Normal,
                            f"Stream-{len(self.editor.connections)+1}"
                        )
                        
                        if ok:
                            line = StreamLine(self.editor.connection_start, dest, stream_name)
                            self.scene().addItem(line)
                            self.editor.connections.append(line)
                            self.editor.statusBar().showMessage(
                                f"✓ Connected:  {stream_name} ({self.editor.connection_start.component_name} → {dest.component_name})"
                            )
                        
                        self.editor.connection_start.setPen(QPen(Qt.black, 3))
                    else:
                        self.editor.statusBar().showMessage("✗ Cannot connect component to itself!")
                    
                    self.editor.connection_start = None
            else:
                if self.editor.connection_start:
                    self.editor.connection_start.setPen(QPen(Qt.black, 3))
                    self.editor.connection_start = None
                    self.editor.statusBar().showMessage("Connection cancelled")
            
            event.accept()
        else:
            super().mousePressEvent(event)


# ============================================================================
# MAIN FLOWSHEET EDITOR
# ============================================================================

class FlowsheetEditor(QMainWindow):
    """Main flowsheet editor - PRODUCTION VERSION"""
    
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("Dry Gas Seal Studio - Flowsheet Editor")
        self.setGeometry(100, 100, 1400, 900)
        
        self.components = []
        self.connections = []
        self.connection_mode = False
        self.connection_start = None
        
        self.init_ui()
        QTimer.singleShot(100, self.reset_viewport)
    
    def init_ui(self):
        """Build UI"""
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QHBoxLayout(central)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        splitter = QSplitter(Qt.Horizontal)
        
        # Component palette
        palette = self.create_component_palette()
        splitter.addWidget(palette)
        
        # Canvas
        self.scene = QGraphicsScene()
        self.scene.setSceneRect(0, 0, 3000, 2000)
        self.view = FlowsheetCanvas(self.scene, self)
        splitter.addWidget(self.view)
        
        splitter.setSizes([220, 1180])
        main_layout.addWidget(splitter)
        
        self.create_toolbar()
        self.statusBar().showMessage("Ready - Double-click components to add")
    
    def create_component_palette(self) -> QWidget:
        """Create component palette"""
        widget = QWidget()
        widget.setMaximumWidth(220)
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(5, 5, 5, 5)
        
        title = QLabel("<b>COMPONENTS</b>")
        title.setStyleSheet("font-size: 14px; color: #1976d2; padding: 5px;")
        layout.addWidget(title)
        
        self.palette_list = QListWidget()
        
        components = [
            "📦 Volume",
            "🌍 BoundaryCondition",
            "⭕ SealFace",
            "🔴 Orifice",
            "🌀 Labyrinth",
            "📏 Pipe",
            "🎛️ Valve",
            "🚨 PSV",
            "🔀 Mixer",
            "🔀 Splitter",
        ]
        
        for comp in components:
            item = QListWidgetItem(comp)
            item.setFont(QFont("Arial", 10))
            self.palette_list.addItem(item)
        
        self.palette_list.itemDoubleClicked.connect(self.add_component_from_palette)
        layout.addWidget(self.palette_list)
        
        info = QLabel(
            "<small>"
            "<b>Double-click</b> to add<br>"
            "<b>Drag</b> to move<br>"
            "<b>Double-click component</b> to edit<br>"
            "<b>Double-click stream</b> for details<br>"
            "<b>'Connect' button</b> then click"
            "</small>"
        )
        info.setWordWrap(True)
        info.setStyleSheet(
            "background:  #e3f2fd; padding: 10px; "
            "border-radius: 4px; border: 1px solid #90caf9;"
        )
        layout.addWidget(info)
        layout.addStretch()
        
        return widget
    
    def create_toolbar(self):
        """Create toolbar"""
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.addToolBar(toolbar)
        
        new_action = QAction("🆕 New", self)
        new_action.triggered.connect(self.new_flowsheet)
        toolbar.addAction(new_action)
        
        open_action = QAction("📂 Open", self)
        open_action.triggered.connect(self.open_flowsheet)
        toolbar.addAction(open_action)
        
        save_action = QAction("💾 Save", self)
        save_action.triggered.connect(self.save_flowsheet)
        toolbar.addAction(save_action)
        
        toolbar.addSeparator()
        
        connect_action = QAction("🔗 Connect", self)
        connect_action.setCheckable(True)
        connect_action.triggered.connect(self.toggle_connect_mode)
        toolbar.addAction(connect_action)
        self.connect_action = connect_action
        
        delete_action = QAction("🗑️ Delete", self)
        delete_action.triggered.connect(self.delete_selected)
        toolbar.addAction(delete_action)
        
        toolbar.addSeparator()
        
        run_action = QAction("▶️ Run Simulation", self)
        run_action.triggered.connect(self.run_simulation)
        toolbar.addAction(run_action)
    
    def reset_viewport(self):
        """Reset viewport to top-left"""
        self.view.setSceneRect(0, 0, 3000, 2000)
        self.view.centerOn(400, 300)
    
    def add_component_from_palette(self, item: QListWidgetItem):
        """Add component to canvas"""
        comp_text = item.text()
        comp_type = comp_text.split()[1]
        
        count = len([c for c in self.components if c.component_type == comp_type]) + 1
        name = f"{comp_type}_{count}"
        
        view_center = self.view.mapToScene(self.view.viewport().rect().center())
        x = view_center.x() - 60
        y = view_center.y() - 40
        
        comp_item = ComponentItem(comp_type, name, x, y, editor=self)
        self.scene.addItem(comp_item)
        self.components.append(comp_item)
        
        self.statusBar().showMessage(f"✓ Added {name}")
    
    def edit_component_properties(self, component_item:  ComponentItem):
        """Open property editor"""
        dialog = PropertyEditorDialog(component_item, self, self)
        if dialog.exec_() == QDialog.Accepted:
            self.statusBar().showMessage(f"✓ Updated {component_item.component_name}")
    
    def toggle_connect_mode(self, checked: bool):
        """Toggle connection mode"""
        self.connection_mode = checked
        
        if checked:
            self.statusBar().showMessage("🔗 Connection mode:  Click source, then destination")
            self.view.setDragMode(QGraphicsView.NoDrag)
            self.connect_action.setText("🔗 Connecting...")
        else:
            self.statusBar().showMessage("Connection mode disabled")
            self.view.setDragMode(QGraphicsView.RubberBandDrag)
            self.connection_start = None
            self.connect_action.setText("🔗 Connect")
    
    def delete_selected(self):
        """Delete selected items"""
        selected = self.scene.selectedItems()
        if selected:
            items_to_remove = []
            
            for item in selected:
                if isinstance(item, ComponentItem):
                    self.components.remove(item)
                    for conn in list(item.connections_out + item.connections_in):
                        if conn in self.connections:
                            self.connections.remove(conn)
                        if conn.scene() == self.scene:
                            self.scene.removeItem(conn)
                    items_to_remove.append(item)
                
                elif isinstance(item, StreamLine):
                    if item in self.connections:
                        self.connections.remove(item)
                    if item in item.from_item.connections_out:
                        item.from_item.connections_out.remove(item)
                    if item in item.to_item.connections_in:
                        item.to_item.connections_in.remove(item)
                    items_to_remove.append(item)
            
            for item in items_to_remove:
                if item.scene() == self.scene:
                    self.scene.removeItem(item)
            
            self.statusBar().showMessage(f"✓ Deleted {len(items_to_remove)} item(s)")
    
    def new_flowsheet(self):
        """Clear canvas"""
        reply = QMessageBox.question(
            self, "New Flowsheet", "Clear current flowsheet?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.scene.clear()
            self.components.clear()
            self.connections.clear()
            self.connection_start = None
            self.statusBar().showMessage("✓ New flowsheet")
    
    def save_flowsheet(self):
        """Save flowsheet to JSON"""
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save Flowsheet", "", "Flowsheet Files (*.flow.json)"
        )
        
        if filename:
            data = {
                'components': [
                    {
                        'type':  c.component_type,
                        'name': c.component_name,
                        'x': c.pos().x(),
                        'y':  c.pos().y(),
                        'config': c.config
                    }
                    for c in self.components
                ],
                'streams': [
                    {
                        'name': s.stream_name,
                        'from': s.from_item.component_name,
                        'to': s.to_item.component_name,
                        'from_type': s.from_item.component_type,  # ← ADD THIS
                        'to_type': s.to_item.component_type        # ← ADD THIS
                    }
                    for s in self.connections
                ]
            }
            
            with open(filename, 'w') as f:
                json.dump(data, f, indent=2)
            
            self.statusBar().showMessage(f"✓ Saved to {filename}")
    
    def open_flowsheet(self):
        """Load flowsheet from JSON"""
        filename, _ = QFileDialog.getOpenFileName(
            self, "Open Flowsheet", "", "Flowsheet Files (*.flow.json)"
        )
        
        if filename:
            with open(filename, 'r') as f:
                data = json.load(f)
            
            self.scene.clear()
            self.components.clear()
            self.connections.clear()
            self.connection_start = None
            
            # Add components
            comp_map = {}
            for comp_data in data['components']:
                comp_item = ComponentItem(
                    comp_data['type'],
                    comp_data['name'],
                    comp_data['x'],
                    comp_data['y'],
                    editor=self
                )
                comp_item.config = comp_data['config']
                if comp_item.config:
                    comp_item.update_status("Configured")
                self.scene.addItem(comp_item)
                self.components.append(comp_item)
                comp_map[comp_data['name']] = comp_item
            
            # Add streams
            for stream_data in data.get('streams', data.get('connections', [])):
                from_item = comp_map[stream_data['from']]
                to_item = comp_map[stream_data['to']]
                stream_name = stream_data.get('name', f"Stream-{len(self.connections)+1}")
                line = StreamLine(from_item, to_item, stream_name)
                self.scene.addItem(line)
                self.connections.append(line)
            
            self.statusBar().showMessage(f"✓ Loaded from {filename}")
    
    def build_component_graph(self):
        """
        Build graph showing component connections for topology analysis
        
        Returns:
            Dict with connection information for solver
        """
        graph = {}
        
        for conn in self.connections:
            from_name = conn.from_item.component_name
            to_name = conn.to_item.component_name
            from_type = conn.from_item.component_type
            to_type = conn.to_item.component_type
            
            graph[(from_name, to_name)] = {
                'stream_name': conn.stream_name,
                'from_type': from_type,
                'to_type': to_type,
                'direct': True  # Direct connection (no intermediate)
            }
        
        return graph
    
    def run_simulation(self):
        """Enter simulation environment with REAL PHYSICS"""
        if not self.components:
            QMessageBox.warning(self, "No Components", "Add components first!")
            return
        
        if not self.connections:
            QMessageBox.warning(self, "No Connections", "Connect components first!")
            return
        
        # Validate boundary conditions
        for c in self.components:
            if c.component_type == 'BoundaryCondition': 
                if 'composition' not in c.config or not c.config['composition']['components']:
                    QMessageBox.warning(
                        self, "Missing Composition",
                        f"{c.component_name} has no gas composition!\n"
                        "Double-click to configure."
                    )
                    return
        
        # Build component graph for topology analysis
        component_graph = self.build_component_graph()
        
        # Prepare component data
        components_data = [
            {
                'type':  c.component_type,
                'name': c.component_name,
                'config': c.config
            }
            for c in self.components
        ]
        
        # Prepare stream data with types
        streams_data = []
        for s in self.connections:
            stream_dict = {
                'name': s.stream_name,
                'from': s.from_item.component_name,
                'to': s.to_item.component_name,
                'from_type': s.from_item.component_type,
                'to_type': s.to_item.component_type
            }
            streams_data.append(stream_dict)
        
        # Show stream order dialog
        from stream_order_dialog import StreamOrderDialog
        
        order_dialog = StreamOrderDialog(streams_data, self)
        if order_dialog.exec_() != QDialog.Accepted:
            return  # User cancelled
        
        # Get settings
        execution_order_indices = order_dialog.get_execution_order()
        fidelity_steps = order_dialog.get_fidelity_setting()
        
        # Reorder streams
        ordered_streams = [streams_data[i] for i in execution_order_indices]
        
        # Package flowsheet data
        flowsheet_data = {
            'components': components_data,
            'streams': ordered_streams,
            'fidelity_steps': fidelity_steps,
            'component_graph': component_graph
        }
        
        # Open simulation environment
        from simulation_environment import SimulationEnvironment
        
        self.sim_env = SimulationEnvironment(flowsheet_data, self)
        self.sim_env.show()


# ============================================================================
# MAIN
# ============================================================================

def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    editor = FlowsheetEditor()
    editor.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()