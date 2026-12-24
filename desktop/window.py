"""Native Qt Widgets studio. No web view, sockets or background service."""
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import tempfile
import threading
import time

from PySide6.QtCore import Qt, QTimer, QUrl, QSize, QStandardPaths,QSettings
from PySide6.QtGui import (QAction, QColor, QFont, QFontDatabase, QIcon, QImage,
                          QPainter, QPixmap,QPen)
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QMainWindow, QProgressBar, QPushButton,
    QSlider, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from desktop import VERSION
from desktop.worker import export_file, render_job, is_ruposh
from desktop.pages import Reading, scroll, title
from desktop.content import website

ROOT=Path(__file__).resolve().parents[1]
RES=ROOT if getattr(sys,"frozen",False) else ROOT/"runtime/desktop-assets"
PUBLIC=ROOT/"frontend/public"


def dispose(workspace):
    """Windows can retain encoder handles briefly after the job exits."""
    def retry():
        for delay in (.08,.2,.5,1,2):
            time.sleep(delay)
            workspace.cleanup()
            if not Path(workspace.name).exists():
                return
    workspace.cleanup()
    if Path(workspace.name).exists():
        threading.Thread(target=retry,name="Finish portrait cleanup",daemon=False).start()

STYLE="""
QWidget {color:#191817;background:#fcf7f0;font:14px 'Manrope'}
QLabel#brand {font:bold 19px 'Manrope';letter-spacing:3px}
QLabel#headline {font:54px 'Instrument Serif'}
QLabel#section {font:32px 'Instrument Serif';padding-top:12px}
QLabel#lead {font:17px 'Manrope';padding-bottom:8px}
QLabel#kicker {font:bold 11px 'Manrope';color:#605852;letter-spacing:1px}
QLabel#caption {font:bold 16px 'Manrope';color:#741421}
QLabel#hint {color:#655852;font-size:13px}
QLabel#status {color:#741421;font-weight:600}
QPushButton {border:0;color:#741421;font-weight:700;padding:7px 8px}
QPushButton:hover {color:#a64b54;text-decoration:underline}
QPushButton#nav {padding:12px 6px 10px;color:#191817;border-bottom:2px solid transparent}
QPushButton#nav:checked {border-bottom-color:#741421;color:#741421}
QPushButton#pick {font:bold 16px 'Manrope';border:2px dashed #c9b8af;border-radius:16px;padding:12px}
QPushButton#pick[empty="true"] {padding-top:52px;padding-bottom:34px}
QPushButton#pick:hover,QPushButton#pick[drag="true"] {background:#f4e7e1;border-color:#741421;text-decoration:none}
QComboBox,QSpinBox {padding:6px 3px;border:0;border-bottom:1px solid #d9cfc6;font-weight:600}
QComboBox::drop-down {border:0;width:22px}
QComboBox QAbstractItemView {selection-background-color:#741421;selection-color:white}
QPushButton#primary {background:#741421;color:white;font-weight:700;padding:10px 20px;border-radius:20px;min-height:21px}
QPushButton#primary:hover {background:#922235}
QPushButton:disabled {color:#756963}
QPushButton#primary:disabled {background:#eee6de;color:#756963}
QPushButton:focus,QComboBox:focus,QSpinBox:focus {border-bottom:2px solid #a64b54}
QScrollBar:vertical {width:9px;background:#fcf7f0}
QScrollBar::handle:vertical {background:#c9b8af;border-radius:4px;min-height:30px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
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
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(action)
    return b


class PhotoPicker(QPushButton):
    def __init__(self,choose):
        super().__init__()
        self.setObjectName("pick")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Choose photograph (Ctrl+O)")
        self.clicked.connect(choose)
        self.empty(True)

    def empty(self,value):
        self.setProperty("empty",value)
        self.setText("Choose a photograph" if value else "Replace photograph…")
        self.style().polish(self)
        self.updateGeometry()

    def paintEvent(self,event):
        super().paintEvent(event)
        if not self.property("empty"):
            return
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.width()//2,28)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f1ddd7"))
        p.drawRoundedRect(-17,-17,34,34,9,9)
        p.setPen(QPen(QColor("#741421"),2,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        for line in [(0,3,0,-8),(-5,-3,0,-8),(5,-3,0,-8),(-8,4,-8,8),(-8,8,8,8),(8,8,8,4)]:
            p.drawLine(*line)
        p.resetTransform()
        p.setFont(QFont("Manrope",10))
        p.setPen(QColor("#605852"))
        p.drawText(0,self.height()-33,self.width(),22,Qt.AlignmentFlag.AlignCenter,"or drag and drop here")
        p.end()


class Selector(QComboBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.width()-13,self.height()//2)
        p.setPen(QPen(QColor("#741421"),2,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        p.drawLine(-4,-2,0,2)
        p.drawLine(0,2,4,-2)
        p.end()


def text(value,style="hint"):
    label=QLabel(value)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setObjectName(style)
    return label


class Studio(QMainWindow):
    def __init__(self,data_dir=None):
        super().__init__()
        self.setWindowTitle("ASCII EYES")
        self.setWindowIcon(QIcon(str(PUBLIC/"favicon.ico")))
        self.setAcceptDrops(True)
        self.resize(1180,760)
        self.source=self.track=self.result=self.workspace=self.process=None
        home=data_dir or Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
        self.settings=QSettings(str(home/"studio.ini"),QSettings.Format.IniFormat)
        candidate=home/"Ruposh.m4a"
        self.default_track=candidate if is_ruposh(candidate) else None
        self.track=self.default_track
        self.has_sound=False
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.observe)
        self.player=QMediaPlayer(self)
        self.audio=QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.player.errorOccurred.connect(self.playback_error)
        self.player.playbackStateChanged.connect(self.playback_state)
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
            self.addAction(item)
        root=QWidget()
        self.setCentralWidget(root)
        layout=QVBoxLayout(root)
        layout.setContentsMargins(28,10,28,14)
        top=QHBoxLayout()
        mark=QLabel()
        mark.setPixmap(QPixmap(str(PUBLIC/"mark.webp")).scaledToWidth(52,Qt.TransformationMode.SmoothTransformation))
        top.addWidget(mark)
        brand=text("ASCII EYES","brand")
        brand.setWordWrap(False)
        top.addWidget(brand)
        self.motto=text("    │    A DIFFERENT WAY TO SEE.","kicker")
        self.motto.setWordWrap(False)
        top.addWidget(self.motto)
        top.addStretch()
        self.nav=[]
        for index,name in enumerate(("Studio","Photo Guide","About")):
            tab=button(name,lambda checked=False,i=index:self.navigate(i))
            tab.setObjectName("nav")
            tab.setCheckable(True)
            self.nav.append(tab)
            top.addWidget(tab)
        layout.addLayout(top)
        rule=QWidget()
        rule.setFixedHeight(1)
        rule.setStyleSheet("background:#d9cfc6")
        layout.addWidget(rule)
        self.pages=QStackedWidget()
        layout.addWidget(self.pages,1)
        studio=QWidget()
        self.pages.addWidget(studio)
        copy=json.loads((ROOT/"website.json").read_text(encoding="utf8")) if getattr(sys,"frozen",False) else website(ROOT)
        self.guide=Reading(PUBLIC,copy,lambda:self.navigate(0),True)
        self.about_page=Reading(PUBLIC,copy,lambda:self.navigate(0),False)
        for page in (self.guide,self.about_page):
            self.pages.addWidget(scroll(page))
        body=QHBoxLayout(studio)
        body.setContentsMargins(0,0,0,0)
        body.setSpacing(20)
        self.controls=QWidget()
        self.panel=scroll(self.controls)
        options=QVBoxLayout(self.controls)
        options.setContentsMargins(0,10,10,10)
        options.setSpacing(10)
        options.addStretch()
        self.heading=title("A photograph,<br/>","seen differently.")
        options.addWidget(self.heading)
        self.lead=text("Turn a portrait into a moving canvas of characters.","lead")
        options.addWidget(self.lead)
        self.open_button=PhotoPicker(self.choose)
        options.addWidget(self.open_button)
        self.remove=button("Remove photograph",self.remove_photo)
        self.remove.hide()
        options.addWidget(self.remove)
        self.form=QWidget()
        fields=QFormLayout(self.form)
        fields.setContentsMargins(0,0,0,0)
        self.mode=Selector()
        self.mode.addItems(["Moving portrait · MP4","Still image · PNG"])
        fields.addRow("&Format",self.mode)
        self.font=Selector()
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
        self.sound_controls=QWidget()
        sound=QVBoxLayout(self.sound_controls)
        sound.setContentsMargins(0,6,0,0)
        sound.setSpacing(1)
        self.track_name=text("","caption")
        sound.addWidget(self.track_name)
        actions=QHBoxLayout()
        actions.setSpacing(0)
        self.music=button("Add soundtrack…",self.choose_music)
        self.silence=button("Remove",lambda:self.set_track(None))
        self.restore=button("Use Ruposh",lambda:self.set_track(self.default_track))
        for b in (self.music,self.silence,self.restore):
            actions.addWidget(b)
        actions.addStretch()
        sound.addLayout(actions)
        fields.addRow(self.sound_controls)
        self.spec=text("")
        fields.addRow(self.spec)
        self.mode.setCurrentIndex(int(self.settings.value("format")=="png"))
        self.columns.setValue(self.settings.value("columns",288,type=int))
        self.font.setCurrentIndex(max(0,self.font.findText(self.settings.value("typeface",""))))
        self.mode.currentIndexChanged.connect(self.update_mode)
        options.addWidget(self.form)
        self.generate=button("Create video",self.start)
        self.generate.setObjectName("primary")
        self.generate.hide()
        options.addWidget(self.generate)
        self.update_mode()
        self.export=button("Save as…",self.save)
        self.export.setObjectName("primary")
        self.export.hide()
        options.addWidget(self.export)
        options.addStretch()
        body.addWidget(self.panel)
        preview=QVBoxLayout()
        body.addLayout(preview,1)
        self.stack=QStackedWidget()
        self.picture=Picture()
        self.original=self.demo=self.picture.image
        self.screen=QVideoWidget()
        self.screen.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self.stack.addWidget(self.picture)
        self.stack.addWidget(self.screen)
        self.player.setVideoOutput(self.screen)
        preview.addWidget(self.stack,1)
        self.playbar=QWidget()
        bar=QHBoxLayout(self.playbar)
        self.play=button("Play",self.toggle)
        bar.addWidget(self.play)
        self.replay=button("Replay",self.restart_video)
        bar.addWidget(self.replay)
        self.seek=QSlider(Qt.Orientation.Horizontal)
        self.seek.setAccessibleName("Playback position")
        self.seek.setRange(0,15000)
        self.seek.actionTriggered.connect(lambda _:self.player.setPosition(self.seek.sliderPosition()))
        self.seek.sliderReleased.connect(lambda:self.player.setPosition(self.seek.sliderPosition()))
        self.player.positionChanged.connect(self.position)
        bar.addWidget(self.seek)
        self.time=text("0:00 / 0:15")
        self.time.setWordWrap(False)
        bar.addWidget(self.time)
        self.audio_label=text("")
        self.audio_label.setWordWrap(False)
        bar.addWidget(self.audio_label)
        preview.addWidget(self.playbar)
        self.playbar.hide()
        self.progress=QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("Rendered frames")
        self.progress.hide()
        layout.addWidget(self.progress)
        line=QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet("background:#d9cfc6")
        layout.addWidget(line)
        bottom=QHBoxLayout()
        self.status=text("JPG, PNG or WebP   ·   Up to 20 MiB and 16 megapixels","status")
        bottom.addWidget(self.status,1)
        self.privacy=text("Private processing   ·   No account required")
        self.privacy.setWordWrap(False)
        bottom.addWidget(self.privacy)
        self.stop=button("Cancel",self.cancel)
        self.stop.hide()
        bottom.addWidget(self.stop)
        layout.addLayout(bottom)
        self.navigate(0)

    def navigate(self,index):
        if index and self.player.isPlaying():
            self.player.pause()
        self.pages.setCurrentIndex(index)
        self.status.setVisible(index==0 or bool(self.process))
        for i,tab in enumerate(self.nav):
            tab.setChecked(i==index)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if not hasattr(self,"panel"):
            return
        w=event.size().width()
        self.motto.setVisible(w>900)
        self.privacy.setVisible(w>880)
        panel=max(282,min(460,int(w*.36)))
        self.panel.setFixedWidth(panel)
        self.heading.setStyleSheet(f"font-size:{int(panel*.144)}px")
        self.heading.setVisible(not self.source or self.height()>=600)
        self.audio_label.setVisible(w>=870)
        self.playbar.layout().setContentsMargins(0,0,0,0)

    def remove_photo(self):
        self.clear_result()
        self.source=None
        self.original=self.picture.image=self.demo
        self.picture.update()
        self.remove.hide()
        self.generate.hide()
        self.lead.show()
        self.heading.show()
        self.open_button.empty(True)
        self.status.setText("JPG, PNG or WebP   ·   Up to 20 MiB and 16 megapixels")

    def change_format(self,index):
        if not self.process:
            self.navigate(0)
            self.mode.setCurrentIndex(index)

    def update_mode(self):
        video=self.mode.currentIndex()==0
        for field in (self.font,self.columns):
            self.form.layout().setRowVisible(field,not video)
        self.form.layout().setRowVisible(self.sound_controls,video)
        default=self.track and self.track==self.default_track
        name=self.track_name.fontMetrics().elidedText(self.track.name,Qt.TextElideMode.ElideMiddle,198) if self.track else ""
        self.track_name.setText("Ruposh · Wajhi Farooki" if default else
            ("File: "+name if self.track else "Silent video"))
        self.track_name.setToolTip(self.track.name if self.track else "No soundtrack selected")
        self.music.setText("Replace" if self.track else "Add soundtrack…")
        self.silence.setVisible(bool(self.track))
        self.restore.setVisible(bool(self.default_track and not default))
        self.generate.setText("Create video" if video else "Create image")
        self.spec.setText("1920 × 1080   ·   15 seconds   ·   30 fps" if video
            else "1920 × 1080   ·   120–320 columns")

    def choose_music(self):
        name,_=QFileDialog.getOpenFileName(self,"Choose audio you may use (15 seconds or longer)","","Audio (*.mp3 *.wav *.flac *.m4a)")
        if name:
            self.set_track(Path(name))

    def set_track(self,path):
        self.track=path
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
            self.navigate(0)
            self.drag_style(True)
            event.acceptProposedAction()

    def drag_style(self,on):
        self.open_button.setProperty("drag",on)
        self.open_button.style().polish(self.open_button)

    def dragLeaveEvent(self,event):
        self.drag_style(False)

    def dropEvent(self,event):
        self.drag_style(False)
        urls=event.mimeData().urls()
        if not self.process and len(urls)==1 and urls[0].isLocalFile():
            self.select(Path(urls[0].toLocalFile()))
            event.acceptProposedAction()

    def select(self,path):
        self.navigate(0)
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
        self.original=self.picture.image=pix
        self.picture.update()
        self.generate.show()
        self.remove.show()
        self.lead.hide()
        self.heading.setVisible(self.height()>=600)
        self.open_button.empty(False)
        self.status.setText(f"{path.name}   ·   {w} × {h}")

    def clear_result(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.playbar.hide()
        self.stack.setCurrentWidget(self.picture)
        self.export.hide()
        self.generate.setObjectName("primary")
        self.generate.style().polish(self.generate)
        self.picture.image=self.original
        self.picture.update()
        self.result=None
        if self.workspace:
            dispose(self.workspace)
            self.workspace=None

    def start(self):
        if not self.source or self.process:
            return
        self.navigate(0)
        self.clear_result()
        self.video=self.mode.currentIndex()==0
        if self.video and self.track and self.track==self.default_track and not is_ruposh(self.track):
            self.default_track=None
            self.set_track(None)
            self.status.setText("Ruposh has changed or is missing. Choose audio or create a silent video.")
            return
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
                    self.has_sound=n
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
        self.navigate(0)
        if cancelled or failed or not self.completed or not self.output.is_file():
            self.clear_result()
            if cancelled:
                self.status.setText("Cancelled. Your original photograph is unchanged.")
            elif failed:
                self.status.setText("The renderer stopped unexpectedly. Check free memory and try again.")
            return
        self.result=self.output
        self.export.setText("Save MP4 as…" if self.video else "Save PNG as…")
        self.export.show()
        self.generate.setObjectName("secondary")
        self.generate.style().polish(self.generate)
        self.panel.ensureWidgetVisible(self.export)
        self.status.setText("Ready. Save a copy to keep it before creating another portrait.")
        if self.video:
            self.audio_label.setText("With audio" if self.has_sound else "Silent")
            self.status.setText(("Video ready with audio." if self.has_sound else "Silent video ready.")+
                                " Save a copy before starting another.")
            self.stack.setCurrentWidget(self.screen)
            self.playbar.show()
            self.player.setSource(QUrl.fromLocalFile(str(self.result)))
            if self.pages.currentIndex()==0:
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

    def restart_video(self):
        self.player.setPosition(0)
        self.player.play()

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
            destination=Path(name)
            if not destination.suffix:
                destination=destination.with_suffix(ext)
            export_file(self.result,destination)
            self.status.setText("Saved   ·   "+destination.name)
            self.status.setToolTip(str(destination))
        except FileExistsError:
            self.status.setText("That file already exists. Choose a new name.")
        except (ValueError,OSError):
            self.status.setText("Couldn’t save. Check the file extension, free space and folder permissions.")

    def closeEvent(self,event):
        self.settings.setValue("format","png" if self.mode.currentIndex() else "mp4")
        self.settings.setValue("columns",self.columns.value())
        if self.font.currentText() in ("Consolas Bold","IBM Plex Mono Bold"):
            self.settings.setValue("typeface",self.font.currentText())
        self.settings.sync()
        self.cancel()
        self.clear_result()
        event.accept()


def configure(app):
    app.setApplicationName("ASCII EYES")
    app.setApplicationVersion(VERSION)
    for path in (RES/"fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(path))
    app.setStyleSheet(STYLE)


def main():
    app=QApplication(sys.argv)
    configure(app)
    window=Studio()
    window.show()
    sys.exit(app.exec())
