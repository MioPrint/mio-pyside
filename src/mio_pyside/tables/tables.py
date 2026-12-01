
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

import os, logging

from ..settings import QMioAppSettingsManager
from ..buttons import QLoadFileButton, QSaveFileButton

import pandas as pd
import numpy as np

# ------------------ #
# --- Table View --- #
# ------------------ #

class QBasicTableView(QTableView):

    csv_loaded_from_file = Signal(str)

    dataframe_updated = Signal(pd.DataFrame)
    
    def __init__(self, 
            editable_table     : bool = False, 
            transposed_display : bool = False, 
            resize_columns     : bool = True,
            tight_on           : bool = False,
            scroll_bar_on      : bool = True,
            parent             : QWidget = None,
            ):
        
        super().__init__(parent=parent)
        
        self.editable_table = editable_table
        self.transposed_display = transposed_display
        self.resize_columns = resize_columns
        self.tight_on = tight_on
        self.scroll_bar_on = scroll_bar_on

        self.dataframe = pd.DataFrame()
        self.display_dataframe = pd.DataFrame()
        self.table_model = None

        if tight_on:
            self.setSizeAdjustPolicy(QAbstractScrollArea.SizeAdjustPolicy.AdjustToContents)
            #self.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
            #self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)

        if not scroll_bar_on:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.verticalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignRight)
        self.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)

        self.update_table(pd.DataFrame())

        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.shortcut = QShortcut(QKeySequence("Ctrl+C"), self)
        self.shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.shortcut.activated.connect(self.copy_selected_cells)

    def clear_table(self):

        self.update_table(pd.DataFrame())
        
    def update_dataframe_from_ui(self):
        
        input_dataframe = self.table_model.get_dataframe()
        self.validate_dataframe(input_dataframe)

    def update_dataframe_from_input_dataframe(self, input_dataframe:pd.DataFrame, emit:bool=True):

        self.validate_dataframe(input_dataframe, emit=emit)

    def update_dataframe_from_dict(self, input_dict:dict):

        dataframe_from_dict = pd.DataFrame([input_dict])
        self.validate_dataframe(dataframe_from_dict)

    def read_dataframe_from_csv(self, input_path, delimiter:str=','):

        input_dataframe = pd.read_csv(input_path, delimiter=delimiter)
        self.validate_dataframe(input_dataframe)
    
    def validate_dataframe(self, input_dataframe:pd.DataFrame, emit:bool=True):

        if input_dataframe.empty:
            self.clear_table()
        else:
            self.update_table(input_dataframe, emit=emit)

    def update_table(self, input_dataframe:pd.DataFrame, emit:bool=True):

        self.dataframe = input_dataframe
        
        if self.transposed_display:
            input_dataframe = input_dataframe.T
        else:
            pass

        self.display_dataframe = input_dataframe

        if self.editable_table:
            self.table_model = QEditableTableModelDataframe(input_dataframe)
        else:
            self.table_model = QDisplayTableModelDataframe(input_dataframe)

        self.setModel(self.table_model)

        if self.resize_columns:
            self.setVisible(False)
            self.resizeColumnsToContents()
            self.resizeRowsToContents()
            self.setVisible(True)
    
        if emit:
            self.dataframe_updated.emit(self.dataframe)

    def wheelEvent(self, event: QWheelEvent):

        step = 1 

        if event.modifiers() == Qt.KeyboardModifier.ShiftModifier:
            if event.angleDelta().y() > 0:
                self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - step)
            else:
                self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() + step)

            if self.horizontalScrollBar().isVisible():
                event.accept()

        else:
            if event.angleDelta().y() > 0:
                self.verticalScrollBar().setValue(self.verticalScrollBar().value() - step)
            else:
                self.verticalScrollBar().setValue(self.verticalScrollBar().value() + step)
            
            if self.verticalScrollBar().isVisible():
                event.accept()

    def copy_selected_cells(self):

        selection_model = self.selectionModel()
        selected_indexes = selection_model.selectedIndexes()

        if not selected_indexes:
            return

        selected_indexes.sort(key=lambda x: (x.row(), x.column()))

        copied_text = []
        current_row = -1
        row_data = []

        for index in selected_indexes:
            if index.row() != current_row:
                if row_data:
                    copied_text.append("\t".join(row_data))
                row_data = []
                current_row = index.row()
            
            data = self.model().data(index, Qt.ItemDataRole.DisplayRole)
            row_data.append(str(data))
        
        if row_data: # Add the last row's data
            copied_text.append("\t".join(row_data))

        clipboard_text = "\n".join(copied_text)
        
        clipboard = QApplication.clipboard()
        clipboard.setText(clipboard_text)
        print("Copied to clipboard:\n", clipboard_text)

