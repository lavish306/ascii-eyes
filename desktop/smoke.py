"""Exercise native controls, actual rendering, cancellation and playback from source."""
from pathlib import Path
import tempfile
import time
import multiprocessing
import shutil
from unittest.mock import patch


def main():
    from PySide6.QtWidgets import QApplication,QFileDialog,QLabel
    from PySide6.QtMultimedia import QMediaPlayer,QAudioBufferOutput
    from PySide6.QtCore import QMimeData,QUrl,Qt,QPoint,QPointF
    from PySide6.QtGui import QDragEnterEvent,QDropEvent
    from PySide6.QtTest import QTest
    from desktop.window import Studio,ROOT,configure
    from desktop.pages import Illustration
    from desktop.content import website
    from desktop.worker import is_ruposh
    from backend.app.video import verify
    app=QApplication([])
    configure(app)
    temp=tempfile.TemporaryDirectory()
    home=Path(temp.name)
    master=ROOT/"backend/assets/audio/reference.m4a"
    audio=is_ruposh(master)
    default=home/"Ruposh.m4a"
    default.write_bytes(b"incorrect file")
    blank=Studio(home)
    assert blank.track is None
    blank.close()
    if audio:
        shutil.copyfile(master,default)
    w=Studio(home)
    if audio:
        assert w.track==default and "Ruposh" in w.track_name.text()
    monitor=QAudioBufferOutput(w)
    samples=[]
    monitor.audioBufferReceived.connect(lambda b:samples.append(b.byteCount()))
    w.player.setAudioBufferOutput(monitor)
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
        for width,height in [(1180,700),(800,480),(1440,850)]:
            w.resize(width,height)
            for i in (1,2,0):
                w.nav[i].click()
                QTest.qWait(80)
                assert w.pages.currentIndex()==i
                if i:
                    assert w.pages.currentWidget().horizontalScrollBar().maximum()==0
                else:
                    assert not w.panel.horizontalScrollBar().maximum()
                if i==1:
                    for n,(heading,caption) in enumerate(website(ROOT)["examples"]):
                        figure=w.guide.items[n]
                        img=figure.findChild(Illustration)
                        assert img.isVisible() and img.width()>200 and img.good==(n<2)
                        assert abs(img.height()-img.width()*1402/1122)<2
                        labels=[x.text() for x in figure.findChildren(QLabel)]
                        assert heading in labels and caption in labels
        print("Navigation, guide and layout passed",flush=True)
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(home/"replacement.wav"),"")):
            w.music.click()
        assert w.track.name=="replacement.wav"
        mime=QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(photo))])
        args=(Qt.DropAction.CopyAction,mime,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier)
        app.sendEvent(w,QDragEnterEvent(QPoint(10,10),*args))
        app.sendEvent(w,QDropEvent(QPointF(10,10),*args))
        assert w.source==photo and w.track.name=="replacement.wav"
        w.remove.click()
        assert not w.source and w.track.name=="replacement.wav"
        w.silence.click()
        assert not w.track
        if audio:
            w.restore.click()
            assert w.track==default
        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(photo),"")):
            w.open_button.click()
        assert w.source==photo
        w.mode.setCurrentIndex(1)
        w.font.setCurrentIndex(w.font.count()-2)
        w.columns.setValue(220)
        w.generate.click()
        wait(lambda:not w.process)
        assert w.result and w.result.is_file(),w.status.text()
        png=home/"copy.png"
        with patch.object(QFileDialog,"getSaveFileName",return_value=(str(png),"")):
            w.export.click()
            w.export.click()
        assert png.read_bytes()==w.result.read_bytes() and "already exists" in w.status.text()
        print("Still generated",flush=True)
        w.mode.setCurrentIndex(0)
        w.generate.click()
        wait(lambda:not w.process or w.progress.value()>5)
        assert w.process,w.status.text()
        folder=w.output.parent
        w.stop.click()
        assert not w.process
        wait(lambda:not folder.exists(),6)
        print("Cancelled during encoding",flush=True)
        w.generate.click()
        wait(lambda:not w.process)
        assert w.result,w.status.text()
        assert w.has_sound==audio
        wait(lambda:w.player.position()>500,30)
        w.play.click()
        assert w.player.playbackState()==QMediaPlayer.PlaybackState.PausedState
        w.play.click()
        wait(lambda:w.player.position()>1800,30)
        if audio:
            assert w.player.hasAudio() and sum(samples)>0
        w.seek.setSliderPosition(8500)
        wait(lambda:8200<w.player.position()<11000,5)
        w.replay.click()
        wait(lambda:w.player.position()<1500 and w.player.isPlaying(),5)
        w.nav[1].click()
        assert w.result.exists() and not w.player.isPlaying()
        w.nav[0].click()
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"local test.mp4"
            with patch.object(QFileDialog,"getSaveFileName",return_value=(str(out),"")):
                w.export.click()
            assert out.read_bytes()==w.result.read_bytes()
            w.mode.setCurrentIndex(1)
            w.close()
            verify(out,audio=audio,seconds=15)
            if audio:
                from scripts.check_continuity import check_audio
                check_audio(out)
            again=Studio(home)
            assert again.mode.currentIndex()==1 and again.columns.value()==220
            assert again.font.currentText()=="IBM Plex Mono Bold"
            again.close()
        assert photo.read_bytes()==before
        print("Video, pause, resume, export, decode and original preservation passed")
    finally:
        w.close()
        temp.cleanup()


if __name__=="__main__":
    multiprocessing.freeze_support()
    main()
