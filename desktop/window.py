"""Native Qt Widgets studio. No web view, sockets or background service."""
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import tempfile

from PySide6.QtCore import Qt, QTimer, QUrl, QSize, QStandardPaths
from PySide6.QtGui import (QAction, QColor, QFont, QFontDatabase, QIcon, QImage,
                          QPainter, QPixmap)
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QMainWindow, QMessageBox, QProgressBar, QPushButton,
    QSlider, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from desktop import VERSION
from desktop.worker import export_file, render_job

ROOT=Path(__file__).resolve().parents[1]
RES=ROOT if getattr(sys,"frozen",False) else ROOT/"runtime/desktop-assets"
PUBLIC=ROOT/"frontend/public"
STYLE="""
QWidget {color:#211b19;background:#fcf7f0;font:14px 'Manrope'}
QLabel#brand {font:bold 19px 'Manrope';letter-spacing:3px}
QLabel#headline {font:42px 'Instrument Serif';color:#741421}
QLabel#hint {color:#655852;font-size:13px}
QLabel#status {color:#741421;font-weight:600}
QPushButton,QComboBox,QSpinBox {padding:9px;border:1px solid #baaaa0;border-radius:6px;background:#fffcf9}
QPushButton:hover {border-color:#741421;background:#f6e9e3}
QPushButton#primary {background:#741421;color:white;font-weight:700;padding:12px}
QPushButton#primary:hover {background:#922235}
QPushButton:disabled,QPushButton#primary:disabled {background:#eee6de;color:#867872;border-color:#ddd2cb}
QPushButton:focus,QComboBox:focus,QSpinBox:focus {border:2px solid #a64b54}
QProgressBar {background:#e3d6cc;border:0;border-radius:3px;max-height:6px}
QProgressBar::chunk {background:#741421;border-radius:3px}
QMenuBar::item:selected,QMenu::item:selected {background:#741421;color:white}
QSlider::groove:horizontal {background:#d9cfc6;height:4px}
QSlider::handle:horizontal {background:#741421;width:14px;margin:-5px 0;border-radius:7px}
"""


def artwork():
    rows=json.loads((ROOT/"frontend/app/portrait.json").read_text())["wide"]
    pix=QPixmap(1344,1026)
    pix.fill(QColor("#fcf7f0"))
    painter=QPainter(pix)
    for ink,char in enumerate(" .:,-~+ixou%&#@#"):
        if ink==0:
            continue
        painter.setPen(QColor("#191817" if ink>12 else "#741421"))
        painter.setOpacity(min(1,.22+ink*.073))
        font=QFont("IBM Plex Mono")
        font.setPixelSize(19)
        font.setBold(True)
        painter.setFont(font)
        for j,row in enumerate(rows):
            for i,code in enumerate(row):
                if int(code,16)==ink:
                    painter.drawText(i*12,j*18+15,char)
    painter.end()
    return pix


class Picture(QWidget):
    def __init__(self):
        super().__init__()
        self.image=artwork()
        self.setMinimumSize(260,180)
        self.setAccessibleName("Portrait preview")

    def paintEvent(self,event):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect=self.rect()
        rect.setSize(self.image.size().scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio))
        rect.moveCenter(self.rect().center())
        painter.drawPixmap(rect,self.image)
        painter.end()


def button(title,action):
    b=QPushButton(title)
    b.clicked.connect(action)
    return b


def text(value,style="hint"):
    label=QLabel(value)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setObjectName(style)
    return label


