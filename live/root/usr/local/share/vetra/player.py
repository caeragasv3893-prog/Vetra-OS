"""Local media queue with native Qt audio/video playback; no library scanning."""
from pathlib import Path

def wave_info(p):
    """Cheap format metadata while enqueueing local PCM. Never read sample frames."""
    if p.suffix.casefold() not in (".wav",".wave"):return "",0
    import wave
    try:
        with wave.open(str(p),"rb") as f:
            rate,channels=f.getframerate(),f.getnchannels()
            if rate<=0:return "",0
            return f"{rate/1000:g} kHz   ·   {f.getsampwidth()*8} bits   ·   "+({1:"Mono",2:"Estéreo"}.get(channels,f"{channels} canais")),int(f.getnframes()*1000/rate)
    except (OSError,ValueError,EOFError,wave.Error):return "",0

from PyQt6.QtCore import Qt,QSize,QRect,QSignalBlocker,QTimer,QUrl
from PyQt6.QtGui import QColor,QFont,QPalette
from PyQt6.QtWidgets import (QFileDialog,QHBoxLayout,QListWidget,QListWidgetItem,QSlider,QWidget,QStackedWidget,
                             QVBoxLayout,QFrame,QStyledItemDelegate,QStyle,QStyleOptionViewItem)
from PyQt6.QtMultimedia import QAudioOutput,QMediaPlayer,QMediaMetaData
from PyQt6.QtMultimediaWidgets import QVideoWidget
from app_surfaces import Sleeve,apply_desk,Elided,text


def stamp(ms):
    sec=max(0,ms)//1000
    return (f"{sec//3600}:{(sec//60)%60:02}:{sec%60:02}" if sec>=3600 else f"{sec//60}:{sec%60:02}")


class Tracks(QStyledItemDelegate):
    def sizeHint(self,option,index): return QSize(95,54)
    def paint(self,p,option,index):
        op=QStyleOptionViewItem(option);self.initStyleOption(op,index)
        title=Path(index.data(Qt.ItemDataRole.UserRole));op.text="";op.icon=type(op.icon)()
        op.widget.style().drawControl(QStyle.ControlElement.CE_ItemViewItem,op,p,op.widget)
        r=op.rect;pal=op.palette; ink=pal.color(QPalette.ColorRole.Text);secondary=pal.color(QPalette.ColorRole.PlaceholderText)
        p.save();p.setPen(secondary);f=QFont(op.font);f.setPointSizeF(8.5);p.setFont(f)
        p.drawText(r.adjusted(9,0,0,0),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,f"{index.row()+1:02}")
        start=r.x()+37;length=max(1,r.width()-89)
        f=QFont(op.font);f.setWeight(QFont.Weight.DemiBold if op.state&QStyle.StateFlag.State_Selected else QFont.Weight.Medium)
        p.setFont(f);p.setPen(ink);name=p.fontMetrics().elidedText(index.data() or title.stem,Qt.TextElideMode.ElideRight,length)
        p.drawText(QRect(start,r.y()+7,length,21),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,name)
        f.setPointSizeF(8.5);f.setWeight(QFont.Weight.Normal);p.setFont(f);p.setPen(secondary)
        sub=index.data(int(Qt.ItemDataRole.UserRole)+1) or title.suffix[1:].upper()
        p.drawText(QRect(start,r.y()+28,length,18),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,p.fontMetrics().elidedText(sub,Qt.TextElideMode.ElideRight,length))
        end=index.data(int(Qt.ItemDataRole.UserRole)+2)
        if end:p.drawText(QRect(r.right()-45,r.y(),38,r.height()),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,stamp(int(end)))
        p.restore()


