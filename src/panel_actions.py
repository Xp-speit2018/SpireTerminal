from textual.widgets import Button

class PanelAction(Button):
    DEFAULT_CSS = '''
    PanelAction {
        height: 1; width: auto; min-width: 10; margin-left: 1;
        border: none !important; background: #273240; color: #c4d2df;
    }
    PanelAction.primary {background:#21473d;color:#a2efd0}
    PanelAction:hover, PanelAction:focus {background:#435870;color:#ffffff;text-style:bold}
    '''
