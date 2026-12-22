"""Path navigation and native, file-backed views for Ficheiros. No web runtime."""
from pathlib import Path
from PyQt6.QtCore import Qt, QSize, QRectF, QRect, QTimer, pyqtSignal, QLocale
from PyQt6.QtGui import QFont, QFontMetrics, QPalette, QColor, QPen, QPainter, QKeySequence
from PyQt6.QtWidgets import (QWidget,QHBoxLayout,QVBoxLayout,QSizePolicy,QPushButton,QStackedLayout,
    QLineEdit,QMenu,QStyledItemDelegate,QStyle,QLabel,QFrame,QHeaderView,QApplication)
from art import icon

ELIDE=Qt.TextElideMode.ElideMiddle
ALIGN=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
LOCALE=QLocale("pt_PT")

def mix(a,b,t):
    return QColor.fromRgbF(a.redF()*(1-t)+b.redF()*t,a.greenF()*(1-t)+b.greenF()*t,a.blueF()*(1-t)+b.blueF()*t)

class EditLocation(QLineEdit):
    escaped=pyqtSignal()
    cancelled=pyqtSignal()
    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape:
            self.cancelled.emit(); self.escaped.emit(); event.accept(); return
        super().keyPressEvent(event)
    def focusOutEvent(self,event):
        super().focusOutEvent(event)
        if event.reason()!=Qt.FocusReason.PopupFocusReason: self.cancelled.emit()

class Crumbs(QWidget):
    """Clickable true ancestors, overflow and keyboard-editable full paths."""
    navigate=pyqtSignal(object)
    backToFiles=pyqtSignal()
    def __init__(self):
        super().__init__()
        self.setMinimumWidth(55)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
        self.setAccessibleName("Localização")
        self.sheet=QStackedLayout(self); self.sheet.setContentsMargins(0,0,0,0)
        self.display=QWidget(); self.line=QHBoxLayout(self.display); self.line.setSpacing(1); self.line.setContentsMargins(2,0,2,0)
        self.edit=EditLocation(); self.edit.setObjectName("path"); self.edit.setAccessibleName("Editar caminho")
        self.sheet.addWidget(self.display); self.sheet.addWidget(self.edit)
        self.edit.returnPressed.connect(self.enter); self.edit.cancelled.connect(self.cancel); self.edit.escaped.connect(self.backToFiles)
        self.path=None; self.signature=None; self.menus=[]
        self.fitTimer=QTimer(self); self.fitTimer.setSingleShot(True); self.fitTimer.timeout.connect(self.rebuild)
    def setPath(self,path):
        self.path=Path(path)
        if self.sheet.currentIndex()==1: self.edit.setText(str(path))
        self.rebuild()
    def editPath(self):
        if not self.path:return
        self.sheet.setCurrentWidget(self.edit); self.edit.setText(str(self.path)); self.edit.setFocus(); self.edit.selectAll()
    def enter(self):
        raw=self.edit.text().strip()
        if not raw:return
        path=Path(raw).expanduser()
        self.cancel(); self.navigate.emit(path if path.is_absolute() else self.path/path); self.backToFiles.emit()
    def cancel(self):
        if self.sheet.currentIndex()==1:self.sheet.setCurrentWidget(self.display)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.fitTimer.start(0)
    def rebuild(self):
        if self.path is None:return
        home=Path.home(); inside=self.path.is_relative_to(home)
        root=home if inside else Path("/")
        chain=[(root,"Início" if inside else "Computador")]
        for piece in self.path.relative_to(root).parts:chain.append((chain[-1][0]/piece,piece))
        fm=self.fontMetrics(); available=max(40,self.width()-7)
        widths=[min(144,max(40,fm.horizontalAdvance(name)+15)) for _,name in chain]
        chosen=list(range(len(chain))); overflow=False
        while len(chosen)>1 and sum(widths[i]+12 for i in chosen)-12+(32 if overflow else 0)>available:
            chosen.pop(0);overflow=True
        last=chosen[-1]; rest=sum(widths[i]+12 for i in chosen[:-1])+(32 if overflow else 0)
        last_width=max(16,min(widths[last],available-rest))
        signature=(str(self.path),tuple(chosen),last_width,self.font().toString())
        if self.signature==signature:return
        self.signature=signature
        while self.line.count():
            item=self.line.takeAt(0)
            if item.widget():item.widget().hide();item.widget().deleteLater()
        def button(text,tip,width,handler,role):
            b=QPushButton(text);b.setObjectName("crumb");b.setProperty("leaf",role=="leaf");b.setAccessibleName(tip)
            b.setFixedWidth(width);b.setFixedHeight(29);b.setToolTip(tip)
            b.setStyleSheet("QPushButton#crumb {padding:0 3px;text-align:center;border-radius:6px;}"
                           "QPushButton#crumb[leaf=true] {font-weight:600;}")
            b.clicked.connect(handler);self.line.addWidget(b);return b
        if overflow:
            overflow_button=button("…","Pastas anteriores",29,lambda:self.overflow(overflow_button,chain[:chosen[0]]),"menu")
        for idx in chosen:
            if idx!=chosen[0]:
                arrow=QLabel("›"); arrow.setFixedWidth(10);arrow.setAccessibleName("");arrow.setStyleSheet("padding:0;");self.line.addWidget(arrow)
            path,name=chain[idx]; last_part=idx==last
            width=last_width if last_part else widths[idx]
            title=fm.elidedText(name,ELIDE,max(7,width-8))
            button(title,("Editar caminho: " if last_part else "Ir para ")+str(path),width,
                   self.editPath if last_part else (lambda checked=False,p=path:self.navigate.emit(p)),
                   "leaf" if last_part else "ancestor")
        self.line.addStretch()
    def overflow(self,b,items):
        m=QMenu(self)
        for path,name in items:m.addAction(name,lambda checked=False,p=path:self.navigate.emit(p))
        m.exec(b.mapToGlobal(b.rect().bottomLeft()));m.deleteLater()

