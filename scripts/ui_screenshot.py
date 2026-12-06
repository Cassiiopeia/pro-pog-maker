import sys, os
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from pro_pog_maker.ui.app import MainWindow
proj, out = sys.argv[1], sys.argv[2]
app = QApplication(sys.argv[:1])
w = MainWindow(proj)
w.show()
w.player.play() if False else None
w.tabs.setCurrentIndex(int(sys.argv[3]) if len(sys.argv) > 3 else 0)
def shot():
    w.grab().save(out)
    try:
        from PIL import ImageGrab
        g = w.geometry()
        ImageGrab.grab(bbox=(g.x(), g.y(), g.x()+g.width(), g.y()+g.height())).save(out.replace(".png", "_screen.png"))
    except Exception as e:
        print("screen grab failed", e)
    app.quit()
QTimer.singleShot(int(os.environ.get("WAIT_MS","4000")), shot)
app.exec()
