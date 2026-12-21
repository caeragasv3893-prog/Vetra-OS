"""One file transfer per process. Work in a Qt worker thread; all clipboard/dialog access stays in GUI."""
from PyQt6.QtCore import QObject, QThread, pyqtSignal, pyqtSlot
from PyQt6.QtWidgets import QApplication,QMessageBox
class Worker(QThread):
    def __init__(self,operation,parent):
        super().__init__(parent);self.operation=operation;self.result=[];self.message=""
    def run(self):
        try:self.result=self.operation()
        except Exception as exc:self.message=str(exc) or "Não foi possível concluir."
class Queue(QObject):
    def __init__(self,app):
        super().__init__(app);self.job=None;self.callback=None;self.quit_after=False
        app.lastWindowClosed.connect(self._last)
    def _last(self):
        if self.job:self.quit_after=True
    def start(self,operation,callback):
        if self.job:raise ValueError("Há uma operação em curso. Aguarda que termine.")
        app=QApplication.instance()
        self.previous=app.quitOnLastWindowClosed();app.setQuitOnLastWindowClosed(False)
        self.callback=callback;self.quit_after=False
        self.job=Worker(operation,self);self.job.finished.connect(self.finished);self.job.start()
    @pyqtSlot()
    def finished(self):
        app=QApplication.instance();job=self.job;self.job=None
        callback=self.callback;self.callback=None;app.setQuitOnLastWindowClosed(self.previous)
        try:
            if not self.quit_after:callback(job.result,job.message)
        except RuntimeError: # tab was closed while copying; data is safe and undo is global
            if job.message and not self.quit_after:QMessageBox.warning(None,"Ficheiros",job.message)
        finally:
            job.deleteLater()
            if self.quit_after and self.previous and not app.activeWindow():app.quit()
def queue():
    app=QApplication.instance()
    if not hasattr(app,"_vetra_file_queue"):app._vetra_file_queue=Queue(app)
    return app._vetra_file_queue
