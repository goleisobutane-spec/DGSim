"""
Stream Execution Order Dialog

User can drag-and-drop to reorder stream calculations.  

Author: mgole1031
Date: 2025-12-22
"""

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QMessageBox, QAbstractItemView, QGroupBox,
    QComboBox, QFormLayout
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QColor, QIcon


class StreamOrderDialog(QDialog):
    """
    Dialog to configure stream execution order and simulation fidelity
    """
    
    def __init__(self, streams, parent=None):
        super().__init__(parent)
        
        self.streams = streams  # List of stream dicts
        self.execution_order = list(range(len(streams)))  # Initial order by index
        
        self.setWindowTitle("Configure Simulation Settings")
        self.setModal(True)
        self.setMinimumWidth(650)
        self.setMinimumHeight(600)
        
        self.init_ui()
    
    def init_ui(self):
        """Build UI"""
        layout = QVBoxLayout()
        
        # === HEADER ===
        header = QLabel("<b>Configure Simulation Settings</b>")
        header.setStyleSheet("font-size: 16px; color: #1976d2; padding: 10px;")
        header.setAlignment(Qt.AlignCenter)
        layout.addWidget(header)
        
        # === FIDELITY SETTINGS ===
        fidelity_group = QGroupBox("⚙️ Fidelity Settings")
        fidelity_layout = QVBoxLayout()
        
        fidelity_label = QLabel(
            "<b>Property Update Frequency</b><br>"
            "<small>How often to recalculate gas properties (MW, Z, μ, γ, Cp)</small>"
        )
        fidelity_layout.addWidget(fidelity_label)
        
        self.fidelity_combo = QComboBox()
        self.fidelity_combo.addItem("⚡ Low (every 100 steps) - FAST, Recommended", 100)
        self.fidelity_combo.addItem("⚙️ Medium (every 50 steps) - Balanced", 50)
        self.fidelity_combo.addItem("🎯 High (every 10 steps) - Accurate", 10)
        self.fidelity_combo.addItem("🔬 Ultra (every step) - SLOW! Use for validation only", 1)
        self.fidelity_combo. setCurrentIndex(0)  # Default to Low
        
        fidelity_layout.addWidget(self.fidelity_combo)
        
        # Performance estimate
        self.perf_label = QLabel()
        self.update_performance_estimate()
        self.fidelity_combo.currentIndexChanged.connect(self.update_performance_estimate)
        fidelity_layout.addWidget(self.perf_label)
        
        fidelity_group.setLayout(fidelity_layout)
        layout.addWidget(fidelity_group)
        
        # === STREAM ORDER SECTION ===
        stream_group = QGroupBox("🔀 Stream Execution Order")
        stream_layout = QVBoxLayout()
        
        # Instructions
        instructions = QLabel(
            "Streams are calculated sequentially in the order shown below.<br>"
            "<b>Drag and drop</b> to reorder, or use <b>Auto-Detect</b> for automatic ordering."
        )
        instructions.setWordWrap(True)
        instructions.setStyleSheet("background: #e3f2fd; padding: 8px; border-radius: 4px;")
        stream_layout.addWidget(instructions)
        
        # Stream list (draggable)
        self.stream_list = QListWidget()
        self.stream_list.setDragDropMode(QAbstractItemView.InternalMove)
        self.stream_list.setDefaultDropAction(Qt. MoveAction)
        self.stream_list.setAlternatingRowColors(True)
        
        # Populate list
        self.populate_list()
        
        stream_layout.addWidget(self.stream_list)
        
        # Stream order control buttons
        stream_btn_layout = QHBoxLayout()
        
        # Auto-detect button
        auto_btn = QPushButton("🔍 Auto-Detect Order")
        auto_btn.clicked.connect(self.auto_detect_order)
        auto_btn.setStyleSheet("background-color: #2196f3; color: white; padding: 8px;")
        auto_btn.setToolTip("Automatically determine execution order using topology analysis")
        stream_btn_layout.addWidget(auto_btn)
        
        # Reset button
        reset_btn = QPushButton("↺ Reset to Original")
        reset_btn.clicked.connect(self.reset_order)
        reset_btn.setStyleSheet("padding: 8px;")
        reset_btn.setToolTip("Reset to the order streams were created")
        stream_btn_layout.addWidget(reset_btn)
        
        stream_layout. addLayout(stream_btn_layout)
        
        stream_group.setLayout(stream_layout)
        layout.addWidget(stream_group)
        
        # === BOTTOM BUTTONS ===
        button_layout = QHBoxLayout()
        
        # Cancel button
        cancel_btn = QPushButton("✖ Cancel")
        cancel_btn.clicked. connect(self.reject)
        cancel_btn.setStyleSheet("padding: 10px; min-width: 100px;")
        button_layout.addWidget(cancel_btn)
        
        button_layout.addStretch()
        
        # Continue button
        continue_btn = QPushButton("✓ Continue to Simulation")
        continue_btn.clicked.connect(self.accept)
        continue_btn.setStyleSheet(
            "background-color:  #4caf50; color:  white; padding: 12px; "
            "font-weight:  bold; min-width: 200px;"
        )
        button_layout.addWidget(continue_btn)
        
        layout. addLayout(button_layout)
        
        self.setLayout(layout)
    
    def populate_list(self):
        """Populate stream list"""
        self.stream_list. clear()
        
        for idx in self.execution_order:
            stream = self.streams[idx]
            
            # Create item
            item_text = f"{stream['name']: <30}  ({stream['from']} → {stream['to']})"
            item = QListWidgetItem(item_text)
            item.setData(Qt.UserRole, idx)  # Store original index
            
            # Styling
            font = QFont("Courier New", 10)
            item.setFont(font)
            
            self.stream_list.addItem(item)
    
    def update_performance_estimate(self):
        """Update performance estimate label"""
        fidelity_steps = self.fidelity_combo.currentData()
        
        if fidelity_steps == 100:
            perf_text = "💚 <b>Performance: </b> Excellent (~50,000+ steps/s)<br><small>Recommended for most simulations</small>"
            color = "#4caf50"
        elif fidelity_steps == 50:
            perf_text = "💛 <b>Performance:</b> Good (~25,000 steps/s)<br><small>Good balance of speed and accuracy</small>"
            color = "#ff9800"
        elif fidelity_steps == 10:
            perf_text = "🟠 <b>Performance:</b> Moderate (~5,000 steps/s)<br><small>Use for critical simulations</small>"
            color = "#ff5722"
        else:  # Ultra
            perf_text = "🔴 <b>Performance:</b> SLOW (~500 steps/s)<br><small>⚠️ Only use for validation! </small>"
            color = "#f44336"
        
        self.perf_label.setText(perf_text)
        self.perf_label.setStyleSheet(f"background:  {color}20; padding: 8px; border-left: 4px solid {color}; border-radius: 4px;")
    
    def auto_detect_order(self):
        """Automatically detect execution order using topological sort"""
        try:
            import sys
            from pathlib import Path
            sys.path.insert(0, str(Path(__file__).parent.parent))
            
            from modular. core.flowsheet_solver import FlowsheetSolver
            
            # Need components list (extract from streams)
            components_set = set()
            for stream in self.streams:
                components_set.add(stream['from'])
                components_set.add(stream['to'])
            
            # Create minimal component list
            components = [{'name': comp, 'type': 'Volume'} for comp in components_set]
            
            # Create solver
            solver = FlowsheetSolver(components, self.streams)
            
            # Validate
            is_valid, errors = solver.validate_flowsheet()
            if not is_valid:
                QMessageBox.warning(
                    self, "Validation Failed",
                    "Flowsheet validation failed:\n\n" + "\n".join(errors[: 5])
                )
                return
            
            # Get execution order
            execution_order, recycle_streams = solver.solve_execution_order()
            
            # Map back to indices
            new_order = []
            for from_comp, to_comp, stream_name in execution_order:
                for idx, stream in enumerate(self.streams):
                    if (stream['from'] == from_comp and 
                        stream['to'] == to_comp and 
                        stream['name'] == stream_name):
                        new_order.append(idx)
                        break
            
            # Add recycle streams at end
            for from_comp, to_comp, stream_name in recycle_streams: 
                for idx, stream in enumerate(self.streams):
                    if (stream['from'] == from_comp and 
                        stream['to'] == to_comp and 
                        stream['name'] == stream_name):
                        if idx not in new_order: 
                            new_order.append(idx)
                        break
            
            # Update order
            self.execution_order = new_order
            self.populate_list()
            
            msg = f"✓ Auto-detected execution order!\n\n"
            msg += f"Streams:  {len(execution_order)}\n"
            if recycle_streams:
                msg += f"⚠️ Recycle streams detected: {len(recycle_streams)}\n"
                msg += "(Recycle streams placed at end - will be solved iteratively)"
            
            QMessageBox.information(self, "Auto-Detect Complete", msg)
        
        except Exception as e: 
            QMessageBox.critical(
                self, "Auto-Detect Failed",
                f"Failed to auto-detect order:\n\n{str(e)}"
            )
    
    def reset_order(self):
        """Reset to original order"""
        self.execution_order = list(range(len(self.streams)))
        self.populate_list()
    
    def get_execution_order(self):
        """Get current execution order"""
        order = []
        for i in range(self.stream_list.count()):
            item = self.stream_list.item(i)
            original_idx = item.data(Qt.UserRole)
            order.append(original_idx)
        return order
    
    def get_fidelity_setting(self):
        """Get selected fidelity (steps between property updates)"""
        return self.fidelity_combo. currentData()
    
    def accept(self):
        """Accept and return settings"""
        self.execution_order = self.get_execution_order()
        self.fidelity_steps = self.get_fidelity_setting()
        super().accept()