def start():
    from __main__ import column,row,button,win,shortcut,args,HOME
    from art import icon
    import data
    apply_desk(win)
    column.setContentsMargins(17,8,17,14);column.setSpacing(12)
    viewport=QWidget()
    panels=QHBoxLayout(viewport);panels.setContentsMargins(0,0,0,0);panels.setSpacing(13)
    video=QVideoWidget(viewport);video.setMinimumSize(120,72)
    stage=QStackedWidget()
    audio_card=Sleeve()
    stack=QVBoxLayout(audio_card);stack.setContentsMargins(22,18,22,22);stack.setSpacing(4)
    top=QHBoxLayout();stack.addLayout(top)
    state=text("EM ESPERA","micro");count=text("","micro");top.addWidget(state);top.addStretch();top.addWidget(count)
    for widget in (state,count):widget.setStyleSheet("color:#e6e5f1;background:transparent;font-size:8pt;font-weight:600;")
    stack.addStretch()
    track_title=Elided("A tua música");track_title.setStyleSheet("font-size:29pt;font-weight:500;color:#ffffff;background:transparent;")
    track_meta=Elided("Adiciona um ficheiro para começar.","detail")
    track_meta.setStyleSheet("font-size:10pt;color:#d4d4e4;background:transparent;")
    stack.addWidget(track_title);stack.addWidget(track_meta)
    stage.addWidget(audio_card);stage.addWidget(video);panels.addWidget(stage,7)
    tray=QFrame();tray.setObjectName("queueTray");tray.setMinimumWidth(128)
    right=QVBoxLayout(tray);right.setContentsMargins(12,13,12,10);right.setSpacing(9)
    headline=QHBoxLayout();headline.addWidget(text("Fila","section"));headline.addStretch()
    queue_count=text("00","detail");headline.addWidget(queue_count);right.addLayout(headline)
    queue=QListWidget();queue.setObjectName("mediaQueue");queue.setItemDelegate(Tracks(queue))
    queue.setAccessibleName("Fila de reprodução");queue.setSpacing(1);right.addWidget(queue,1)
    panels.addWidget(tray,4);column.addWidget(viewport,1)
    player=QMediaPlayer(video);audio=QAudioOutput(video)
    player.setAudioOutput(audio);player.setVideoOutput(video)
    bar=row();bar.setSpacing(5)
    elapsed=text("0:00","detail");elapsed.setMinimumWidth(32)
    seek=QSlider(Qt.Orientation.Horizontal); seek.setObjectName("mediaSeek")
    seek.setAccessibleName("Posição da reprodução"); seek.setRange(0,0)
    duration=text("0:00","detail")
    error_line=text("","detail");error_line.setWordWrap(True);column.addWidget(error_line);error_line.hide()
    def tool(title,mark,call):
        b=button("",call,mark);b.setToolTip(title);b.setAccessibleName(title);b.setObjectName("deskTool");b.setFixedSize(33,32);b.setIconSize(QSize(16,16));return b
    def load(i):
        if not 0<=i<queue.count(): return
        with QSignalBlocker(queue): queue.setCurrentRow(i)
        path=Path(queue.item(i).data(Qt.ItemDataRole.UserRole))
        stage.setCurrentWidget(audio_card);audio_card.setTrack(path.name);error_line.hide()
        track_title.setText(path.stem);track_meta.setText(queue.item(i).data(int(Qt.ItemDataRole.UserRole)+3) or path.suffix[1:].upper())
        player.setSource(QUrl.fromLocalFile(str(path)));player.play()
        win.setWindowTitle("Multimédia · "+path.name)
        try:data.remember(path,"media")
        except OSError:pass
        sync()
    def append(paths):
        was_empty=queue.count()==0
        for path in paths:
            p=Path(path).absolute()
            if not p.is_file(): continue
            item=QListWidgetItem(p.stem)
            item.setData(Qt.ItemDataRole.UserRole,str(p));item.setToolTip(str(p))
            summary,ms=wave_info(p)
            if ms:item.setData(int(Qt.ItemDataRole.UserRole)+2,ms)
            if summary:item.setData(int(Qt.ItemDataRole.UserRole)+3,summary)
            queue.addItem(item)
        if was_empty and queue.count(): load(0)
        else: sync()
    def choose():
        names=QFileDialog.getOpenFileNames(win,"Adicionar à fila",str(HOME),
            "Multimédia (*.wav *.mp3 *.m4a *.aac *.flac *.ogg *.opus *.mp4 *.mkv *.webm *.mov *.avi);;Todos (*)")[0]
        if names: append(names)
    def play_pause():
        if player.playbackState()==QMediaPlayer.PlaybackState.PlayingState: player.pause()
        elif queue.count(): player.play()
    def sync(*_):
        i=queue.currentRow();playing=player.playbackState()==QMediaPlayer.PlaybackState.PlayingState
        previous.setEnabled(i>0);after.setEnabled(0<=i<queue.count()-1);play.setEnabled(i>=0)
        play.setIcon(icon("pause" if playing else "play"))
        play.setToolTip("Pausa · Espaço" if playing else "Reproduzir · Espaço");play.setAccessibleName("Pausa" if playing else "Reproduzir")
        state.setText("A REPRODUZIR" if playing else ("EM PAUSA" if player.playbackState()==QMediaPlayer.PlaybackState.PausedState else "EM ESPERA"))
        count.setText(f"{i+1:02} / {queue.count():02}" if i>=0 else "");queue_count.setText(f"{queue.count():02}")
        if not seek.isSliderDown():
            with QSignalBlocker(seek): seek.setValue(min(seek.maximum(),player.position()//1000))
        elapsed.setText(stamp(player.position()));duration.setText(stamp(player.duration()))
    previous=tool("Faixa anterior","back",lambda:load(queue.currentRow()-1));bar.addWidget(previous)
    play=tool("Reproduzir","play",play_pause);play.setObjectName("transport");play.setFixedSize(41,40);bar.addWidget(play)
    after=tool("Faixa seguinte","next",lambda:load(queue.currentRow()+1));bar.addWidget(after)
    bar.addSpacing(6);bar.addWidget(elapsed);bar.addWidget(seek,1);bar.addWidget(duration);bar.addSpacing(9)
    mute=tool("Silenciar","audio",lambda:audio.setMuted(not audio.isMuted()))
    mute.setCheckable(True); audio.mutedChanged.connect(mute.setChecked);bar.addWidget(mute)
    volume=QSlider(Qt.Orientation.Horizontal);volume.setObjectName("mediaVolume")
    volume.setAccessibleName("Volume");volume.setRange(0,100);volume.setFixedWidth(65)
    volume.setValue(round(audio.volume()*100));volume.valueChanged.connect(lambda value:audio.setVolume(value/100))
    bar.addWidget(volume)
    add=tool("Adicionar à fila · Ctrl+O","add",choose);headline.addWidget(add)
    queue.currentRowChanged.connect(load)
    player.hasVideoChanged.connect(lambda present:stage.setCurrentWidget(video if present else audio_card))
    def metadata(*_):
        if queue.currentRow()<0:return
        item=queue.currentItem();p=Path(item.data(Qt.ItemDataRole.UserRole));meta=player.metaData()
        title=meta.stringValue(QMediaMetaData.Key.Title) or p.stem;artist=meta.stringValue(QMediaMetaData.Key.ContributingArtist)
        album=meta.stringValue(QMediaMetaData.Key.AlbumTitle);codec=meta.stringValue(QMediaMetaData.Key.AudioCodec)
        ext=p.suffix[1:].upper()
        # The WAV backend labels its codec “Wave”; don't duplicate WAV / Wave.
        if codec and codec.casefold() in ({ext.casefold(),"wave"} if ext=="WAV" else {ext.casefold()}):codec=""
        props=[v for v in (artist,album,ext,item.data(int(Qt.ItemDataRole.UserRole)+3) or codec) if v]
        track_title.setText(title);track_meta.setText("  ·  ".join(dict.fromkeys(props)));item.setText(title)
        item.setData(int(Qt.ItemDataRole.UserRole)+1,artist or p.suffix[1:].upper())
        if player.duration():item.setData(int(Qt.ItemDataRole.UserRole)+2,player.duration())
        audio_card.setCover(meta.value(QMediaMetaData.Key.CoverArtImage))
    def issue(*_):
        error_line.setText("Não foi possível reproduzir: "+player.errorString());error_line.show()
    player.metaDataChanged.connect(metadata)
    player.mediaStatusChanged.connect(lambda st:load(queue.currentRow()+1) if st==QMediaPlayer.MediaStatus.EndOfMedia and queue.currentRow()+1<queue.count() else None)
    player.durationChanged.connect(lambda n:(seek.setRange(0,min(2**31-1,max(0,n)//1000)),sync(),metadata()))
    player.seekableChanged.connect(seek.setEnabled);seek.setEnabled(False);seek.valueChanged.connect(lambda value: player.setPosition(value*1000))
    player.positionChanged.connect(sync);player.playbackStateChanged.connect(sync);player.errorOccurred.connect(issue)
    shortcut("Ctrl+O",choose);shortcut("Space",play_pause)
    shortcut("Ctrl+Right",lambda:load(queue.currentRow()+1));shortcut("Ctrl+Left",lambda:load(queue.currentRow()-1))
    from music_link import publish
    transport,covers=publish(win,player,queue,load)
    def finish(): transport.stop();player.stop();covers.cleanup();return True
    win.on_close=finish;sync()
    if args: QTimer.singleShot(0,lambda:append(args))
