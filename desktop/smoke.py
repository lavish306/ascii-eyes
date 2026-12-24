"""Exercise native controls, actual rendering, cancellation and playback from source."""
from pathlib import Path
import tempfile
import time
import multiprocessing
from unittest.mock import patch


def main():
    from PySide6.QtWidgets import QApplication,QFileDialog
    from PySide6.QtMultimedia import QMediaPlayer
    from desktop.window import Studio,ROOT
    from backend.app.video import verify
    app=QApplication([])
    w=Studio()
    w.show()

    def wait(condition,seconds=600):
        end=time.monotonic()+seconds
        while not condition():
            app.processEvents()
            if time.monotonic()>end:
                raise TimeoutError(w.status.text())
            time.sleep(.03)

    photo=ROOT/"frontend/public/guide-0.jpg"
    before=photo.read_bytes()
    try:
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(photo),"")):
            w.open_button.click()
        assert w.source==photo
        w.mode.setCurrentIndex(1)
        w.font.setCurrentIndex(w.font.count()-2)
        w.columns.setValue(220)
        w.generate.click()
        wait(lambda:not w.process)
        assert w.result and w.result.is_file(),w.status.text()
        print("Still generated",flush=True)
        w.mode.setCurrentIndex(0)
        w.generate.click()
        wait(lambda:not w.process or w.progress.value()>5)
        assert w.process,w.status.text()
        folder=w.output.parent
        w.stop.click()
        assert not w.process and not folder.exists()
        print("Cancelled during encoding",flush=True)
        w.generate.click()
        wait(lambda:not w.process)
        assert w.result,w.status.text()
        wait(lambda:w.player.position()>500,30)
        w.play.click()
        assert w.player.playbackState()==QMediaPlayer.PlaybackState.PausedState
        w.play.click()
        wait(lambda:w.player.position()>1800,30)
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"local test.mp4"
            with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"")):
                w.export.click()
            assert out.read_bytes()==w.result.read_bytes()
            w.close()
            verify(out,audio=False,seconds=15)
        assert photo.read_bytes()==before
        print("Video, pause, resume, export, decode and original preservation passed")
    finally:
        w.close()


if __name__=="__main__":
    multiprocessing.freeze_support()
    main()