# -------------- #
# --- Widget --- #
# -------------- #

class QSheetDisplayWidget(QWidget):

    csv_loaded_from_file = Signal(str)

    def __init__(self,
            settings_manager     : QMioAppSettingsManager,
            input_data           : pd.DataFrame|np.ndarray= pd.DataFrame(),
            window_title         : str  = " ",
            adjust_column_widths : bool = False,
            is_transposed        : bool = False,
            enable_load_button   : bool = False,
            parent               : QWidget = None,
            ):
        
        super().__init__(parent=parent)

        self._settings_manager = settings_manager

        if parent is None:
            self.setWindowTitle(window_title)
        
        self.df                   = pd.DataFrame()
        self.input_data           = input_data
        self.adjust_column_widths = adjust_column_widths
        self.is_transposed        = is_transposed
        self.enable_load_button   = enable_load_button

        self.init_widgets()
        self.init_layout()

    def init_widgets(self):

        self.basic_table = QBasicTableView(
            resize_columns = False,
            tight_on       = self.adjust_column_widths,
            )

        if self.adjust_column_widths:
            self.basic_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)

        if isinstance(self.input_data, pd.DataFrame):
            self.startup_via_df(self.input_data)
        elif isinstance(self.input_data, np.ndarray):
            self.startup_via_np_masked_array(self.input_data)

        self.button_load_table_from_csv = QLoadFileButton(
            settings_manager   = self._settings_manager,
            button_text        = "Load from .csv",
            update_working_dir = False,
            target_extension   = '.csv',
            parent             = self,
            )
        self.button_load_table_from_csv.setEnabled(self.enable_load_button)
        self.button_load_table_from_csv.file_abspath_selected.connect(self.on_button_load_table_from_csv_click)

        self.button_save_table_to_csv = QSaveFileButton(
            settings_manager   = self._settings_manager,
            button_text        = "Save to .csv",
            update_working_dir = False,
            target_extension   = '.csv',
            default_file_name  = "table",
            parent             = self,
            )
        self.button_save_table_to_csv.file_abspath_selected.connect(self.on_button_save_table_to_csv_click)

        self.checkbox_transpose = QCheckBox('Transpose', parent=self)
        self.checkbox_transpose.setChecked(self.is_transposed)
        self.checkbox_transpose.clicked.connect(self.on_checkbox_transpose_clicked)

    def init_layout(self):

        layout_footer = QHBoxLayout()
        layout_footer.addWidget(self.checkbox_transpose, alignment=Qt.AlignmentFlag.AlignRight)
        layout_footer.addWidget(self.button_load_table_from_csv, alignment=Qt.AlignmentFlag.AlignRight)
        layout_footer.addWidget(self.button_save_table_to_csv, alignment=Qt.AlignmentFlag.AlignRight)
        layout_footer.setAlignment(Qt.AlignmentFlag.AlignRight)

        layout = QVBoxLayout()
        layout.addWidget(self.basic_table,1)
        layout.addLayout(layout_footer)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.setLayout(layout)

    def startup_via_df(self, init_df:pd.DataFrame):

        self.df = init_df
        
        if self.is_transposed:
            self.df = self.df.T
            
        self.basic_table.update_dataframe_from_input_dataframe(self.df)

    def startup_via_np_masked_array(self, init_masked_array:np.ma.array):

        self.df = pd.DataFrame(init_masked_array)
        
        if self.is_transposed:
            self.df = self.df.T
            
        self.basic_table.update_dataframe_from_input_dataframe(self.df)

    @Slot(str)
    def on_button_save_table_to_csv_click(self, input_path:str):
        
        if input_path != '':
            self.df.to_csv(input_path, index=False)
            logging.info(f' table saved to {input_path}')
        else:
            logging.info(f' saving table cancelled')

    @Slot(str)
    def on_button_load_table_from_csv_click(self, input_path:str):

        if input_path != '':
            self.basic_table.read_dataframe_from_csv(input_path)
            logging.info(f' loading csv done from {input_path}')
            self.csv_loaded_from_file.emit(input_path)
        else: 
            logging.info(f' loading table cancelled')

    @Slot()
    def on_checkbox_transpose_clicked(self):

        if self.checkbox_transpose.isChecked() != self.is_transposed:

            self.is_transposed = self.checkbox_transpose.isChecked()

            self.df = self.df.T

            self.basic_table.update_dataframe_from_input_dataframe(self.df)

