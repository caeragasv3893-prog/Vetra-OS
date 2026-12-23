"""Private, native command palette. Filename-only searches in the user's home."""
from pathlib import Path
import stat
from threading import Event
from PyQt6.QtCore import Qt, QObject, QTimer, QSize, QRect, QRectF, QPoint, QThreadPool, QRunnable, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QFontMetrics
from PyQt6.QtWidgets import QListWidgetItem, QStyledItemDelegate, QStyle, QAbstractItemView
from art import icon
from golden_shell import Spotlight as Base
from explorer_search import walk_names, folded
from motion import glide
from theme import colors
import shell_shape

ROLE=Qt.ItemDataRole.UserRole
ALIASES={'display':'resolução monitor ecrã','wall':'wallpaper fundo notch ilha tema personalizar',
         'sound':'volume áudio saída som','net':'wi-fi wifi internet ethernet rede',
         'bluetooth':'dispositivos bluetooth','energy':'bateria brilho energia',
         'access':'contraste movimento texto acessibilidade','system':'versão atualizações sistema'}


def valid_local(home,path,isdir):
    """Do not open out-of-scope paths if results are stale or renamed."""
    try:
        p=Path(path);parts=p.relative_to(home).parts
        if not parts or any(x.startswith('.') for x in parts) or p.resolve(strict=True)!=p:return False
        mode=p.stat().st_mode
        return stat.S_ISDIR(mode) if isdir else stat.S_ISREG(mode)
    except (OSError,ValueError,RuntimeError):return False


class Ready(QObject):
    files=pyqtSignal(int,object,bool)


class Names(QRunnable):
    def __init__(self,home,query,epoch,cancel,signal):
        super().__init__();self.home=home;self.query=query;self.epoch=epoch;self.cancel=cancel;self.signal=signal
    def run(self):
        found=[];partial=False
        def add(kind,rows):
            nonlocal partial
            if kind=='done':
                partial=bool(rows[2]);return
            for name,folder,isdir,link in rows:
                path=Path(folder)/name
                if link or not valid_local(self.home,path,isdir):continue
                try:where=str(Path(folder).relative_to(self.home))
                except ValueError:continue
                hint='Pasta pessoal' if where=='.' else where
                found.append((name,hint,'folder' if isdir else 'notes',('vetra','files' if isdir else 'open',str(path)),
                              'Pasta' if isdir else 'Ficheiro'))
        try:walk_names(self.home,self.query,'Todos',False,self.cancel,add,limit=28,budget=18000)
        except OSError:partial=True
        if not self.cancel.is_set():self.signal.files.emit(self.epoch,found,partial)


class ResultRow(QStyledItemDelegate):
    def sizeHint(self,op,ix):return QSize(240,48)
    def paint(self,p,op,ix):
        p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=op.rect.adjusted(0,1,-1,-1);_,_,fg,hover,_,accent,muted=colors(self.parent().window().desktop.cfg)
        if op.state&QStyle.StateFlag.State_Selected:
            wash=QColor(accent);wash.setAlpha(31)
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(wash);p.drawRoundedRect(QRectF(r),10,10)
        image=ix.data(Qt.ItemDataRole.DecorationRole)
        if image:image.paint(p,QRect(r.x()+10,r.center().y()-14,28,28))
        x=r.x()+49;end=r.right()-11
        f=op.font;f.setPointSizeF(8.7);p.setFont(f)
        kind=ix.data(ROLE+2);kw=QFontMetrics(f).horizontalAdvance(kind)+8
        p.setPen(QColor(muted));p.drawText(QRect(end-kw,r.y(),kw,r.height()),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,kind)
        width=max(0,end-x-kw-14)
        sub=ix.data(ROLE+1)
        if sub:
            detail=QFontMetrics(f).elidedText(sub,Qt.TextElideMode.ElideMiddle,width)
            p.drawText(QRect(x,r.y()+24,width,17),Qt.AlignmentFlag.AlignVCenter,detail)
        f.setPointSizeF(10.3);f.setWeight(f.Weight.DemiBold);p.setFont(f);p.setPen(QColor(fg))
        title=QFontMetrics(f).elidedText(ix.data(),Qt.TextElideMode.ElideRight,width)
        p.drawText(QRect(x,r.y()+(4 if sub else 0),width,22 if sub else r.height()),Qt.AlignmentFlag.AlignVCenter,title)
        p.restore()


