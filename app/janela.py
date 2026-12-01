"""Janela independente: fechar a UI nunca encerra o servidor."""
import logging
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:8765'


class DesktopAPI:
    def __init__(self, caminho_icone):
        self._window=None
        self._caminho_icone=caminho_icone
        self._tray=None
        self._timer=None

    def notificar(self,titulo,texto):
        """Notificação nativa na thread WinForms, inclusive com janela minimizada."""
        from System import Action
        from System.Drawing import Icon
        from System.Windows.Forms import NotifyIcon, Timer, ToolTipIcon
        def mostrar():
            if self._tray is None:
                self._tray=NotifyIcon()
                self._tray.Icon=Icon(str(self._caminho_icone))
                self._tray.Text='4Gamers Project Manager'
                self._timer=Timer()
                self._timer.Interval=8000
                def ocultar(sender,args):
                    self._tray.Visible=False
                    self._timer.Stop()
                self._timer.Tick+=ocultar
            self._timer.Stop()
            self._tray.Visible=True
            self._tray.ShowBalloonTip(6000,str(titulo)[:63],str(texto)[:240],ToolTipIcon.Info)
            self._timer.Start()
        self._window.native.Invoke(Action(mostrar))
        return True


def icone(data: Path) -> Path:
    from PIL import Image
    data.mkdir(parents=True, exist_ok=True)
    destino = data / 'logo.ico'
    with Image.open(ROOT / 'assets/logo-4gamers.png') as img:
        img.save(destino, format='ICO', sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    return destino


def abrir_reserva():
    for base in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA'):
        path = Path(os.environ.get(base, '')) / 'Microsoft/Edge/Application/msedge.exe'
        if path.is_file():
            subprocess.Popen([str(path), '--app=' + URL, '--window-size=1440,960'])
            return
    raise RuntimeError('Instale o WebView2 Runtime ou o Microsoft Edge para abrir a janela.')


def main():
    # Identidade própria evita que o Explorer agrupe a janela como pythonw.exe.
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('4Gamers.ProjectManager')
    import webview
    from webview.platforms.winforms import _is_chromium
    data = Path(os.environ['LOCALAPPDATA']) / '4GamersPM'
    data.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=data / 'janela.log', level=logging.INFO)
    if not _is_chromium():
        logging.warning('WebView2 indisponível. Usando Edge como reserva.')
        abrir_reserva()
        return
    webview.settings['ALLOW_DOWNLOADS'] = True
    api=DesktopAPI(icone(data))
    api._window=webview.create_window('4Gamers Project Manager', URL, width=1440, height=960, js_api=api,
                          min_size=(960, 640), background_color='#0b0e17')
    webview.start(gui='edgechromium', debug=False, icon=str(icone(data)),
                  private_mode=False, storage_path=str(data / 'webview'))


if __name__ == '__main__':
    main()
