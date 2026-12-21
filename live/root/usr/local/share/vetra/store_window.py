"""Native Debian software library, updates and recovery. No GUI-thread package queries."""
import json, os, sys, subprocess as sp
from pathlib import Path
from datetime import datetime
from PyQt6.QtCore import Qt, QProcess, QTimer, QSize, QRect, QRectF
from PyQt6.QtGui import QKeySequence,QShortcut,QColor,QPalette,QFont,QFontMetrics,QPainter,QLinearGradient,QPen
from PyQt6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QComboBox,
    QListWidget,QListWidgetItem,QPushButton,QPlainTextEdit,QMessageBox,QFrame,QTabWidget,
    QSplitter,QProgressBar,QFileDialog,QStyledItemDelegate,QStyle,QGridLayout,QStackedWidget,QButtonGroup,QSizePolicy,QDialog,QDialogButtonBox)
from package_ops import ADMIN, STATE, is_live, target
from store_art import FocusPlate

WORKER=str(Path(__file__).with_name("package_ops.py"))
ROLE=Qt.ItemDataRole.UserRole
CATS={"graphics":"Imagem","sound":"Áudio","video":"Vídeo","editors":"Edição","games":"Jogos",
      "net":"Rede","web":"Internet","science":"Ciência","education":"Educação","office":"Escritório",
      "text":"Texto","utils":"Utilitários","devel":"Desenvolvimento","math":"Matemática","x11":"Desktop"}
NAMES={"gimp":"GIMP","inkscape":"Inkscape","vlc":"VLC","blender":"Blender","krita":"Krita","geany":"Geany","audacity":"Audacity","keepassxc":"KeePassXC","firefox-esr":"Firefox ESR","supertuxkart":"SuperTuxKart"}
def display_name(pkg):return NAMES.get(pkg,pkg)

def txt(s,role=None):
    w=QLabel(s);w.setWordWrap(True);w.setTextFormat(Qt.TextFormat.PlainText)
    if role:w.setObjectName(role)
    return w
def btn(s,fn,primary=False):
    w=QPushButton(s);w.clicked.connect(lambda:fn())
    if primary:w.setObjectName("primary")
    return w
def hrow(box):
    l=QHBoxLayout();l.setSpacing(6);box.addLayout(l);return l
def plain():
    w=QPlainTextEdit();w.setReadOnly(True);return w
def ask(parent,title,text,detail=None):
    box=QMessageBox(parent);box.setWindowTitle(title);box.setTextFormat(Qt.TextFormat.PlainText)
    box.setText(text);box.setIcon(QMessageBox.Icon.Question)
    if detail:box.setDetailedText(detail)
    box.setStandardButtons(QMessageBox.StandardButton.Cancel|QMessageBox.StandardButton.Ok)
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    box.button(QMessageBox.StandardButton.Ok).setText("Confirmar")
    return box.exec()==QMessageBox.StandardButton.Ok

# These are category pictograms from Vetra, not logos of third-party apps.
CLASS_ART={"graphics":("photos","#8574ab"),"sound":("audio","#aa7480"),"video":("play","#97779b"),
    "editors":("notes","#648b9c"),"games":("grid","#a9815f"),"devel":("terminal","#608e86"),
    "net":("net","#6286a8"),"web":("web","#6286a8"),"math":("calc","#897ea4"),
    "science":("monitor","#668981"),"office":("writer","#7892a7")}