class Spotlight(Base):
    def __init__(self,*args):
        super().__init__(*args)
        from hardware_ui import titles
        self.settings=[(title,'Definições',key,('vetra','settings',section),'Definição',ALIASES.get(section,'')) for section,title,key in titles]
        self.home=Path.home().resolve()
        self.pool=QThreadPool(self);self.pool.setMaxThreadCount(1)
        self.ready=Ready(self);self.ready.files.connect(self.got)
        self.delay=QTimer(self);self.delay.setSingleShot(True);self.delay.setInterval(110);self.delay.timeout.connect(self.scan)
        self.epoch=0;self.cancel=Event();self.local=[];self.pending=False;self.partial=False
        self.query.setAccessibleName('Pesquisar aplicações, definições e ficheiros locais')
        self.query.setPlaceholderText('Pesquisar no Vetra')
        self.query.setMaxLength(160)
        self.list.setItemDelegate(ResultRow(self.list));self.list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setMouseTracking(True)
        self.section.setTextFormat(Qt.TextFormat.PlainText)
        self.layout().setContentsMargins(14,9,14,9)
    def present(self,screen):
        self.refreshWindows();self.screenBox=screen;self.query.clear()
        self.setFixedWidth(min(610,max(220,screen.width()-24)))
        self.filter('')
        target=QPoint(screen.x()+(screen.width()-self.width())//2,
                      screen.y()+max(10,min(round(screen.height()*.275),screen.height()-min(468,screen.height()-28)-12)))
        self.move(target);self.show();self.raise_();self.activateWindow();self.query.setFocus()
        glide(self,target+QPoint(0,6),target,130)
    def filter(self,text):
        self.epoch+=1;self.cancel.set();self.cancel=Event();self.delay.stop()
        self.local=[];self.partial=False
        self.pending=len(text.strip())>=2 and self.isVisible()
        if self.pending:self.delay.start()
        self.draw_rows()
    def scan(self):
        if self.isVisible() and self.pending:
            self.pool.start(Names(self.home,self.query.text().strip(),self.epoch,self.cancel,self.ready))
    def got(self,epoch,rows,partial):
        if epoch!=self.epoch or not self.isVisible():return
        self.pending=False;self.local=rows;self.partial=partial;self.draw_rows()
    def draw_rows(self):
        q=folded(self.query.text().strip());rows=[];terms=q.split()
        if q:
            pool=[(name,'',key,tuple(cmd),'Aplicação','') for name,key,cmd in self.apps]
            pool+=self.settings
            pool.extend((name,'',key,tuple(cmd),'Janela','') for name,key,cmd in self.windows())
            hits=[r for r in pool if all(t in folded(r[0]+' '+r[5]) for t in terms)]
            hits.sort(key=lambda r:(folded(r[0])!=q,not folded(r[0]).startswith(q),r[4]=='Janela',len(r[0]),folded(r[0])))
            local=sorted(self.local,key=lambda r:(folded(r[0])!=q,not folded(r[0]).startswith(q),len(r[0]),r[1],folded(r[0])))
            # Reserve space for actual files rather than burying them below apps.
            n=min(3,len(local));rows=[r[:5] for r in hits[:7-n]]+local[:7-min(7-n,len(hits))]
        old=self.list.currentItem();selected=old.data(ROLE) if old else None;idx=0
        self.list.clear()
        for i,(name,sub,key,cmd,kind) in enumerate(rows):
            item=QListWidgetItem(icon(key,kind in ('Aplicação','Janela')),name)
            item.setData(ROLE,list(cmd));item.setData(ROLE+1,sub);item.setData(ROLE+2,kind)
            item.setData(Qt.ItemDataRole.AccessibleTextRole,', '.join(s for s in (name,kind,sub) if s))
            self.list.addItem(item)
            if list(cmd)==selected:idx=i
        self.list.setCurrentRow(idx if rows else -1)
        n=len(rows);self.section.setVisible(bool(q));self.list.setVisible(bool(n))
        self.section.setText('Resultados' if n else ('A procurar ficheiros…' if self.pending else
                             ('Sem resultados nos ficheiros consultados' if self.partial else 'Sem resultados')))
        if hasattr(self,'screenBox'):
            h=66 if not q else (91+n*48 if n else 87)
            self.setFixedHeight(min(h,self.screenBox.height()-24));shell_shape.single(self,22)
    def enter(self):
        item=self.list.currentItem()
        if not item:return
        cmd=item.data(ROLE);kind=item.data(ROLE+2)
        if kind in ('Pasta','Ficheiro') and not valid_local(self.home,cmd[-1],kind=='Pasta'):
            self.filter(self.query.text());return
        self.hide();self.launch(cmd)
    def hideEvent(self,event):
        super().hideEvent(event);self.query.clear();self.filter('')
