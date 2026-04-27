from __future__ import annotations

from batch.resources import ICONS_DIR

APP_ICON_PATH = ICONS_DIR / "reactsim.png"
SPLASH_ICON_PATH = APP_ICON_PATH
SPIN_UP_ICON_PATH = ICONS_DIR / "spin_up.svg"
SPIN_DOWN_ICON_PATH = ICONS_DIR / "spin_down.svg"

PRIMARY_COLOR = "#5170ff"
PRIMARY_SOFT = "#eef2ff"
PRIMARY_SOFT_HOVER = "#e4ebff"
PRIMARY_BORDER = "#cdd6ff"
PRIMARY_TEXT = "#2f4ddb"
FIELD_SELECTION = "#5f7cff"
TABLE_SELECTION = "#d9e4ff"
TABLE_SELECTION_TEXT = "#2641a3"

PLOT_COLORS = [
    PRIMARY_COLOR,
    "#d16a1e",
    "#3b8f5a",
    "#7b4ab2",
    "#495057",
]

APP_TITLE = "ReactSim Studio v1.0"

APP_STYLESHEET = """
QMainWindow, QWidget {
    background: #ffffff;
    color: #1f2933;
    font-family: "Segoe UI";
    font-size: 13px;
}

QFrame#topBar,
QFrame#sectionCard,
QFrame#plotCard,
QFrame#metricCard,
QFrame#creditsBar,
QFrame#splashCard {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
}

QLabel#appTitle {
    color: #0f172a;
    font-size: 24px;
    font-weight: 700;
}

QLabel#appSubtitle {
    color: #64748b;
    font-size: 12px;
}

QLabel#statusPill {
    color: __PRIMARY_TEXT__;
    background: __PRIMARY_SOFT__;
    border: 1px solid __PRIMARY_BORDER__;
    border-radius: 6px;
    padding: 6px 10px;
    font-weight: 600;
}

QLabel#alertBanner {
    color: #31518b;
    background: #f5f8ff;
    border: 1px solid #d8e3ff;
    border-radius: 6px;
    padding: 8px 10px;
    font-weight: 600;
}

QLabel#alertBanner[alertState="warning"] {
    color: #9a3412;
    background: #fff7ed;
    border: 1px solid #fed7aa;
}

QLabel#alertBanner[alertState="success"] {
    color: #166534;
    background: #f3fcf5;
    border: 1px solid #b7e3c4;
}

QLabel#sectionTitle {
    font-size: 16px;
    font-weight: 600;
    color: #102a43;
    background: transparent;
}

QLabel#sectionSubtitle,
QLabel#viewerHint {
    color: #64748b;
    font-size: 12px;
    background: transparent;
}

QLabel#creditsTag {
    color: __PRIMARY_TEXT__;
    font-size: 11px;
    font-weight: 700;
    background: __PRIMARY_SOFT__;
    border: 1px solid __PRIMARY_BORDER__;
    border-radius: 999px;
    padding: 4px 10px;
}

QLabel#creditsText {
    color: #66758a;
    font-size: 11px;
    background: transparent;
}

QWidget#splashWindow {
    background: transparent;
}

QFrame#splashCard {
    border-radius: 18px;
}

QLabel#splashTitle {
    color: #0f172a;
    font-size: 28px;
    font-weight: 700;
    background: transparent;
}

QLabel#splashSubtitle {
    color: #64748b;
    font-size: 13px;
    background: transparent;
}

QLabel#splashStatus {
    color: #5b6b7f;
    font-size: 12px;
    background: transparent;
}

QProgressBar#splashProgress {
    background: #f4f7fc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    min-height: 12px;
    max-height: 12px;
    text-align: center;
}

QProgressBar#splashProgress::chunk {
    background: __PRIMARY__;
    border-radius: 7px;
}

QLabel[fieldState="disabled"] {
    color: #9aa5b1;
}

QLabel[fieldState="invalid"] {
    color: #b42318;
}

QLabel#metricTitle {
    color: #64748b;
    font-size: 11px;
    font-weight: 600;
    background: transparent;
}

QLabel#metricTitle[fieldState="disabled"] {
    color: #9aa5b1;
}

QLabel#metricTitle[fieldState="invalid"] {
    color: #b42318;
}

QLabel#metricValue {
    color: #102a43;
    font-size: 24px;
    font-weight: 700;
    background: transparent;
}

QLabel#metricNote {
    color: #6b7280;
    font-size: 12px;
    background: transparent;
}

QPushButton {
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
    border: 1px solid #dbe4ee;
    background: #ffffff;
    color: #334155;
}

QPushButton:hover {
    background: __PRIMARY_SOFT__;
    border: 1px solid __PRIMARY_BORDER__;
}

QPushButton#primaryButton {
    background: __PRIMARY__;
    color: #ffffff;
    border: 1px solid __PRIMARY__;
}

QPushButton#primaryButton:hover {
    background: #415fe8;
    border: 1px solid #415fe8;
}

QPushButton#secondaryButton {
    background: #ffffff;
    color: __PRIMARY_TEXT__;
    border: 1px solid __PRIMARY_BORDER__;
}

QPushButton#secondaryButton:hover {
    background: __PRIMARY_SOFT__;
}

QLineEdit,
QComboBox,
QPlainTextEdit,
QTextEdit,
QSpinBox,
QTableWidget {
    background: #ffffff;
    border: 1px solid #dbe4ee;
    border-radius: 6px;
    selection-background-color: __FIELD_SELECTION__;
    selection-color: #ffffff;
}

QLineEdit,
QComboBox,
QSpinBox {
    padding: 5px 8px;
    min-height: 18px;
}

QLineEdit:focus,
QComboBox:focus,
QPlainTextEdit:focus,
QTextEdit:focus,
QSpinBox:focus,
QTableWidget:focus {
    border: 1px solid __PRIMARY_SOFT_HOVER__;
}

QTableWidget {
    selection-background-color: __TABLE_SELECTION__;
    selection-color: __TABLE_SELECTION_TEXT__;
}

QTableWidget:focus {
    border: 1px solid __PRIMARY_BORDER__;
}

QLineEdit[validationState="invalid"],
QComboBox[validationState="invalid"],
QPlainTextEdit[validationState="invalid"],
QTextEdit[validationState="invalid"],
QSpinBox[validationState="invalid"],
QTableWidget[validationState="invalid"] {
    border: 1px solid #d92d20;
    background: #fff5f5;
}

QPlainTextEdit,
QTextEdit {
    padding: 8px;
}

QLineEdit:disabled,
QComboBox:disabled,
QPlainTextEdit:disabled,
QTextEdit:disabled,
QSpinBox:disabled,
QTableWidget:disabled {
    background: #f6f8fb;
    color: #8a94a3;
    border: 1px solid #e2e8f0;
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}

QComboBox::down-arrow {
    image: url("__SPIN_DOWN_ICON__");
    width: 10px;
    height: 10px;
}

QSpinBox::up-button,
QSpinBox::down-button {
    width: 22px;
    background: #ffffff;
    border-left: 1px solid #dbe4ee;
}

QSpinBox::up-button:hover,
QSpinBox::down-button:hover {
    background: __PRIMARY_SOFT__;
}

QSpinBox::up-button:disabled,
QSpinBox::down-button:disabled {
    background: #f6f8fb;
}

QSpinBox::up-arrow {
    image: url("__SPIN_UP_ICON__");
    width: 10px;
    height: 10px;
}

QSpinBox::down-arrow {
    image: url("__SPIN_DOWN_ICON__");
    width: 10px;
    height: 10px;
}

QTabWidget::pane {
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    background: #ffffff;
    top: -1px;
}

QTabBar::tab {
    background: #ffffff;
    color: #64748b;
    border: 1px solid #e2e8f0;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 7px 14px;
    margin-right: 4px;
    min-width: 96px;
}

QTabBar::tab:selected {
    background: #ffffff;
    color: __PRIMARY_TEXT__;
    border-top: 2px solid __PRIMARY__;
}

QTabBar::tab:hover {
    background: __PRIMARY_SOFT__;
    color: __PRIMARY_TEXT__;
}

QHeaderView::section {
    background: #ffffff;
    color: #334155;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    padding: 8px;
    font-weight: 600;
}

QTableWidget {
    gridline-color: #edf2f7;
    alternate-background-color: #fafcff;
}

QTableWidget::item:selected,
QTableWidget::item:selected:active,
QTableWidget::item:selected:!active {
    background: __TABLE_SELECTION__;
    color: __TABLE_SELECTION_TEXT__;
}

QScrollArea {
    border: none;
}

QMenuBar,
QStatusBar,
QToolBar,
QMenu {
    background: #ffffff;
}

QMenuBar {
    border-bottom: 1px solid #e2e8f0;
}

QMenu {
    border: 1px solid #e2e8f0;
}

QMenu::item:selected {
    background: __PRIMARY_SOFT__;
    color: __PRIMARY_TEXT__;
}

QStatusBar {
    border-top: 1px solid #e2e8f0;
}

QToolTip {
    background: #ffffff;
    color: #334155;
    border: 1px solid __PRIMARY_BORDER__;
    padding: 6px 8px;
}

QTextEdit#consoleOutput {
    background: #fcfdff;
    color: #102a43;
    border: 1px solid #dbe4ee;
    font-family: "Consolas";
    font-size: 12px;
}

QTextEdit#consoleOutput[consoleState="success"] {
    background: #f3fcf5;
    color: #166534;
    border: 1px solid #b7e3c4;
}

QTextEdit#consoleOutput[consoleState="warning"] {
    background: #fff9e8;
    color: #8a5b00;
    border: 1px solid #f2d58a;
}

QTextEdit#consoleOutput[consoleState="error"] {
    background: #fff5f5;
    color: #b42318;
    border: 1px solid #f1b4ad;
}

QSplitter::handle {
    background: #ffffff;
    width: 3px;
}
"""

APP_STYLESHEET = (
    APP_STYLESHEET.replace("__PRIMARY__", PRIMARY_COLOR)
    .replace("__PRIMARY_SOFT__", PRIMARY_SOFT)
    .replace("__PRIMARY_SOFT_HOVER__", PRIMARY_SOFT_HOVER)
    .replace("__PRIMARY_BORDER__", PRIMARY_BORDER)
    .replace("__PRIMARY_TEXT__", PRIMARY_TEXT)
    .replace("__FIELD_SELECTION__", FIELD_SELECTION)
    .replace("__TABLE_SELECTION__", TABLE_SELECTION)
    .replace("__TABLE_SELECTION_TEXT__", TABLE_SELECTION_TEXT)
    .replace("__SPIN_UP_ICON__", SPIN_UP_ICON_PATH.as_posix())
    .replace("__SPIN_DOWN_ICON__", SPIN_DOWN_ICON_PATH.as_posix())
)