class QBasicTableWidget(QWidget):
    
    csv_loaded_from_file = Signal(str)

    default_file_name = ''

    dataframe = pd.DataFrame()

    dataframe_updated = Signal(pd.DataFrame)

    def __init__(self, 
            editable_table     : bool = False, 
            transposed_display : bool = False, 
            resize_columns     : bool = True,
            tight_on           : bool = False,
            scroll_bar_on      : bool = True,
            delimiter          : str  = ",",
            parent             : QWidget = None,
            ):
        
        super().__init__(parent=parent)

        self.editable_table = editable_table
        self.transposed_display = transposed_display
        self.resize_columns = resize_columns
        self.tight_on = tight_on
        self.scroll_bar_on = scroll_bar_on
        self.delimiter = delimiter

        self.init_widgets()
        self.init_layout()
        
    def init_widgets(self):

        self.basic_table_view = QBasicTableView(
            editable_table     = self.editable_table,
            transposed_display = self.transposed_display,
            resize_columns     = self.resize_columns,
            tight_on           = self.tight_on,
            scroll_bar_on      = self.scroll_bar_on,
            parent             = self,
            )
        self.basic_table_view.dataframe_updated.connect(self.dataframe_updated_slot)

        self.button_load_table_from_csv = QLoadFileButton(
            settings_manager   = self._settings_manager,
            button_text        = "Load from .csv",
            update_working_dir = False,
            target_extension   = '.csv',
            parent             = self,
            )
        self.button_load_table_from_csv.file_abspath_selected.connect(self.on_load_table_from_csv)

        self.button_save_table_to_csv = QSaveFileButton(
            settings_manager   = self._settings_manager,
            button_text        = "Save to .csv",
            update_working_dir = True,
            target_extension   = '.csv',
            default_file_name  = "table",
            parent             = self,
            )
        self.button_save_table_to_csv.file_abspath_selected.connect(self.on_save_table_to_csv)

        self.csv_file_abspath = QLabel()

    def init_layout(self):

        layout_csv_buttons = QHBoxLayout()
        layout_csv_buttons.addWidget(self.button_save_table_to_csv)
        layout_csv_buttons.addWidget(self.button_load_table_from_csv)
        layout_csv_buttons.setAlignment(Qt.AlignmentFlag.AlignRight)

        layout_table_footer = QHBoxLayout()
        layout_table_footer.addWidget(self.csv_file_abspath, alignment=Qt.AlignmentFlag.AlignLeft)
        layout_table_footer.addLayout(layout_csv_buttons)
        
        layout_main_v = QVBoxLayout()
        layout_main_v.addWidget(self.basic_table_view, 1)
        layout_main_v.addLayout(layout_table_footer)

        self.setLayout(layout_main_v)

    @Slot(pd.DataFrame)
    def dataframe_updated_slot(self, dataframe:pd.DataFrame):

        self.dataframe = dataframe
        self.dataframe_updated.emit(self.dataframe)

    @Slot(str)
    def on_save_table_to_csv(self, csv_abspath:str):

        self.basic_table_view.dataframe.to_csv(csv_abspath, index=False)
        self.default_file_name = os.path.basename(csv_abspath)
        logging.info(f' table saved to {csv_abspath}')

    @Slot(str)
    def on_load_table_from_csv(self, csv_abspath:str):

        self.basic_table_view.read_dataframe_from_csv(csv_abspath, delimiter= self.delimiter)
        self.default_file_name = os.path.basename(csv_abspath)
        self.csv_file_abspath.setText(csv_abspath)
        logging.info(f' loading csv done from {csv_abspath}')
        self.csv_loaded_from_file.emit(csv_abspath)

    def set_dataframe(self, dataframe:pd.DataFrame):

        self.basic_table_view.update_dataframe_from_input_dataframe(dataframe, emit=False)
        self.dataframe = dataframe

