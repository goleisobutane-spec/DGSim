"""
Simulation Environment - Run and Visualize Results
PRODUCTION VERSION with real physics integration

Features:
- Real-time simulation with PRMIX gas properties
- Automatic flow restriction detection
- Results table with stream data
- Stream plots (Flow, P, T, enthalpy, volumetric flow vs time)
- Custom plots (any column vs any column)
- Stream selection (show/hide streams)
- Pause/Resume/Stop controls

Author: mgole1031
Date: 2025-12-23
"""

import sys
from pathlib import Path
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QTabWidget, QGroupBox, QFormLayout, QProgressBar, QListWidget,
    QCheckBox, QComboBox, QHeaderView, QAbstractItemView, QMessageBox,
    QScrollArea
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt5.QtGui import QFont, QColor
import numpy as np
import time

# Plotting
try:
    import matplotlib
    matplotlib.use('Qt5Agg')
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    print("⚠️  Matplotlib not available - install with: pip install matplotlib")


# ============================================================================
# SIMULATION WORKER THREAD - REAL PHYSICS VERSION
# ============================================================================

class SimulationWorker(QThread):
    """Background thread with REAL physics - PRODUCTION VERSION"""
    
    progress = pyqtSignal(float, int, int)
    result_ready = pyqtSignal(dict)
    finished = pyqtSignal()
    error = pyqtSignal(str)
    
    def __init__(self, flowsheet_data, sim_params):
        super().__init__()
        self.flowsheet_data = flowsheet_data
        self.sim_params = sim_params
        self.is_running = True
        self.is_paused = False
    
    def run(self):
        """Run simulation with REAL physics"""
        try: 
            # Import solver
            import sys
            from pathlib import Path
            sys.path.insert(0, str(Path(__file__).parent.parent))
            
            from modular.core.flowsheet_solver import FlowsheetSolver
            
            # Extract parameters
            dt = self.sim_params['dt']
            total_time = self.sim_params['total_time']
            record_interval = self.sim_params['record_interval']
            fidelity_steps = self.flowsheet_data.get('fidelity_steps', 100)
            
            total_steps = int(total_time / dt)
            record_steps = int(record_interval / dt)
            
            # Create solver
            solver = FlowsheetSolver(
                self.flowsheet_data['components'],
                self.flowsheet_data['streams'],
                self.flowsheet_data.get('component_graph', {})
            )
            
            # Validate
            is_valid, errors = solver.validate_flowsheet()
            if not is_valid:
                self.error.emit("Flowsheet validation failed:\n" + "\n".join(errors[: 5]))
                return
            
            # Initialize components
            solver.initialize_components()
            
            # Build stream connections (with automatic restriction detection)
            solver.build_stream_connections()
            
            print(f"\n{'='*60}")
            print(f"🚀 STARTING REAL PHYSICS SIMULATION")
            print(f"{'='*60}")
            print(f"   Total time: {total_time:.2f} s")
            print(f"   Time step: {dt*1000:.4f} ms")
            print(f"   Total steps: {total_steps: ,}")
            print(f"   Property update frequency: every {fidelity_steps} steps")
            print(f"   Record interval: {record_interval:.3f} s ({record_steps} steps)")
            print(f"{'='*60}\n")
            
            current_time = 0.0
            step = 0
            next_record_time = 0.0
            
            while self.is_running and current_time < total_time: 
                # Check if paused
                if self.is_paused:
                    self.msleep(50)
                    continue
                
                # === TIME STEP (REAL PHYSICS) ===
                solver.time_step(dt, fidelity_steps, step)
                
                step += 1
                current_time = step * dt
                
                # Record results
                if current_time >= next_record_time:
                    result = solver.get_results()
                    result['time'] = current_time
                    self.result_ready.emit(result)
                    next_record_time += record_interval
                
                # Update progress (every 5000 steps)
                if step % 5000 == 0:
                    progress_pct = (current_time / total_time) * 100
                    self.progress.emit(progress_pct, step, total_steps)
            
            print(f"\n{'='*60}")
            print(f"✅ SIMULATION COMPLETED")
            print(f"{'='*60}\n")
            
            self.finished.emit()
        
        except Exception as e:
            import traceback
            self.error.emit(f"{str(e)}\n\n{traceback.format_exc()}")
    
    def pause(self):
        self.is_paused = True
    
    def resume(self):
        self.is_paused = False
    
    def stop(self):
        self.is_running = False