def source_info(index):
    source=index.model().mapToSource(index.siblingAtColumn(0))
    return source.model().fileInfo(source)

def kind(info):
    if info.isSymLink():return "Ligação"
    if info.isDir():return "Pasta"
    ext=info.suffix().lower()
    groups=(("Imagem",("jpg","jpeg","webp","bmp","png","gif","svg","heic")),("Áudio",("wav","flac","mp3","ogg","aac")),("Vídeo",("mkv","mp4","webm","mov")))
    for name,exts in groups:
        if ext in exts:return name+" "+ext.upper()
    return {"pdf":"Documento PDF","md":"Markdown","txt":"Texto","csv":"Tabela CSV","xlsx":"Folha de cálculo","zip":"Arquivo ZIP",
            "py":"Código Python","docx":"Documento Word","odt":"Documento de texto"}.get(ext,(ext.upper() if ext else "Ficheiro"))

class EntryDelegate(QStyledItemDelegate):
    """Same folder/document icon at the true device ratio in both visual modes."""
    def __init__(self,view,tiles=False):
        super().__init__(view);self.view=view;self.tiles=tiles;self.tight=False
    def sizeHint(self,option,index):
        return self.view.gridSize() if self.tiles else QSize(100,18 if self.tight else 22)
    def paint(self,p,option,index):
        if not index.isValid():return
        palette=option.palette
        fg=palette.color(QPalette.ColorRole.Text);bg=palette.color(QPalette.ColorRole.Base)
        muted=mix(bg,fg,.66); hover=mix(bg,fg,.067);select=mix(bg,fg,.145)
        focus=palette.color(QPalette.ColorRole.Highlight)
        if self.view.hasFocus(): select=focus
        selected=bool(option.state & QStyle.StateFlag.State_Selected)
        hot=bool(option.state & QStyle.StateFlag.State_MouseOver)
        focused=bool(option.state & QStyle.StateFlag.State_HasFocus) and self.view.hasFocus() and self.view.window().testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange)
        r=QRect(option.rect);p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setClipRect(r)
        if self.tiles:
            box=r.adjusted(2,3,-4,-3)
        else:
            box=r.adjusted(0,1,0,-1)
        if not self.tiles and index.row()%2 and not(selected or hot):
            p.fillRect(r,mix(bg,fg,.032))
        if selected and self.view.hasFocus():
            fg=palette.color(QPalette.ColorRole.HighlightedText);muted=mix(fg,select,.12)
        if selected or hot or focused:
            p.setBrush(select if selected else hover if hot else Qt.BrushStyle.NoBrush)
            p.setPen(QPen(focus,1.) if focused else Qt.PenStyle.NoPen)
            if self.tiles:p.drawRoundedRect(QRectF(box.adjusted(1,1,-1,-1)),9.,9.)
            else:
                p.drawRoundedRect(box,4.0,4.0)

        col=index.column()
        if col==0:
            s=(34 if self.tight else 45) if self.tiles else (15 if self.tight else 17)
            x=r.x()+(9 if self.tiles else 8)
            smallRect=QRect(x,r.y()+(r.height()-s)//2,s,s)
            if self.tiles:
                s=40 if self.tight else 53
                smallRect=QRect(r.center().x()-s//2,r.top()+7,s,s)
            ico=index.data(Qt.ItemDataRole.DecorationRole)
            thumbs=getattr(self.view,"thumbs",None)
            pic=thumbs.get(source_info(index),144) if self.tiles and thumbs else None
            if pic is not None:
                dim=pic.size().scaled(smallRect.size(),Qt.AspectRatioMode.KeepAspectRatio)
                tr=QRect(0,0,dim.width(),dim.height());tr.moveCenter(smallRect.center())
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,True)
                p.drawPixmap(tr,pic,pic.rect())
            elif ico:ico.paint(p,smallRect)
            tx=smallRect.right()+(9 if self.tiles else 11)
            textRect=QRect(tx,r.y(),max(1,r.right()-tx-7),r.height())
            if self.tiles:
                one=QRect(r.left()+5,smallRect.bottom()+10,r.width()-10,max(22,r.bottom()-smallRect.bottom()-11))
            else:one=textRect
            f=QFont(option.font); f.setWeight(QFont.Weight.Medium if self.tiles else QFont.Weight.Normal)
            if self.tiles and f.pointSizeF()>0:f.setPointSizeF(max(7.5,f.pointSizeF()*.85))
            p.setFont(f);p.setPen(fg)
            name=str(index.data(Qt.ItemDataRole.DisplayRole) or "")
            if self.tiles:
                fm=QFontMetrics(f);available=one.width();remaining=name;lines=[]
                while remaining and len(lines)<(2 if one.height()>=fm.height()*2 else 1):
                    if fm.horizontalAdvance(remaining)<=available:lines.append(remaining);break
                    if lines or one.height()<2*fm.height():lines.append(fm.elidedText(remaining,ELIDE,available));break
                    # Break at a space or a filename component before falling back to a character boundary.
                    n=1
                    while n<len(remaining) and fm.horizontalAdvance(remaining[:n+1])<=available:n+=1
                    breaks=[k for k in range(1,n+1) if remaining[k-1] in " -_." and k>=max(2,n//2)]
                    if breaks:n=breaks[-1]
                    lines.append(remaining[:n].rstrip());remaining=remaining[n:].lstrip()
                for j,part in enumerate(lines):
                    p.drawText(QRect(one.x(),one.y()+j*fm.height(),one.width(),fm.height()),Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignTop,part)
            else:p.drawText(one,ALIGN,QFontMetrics(f).elidedText(name,ELIDE,one.width()))

        else:
            text=str(index.data(Qt.ItemDataRole.DisplayRole) or "")
            out=r.adjusted(8,0,-6,0)
            p.setFont(option.font);p.setPen(muted)
            p.drawText(out,ALIGN,QFontMetrics(option.font).elidedText(text,Qt.TextElideMode.ElideRight,max(1,out.width())))
        p.restore()

# Design applies only to the native descendant-search dialog; no shell/global restyle.
SEARCH_STYLE="""
QDialog#findDescendants {background:palette(window);}
QDialog#findDescendants QTreeWidget#descendantResults {background:palette(base); border:0;padding:4px 3px;border-radius:8px;outline:0;show-decoration-selected:1;}
QDialog#findDescendants QTreeWidget#descendantResults::item {border:0;border-radius:0;padding:7px 5px;}
QDialog#findDescendants QTreeWidget#descendantResults::item:selected {background:palette(midlight);color:palette(text);}
QDialog#findDescendants QTreeWidget#descendantResults::item:selected:focus {border-bottom:1px solid palette(placeholder-text);}
QDialog#findDescendants QHeaderView::section {background:palette(base);color:palette(placeholder-text);padding:6px;border:0;border-bottom:1px solid palette(midlight);}
QDialog#findDescendants QLineEdit#descendantQuery {background:palette(base);border:1px solid palette(mid);border-radius:8px;}
QDialog#findDescendants QLineEdit#descendantQuery:focus {border:1px solid palette(placeholder-text);}
"""