# -------------------- #
# --- Table Widget --- #
# -------------------- #

class QWidgetsInTableWidget(QTableWidget):

    widget_changed = Signal()
    df_changed     = Signal(pd.DataFrame)
    
    widgets_df : pd.DataFrame = pd.DataFrame()

    def __init__(self,
            resize_columns : bool = True,
            scroll_bar_on  : bool = False,
            parent         : QWidget = None,
            ):

        super().__init__(parent=parent)

        self.resize_columns = resize_columns

        self.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)

        if not scroll_bar_on:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.verticalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)

    @Slot()
    def clear_table(self):

        self.configure_table(pd.DataFrame())

    @Slot(pd.DataFrame)
    def configure_table(self, input_dataframe:pd.DataFrame):

        self.widgets_df = input_dataframe.copy()
        
        self.setRowCount(len(self.widgets_df.index))
        self.setColumnCount(len(self.widgets_df.columns))

        row_labels = [str(index) if not isinstance(index, str) else index for index in self.widgets_df.index]

        self.setVerticalHeaderLabels(row_labels)
        self.setHorizontalHeaderLabels(self.widgets_df.columns)

        for row_index, (row_name, row) in enumerate(self.widgets_df.iterrows()):
            for column_index, (column_name, cell_value) in enumerate(row.items()):

                if isinstance(cell_value, QWidget):

                    self.add_widget_to_cell(row_index, column_index, cell_value)

                else:

                    cell_value_label = QLabel(str(cell_value))
                    self.add_widget_to_cell(row_index, column_index, cell_value_label)
                    
        if self.resize_columns:
            self.setVisible(False)
            self.resizeColumnsToContents()
            self.resizeRowsToContents()
            self.setVisible(True)

    def get_widget_values(self) -> pd.DataFrame:
        
        return_df = self.widgets_df.copy()

        for row_index, (row_name, row) in enumerate(self.widgets_df.iterrows()):
            for column_index, (column_name, cell_widget) in enumerate(row.items()):

                if isinstance(cell_widget, QSpinBox):
                    return_df.at[row_index, column_name] = cell_widget.value()

                if isinstance(cell_widget, QDoubleSpinBox):
                    return_df.at[row_index, column_name] = cell_widget.value()

                elif isinstance(cell_widget, QCheckBox):
                    return_df.at[row_index, column_name] = cell_widget.isChecked()

                elif isinstance(cell_widget, QPushButton):
                    return_df.at[row_index, column_name] = cell_widget.text()

                elif isinstance(cell_widget, QLabel):
                    if cell_widget.text() == '':
                        return_df.at[row_index, column_name] = None
                    else:
                        return_df.at[row_index, column_name] = cell_widget.text()

                elif isinstance(cell_widget, QLineEdit):
                    return_df.at[row_index, column_name] = cell_widget.text()

                elif isinstance(cell_widget, QComboBox):
                    return_df.at[row_index, column_name] = cell_widget.currentText()

        return return_df

    @Slot(pd.DataFrame)
    def set_widget_values(self, input_df:pd.DataFrame):

        if len(input_df) != len(self.widgets_df):
            raise ValueError(f' len(input_df) ({len(input_df)}) not equal to len(self.widgets_df) ({len(self.widgets_df)})')
        
        if input_df.columns.to_list() != self.widgets_df.columns.to_list():
            raise ValueError(f' input_df.columns {input_df.columns.to_list()} \n not equal to\n self.widgets_df.columns {self.widgets_df.columns.to_list()}')
        
        for row_index, (row_name, row) in enumerate(self.widgets_df.iterrows()):
            for column_index, (column_name, cell_widget) in enumerate(row.items()):

                if isinstance(cell_widget, QWidget):
                        
                    cell_widget.blockSignals(True)

                    if isinstance(cell_widget, QDoubleSpinBox):
                        cell_widget.setValue( float(input_df.at[row_index, column_name]) )

                    elif isinstance(cell_widget, QSpinBox):
                        cell_widget.setValue( int(input_df.at[row_index, column_name]) )

                    elif isinstance(cell_widget, QCheckBox):
                        cell_widget.setChecked( bool(input_df.at[row_index, column_name]) )

                    elif isinstance(cell_widget, QLabel):
                        cell_widget.setText( str(input_df.at[row_index, column_name]) )

                    elif isinstance(cell_widget, QLineEdit):
                        cell_widget.setText( str(input_df.at[row_index, column_name]) )

                    elif isinstance(cell_widget, QComboBox):
                        cell_widget.setCurrentText( str(input_df.at[row_index, column_name]) )

                    cell_widget.blockSignals(False)

                else:

                    cell_widget = input_df.loc[row_name, column_name]
    
    @Slot()
    def resize_vertical_header_to_largest_cell_height(self):

        self.setVisible(False)
        max_height = 0
        for r, (row_index, row) in enumerate(self.widgets_df.iterrows()):
            max_height = max(max_height, self.verticalHeader().sectionSize(r))
            for column_index, cell_widget in row.items():
                if isinstance(cell_widget, QWidget):
                    max_height = max(max_height, cell_widget.sizeHint().height())

        self.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.verticalHeader().setDefaultSectionSize(max_height)
        self.setVisible(True)

    @Slot(int,list)
    def add_row(self, row_index:int, values_list:list=[]):

        self.insertRow(row_index)

        previous_row = self.widgets_df.loc[row_index-1] if len(self.widgets_df) > 0 else None

        if previous_row is not None:

            new_row_widget_list = []

            for column_index, (column_name, cell_widget) in enumerate(previous_row.items()):

                new_cell_widget = self.get_widget_copy(cell_widget)

                self.add_widget_to_cell(row_index, column_index, new_cell_widget)

                new_row_widget_list.append(new_cell_widget)

            new_row_df = pd.DataFrame(
                data    = [new_row_widget_list], 
                columns = self.widgets_df.columns,
                )

            self.widgets_df = pd.concat(
                [ self.widgets_df.iloc[:row_index], new_row_df, self.widgets_df.iloc[row_index:] ],
                ).reset_index(drop=True)

    @Slot(int)
    def remove_row(self, row_index:int):

        self.removeRow(row_index)

        self.widgets_df.drop([row_index], inplace=True)

    @Slot(QWidget)
    def get_widget_copy(self, widget : QWidget) -> QWidget:
        
        new_widget = type(widget)(parent=self)

        # 1. Copy readable/writable Qt properties
        meta = widget.metaObject()
        for i in range(meta.propertyCount()):
            prop = meta.property(i)
            if prop.isReadable() and prop.isWritable():
                name = prop.name()
                # Skip objectName if you need unique names, or keep it if desired
                if name != "objectName":
                    new_widget.setProperty(name, widget.property(name))

        # 2. Copy dynamic properties
        for name in widget.dynamicPropertyNames():
            prop_name = bytes(name).decode("utf-8")
            new_widget.setProperty(prop_name, widget.property(prop_name))
        
        # 3. Explicitly copy input values and item lists
        self._copy_widget_values(widget, new_widget)

        # 4. Recursively clone layout and child widgets (if present)
        old_layout = widget.layout()
        if old_layout is not None:
            new_layout = type(old_layout)()
            new_layout.setContentsMargins(old_layout.contentsMargins())
            new_layout.setSpacing(old_layout.spacing())

            for i in range(old_layout.count()):
                item = old_layout.itemAt(i)
                child_widget = item.widget()
                if child_widget is not None:
                    cloned_child = self.get_widget_copy(child_widget, parent=new_widget)
                    if isinstance(old_layout, QGridLayout):
                        row, col, row_span, col_span = old_layout.getItemPosition(i)
                        new_layout.addWidget(cloned_child, row, col, row_span, col_span)
                    else:
                        new_layout.addWidget(cloned_child)

            new_widget.setLayout(new_layout)

        return new_widget

        widget_copy = orig_widget.__class__()

        if isinstance(orig_widget, QLabel):

            widget_copy.setText(orig_widget.text())
        
        elif isinstance(orig_widget, QSpinBox):

            widget_copy.setRange(orig_widget.minimum(), orig_widget.maximum())
            widget_copy.setSingleStep(orig_widget.singleStep())
            widget_copy.setValue(orig_widget.value())
        
        elif isinstance(orig_widget, QDoubleSpinBox):

            widget_copy.setRange(orig_widget.minimum(), orig_widget.maximum())
            widget_copy.setSingleStep(orig_widget.singleStep())
            widget_copy.setValue(orig_widget.value())

        elif isinstance(orig_widget, QCheckBox):

            widget_copy.setChecked(orig_widget.checkState()) 
        
        elif isinstance(orig_widget, QLineEdit):

            widget_copy.setText(orig_widget.text())
        
        elif isinstance(orig_widget, QComboBox):

            widget_copy.addItems( [ orig_widget.itemText(idx) for idx in range(orig_widget.count())] )
            widget_copy.setCurrentText(orig_widget.currentText())
        
        return widget_copy

    @Slot(QWidget,QWidget)
    def _copy_widget_values(self, src: QWidget, dst: QWidget) -> None:

        if isinstance(src, QLineEdit):
            dst.setText(src.text())

        elif isinstance(src, QTextEdit):
            dst.setHtml(src.toHtml())

        elif isinstance(src, QPlainTextEdit):
            dst.setPlainText(src.toPlainText())

        elif isinstance(src, (QSpinBox, QDoubleSpinBox)):
            dst.setRange(src.minimum(), src.maximum())
            dst.setValue(src.value())

        elif isinstance(src, QAbstractSlider):  # QSlider, QDial, QScrollBar
            dst.setRange(src.minimum(), src.maximum())
            dst.setValue(src.value())

        elif isinstance(src, QDateTimeEdit):  # QDateEdit, QTimeEdit, QDateTimeEdit
            dst.setDateTimeRange(src.minimumDateTime(), src.maximumDateTime())
            dst.setDateTime(src.dateTime())

        elif isinstance(src, QCheckBox):
            dst.setTristate(src.isTristate())
            dst.setCheckState(src.checkState())

        elif isinstance(src, QAbstractButton):  # QRadioButton, checkable QPushButton
            if src.isCheckable():
                dst.setChecked(src.isChecked())

        elif isinstance(src, QComboBox):
            dst.clear()
            for i in range(src.count()):
                dst.addItem(src.itemIcon(i), src.itemText(i), src.itemData(i))
            dst.setCurrentIndex(src.currentIndex())
            if src.isEditable():
                dst.setEditText(src.currentText())

        elif isinstance(src, QListWidget):
            dst.clear()
            for i in range(src.count()):
                src_item = src.item(i)
                dst_item = QListWidgetItem(src_item)
                dst.addItem(dst_item)
                dst_item.setSelected(src_item.isSelected())
                
    @Slot(int,int,QWidget)
    def add_widget_to_cell(self, row_index:int, column_index:int, widget:QWidget):

        if isinstance(widget, QLabel):

            widget_alignment = Qt.AlignmentFlag.AlignCenter

        elif isinstance(widget, QSpinBox):

            widget.valueChanged.connect(lambda : self.widget_changed.emit())
            widget.valueChanged.connect(lambda : self.df_changed.emit(self.widgets_df))
            widget_alignment = Qt.AlignmentFlag.AlignRight

        elif isinstance(widget, QDoubleSpinBox):

            widget.valueChanged.connect(lambda : self.widget_changed.emit())
            widget.valueChanged.connect(lambda : self.df_changed.emit(self.widgets_df))
            widget_alignment = Qt.AlignmentFlag.AlignRight

        elif isinstance(widget, QCheckBox):

            widget.clicked.connect(lambda : self.widget_changed.emit())
            widget.clicked.connect(lambda : self.df_changed.emit(self.widgets_df))
            widget_alignment = Qt.AlignmentFlag.AlignCenter
        
        elif isinstance(widget, QLineEdit):

            widget.editingFinished.connect(lambda : self.widget_changed.emit())
            widget.editingFinished.connect(lambda : self.df_changed.emit(self.widgets_df))
            widget_alignment = Qt.AlignmentFlag.AlignCenter
            
        elif isinstance(widget, QComboBox):

            widget.currentTextChanged.connect(lambda : self.widget_changed.emit())
            widget.currentTextChanged.connect(lambda : self.df_changed.emit(self.widgets_df))
            widget_alignment = Qt.AlignmentFlag.AlignCenter

        else:
            
            widget_alignment = Qt.AlignmentFlag.AlignCenter

        layout = QHBoxLayout()
        layout.addWidget(widget, alignment= widget_alignment)
        layout.setContentsMargins(1,1,1,1)
        widget_container = QWidget()
        widget_container.setLayout(layout)
        self.setCellWidget(row_index, column_index, widget_container)

    def resize_to_contents(self):

        margin = 10
        width = self.sizeHint().width() + margin
        height = self.sizeHint().height() + margin

        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.setMinimumSize(width, height)
        self.resize(width, height)