# ============================================================================
# RESULTS TABLE WIDGET
# ============================================================================

class ResultsTableWidget(QWidget):
    """Widget showing results in tabular format"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.results = []
        self.stream_names = []
        self.init_ui()
    
    def init_ui(self):
        """Build UI"""
        layout = QVBoxLayout()
        
        # Table
        self.table = QTableWidget()
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        
        layout.addWidget(self.table)
        
        self.setLayout(layout)
    
    def setup_columns(self, stream_names):
        """Setup table columns based on streams"""
        self.stream_names = stream_names
        
        # Columns:  Time, then for each stream:  Flow, P, T
        columns = ['Time (s)']
        for stream in stream_names:
            columns.append(f'{stream}\nFlow (kg/s)')
            columns.append(f'{stream}\nP (bar)')
            columns.append(f'{stream}\nT (°C)')
        
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(columns)
        
        # Set column widths
        self.table.setColumnWidth(0, 100)
        for i in range(1, len(columns)):
            self.table.setColumnWidth(i, 120)
    
    def add_result(self, result):
        """Add a result row"""
        self.results.append(result)
        
        row = self.table.rowCount()
        self.table.insertRow(row)
        
        # Time
        time_item = QTableWidgetItem(f"{result['time']:.3f}")
        time_item.setTextAlignment(Qt.AlignCenter)
        self.table.setItem(row, 0, time_item)
        
        # Stream data
        col = 1
        for stream in self.stream_names:
            # Flow (kg/s)
            flow = result.get(f'{stream}_flow', 0.0)
            flow_item = QTableWidgetItem(f"{flow:.6f}")
            flow_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, col, flow_item)
            col += 1
            
            # Pressure (bar)
            pressure = result.get(f'{stream}_pressure', 0.0)
            pressure_item = QTableWidgetItem(f"{pressure:.4f}")
            pressure_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, col, pressure_item)
            col += 1
            
            # Temperature (°C)
            temperature = result.get(f'{stream}_temperature', 0.0)
            temp_item = QTableWidgetItem(f"{temperature:.2f}")
            temp_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, col, temp_item)
            col += 1
        
        # Auto-scroll to bottom
        self.table.scrollToBottom()
    
    def clear_results(self):
        """Clear all results"""
        self.results.clear()
        self.table.setRowCount(0)
    
    def get_results(self):
        """Get all results"""
        return self.results


# ============================================================================
# STREAM PLOTS WIDGET
# ============================================================================

class StreamPlotsWidget(QWidget):
    """Widget showing stream properties vs time"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.stream_names = []
        self.stream_enabled = {}
        self.results = []
        self.init_ui()
    
    def init_ui(self):
        """Build UI"""
        layout = QHBoxLayout()
        
        # Left:  Stream selector
        selector_group = QGroupBox("Select Streams")
        selector_layout = QVBoxLayout()
        
        self.stream_checkboxes = {}
        self.checkbox_widget = QWidget()
        checkbox_layout = QVBoxLayout()
        
        selector_layout.addWidget(self.checkbox_widget)
        self.checkbox_widget.setLayout(checkbox_layout)
        
        # Select/Deselect all buttons
        btn_layout = QHBoxLayout()
        select_all_btn = QPushButton("Select All")
        select_all_btn.clicked.connect(self.select_all)
        btn_layout.addWidget(select_all_btn)
        
        deselect_all_btn = QPushButton("Deselect All")
        deselect_all_btn.clicked.connect(self.deselect_all)
        btn_layout.addWidget(deselect_all_btn)
        
        selector_layout.addLayout(btn_layout)
        
        # Update button
        update_btn = QPushButton("Update Plots")
        update_btn.clicked.connect(self.update_plots)
        update_btn.setStyleSheet("background-color: #2196f3; color: white; padding:  10px;")
        selector_layout.addWidget(update_btn)
        
        selector_group.setLayout(selector_layout)
        selector_group.setMaximumWidth(200)
        layout.addWidget(selector_group)
        
        # Right:  Plots
        if MATPLOTLIB_AVAILABLE:
            plots_widget = QWidget()
            plots_layout = QVBoxLayout()
            
            # Create 5 plot canvases
            self.figures = []
            self.axes = []
            self.canvases = []
            
            plot_titles = ['Mass Flow Rate', 'Pressure', 'Temperature', 'Enthalpy', 'Volumetric Flow Rate']
            
            for title in plot_titles:
                fig = Figure(figsize=(8, 2))
                ax = fig.add_subplot(111)
                ax.set_title(title)
                ax.set_xlabel('Time (s)')
                ax.grid(True, alpha=0.3)
                
                canvas = FigureCanvas(fig)
                plots_layout.addWidget(canvas)
                
                self.figures.append(fig)
                self.axes.append(ax)
                self.canvases.append(canvas)
            
            plots_widget.setLayout(plots_layout)
            
            # Scroll area
            scroll = QScrollArea()
            scroll.setWidget(plots_widget)
            scroll.setWidgetResizable(True)
            layout.addWidget(scroll)
        else:
            no_plot_label = QLabel("Matplotlib not available.\nInstall with:  pip install matplotlib")
            no_plot_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(no_plot_label)
        
        self.setLayout(layout)
    
    def setup_streams(self, stream_names):
        """Setup stream selector with checkboxes"""
        self.stream_names = stream_names
        
        # Clear old checkboxes
        for checkbox in self.stream_checkboxes.values():
            checkbox.deleteLater()
        self.stream_checkboxes.clear()
        
        # Create new checkboxes
        layout = self.checkbox_widget.layout()
        for stream in stream_names:
            checkbox = QCheckBox(stream)
            checkbox.setChecked(True)
            checkbox.stateChanged.connect(lambda state, s=stream: self.on_checkbox_changed(s, state))
            layout.addWidget(checkbox)
            self.stream_checkboxes[stream] = checkbox
            self.stream_enabled[stream] = True
    
    def on_checkbox_changed(self, stream, state):
        """Handle checkbox state change"""
        self.stream_enabled[stream] = (state == Qt.Checked)
    
    def select_all(self):
        """Select all streams"""
        for stream, checkbox in self.stream_checkboxes.items():
            checkbox.setChecked(True)
            self.stream_enabled[stream] = True
        self.update_plots()
    
    def deselect_all(self):
        """Deselect all streams"""
        for stream, checkbox in self.stream_checkboxes.items():
            checkbox.setChecked(False)
            self.stream_enabled[stream] = False
        self.update_plots()
    
    def update_results(self, results):
        """Update with new results"""
        self.results = results
        self.update_plots()
    
    def update_plots(self):
        """Redraw all plots"""
        if not MATPLOTLIB_AVAILABLE or not self.results:
            return
        
        # Extract data
        times = [r['time'] for r in self.results]
        
        # Plot 1: Flow Rate
        ax = self.axes[0]
        ax.clear()
        ax.set_title('Mass Flow Rate')
        ax.set_xlabel('Time (s)')
        ax.set_ylabel('Flow (kg/s)')
        ax.grid(True, alpha=0.3)
        
        for stream in self.stream_names:
            if self.stream_enabled.get(stream, False):
                flows = [r.get(f'{stream}_flow', 0.0) for r in self.results]
                ax.plot(times, flows, label=stream, linewidth=2)
        
        if any(self.stream_enabled.values()):
            ax.legend()
        self.canvases[0].draw()
        
        # Plot 2: Pressure
        ax = self.axes[1]
        ax.clear()
        ax.set_title('Pressure')
        ax.set_xlabel('Time (s)')
        ax.set_ylabel('Pressure (bar)')
        ax.grid(True, alpha=0.3)
        
        for stream in self.stream_names:
            if self.stream_enabled.get(stream, False):
                pressures = [r.get(f'{stream}_pressure', 0.0) for r in self.results]
                ax.plot(times, pressures, label=stream, linewidth=2)
        
        if any(self.stream_enabled.values()):
            ax.legend()
        self.canvases[1].draw()
        
        # Plot 3: Temperature
        ax = self.axes[2]
        ax.clear()
        ax.set_title('Temperature')
        ax.set_xlabel('Time (s)')
        ax.set_ylabel('Temperature (°C)')
        ax.grid(True, alpha=0.3)
        
        for stream in self.stream_names:
            if self.stream_enabled.get(stream, False):
                temps = [r.get(f'{stream}_temperature', 0.0) for r in self.results]
                ax.plot(times, temps, label=stream, linewidth=2)
        
        if any(self.stream_enabled.values()):
            ax.legend()
        self.canvases[2].draw()
        
        # Plot 4: Enthalpy
        ax = self.axes[3]
        ax.clear()
        ax.set_title('Enthalpy')
        ax.set_xlabel('Time (s)')
        ax.set_ylabel('Enthalpy (J/kg)')
        ax.grid(True, alpha=0.3)
        
        for stream in self.stream_names:
            if self.stream_enabled.get(stream, False):
                enthalpies = [r.get(f'{stream}_enthalpy', 0.0) for r in self.results]
                ax.plot(times, enthalpies, label=stream, linewidth=2)
        
        if any(self.stream_enabled.values()):
            ax.legend()
        self.canvases[3].draw()
        
        # Plot 5: Volumetric Flow
        ax = self.axes[4]
        ax.clear()
        ax.set_title('Volumetric Flow Rate')
        ax.set_xlabel('Time (s)')
        ax.set_ylabel('Vol Flow (L/min)')
        ax.grid(True, alpha=0.3)
        
        for stream in self.stream_names:
            if self.stream_enabled.get(stream, False):
                vol_flows = [r.get(f'{stream}_vol_flow', 0.0) for r in self.results]
                ax.plot(times, vol_flows, label=stream, linewidth=2)
        
        if any(self.stream_enabled.values()):
            ax.legend()
        self.canvases[4].draw()


