"""Native reading views shared by Studio navigation."""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor,QPainter,QPen,QPixmap
from PySide6.QtWidgets import (QApplication,QGridLayout,QLabel,QPushButton,
                               QScrollArea,QVBoxLayout,QWidget,QSizePolicy)
from desktop import VERSION


def label(value,style="body"):
    item=QLabel(value)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setWordWrap(True)
    item.setObjectName(style)
    return item


def title(first,last):
    item=label(f'{first} <i style="color:#741421">{last}</i>',"headline")
    item.setTextFormat(Qt.TextFormat.RichText)
    return item


def scroll(content):
    area=QScrollArea()
    area.setFrameShape(QScrollArea.Shape.NoFrame)
    area.setWidgetResizable(True)
    area.setWidget(content)
    return area


class Illustration(QWidget):
    def __init__(self,path,description,good=None):
        super().__init__()
        self.pix=QPixmap(str(path))
        if self.pix.isNull():
            raise ValueError(f"Cannot open {path.name}")
        self.good=good
        self.setAccessibleName(description)
        policy=QSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def heightForWidth(self,width):
        return round(width*self.pix.height()/self.pix.width())

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform|QPainter.RenderHint.Antialiasing)
        p.drawPixmap(self.rect(),self.pix)
        if self.good is not None:
            p.setPen(QPen(QColor("#fcf7f0"),2))
            p.setBrush(QColor("#206044" if self.good else "#aa2331"))
            p.drawEllipse(QRectF(12,self.height()-44,32,32))
            p.translate(28,self.height()-28)
            p.setPen(QPen(Qt.GlobalColor.white,3,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
            if self.good:
                p.drawLine(-7,0,-2,5)
                p.drawLine(-2,5,7,-5)
            else:
                p.drawLine(-5,-5,5,5)
                p.drawLine(-5,5,5,-5)
        p.end()


class Reading(QWidget):
    def __init__(self,public,copy,back,guide):
        super().__init__()
        self.guide=guide
        self.columns=0
        self.items=[]
        outer=QVBoxLayout(self)
        outer.setContentsMargins(6,24,18,40)
        outer.setSpacing(16)
        outer.addWidget(title("Photo","Guide") if guide else title("About","ASCII EYES"))
        outer.addWidget(label(copy["intro"] if guide else
            "ASCII EYES turns one photograph into a short film drawn with type.","lead"))
        self.grid=QGridLayout()
        self.grid.setHorizontalSpacing(26)
        self.grid.setVerticalSpacing(30)
        outer.addLayout(self.grid)
        if guide:
            for i,(heading,caption) in enumerate(copy["examples"]):
                figure=QWidget()
                fields=QVBoxLayout(figure)
                fields.setContentsMargins(0,0,0,0)
                fields.setSpacing(8)
                fields.addWidget(Illustration(public/f"guide-{i}.jpg",heading,i<2))
                fields.addWidget(label("GOOD" if i<2 else "NOT IDEAL","kicker"))
                fields.addWidget(label(heading,"caption"))
                fields.addWidget(label(caption))
                fields.addStretch()
                self.items.append(figure)
            outer.addWidget(label("Need a little more light?","section"))
            outer.addWidget(label(copy["advice"]))
            prompt=label(copy["prompt"],"hint")
            prompt.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            outer.addWidget(prompt)
            self.copy_button=QPushButton("Copy prompt")
            def copy_prompt():
                QApplication.clipboard().setText(prompt.text())
                self.copy_button.setText("Prompt copied")
            self.copy_button.clicked.connect(copy_prompt)
            outer.addWidget(self.copy_button,0,Qt.AlignmentFlag.AlignLeft)
        else:
            story=QWidget()
            body=QVBoxLayout(story)
            body.setContentsMargins(0,0,0,0)
            body.setSpacing(12)
            for heading,paragraph in copy["story"]:
                body.addWidget(label(heading,"section"))
                body.addWidget(label(paragraph.replace("upload a photo","choose a photo")))
            body.addStretch()
            self.items=[story,Illustration(public/"study.webp","An eye drawn in characters beneath a burgundy sun")]
            outer.addWidget(label("Privacy on Windows","section"))
            outer.addWidget(label("Photos, sound and rendering stay on this computer. No account or generation limit. "
                "Save your work before closing. Temporary previews are cleared when you close the studio."))
            outer.addWidget(label(f"ASCII EYES {VERSION}  ·  Lavish Sharma","caption"))
            outer.addWidget(label("Instrument Serif, Manrope and IBM Plex Mono. Built with Python, PySide6, "
                "MediaPipe, OpenCV, Pillow and FFmpeg. See the licenses folder for credits. "
                "Ruposh · Wajhi Farooki is optional and supplied separately.","hint"))
            repo=label("https://github.com/lavish306/ascii-eyes")
            repo.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            outer.addWidget(repo)
        close=QPushButton("Back to Studio")
        close.setObjectName("primary")
        close.clicked.connect(back)
        outer.addWidget(close,0,Qt.AlignmentFlag.AlignLeft)
        outer.addStretch()
        self.reflow(800)

    def reflow(self,width):
        cols=(3 if width>=930 else 2 if width>=510 else 1) if self.guide else (2 if width>=720 else 1)
        if self.columns==cols:
            return
        for i in range(3):
            self.grid.setColumnStretch(i,int(i<cols))
        self.columns=cols
        for i,item in enumerate(self.items):
            self.grid.removeWidget(item)
            self.grid.addWidget(item,i//cols,i%cols,Qt.AlignmentFlag.AlignTop)

    def resizeEvent(self,event):
        self.reflow(event.size().width())
        super().resizeEvent(event)