# -------------------- #
# --- Table Models --- #
# -------------------- #

class QDisplayTableModelDataframe(QAbstractTableModel):

    def __init__(self, 
            init_dataframe : pd.DataFrame,
            ):
        
        super().__init__()
        
        self.df = init_dataframe

        self.background_colors_df = pd.DataFrame().reindex_like(self.df)
        self.foreground_colors_df = pd.DataFrame().reindex_like(self.df)

    def set_background_colors(self, input_background_colors_df:pd.DataFrame):
        self.background_colors_df = input_background_colors_df

    def set_foreground_colors(self, input_foreground_colors_df:pd.DataFrame):
        self.foreground_colors_df = input_foreground_colors_df

    def get_dataframe(self):
        return self.df
    
    def data(self, index:QModelIndex, role:int):

        if index.isValid():
        
            value = self.df.iloc[index.row(), index.column()]
            column_name = self.df.columns[index.column()]

            if role == Qt.ItemDataRole.DisplayRole:

                if isinstance(value, int):
                    return str(value)
                
                if isinstance(value, float):
                    return str(value)

                if isinstance(value, str):

                    if value=='':
                        return value
                    else:
                        return '"%s"' % value
                
                return str(value)
            
            if role == Qt.ItemDataRole.DecorationRole: 
                pass
            
            if role == Qt.ItemDataRole.BackgroundRole:
                background_color = self.background_colors_df.iloc[index.row(), index.column()]
                if background_color is not None:
                    return background_color
                else:
                    return QColor('white')

            if role == Qt.ItemDataRole.ForegroundRole:
                foreground_color = self.foreground_colors_df.iloc[index.row(), index.column()]
                if foreground_color is not None:
                    return foreground_color
                else:
                    return QColor('black')
            
        else:
            return False
                    
    def rowCount(self, index:QModelIndex):
        return self.df.shape[0]

    def columnCount(self, index:QModelIndex):
        return self.df.shape[1]

    def headerData(self, section, orientation, role):
        if role == Qt.ItemDataRole.DisplayRole and not self.df.empty:

            if orientation == Qt.Orientation.Horizontal:
                return str(self.df.columns[section])

            if orientation == Qt.Orientation.Vertical:
                return str(self.df.index[section])