# ============================================================================
# CUSTOM PLOTS WIDGET
# ============================================================================

class CustomPlotsWidget(QWidget):
    """Widget for custom X vs Y plots"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.results = []
        self.available_columns = []
        self.init_ui()
    
    def init_ui(self):
        """Build UI"""
        layout = QVBoxLayout()
        
        # Controls
        controls = QHBoxLayout()
        
        controls.addWidget(QLabel("X-Axis:"))
        self.x_combo = QComboBox()
        controls.addWidget(self.x_combo)
        
        controls.addWidget(QLabel("Y-Axis:"))
        self.y_combo = QComboBox()
        controls.addWidget(self.y_combo)
        
        plot_btn = QPushButton("Plot")
        plot_btn.clicked.connect(self.update_plot)
        plot_btn.setStyleSheet("background-color: #4caf50; color: white; padding: 8px;")
        controls.addWidget(plot_btn)
        
        controls.addStretch()
        
        layout.addLayout(controls)
        
        # Plot canvas
        if MATPLOTLIB_AVAILABLE:
            self.figure = Figure(figsize=(10, 6))
            self.ax = self.figure.add_subplot(111)
            self.canvas = FigureCanvas(self.figure)
            layout.addWidget(self.canvas)
        else:
            no_plot = QLabel("Matplotlib not available")
            no_plot.setAlignment(Qt.AlignCenter)
            layout.addWidget(no_plot)
        
        self.setLayout(layout)
    
    def setup_columns(self, stream_names):
        """Setup available columns"""
        self.available_columns = ['time']
        
        for stream in stream_names: 
            self.available_columns.append(f'{stream}_flow')
            self.available_columns.append(f'{stream}_pressure')
            self.available_columns.append(f'{stream}_temperature')
            self.available_columns.append(f'{stream}_enthalpy')
            self.available_columns.append(f'{stream}_vol_flow')
        
        self.x_combo.clear()
        self.y_combo.clear()
        self.x_combo.addItems(self.available_columns)
        self.y_combo.addItems(self.available_columns)
        
        # Default:  time vs first stream flow
        self.x_combo.setCurrentIndex(0)
        if len(self.available_columns) > 1:
            self.y_combo.setCurrentIndex(1)
    
    def update_results(self, results):
        """Update with new results"""
        self.results = results
    
    def update_plot(self):
        """Update plot"""
        if not MATPLOTLIB_AVAILABLE or not self.results:
            return
        
        x_col = self.x_combo.currentText()
        y_col = self.y_combo.currentText()
        
        x_data = [r.get(x_col, 0.0) for r in self.results]
        y_data = [r.get(y_col, 0.0) for r in self.results]
        
        self.ax.clear()
        self.ax.plot(x_data, y_data, 'b-', linewidth=2)
        self.ax.set_xlabel(x_col)
        self.ax.set_ylabel(y_col)
        self.ax.set_title(f'{y_col} vs {x_col}')
        self.ax.grid(True, alpha=0.3)
        
        self.canvas.draw()


# ============================================================================
# MAIN SIMULATION ENVIRONMENT
# ============================================================================

class SimulationEnvironment(QMainWindow):
    """Main simulation environment window - PRODUCTION VERSION"""
    
    def __init__(self, flowsheet_data, parent=None):
        super().__init__(parent)
        
        self.flowsheet_data = flowsheet_data
        self.worker = None
        
        self.setWindowTitle("Dry Gas Seal Studio - Simulation Environment")
        self.setGeometry(100, 100, 1600, 900)
        
        self.init_ui()
    
    def init_ui(self):
        """Build UI"""
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QHBoxLayout(central)
        
        # Left panel:  Simulation setup
        setup_panel = self.create_setup_panel()
        setup_panel.setMaximumWidth(250)
        main_layout.addWidget(setup_panel)
        
        # Right panel: Results tabs
        self.tabs = QTabWidget()
        
        # Tab 1: Results Table
        self.results_table = ResultsTableWidget()
        self.tabs.addTab(self.results_table, "📊 Results Table")
        
        # Tab 2: Stream Plots
        self.stream_plots = StreamPlotsWidget()
        self.tabs.addTab(self.stream_plots, "📈 Stream Plots")
        
        # Tab 3: Custom Plots
        self.custom_plots = CustomPlotsWidget()
        self.tabs.addTab(self.custom_plots, "🎨 Custom Plots")
        
        main_layout.addWidget(self.tabs)
        
        # Setup stream names
        stream_names = [s['name'] for s in self.flowsheet_data['streams']]
        self.results_table.setup_columns(stream_names)
        self.stream_plots.setup_streams(stream_names)
        self.custom_plots.setup_columns(stream_names)
        
        # Status bar
        self.statusBar().showMessage("Ready to simulate with REAL physics")
    
    def create_setup_panel(self):
        """Create simulation setup panel"""
        panel = QWidget()
        layout = QVBoxLayout()
        
        # Title
        title = QLabel("<b>SIMULATION SETUP</b>")
        title.setStyleSheet("font-size: 14px; color: #1976d2; padding: 10px;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # Parameters
        params_group = QGroupBox("Parameters")
        params_layout = QFormLayout()
        
        self.total_time_field = QLineEdit("10.0")
        params_layout.addRow("Total Time (s):", self.total_time_field)
        
        self.dt_field = QLineEdit("0.0001")
        params_layout.addRow("Time Step (s):", self.dt_field)
        
        self.rt_field = QLineEdit("0.1")
        params_layout.addRow("Record Δt (s):", self.rt_field)
        
        params_group.setLayout(params_layout)
        layout.addWidget(params_group)
        
        # Progress
        progress_group = QGroupBox("Progress")
        progress_layout = QVBoxLayout()
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        progress_layout.addWidget(self.progress_bar)
        
        self.status_label = QLabel("Idle")
        self.status_label.setAlignment(Qt.AlignCenter)
        progress_layout.addWidget(self.status_label)
        
        progress_group.setLayout(progress_layout)
        layout.addWidget(progress_group)
        
        # Control buttons
        self.run_btn = QPushButton("▶️ RUN")
        self.run_btn.clicked.connect(self.run_simulation)
        self.run_btn.setStyleSheet("background-color: #4caf50; color: white; padding: 15px; font-size: 14px;")
        layout.addWidget(self.run_btn)
        
        self.pause_btn = QPushButton("⏸️ PAUSE")
        self.pause_btn.clicked.connect(self.pause_simulation)
        self.pause_btn.setEnabled(False)
        self.pause_btn.setStyleSheet("background-color: #ff9800; color: white; padding: 10px;")
        layout.addWidget(self.pause_btn)
        
        self.stop_btn = QPushButton("⏹️ STOP")
        self.stop_btn.clicked.connect(self.stop_simulation)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet("background-color: #f44336; color: white; padding: 10px;")
        layout.addWidget(self.stop_btn)
        
        layout.addStretch()
        
        panel.setLayout(layout)
        return panel
    
    def run_simulation(self):
        """Start simulation with REAL physics"""
        # Clear previous results
        self.results_table.clear_results()
        
        # Get parameters
        try:
            total_time = float(self.total_time_field.text())
            dt = float(self.dt_field.text())
            record_interval = float(self.rt_field.text())
        except ValueError:
            QMessageBox.warning(self, "Invalid Parameters", "Please enter valid numbers!")
            return
        
        # Validate
        if dt >= record_interval:
            QMessageBox.warning(self, "Invalid Parameters", "Time step must be smaller than record interval!")
            return
        
        if dt >= total_time:
            QMessageBox.warning(self, "Invalid Parameters", "Time step must be smaller than total time!")
            return
        
        sim_params = {
            'total_time': total_time,
            'dt': dt,
            'record_interval': record_interval
        }
        
        # Create worker
        self.worker = SimulationWorker(self.flowsheet_data, sim_params)
        self.worker.progress.connect(self.on_progress)
        self.worker.result_ready.connect(self.on_result)
        self.worker.finished.connect(self.on_finished)
        self.worker.error.connect(self.on_error)
        
        # Update UI
        self.run_btn.setEnabled(False)
        self.pause_btn.setEnabled(True)
        self.stop_btn.setEnabled(True)
        self.status_label.setText("Running...")
        
        # Start
        self.worker.start()
    
    def pause_simulation(self):
        """Pause simulation"""
        if self.worker:
            if self.worker.is_paused: 
                self.worker.resume()
                self.pause_btn.setText("⏸️ PAUSE")
                self.status_label.setText("Running...")
            else:
                self.worker.pause()
                self.pause_btn.setText("▶️ RESUME")
                self.status_label.setText("Paused")
    
    def stop_simulation(self):
        """Stop simulation"""
        if self.worker:
            self.worker.stop()
            self.worker.wait()
            self.status_label.setText("Stopped")
            self.run_btn.setEnabled(True)
            self.pause_btn.setEnabled(False)
            self.stop_btn.setEnabled(False)
    
    def on_progress(self, progress_pct, current_step, total_steps):
        """Update progress"""
        self.progress_bar.setValue(int(progress_pct))
        self.status_label.setText(f"Step {current_step: ,} / {total_steps:,}")
    
    def on_result(self, result):
        """New result available"""
        self.results_table.add_result(result)
        
        # Update plots
        results = self.results_table.get_results()
        self.stream_plots.update_results(results)
        self.custom_plots.update_results(results)
    
    def on_finished(self):
        """Simulation finished"""
        self.run_btn.setEnabled(True)
        self.pause_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setValue(100)
        self.status_label.setText("Completed!")
        
        # Final plot update
        self.stream_plots.update_plots()
        
        QMessageBox.information(self, "Simulation Complete",
            f"✅ Simulation finished!\n{len(self.results_table.results)} data points recorded.")
    
    def on_error(self, error_msg):
        """Simulation error"""
        self.run_btn.setEnabled(True)
        self.pause_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.status_label.setText("Error")
        
        QMessageBox.critical(self, "Simulation Error", f"Error occurred:\n\n{error_msg}")


def main():
    """Test the simulation environment"""
    from PyQt5.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # Fake flowsheet data for testing
    test_data = {
        'components': [],
        'streams': [
            {'name': 'Seal Gas Supply', 'from': 'BC1', 'to': 'V1'},
            {'name': 'Process Gas', 'from': 'BC2', 'to': 'V1'},
            {'name': 'Cavity to Annulus', 'from': 'V1', 'to': 'V2'},
            {'name': 'Vent', 'from': 'V2', 'to': 'Atm'},
        ],
        'fidelity_steps': 100,
        'component_graph': {}
    }
    
    env = SimulationEnvironment(test_data)
    env.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()