class Studio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ASCII EYES")
        self.setWindowIcon(QIcon(str(PUBLIC/"favicon.ico")))
        self.setAcceptDrops(True)
        self.resize(1080,680)
        self.source=self.track=self.result=self.workspace=self.process=None
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.observe)
        self.player=QMediaPlayer(self)
        self.audio=QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.errorOccurred.connect(self.playback_error)
        self.player.playbackStateChanged.connect(self.playback_state)
        self.file_menu=self.menuBar().addMenu("&File")
        for caption,keys,action in [
            ("Open photograph…","Ctrl+O",self.choose),
            ("Moving portrait","Ctrl+1",lambda:self.change_format(0)),
            ("Still image","Ctrl+2",lambda:self.change_format(1)),
            ("Create","Ctrl+Return",self.start),
            ("Save as…","Ctrl+S",self.save),("Cancel render","Esc",self.cancel),
            ("Exit","Alt+F4",self.close)]:
            item=QAction(caption,self)
            item.setShortcut(keys)
            item.triggered.connect(action)
            self.file_menu.addAction(item)
        self.menuBar().addAction("About",self.about)
        root=QWidget()
        self.setCentralWidget(root)
        layout=QVBoxLayout(root)
        layout.setContentsMargins(32,18,32,24)
        top=QHBoxLayout()
        mark=QLabel()
        mark.setPixmap(QIcon(str(PUBLIC/"favicon.ico")).pixmap(QSize(46,46)))
        top.addWidget(mark)
        top.addWidget(text("ASCII EYES","brand"))
        top.addStretch()
        local=text("Local processing   /   "+VERSION)
        local.setWordWrap(False)
        top.addWidget(local)
        layout.addLayout(top)
        rule=QWidget()
        rule.setFixedHeight(1)
        rule.setStyleSheet("background:#d9cfc6")
        layout.addWidget(rule)
        body=QHBoxLayout()
        layout.addLayout(body,1)
        self.controls=QWidget()
        self.controls.setFixedWidth(302)
        options=QVBoxLayout(self.controls)
        options.setContentsMargins(0,10,10,10)
        options.setSpacing(12)
        options.addStretch()
        options.addWidget(text("A photograph,\nseen differently.","headline"))
        options.addWidget(text("Choose a portrait or drop a photo here. Keep both eyes sharp and visible."))
        self.open_button=button("Choose photograph…",self.choose)
        options.addWidget(self.open_button)
        self.form=QWidget()
        fields=QFormLayout(self.form)
        fields.setContentsMargins(0,0,0,0)
        self.mode=QComboBox()
        self.mode.addItems(["Moving portrait · MP4","Still image · PNG"])
        fields.addRow("&Format",self.mode)
        self.font=QComboBox()
        if (Path(os.environ["SystemRoot"])/"Fonts/consolab.ttf").exists():
            self.font.addItem("Consolas Bold","consolab.ttf")
        self.font.addItem("IBM Plex Mono Bold",str(RES/"fonts/IBMPlexMono-Bold.ttf"))
        self.font.addItem("Browse for a font…",None)
        self.font.activated.connect(self.pick_font)
        fields.addRow("&Typeface",self.font)
        self.columns=QSpinBox()
        self.columns.setRange(120,320)
        self.columns.setValue(288)
        fields.addRow("&Columns",self.columns)
        self.music=button("Add soundtrack…",self.choose_music)
        fields.addRow(self.music)
        self.spec=text("")
        fields.addRow(self.spec)
        self.mode.currentIndexChanged.connect(self.update_mode)
        options.addWidget(self.form)
        self.generate=button("Create video",self.start)
        self.generate.setObjectName("primary")
        self.generate.setEnabled(False)
        options.addWidget(self.generate)
        self.update_mode()
        self.export=button("Save as…",self.save)
        self.export.setEnabled(False)
        options.addWidget(self.export)
        options.addStretch()
        body.addWidget(self.controls)
        preview=QVBoxLayout()
        body.addLayout(preview,1)
        self.stack=QStackedWidget()
        self.picture=Picture()
        self.screen=QVideoWidget()
        self.stack.addWidget(self.picture)
        self.stack.addWidget(self.screen)
        self.player.setVideoOutput(self.screen)
        preview.addWidget(self.stack,1)
        self.playbar=QWidget()
        bar=QHBoxLayout(self.playbar)
        self.play=button("Play",self.toggle)
        bar.addWidget(self.play)
        self.seek=QSlider(Qt.Orientation.Horizontal)
        self.seek.setAccessibleName("Playback position")
        self.seek.setRange(0,15000)
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.seek.sliderReleased.connect(lambda:self.player.setPosition(self.seek.value()))
        self.player.positionChanged.connect(self.position)
        bar.addWidget(self.seek)
        self.time=text("0:00 / 0:15")
        bar.addWidget(self.time)
        preview.addWidget(self.playbar)
        self.playbar.hide()
        self.progress=QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("Rendered frames")
        self.progress.hide()
        layout.addWidget(self.progress)
        bottom=QHBoxLayout()
        self.status=text("JPG, PNG or WebP   ·   Up to 20 MiB and 16 megapixels","status")
        bottom.addWidget(self.status,1)
        self.stop=button("Cancel",self.cancel)
        self.stop.hide()
        bottom.addWidget(self.stop)
        layout.addLayout(bottom)

    def about(self):
        QMessageBox.about(self,"About ASCII EYES",f"ASCII EYES {VERSION}\n© 2026 Lavish Sharma\n\n"
            "Your photos stay on this computer. Save results before opening another photograph or closing the app.\n\n"
            "Built with Python, PySide6, MediaPipe, OpenCV, Pillow and FFmpeg. "
            "See the licenses directory in the installation folder for notices.")

    def change_format(self,index):
        if not self.process:
            self.mode.setCurrentIndex(index)

    def update_mode(self):
        video=self.mode.currentIndex()==0
        for field in (self.font,self.columns):
            self.form.layout().setRowVisible(field,not video)
        self.music.setVisible(video)
        self.generate.setText("Create video" if video else "Create image")
        self.spec.setText("1920 × 1080   ·   15 seconds   ·   30 fps\n"+
            ("Audio: "+self.track.name if self.track else "Silent unless you add a track.") if video
            else "1920 × 1080   ·   120–320 columns")

    def choose_music(self):
        if self.track:
            self.track=None
        else:
            name,_=QFileDialog.getOpenFileName(self,"Choose audio you may use (15 seconds or longer)","","Audio (*.mp3 *.wav *.flac *.m4a)")
            if name:
                self.track=Path(name)
        self.music.setText("Remove soundtrack" if self.track else "Add soundtrack…")
        self.update_mode()

    def pick_font(self,index):
        if self.font.itemData(index) is None:
            name,_=QFileDialog.getOpenFileName(self,"Choose a monospaced font","","Fonts (*.ttf *.otf)")
            if name:
                self.font.insertItem(index,Path(name).stem,name)
            self.font.setCurrentIndex(index if name else 0)

    def choose(self):
        if self.process:
            return
        name,_=QFileDialog.getOpenFileName(self,"Choose photograph","","Photos (*.jpg *.jpeg *.png *.webp)")
        if name:
            self.select(Path(name))

    def dragEnterEvent(self,event):
        urls=event.mimeData().urls()
        if not self.process and len(urls)==1 and urls[0].isLocalFile():
            event.acceptProposedAction()

    def dropEvent(self,event):
        if not self.process:
            self.select(Path(event.mimeData().urls()[0].toLocalFile()))
            event.acceptProposedAction()

    def select(self,path):
        from backend.app.ingest import load, Problem
        try:
            rgb=load(path).rgb.copy()
            h,w=rgb.shape[:2]
            image=QImage(rgb.data,w,h,w*3,QImage.Format.Format_RGB888)
            pix=QPixmap.fromImage(image.scaled(1600,1200,Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation))
        except (Problem,OSError) as exc:
            self.status.setText(str(exc) if isinstance(exc,Problem) else "Couldn’t open this file.")
            return
        self.clear_result()
        self.source=path
        self.picture.image=pix
        self.picture.update()
        self.generate.setEnabled(True)
        self.open_button.setText("Replace photograph…")
        self.status.setText(f"{path.name}   ·   {w} × {h}")

    def clear_result(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.playbar.hide()
        self.stack.setCurrentWidget(self.picture)
        self.export.setEnabled(False)
        self.result=None
        if self.workspace:
            self.workspace.cleanup()
            self.workspace=None

    def start(self):
        if not self.source or self.process:
            return
        self.clear_result()
        self.video=self.mode.currentIndex()==0
        try:
            self.workspace=tempfile.TemporaryDirectory(prefix="ascii-eyes-",ignore_cleanup_errors=True)
            folder=Path(self.workspace.name)
            self.output=folder/("portrait.mp4" if self.video else "portrait.png")
            self.reader,writer=mp.Pipe(duplex=False)
            self.process=mp.Process(target=render_job,args=(writer,folder,self.source,self.video,
                self.font.currentData(),self.columns.value(),self.track),daemon=True)
            self.process.start()
            writer.close()
        except (OSError,RuntimeError):
            self.process=None
            self.clear_result()
            self.status.setText("Couldn’t start the renderer. Check temporary storage.")
            return
        self.completed=False
        self.controls.setEnabled(False)
        self.stop.show()
        self.progress.setRange(0,0)
        self.progress.show()
        self.status.setText("Preparing the renderer…")
        self.timer.start(90)

    def observe(self):
        stages={"checking":"Checking photograph","sound":"Preparing soundtrack","detecting":"Finding both eyes",
                "composing":"Composing the portrait","animating":"Preparing character shapes","verifying":"Checking the finished video"}
        done=not self.process.is_alive()
        try:
            while self.reader.poll():
                stage,n=self.reader.recv()
                if stage=="ready":
                    self.completed=True
                elif stage=="error":
                    self.status.setText(n)
                elif stage=="rendering":
                    self.progress.setRange(0,451)
                    self.progress.setValue(n)
                    self.status.setText(f"Rendering video   ·   {n} / 450 frames")
                else:
                    self.progress.setRange(0,0)
                    self.status.setText(stages.get(stage,"Working")+"…")
        except (EOFError,BrokenPipeError):
            # Windows PeekNamedPipe can report ERROR_BROKEN_PIPE after the
            # final message and before the process exit becomes observable.
            pass
        if done:
            self.finish()

    def finish(self,cancelled=False):
        self.timer.stop()
        self.process.join()
        failed=self.process.exitcode!=0
        self.process.close()
        self.process=None
        self.reader.close()
        self.stop.hide()
        self.progress.hide()
        self.controls.setEnabled(True)
        if cancelled or failed or not self.completed or not self.output.is_file():
            self.clear_result()
            if cancelled:
                self.status.setText("Cancelled. Your original photograph is unchanged.")
            elif failed:
                self.status.setText("The renderer stopped unexpectedly. Check free memory and try again.")
            return
        self.result=self.output
        self.export.setEnabled(True)
        self.status.setText("Ready. Save a copy to keep it before creating another portrait.")
        if self.video:
            self.stack.setCurrentWidget(self.screen)
            self.playbar.show()
            self.player.setSource(QUrl.fromLocalFile(str(self.result)))
            self.player.play()
        else:
            self.picture.image=QPixmap(str(self.result))
            self.picture.update()

    def cancel(self):
        if self.process:
            self.process.kill()
            self.finish(True)

    def position(self,ms):
        if not self.seek.isSliderDown():
            self.seek.setValue(ms)
        self.time.setText(f"0:{ms//1000:02} / 0:15")

    def playback_state(self,state):
        self.play.setText("Pause" if state==QMediaPlayer.PlaybackState.PlayingState else "Play")

    def playback_error(self,*_):
        if self.result:
            self.status.setText("Preview unavailable. You can still save the verified MP4.")

    def toggle(self):
        if self.player.isPlaying():
            self.player.pause()
        else:
            if self.player.position()>=14990:
                self.player.setPosition(0)
            self.player.play()

    def save(self):
        if not self.result or self.process:
            return
        ext=self.result.suffix
        base=QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        name,_=QFileDialog.getSaveFileName(self,"Save a new copy",str(Path(base)/("ASCII EYES"+ext)),
            f"{ext[1:].upper()} (*{ext})",options=QFileDialog.Option.DontConfirmOverwrite)
        if not name:
            return
        try:
            export_file(self.result,Path(name))
            self.status.setText("Saved   ·   "+name)
        except FileExistsError:
            self.status.setText("That file already exists. Choose a new name.")
        except (ValueError,OSError):
            self.status.setText("Couldn’t save. Check the file extension, free space and folder permissions.")

    def closeEvent(self,event):
        self.cancel()
        self.clear_result()
        event.accept()


def main():
    app=QApplication(sys.argv)
    app.setApplicationName("ASCII EYES")
    app.setApplicationVersion(VERSION)
    for path in (RES/"fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(path))
    app.setStyleSheet(STYLE)
    window=Studio()
    window.show()
    sys.exit(app.exec())