class AppRow(QStyledItemDelegate):
    def sizeHint(self,option,index):return QSize(120,54)
    def paint(self,p,o,index):
        from art import cached_icon
        r=index.data(ROLE)
        if not r:return
        p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing);fg=o.palette.color(QPalette.ColorRole.Text)
        bg=o.palette.color(QPalette.ColorRole.Window);muted=o.palette.color(QPalette.ColorRole.PlaceholderText)
        sel=o.state & QStyle.StateFlag.State_Selected
        rect=o.rect.adjusted(0,1,-1,-1)
        if sel or o.state & QStyle.StateFlag.State_MouseOver:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(o.palette.color(QPalette.ColorRole.AlternateBase if sel else QPalette.ColorRole.Base))
            p.drawRoundedRect(QRectF(rect),11,11)
        mark,colour=CLASS_ART.get(r[2],("archive","#818694"))
        ink=QColor(colour);ink=ink.lighter(145) if bg.lightness()<128 else ink.darker(125)
        wash=QColor(ink);wash.setAlpha(32 if bg.lightness()<128 else 26)
        a=QRect(rect.left()+9,rect.center().y()-16,32,32)
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(wash);p.drawRoundedRect(QRectF(a),10,10)
        cached_icon(mark,False,ink.name()).paint(p,a.adjusted(7,7,-7,-7))
        left=a.right()+11;width=max(0,rect.right()-left-9)
        font=QFont(o.font);font.setWeight(QFont.Weight.DemiBold);p.setFont(font);p.setPen(fg)
        top=QRect(left,rect.center().y()-17,width,19)
        p.drawText(top,Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,QFontMetrics(font).elidedText(index.data(),Qt.TextElideMode.ElideRight,width))
        font.setWeight(QFont.Weight.Normal);font.setPointSizeF(max(8.,font.pointSizeF()-1));p.setFont(font);p.setPen(muted)
        p.drawText(QRect(left,top.bottom()+1,width,17),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,QFontMetrics(font).elidedText(r[1],Qt.TextElideMode.ElideRight,width));p.restore()

class StatusBand(QFrame):
    def __init__(self,color):super().__init__();self.accent=QColor(color)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(self.rect()).adjusted(.5,.5,-.5,-.5);bg=self.palette().color(QPalette.ColorRole.Base)
        edge=QColor(self.accent);edge.setAlpha(63)
        a=QColor(*(round(.82*bg.getRgb()[i]+.18*self.accent.getRgb()[i]) for i in range(3)))
        gr=QLinearGradient(0.,0.,float(self.width()*.6),float(self.height()));gr.setColorAt(0,a);gr.setColorAt(.75,bg)
        p.setPen(QPen(edge,1));p.setBrush(gr);p.drawRoundedRect(r,16,16)