class QEditableTableModelDataframe(QAbstractTableModel):

    def __init__(self, 
            init_dataframe : pd.DataFrame,
            ):
        
        super().__init__()
        
        self.df = init_dataframe

        self.background_colors_df = pd.DataFrame().reindex_like(self.df)
        self.foreground_colors_df = pd.DataFrame().reindex_like(self.df)

    def set_background_colors(self, input_background_colors_df:pd.DataFrame):
        self.background_colors_df = input_background_colors_df

    def set_foreground_colors(self, input_foreground_colors_df:pd.DataFrame):
        self.foreground_colors_df = input_foreground_colors_df

    def get_dataframe(self):
        return self.df
    
    def data(self, index:QModelIndex, role:int):

        if index.isValid():

            value = self.df.iloc[index.row(), index.column()]
            column_name = self.df.columns[index.column()]

            if role == Qt.ItemDataRole.DisplayRole:

                if isinstance(value, int):
                    return str(value)
                
                if isinstance(value, float):
                    return str(value)

                if isinstance(value, str):

                    if value=='':
                        return value
                    else:
                        return '"%s"' % value
                
                return str(value)
            
            if role == Qt.ItemDataRole.BackgroundRole:
                background_color = self.background_colors_df.iloc[index.row(), index.column()]
                if background_color is not None:
                    return background_color
                else:
                    return QColor('white')

            if role == Qt.ItemDataRole.ForegroundRole:
                foreground_color = self.foreground_colors_df.iloc[index.row(), index.column()]
                if foreground_color is not None:
                    return foreground_color
                else:
                    return QColor('black')
            
        else:
            return False
                    
    def rowCount(self, index:QModelIndex):
        return self.df.shape[0]

    def columnCount(self, index:QModelIndex):
        return self.df.shape[1]

    def headerData(self, section:int, orientation:Qt.Orientation, role:int):
        if role == Qt.ItemDataRole.DisplayRole and not self.df.empty:
            if orientation == Qt.Orientation.Horizontal:
                return str(self.df.columns[section])

            if orientation == Qt.Orientation.Vertical:
                return str(self.df.index[section])
            
    def setData(self, index:QModelIndex, value, role:int):
        if index.isValid():
            if role == Qt.ItemDataRole.EditRole:
                self.df.iloc[index.row(), index.column()] = value
                self.dataChanged.emit(index, index, [Qt.ItemDataRole.UserRole, Qt.ItemDataRole.DisplayRole])
                self.background_colors_df = pd.DataFrame().reindex_like(self.df)
                self.foreground_colors_df = pd.DataFrame().reindex_like(self.df)
                return True
            else:
                return False
        else:
            return False

    def flags(self, index:QModelIndex):
        flags = super(self.__class__,self).flags(index)
        flags |= Qt.ItemFlag.ItemIsEditable
        flags |= Qt.ItemFlag.ItemIsSelectable
        flags |= Qt.ItemFlag.ItemIsEnabled
        flags |= Qt.ItemFlag.ItemIsDragEnabled
        flags |= Qt.ItemFlag.ItemIsDropEnabled
        return flags