class Software(QWidget):
    def __init__(self,owner,mode):
        super().__init__(owner);self.owner=owner;self.mode=mode;self.proc=None;self.busy_write=False
        self.compact_groups=[];self.apps=[];self.versions={};self.managed=set();self.latest=None;self.upgrade_pending=None;self.admin_args=None
        box=QVBoxLayout(self);box.setContentsMargins(2,1,2,0);box.setSpacing(9)
        head=hrow(box)
        heading=txt("Loja" if mode=="store" else "Manutenção")
        heading.setStyleSheet("font-size:23pt;font-weight:500;")
        head.addWidget(heading,1)
        self.nav=QFrame();self.nav.setObjectName("softNav");self.nav.setStyleSheet("QFrame#softNav{background:palette(base);border-radius:13px;}QPushButton{padding:5px 13px;border:0;border-radius:10px;font-size:9pt;}QPushButton:checked{background:palette(alternate-base);color:palette(text);font-weight:600;}")
        self.navrow=QHBoxLayout(self.nav);self.navrow.setSpacing(2);self.navrow.setContentsMargins(3,3,3,3);head.addWidget(self.nav)
        self.group=QButtonGroup(self);self.group.setExclusive(True)
        self.modeinfo=txt("Sessão Live · instalações temporárias" if is_live()
            else "Sistema instalado · alterações permanentes","muted")
        if not target():self.modeinfo.setText("Pré-visualização · só leitura")
        self.tabs=QStackedWidget();self.tabs.currentChanged.connect(lambda i:self.group.button(i).setChecked(True) if self.group.button(i) else None)
        box.addWidget(self.tabs,1)
        if mode=="store":self.library_page()
        else:self.updates_page()
        self.recovery_page()
        foot=hrow(box);self.status=txt("A ler dados locais…","muted");foot.addWidget(self.status,1)
        self.modeinfo.setWordWrap(False);self.modeinfo.setStyleSheet("font-size:8pt;");foot.addWidget(self.modeinfo)
        self.spin=QProgressBar();self.spin.setRange(0,0);self.spin.setTextVisible(False);self.spin.setFixedSize(72,5);foot.addWidget(self.spin);self.spin.hide()
        self.authorize=btn("Autorizar no terminal",self.use_terminal);foot.addWidget(self.authorize);self.authorize.hide()
        self.owner.on_close=self.may_close
        QTimer.singleShot(0,self.load)

    def tab(self,title):
        w=QWidget();box=QVBoxLayout(w);box.setContentsMargins(0,2,0,1);box.setSpacing(9)
        idx=self.tabs.addWidget(w);b=QPushButton(title);b.setCheckable(True);b.setChecked(idx==0)
        self.group.addButton(b,idx);self.navrow.addWidget(b);b.clicked.connect(lambda:self.tabs.setCurrentIndex(idx))
        return box

    def feature(self,mode):
        p=FocusPlate(mode);p.setMinimumWidth(207)
        p.setStyleSheet("QLabel{color:#f6f2fc;background:transparent;} QLabel#muted{color:#c1b6d2;} "
                        "QPushButton#primary{background:#ede9f4;color:#19171e;border:0;border-radius:12px;padding:8px 13px;font-weight:600;} "
                        "QPushButton#primary:hover{background:#fff;} QPushButton#more{color:#dfd7ed;border:0;border-radius:9px;padding:7px 8px;}"
                        "QPushButton#more:hover{background:rgba(222,212,242,18);}")
        l=QVBoxLayout(p);l.setContentsMargins(19,15,19,17);l.setSpacing(6);l.addStretch(4)
        return p,l
    def library_page(self):
        box=self.tab("Descobrir");split=QSplitter();self.library_split=split;split.setChildrenCollapsible(False);split.setHandleWidth(16)
        split.setStyleSheet("QSplitter::handle{image:none;background:transparent;}")
        box.addWidget(split,1)
        self.plate,pv=self.feature("ink")
        self.category=txt("","muted");self.category.setStyleSheet("font-weight:600;font-size:9pt;")
        self.title=txt("Escolhe uma aplicação");self.title.setStyleSheet("font-weight:500;font-size:23pt;")
        self.desc=txt("");self.desc.setMaximumHeight(49);self.desc.setToolTip("")
        self.meta=txt("","muted");self.meta.setStyleSheet("font-size:9pt;")
        for w in [self.category,self.title,self.desc,self.meta]:pv.addWidget(w)
        pv.addSpacing(5);actions=hrow(pv)
        self.action=btn("Instalar",self.apply_selection,True);actions.addWidget(self.action,2);self.action.setEnabled(False)
        self.more=btn("Ficha",self.details_dialog);self.more.setObjectName("more");actions.addWidget(self.more)
        split.addWidget(self.plate)
        pane=QWidget();right=QVBoxLayout(pane);right.setContentsMargins(0,6,0,0);right.setSpacing(6)
        top=hrow(right);cataloglabel=txt("Catálogo Debian");cataloglabel.setStyleSheet("font-size:13pt;font-weight:600;");top.addWidget(cataloglabel,1)
        refresh=btn("Sincronizar",self.sync);refresh.setToolTip("Atualizar metadados dos repositórios");top.addWidget(refresh)
        self.search=QLineEdit();self.search.setPlaceholderText("Pesquisar aplicações…");self.search.setClearButtonEnabled(True)
        from art import icon
        self.search.addAction(icon("search"),QLineEdit.ActionPosition.LeadingPosition);self.search.setAccessibleName("Pesquisar na loja")
        right.addWidget(self.search)
        filters=hrow(right);self.count=txt("","muted");self.count.setStyleSheet("font-size:9pt;");filters.addWidget(self.count,1)
        self.filter=QComboBox();self.filter.setAccessibleName("Filtrar catálogo");self.filter.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.filter.setMinimumContentsLength(15);self.filter.setMinimumWidth(146);self.filter.setMaximumWidth(185);self.filter.setStyleSheet("QComboBox{padding:4px 8px;border:0;background:transparent;}")
        self.filter.addItem("Todas as categorias","");self.filter.addItem("Instaladas","installed");filters.addWidget(self.filter)
        self.items=QListWidget();self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.items.setFrameShape(QFrame.Shape.NoFrame);self.items.setMouseTracking(True)
        self.items.setStyleSheet("QListWidget{background:transparent;padding:0;border:none;}");self.items.setItemDelegate(AppRow(self.items));right.addWidget(self.items,1)
        self.compact=QFrame();self.compact.setObjectName("packageFoot");self.compact.setStyleSheet("QFrame#packageFoot{border:0;border-top:1px solid palette(alternate-base);}")
        cr=QHBoxLayout(self.compact);cr.setContentsMargins(0,7,0,0)
        self.compact_go=btn("Rever instalação",self.apply_selection,True);self.compact_more=btn("Ficha",self.details_dialog);cr.addWidget(self.compact_go);cr.addWidget(self.compact_more);cr.addStretch()
        right.addWidget(self.compact);self.tail=QWidget();self.tail.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Expanding);right.addWidget(self.tail,1);self.tail.hide();self.compact.hide();self.compact_groups.append((self.plate,self.compact))
        split.addWidget(pane);split.setStretchFactor(0,5);split.setStretchFactor(1,6);split.setSizes([350,400])
        self.items.currentItemChanged.connect(self.detail);self.search.textChanged.connect(self.fill);self.filter.currentIndexChanged.connect(self.fill)
        self.key=QShortcut(QKeySequence.StandardKey.Find,self,activated=self.search.setFocus)

    def details_dialog(self):
        item=self.items.currentItem()
        if not item:return
        n,d,c,v,s,sz=item.data(ROLE);dlg=QDialog(self.window());dlg.setWindowTitle("Ficha Debian · "+display_name(n))
        pv=QVBoxLayout(dlg);pv.setContentsMargins(18,16,18,16);pv.addWidget(txt(display_name(n),"title"));pv.addWidget(txt(d));grid=QGridLayout();pv.addLayout(grid)
        for i,(k,val) in enumerate([("Categoria",CATS.get(c,c.capitalize())),("Pacote",n),("Versão disponível",v),("Versão instalada",self.versions.get(n) or "Não instalada"),("Transferência",f"{s/1048576:.1f} MiB"),("Tamanho em disco",f"{sz/1024:.1f} MiB")]):
            grid.addWidget(txt(k,"muted"),i,0);grid.addWidget(txt(val),i,1)
        pv.addWidget(txt("Os tamanhos não incluem dependências.","muted"));close=QDialogButtonBox(QDialogButtonBox.StandardButton.Close);close.rejected.connect(dlg.reject);pv.addWidget(close);dlg.exec()

    def state_band(self,box,kicker,accent,act):
        card=StatusBand(accent);lay=QHBoxLayout(card);lay.setContentsMargins(17,12,17,13);lay.setSpacing(12)
        text=QVBoxLayout();text.setSpacing(3);lay.addLayout(text,1);text.addWidget(txt(kicker,"muted"))
        state=txt("A consultar…");state.setStyleSheet("font-size:18pt;font-weight:500;");text.addWidget(state)
        detail=txt("","muted");text.addWidget(detail);go=btn("Verificar",act,True);lay.addWidget(go);box.addWidget(card)
        return state,detail,go
    def updates_page(self):
        p=self.tab("Atualizações");self.upmode="check"
        self.upstate,self.upsince,self.upaction=self.state_band(p,"Pacotes Debian","#677baa",self.update_action)
        top=hrow(p);title=txt("Alterações propostas");title.setStyleSheet("font-size:14pt;font-weight:600;");top.addWidget(title,1)
        self.refresh=btn("Sincronizar índices",self.sync);top.addWidget(self.refresh)
        self.planhint=txt("Ainda não foi feita uma verificação nesta sessão.","muted");p.addWidget(self.planhint)
        self.plantext=plain();self.plantext.setPlaceholderText("Nenhum plano de atualização.");self.plantext.hide();p.addWidget(self.plantext,1)
        self.notes_pane=QWidget();n=QVBoxLayout(self.notes_pane);n.setContentsMargins(0,6,0,4);n.setSpacing(9)
        for key,val in [("O que é atualizado","Os pacotes Debian instalados. Não é feita uma atualização de versão da imagem Vetra."),("Antes de aplicar","O APT apresenta a lista de mudanças. Nenhum pacote será removido.")]:
            v=txt(key);v.setStyleSheet("font-weight:600;");n.addWidget(v);n.addWidget(txt(val,"muted"))
        n.addStretch();p.addWidget(self.notes_pane,1)
    def update_action(self):
        if self.upmode=="sync":self.sync()
        elif self.upmode=="apply" and self.upgrade_pending:self.confirm_latest(self.upgrade_pending)
        else:self.preview("upgrade")
    def recovery_page(self):
        p=self.tab("Recuperação");self.diagnosis=None
        self.healthstate,self.healthsince,self.healthact=self.state_band(p,"Integridade do sistema","#86769c",self.health_action)
        self.healthstate.setText("Ainda não verificado");self.healthsince.setText("O diagnóstico analisa o dpkg e as dependências sem alterar ficheiros.");self.healthact.setText("Executar diagnóstico")
        top=hrow(p);h=txt("Relatório");h.setStyleSheet("font-size:14pt;font-weight:600;");top.addWidget(h,1);top.addWidget(btn("Histórico APT",self.logs))
        self.report=plain();self.report.setAccessibleName("Relatório de diagnóstico e histórico APT");self.report.setPlaceholderText("Nenhum diagnóstico nesta sessão.");p.addWidget(self.report,1)
        bar=hrow(p);self.retry=btn("Repetir diagnóstico",self.audit);bar.addWidget(self.retry);self.retry.hide();bar.addStretch()
        bar.addWidget(btn("Cópias de ficheiros",lambda:sp.Popen(["vetra","backup"])))
        self.saved=btn("Exportar inventário",self.manifest);self.saved.setEnabled((STATE/"before-last.tsv").is_file());self.saved.setToolTip("Guarda versões; não é um ponto de restauro. Disponível após a primeira alteração.");bar.addWidget(self.saved)
    def health_action(self):
        if self.diagnosis is False:self.preview("repair")
        else:self.audit()
    def size_results(self):
        if self.mode!="store" or not hasattr(self,"tail"):return
        count=self.items.count();tiny=self.width()<605 or self.height()<310
        short=tiny and count<4;self.tail.setVisible(short)
        self.items.setMaximumHeight(max(40,56*count+4) if short else 16777215)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        small=self.width()<605 or self.height()<310
        for plate,quick in self.compact_groups:plate.setVisible(not small);quick.setVisible(small)
        self.modeinfo.setVisible(self.width()>=530);self.size_results()

    def manifest(self):
        src=STATE/"before-last.tsv"
        if not src.is_file():self.status.setText("Ainda não há uma operação que tenha guardado versões anteriores.");return
        dest,_=QFileDialog.getSaveFileName(self,"Exportar registo","versoes-anteriores.tsv","Texto (*.tsv)")
        if dest:
            try:Path(dest).write_bytes(src.read_bytes());self.status.setText("Registo de versões exportado.")
            except OSError as e:self.status.setText(str(e))

    def may_close(self):
        if self.busy_write:
            self.status.setText("Espera que a operação APT termine antes de fechar.");return False
        if self.proc:self.proc.kill();self.proc.waitForFinished(700)
        return True

    def run(self,args,on_ok,write=False,title="A consultar…",fail=None):
        if self.proc:return
        self.status.setText(title);self.spin.show();self.tabs.setEnabled(False);self.authorize.hide()
        p=QProcess(self);self.proc=p;self.busy_write=write;out=bytearray();err=bytearray()
        def ready():
            b=bytes(p.readAllStandardOutput());out.extend(b)
            if write and b.strip():
                last=b.decode(errors="replace").strip().splitlines()[-1];self.status.setText(last[:170])
                if len(out)>1000000:del out[:-500000]
        def errors():
            err.extend(bytes(p.readAllStandardError()))
            if len(err)>20000:del err[:-12000]
        def complete(code):
            if self.proc is not p:return
            ready();errors();self.proc=None;self.busy_write=False;self.tabs.setEnabled(True);self.spin.hide()
            sout=out.decode(errors="replace");serr=err.decode(errors="replace").strip()
            p.deleteLater()
            if code:
                msg=serr or sout.strip() or "Operação não executada."
                self.status.setText(msg.splitlines()[-1][:190]);self.report.setPlainText(msg)
                if fail:fail(msg)
                return
            try:
                self.status.setText("Concluído.");on_ok(sout if write else json.loads(sout))
            except (ValueError,OSError,KeyError) as e:self.status.setText("Não foi possível ler o resultado: "+str(e))
        p.readyReadStandardOutput.connect(ready);p.readyReadStandardError.connect(errors)
        p.finished.connect(lambda code,*_:complete(code))
        p.errorOccurred.connect(lambda e:complete(1) if e==QProcess.ProcessError.FailedToStart else None)
        p.start(args[0],args[1:])
    def read(self,cmd,callback,*args):
        self.run([sys.executable,"-B",WORKER,cmd,*args],callback)
    def load(self):
        def done(data):
            self.versions=data["installed"];self.apps=data["apps"];self.managed=set(data["managed"])
            if self.mode=="store":
                last=self.filter.currentData();self.filter.blockSignals(True)
                self.filter.clear();self.filter.addItem("Todas as categorias","");self.filter.addItem("Instaladas","installed")
                cats=sorted({r[2] for r in self.apps},key=lambda x:CATS.get(x,x))
                for cat in cats:self.filter.addItem(CATS.get(cat,cat.capitalize()),cat)
                self.filter.setCurrentIndex(max(0,self.filter.findData(last)));self.filter.blockSignals(False);self.fill()
                if not self.apps:self.status.setText("Catálogo indisponível. Sincroniza os índices Debian.")
            else:
                self.upgrade_pending=None;self.plantext.hide();self.notes_pane.show();self.planhint.setText("Ainda não há uma simulação válida para este estado dos pacotes.")
                self.upmode="check" if data["lists"] else "sync"
                self.upstate.setText("Pronto a verificar" if data["lists"] else "Índices em falta")
                self.upsince.setText("Nenhuma verificação nesta sessão." if data["lists"] else "Obtém a lista de versões disponíveis nos repositórios configurados.")
                self.upaction.setText("Verificar atualizações" if data["lists"] else "Sincronizar índices");self.refresh.setVisible(bool(data["lists"]))
                self.status.setText(f"{len(self.versions)} pacotes instalados." if self.versions else "Sem inventário dpkg nesta sessão.")
        self.read("catalog",done)
    def fill(self,*_):
        if self.mode!="store":return
        needle=self.search.text().strip().casefold();group=self.filter.currentData();self.items.clear()
        hits=[r for r in self.apps if (not group or (r[0] in self.versions if group=="installed" else r[2]==group)) and (not needle or needle in (r[0]+" "+r[1]).casefold())]
        pin=("inkscape","gimp","blender","vlc","audacity","krita","geany","keepassxc")
        hits.sort(key=lambda r:(0 if r[0]==needle else 1,pin.index(r[0]) if r[0] in pin else 99,r[0]))
        for r in hits[:180]:
            item=QListWidgetItem(display_name(r[0])+("   ·   Instalada" if r[0] in self.versions else ""));item.setData(ROLE,r);self.items.addItem(item)
        self.count.setText("1 aplicação" if len(hits)==1 else f"{len(hits):,} aplicações".replace(","," "));self.size_results()
        self.status.setText("As primeiras 180 · pesquisa para ver mais." if len(hits)>180 else "Catálogo local.")
        if hits:self.items.setCurrentRow(0)
        else:self.detail(None)
    def detail(self,item,*_):
        self.action.setEnabled(False)
        if not item:
            self.title.setText("Sem resultados");self.desc.clear();self.category.clear();self.meta.clear();self.more.setEnabled(False);self.compact_more.setEnabled(False);self.compact_go.setEnabled(False)
            return
        n,d,c,v,s,sz=item.data(ROLE);self.title.setText(display_name(n));self.title.setToolTip(n);self.desc.setText(d);self.desc.setToolTip(d);self.more.setEnabled(True)
        installed=self.versions.get(n);self.category.setText("Debian   /   "+CATS.get(c,c.capitalize()))
        self.meta.setText(f"v{v}    ·    {s/1048576:.1f} MiB"+("    ·    Instalada" if installed else ""))
        self.plate.mode="rose" if c in ("video","sound") else "blue" if c in ("net","web","devel") else "ink";self.plate.update()
        self.action.setText("Remover" if n in self.managed else ("Já instalada" if installed else "Rever instalação"))
        self.action.setEnabled(not installed or n in self.managed);self.compact_go.setText(self.action.text());self.compact_go.setEnabled(self.action.isEnabled());self.compact_more.setEnabled(True)
    def apply_selection(self):
        item=self.items.currentItem()
        if item:
            n=item.data(ROLE)[0];self.preview("remove" if n in self.versions else "install",n)
    def preview(self,action,pkg=""):
        self.latest=None
        if action=="upgrade":self.upgrade_pending=None
        def done(p):
            self.latest=(action,pkg,p);out=p["summary"]
            if action=="upgrade" and self.mode!="store":
                count=len({l.split()[1] for l in p["changes"] if l.startswith(("Inst ","Conf "))})
                self.upgrade_pending=(action,pkg,p) if count else None
                self.upmode="apply" if count else "check";self.upstate.setText(("1 pacote com alterações" if count==1 else f"{count} pacotes com alterações") if count else "Sem alterações propostas")
                self.upsince.setText("Verificado às "+datetime.now().astimezone().strftime("%H:%M")+" · índices locais");self.upaction.setText("Rever e aplicar" if count else "Verificar novamente")
                self.refresh.show();self.plantext.setPlainText(out);self.plantext.show();self.notes_pane.hide();self.planhint.setText("Resultado da simulação APT. Nenhuma alteração foi aplicada.")
            if action=="repair":self.report.setPlainText(out)
            if not p["changes"]:self.status.setText("O APT não propõe alterações.");return
            self.status.setText("Plano pronto para revisão.")
            if action!="upgrade":self.confirm_latest()
        self.read("plan",done,action,pkg)
    def confirm_latest(self,proposal=None):
        proposal=proposal or self.latest
        if not proposal:return
        action,pkg,p=proposal
        title={"install":"Instalar","remove":"Remover","upgrade":"Atualizar","repair":"Reparar"}[action]
        lines=p["changes"];visible=[l for l in lines if not l.startswith("Conf ")] or lines
        sample="\n".join(visible[:6]);suffix="\n… (ver detalhes)" if len(visible)>6 else ""
        if ask(self,title+" pacotes",title+" "+(pkg or "os pacotes propostos")+"?\n\n"+sample+suffix+"\n\n"+self.modeinfo.text(),p["summary"]):
            self.write(action,pkg,p["seal"])
    def sync(self):
        if ask(self,"Sincronizar índices","Procurar metadados novos nos repositórios APT configurados? Não instala aplicações."):
            self.write("sync","","")
    def write(self,action,pkg,seal):
        if not target():self.status.setText("Esta operação só é permitida num sistema Vetra.");return
        self.admin_args=[action,pkg,seal];self.latest=None
        def denied(msg):
            if "sudo:" in msg and ("password" in msg.lower() or "senha" in msg.lower() or "passe" in msg.lower() or "terminal" in msg.lower()):
                self.status.setText("É necessária a autorização de um administrador.");self.authorize.show()
        def done(_):
            self.admin_args=None
            if action=="sync" and self.mode!="store":self.upgrade_pending=None;self.upmode="check";self.preview("upgrade")
            else:self.load()
        cmd=[ADMIN,*self.admin_args]
        if os.geteuid()!=0:cmd=["/usr/bin/sudo","-n","--",*cmd]
        self.run(cmd,done,True,"A aguardar o APT…",denied)
    def use_terminal(self):
        if self.admin_args:
            sp.Popen(["vetra","terminal","pacotes",*self.admin_args]);self.authorize.hide()
            self.status.setText("Autoriza no terminal do sistema. No fim, reabre a loja para consultar o estado.")
    def audit(self):
        def done(d):
            self.diagnosis=d["state"]!="issues";self.healthstate.setText("Verificação parcial" if self.diagnosis else "Requer atenção")
            clock=datetime.now().astimezone().strftime("%H:%M")
            note=("Avisos ou restrições de acesso; consulta o relatório." if d["restricted"] else "dpkg consultado; APT em simulação de leitura.") if self.diagnosis else "Inconsistências reportadas pelo dpkg ou pelo APT."
            self.healthsince.setText(clock+" · "+note)
            self.healthact.setText("Verificar novamente" if self.diagnosis else "Rever reparação");self.retry.setVisible(not self.diagnosis)
            self.report.setPlainText("dpkg --audit\n"+d["audit"]+"\n\nAPT\n"+d["apt"])
            self.status.setText("Verificação de leitura, não certifica o sistema completo." if self.diagnosis else "O diagnóstico encontrou um problema. Consulta o relatório.")
        self.read("check",done)
    def logs(self):self.read("journal",lambda d:self.report.setPlainText(d["text"]))

def mount(owner,column,mode):
    w=Software(owner,mode);column.addWidget(w,1);return w
