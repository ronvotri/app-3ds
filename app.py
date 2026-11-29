"""3DS AI Movie Converter: private localhost UI and sequential conversion queue."""
from __future__ import annotations
import base64, copy, json, os, queue, re, secrets, shutil, subprocess, sys, threading, time, uuid, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import engine

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'; DATA.mkdir(exist_ok=True)
TOKEN=secrets.token_urlsafe(32)
STATE_FILE=DATA/'queue.json'
LOCK=threading.RLock(); RUNNING=False; STOP=threading.Event(); ACTIVE=None; DIALOG=threading.Lock(); SERVER=None

def config():
    try: obj=json.loads((DATA/'config.json').read_text(encoding='utf-8-sig'))
    except (OSError,ValueError): obj={}
    if not isinstance(obj,dict): obj={}
    return obj

def discover():
    c=config(); exe='.exe' if os.name=='nt' else ''
    def program(name):
        p=c.get(name,'')
        if p and Path(p).is_file(): return str(Path(p).resolve())
        direct=ROOT/'tools'/'ffmpeg'/('bin' if (ROOT/'tools'/'ffmpeg'/'bin').exists() else '')/(name+exe)
        if direct.is_file(): return str(direct)
        return shutil.which(name)
    n=c.get('nunif',''); p=c.get('python','')
    return {'ffmpeg':program('ffmpeg'),'ffprobe':program('ffprobe'),'nunif':str(Path(n).resolve()) if n and (Path(n)/'iw3').is_dir() else None,'python':str(Path(p).resolve()) if p and Path(p).is_file() else None}

DEFAULT={'mode':'ai','preset':'custom','profile':'new','depth':1.5,'model':'Any_V2_S','device':'auto','low_vram':False,'fps':24,'crf':20,'fit':'pad','swap':False,'audio':0,'preview':False,'subtitle':''}
try:
    JOBS=json.loads(STATE_FILE.read_text(encoding='utf-8'))
    if not isinstance(JOBS,list): JOBS=[]
    for j in JOBS:
        j.setdefault('preset','custom')
        if j.get('status')=='running': j.update(status='queued',phase='Chờ chạy lại',progress=0)
except (OSError,ValueError,TypeError): JOBS=[]

def save():
    with LOCK:
        tmp=STATE_FILE.with_suffix('.tmp'); tmp.write_text(json.dumps(JOBS,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,STATE_FILE)

def job_by(id):
    return next((j for j in JOBS if j['id']==id),None)

def update(j,**changes):
    with LOCK: j.update(changes)

def stop_process(p):
    if p.poll() is not None: return
    try:
        if os.name=='nt': subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10,**engine.hidden())
        else: p.terminate()
    except (OSError,subprocess.TimeoutExpired): pass
    try: p.wait(timeout=4)
    except subprocess.TimeoutExpired: p.kill(); p.wait()

def runner(job,cmd,cwd,phase,duration):
    global ACTIVE
    if STOP.is_set(): raise engine.Cancelled()
    update(job,phase=phase,progress=0)
    log=DATA/(job['id']+'.log')
    env=os.environ.copy(); env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8',PYTHONUNBUFFERED='1')
    with log.open('a',encoding='utf-8') as f:
        f.write('\n--- '+phase+' ---\n'+subprocess.list2cmdline(cmd)+'\n'); f.flush()
        p=subprocess.Popen(cmd,cwd=str(cwd),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,encoding='utf-8',errors='replace',env=env,**engine.hidden()); ACTIVE=p
        lines=queue.Queue()
        def read():
            try:
                for line in p.stdout: lines.put(line)
            finally: lines.put(None)
        t=threading.Thread(target=read,daemon=True); t.start(); done=False; tail=[]
        try:
            while not done:
                if STOP.is_set(): stop_process(p); raise engine.Cancelled()
                try: line=lines.get(timeout=.15)
                except queue.Empty: continue
                if line is None: done=True; break
                f.write(line); f.flush(); text=line.strip()
                if not text: continue
                tail=(tail+[text])[-12:]
                if text.startswith('out_time_us=') and duration>0:
                    try: update(job,progress=min(99,round(int(text.split('=')[1])/1e6/duration*100,1)))
                    except ValueError: pass
                elif phase.startswith('AI'):
                    m=re.search(r'(\d{1,3})%\|',text)
                    if m: update(job,progress=min(99,int(m.group(1))),detail=text[-200:])
                    else: update(job,detail=text[-200:])
            rc=p.wait()
            if STOP.is_set(): raise engine.Cancelled()
            if rc: raise RuntimeError(f'{phase}: lỗi {rc}. '+ '\n'.join(tail[-6:]))
            update(job,progress=100)
        finally:
            if p.poll() is None: stop_process(p)
            ACTIVE=None

def worker():
    global RUNNING
    try:
        while not STOP.is_set():
            with LOCK:
                j=next((x for x in JOBS if x['status']=='queued'),None)
                if j is None: break
                j.update(status='running',phase='Đang kiểm tra',progress=0,detail='',error='',result=None); save()
                work=copy.deepcopy(j)
            try:
                tools=discover()
                if not tools['ffmpeg'] or not tools['ffprobe']: raise RuntimeError('Thiếu FFmpeg/FFprobe. Chạy SETUP.bat.')
                res=engine.convert(work,tools,lambda *args:runner(j,*args),lambda ph,msg:update(j,detail=msg))
                update(j,status='done',phase='Hoàn tất' if res['fat32'] else 'File vượt FAT32',progress=100,result=res)
            except engine.Cancelled: update(j,status='cancelled',phase='Đã dừng',error='')
            except Exception as ex: update(j,status='error',phase='Lỗi',error=str(ex)[-2200:])
            finally: save()
    finally:
        with LOCK: RUNNING=False; save()

def native_dialog(kind):
    if os.name!='nt': raise RuntimeError('Hộp thoại chỉ có trên Windows. Dán đường dẫn để thử trên hệ khác.')
    if not DIALOG.acquire(blocking=False): raise RuntimeError('Đang có hộp thoại mở.')
    try:
        if kind=='folder':
            body="$d=New-Object System.Windows.Forms.FolderBrowserDialog; if($d.ShowDialog() -eq 'OK'){ $d.SelectedPath | ConvertTo-Json -Compress }"
        else:
            filt='Video|*.mp4;*.mkv;*.avi;*.mov;*.m4v;*.webm;*.ts;*.mts;*.m2ts;*.mpg;*.mpeg;*.wmv' if kind=='video' else 'Subtitle|*.srt;*.ass;*.ssa'
            body=f"$d=New-Object System.Windows.Forms.OpenFileDialog; $d.Filter='{filt}'; $d.Multiselect=${'true' if kind=='video' else 'false'}; if($d.ShowDialog() -eq 'OK'){{ ConvertTo-Json -InputObject @($d.FileNames) -Compress }}"
        script="[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false); Add-Type -AssemblyName System.Windows.Forms; "+body
        encoded=base64.b64encode(script.encode('utf-16-le')).decode('ascii')
        p=subprocess.run(['powershell.exe','-NoProfile','-STA','-EncodedCommand',encoded],capture_output=True,encoding='utf-8',errors='replace',timeout=600,**engine.hidden())
        if p.returncode: raise RuntimeError(p.stderr[-400:])
        return json.loads(p.stdout) if p.stdout.strip() else ([] if kind!='folder' else '')
    finally: DIALOG.release()

def add_files(paths):
    if not isinstance(paths,list) or len(paths)>200: raise ValueError('Tối đa 200 đường dẫn mỗi lượt thêm.')
    tools=discover(); probe=tools['ffprobe']; added=0; errors=[]
    for path in paths:
        p=Path(str(path).strip().strip('"')).expanduser().resolve()
        if not p.is_file() or p.suffix.lower() not in engine.VIDEO_EXT: errors.append(p.name+': không phải file phim'); continue
        with LOCK:
            if any(j['path']==str(p) and j['status'] in ('queued','running') for j in JOBS): continue
        try:
            info=engine.video_info(probe,p) if probe else {'audio':[],'duration':0,'stereo':''}
            job={**DEFAULT,'id':uuid.uuid4().hex[:12],'path':str(p),'name':p.name,'output':str(p.parent),'subtitle':engine.find_subtitle(p),'info':info,'status':'queued','phase':'Đang chờ','progress':0,'detail':'','result':None,'error':''}
            # Do not guess Full vs Half SBS from a name or stereo metadata: user explicitly selects it.
            if info.get('stereo'): job['detail']='Có metadata 3D — hãy chọn đúng Full/Half SBS nếu phim đã là 3D.'
            with LOCK: JOBS.append(job); added+=1
        except Exception as ex: errors.append(f'{p.name}: {ex}')
    save(); return {'added':added,'errors':errors}

def edit_job(j,changes):
    if not j or j['status']=='running': raise ValueError('Không thể sửa phim đang chạy.')
    allowed=set(DEFAULT)|{'output'}
    patch={k:v for k,v in changes.items() if k in allowed}
    candidate={**j,**patch}; engine.validate(candidate); j.update(patch); save()

def action(data):
    global RUNNING
    a=data.get('action'); id=data.get('id'); j=job_by(id)
    if a=='pick': return {'paths':native_dialog(data.get('kind'))}
    if a=='add': return add_files(data.get('paths',[]))
    if a=='edit':
        with LOCK: edit_job(j,data.get('changes',{}))
    elif a=='apply_all':
        with LOCK:
            for item in JOBS:
                if item['status']=='queued': edit_job(item,data.get('changes',{}))
    elif a=='start':
        with LOCK:
            if RUNNING: return {'ok':True}
            if not any(x['status']=='queued' for x in JOBS): raise ValueError('Chưa có phim đang chờ.')
            STOP.clear(); RUNNING=True; threading.Thread(target=worker,daemon=True).start()
    elif a=='stop': STOP.set()
    elif a=='retry':
        with LOCK:
            if not j or j['status']=='running': raise ValueError('Không thể chạy lại.')
            j.update(status='queued',phase='Đang chờ',progress=0,error='',detail='',result=None); save()
    elif a=='remove':
        with LOCK:
            if j and j['status']!='running': JOBS.remove(j); save()
    elif a=='open':
        if not j: raise ValueError('Không tìm thấy phim.')
        path=j.get('output') or str(Path(j['path']).parent)
        if os.name=='nt': os.startfile(path)
        else: raise RuntimeError('Chỉ hỗ trợ Windows.')
    elif a=='log':
        if not j: raise ValueError('Không tìm thấy phim.')
        p=DATA/(j['id']+'.log'); return {'log':p.read_text(encoding='utf-8',errors='replace')[-24000:] if p.exists() else 'Chưa có nhật ký.'}
    elif a=='shutdown':
        STOP.set()
        threading.Thread(target=SERVER.shutdown,daemon=True).start()
    else: raise ValueError('Lệnh không hợp lệ.')
    return {'ok':True}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def valid_host(self): return self.headers.get('Host','')==f'127.0.0.1:{SERVER.server_port}'
    def auth(self): return self.valid_host() and secrets.compare_digest(self.headers.get('X-Token',''),TOKEN)
    def reply(self,code,data,ctype='application/json; charset=utf-8'):
        b=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode('utf-8')
        self.send_response(code); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(b))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Frame-Options','DENY'); self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        url=urlsplit(self.path)
        if not self.valid_host(): return self.reply(403,{'error':'Host không hợp lệ'})
        if url.path=='/' and url.query=='token='+TOKEN:
            html=(ROOT/'ui.html').read_text(encoding='utf-8').replace('__SESSION_TOKEN__',TOKEN); return self.reply(200,html.encode('utf-8'),'text/html; charset=utf-8')
        if url.path=='/api/state' and self.auth():
            with LOCK: return self.reply(200,{'jobs':copy.deepcopy(JOBS),'running':RUNNING,'tools':{k:bool(v) for k,v in discover().items()}})
        return self.reply(403,{'error':'Phiên không hợp lệ. Mở lại START.bat.'})
    def do_POST(self):
        if self.path!='/api/action' or not self.auth() or self.headers.get('Origin') not in (None,f'http://127.0.0.1:{SERVER.server_port}'): return self.reply(403,{'error':'Phiên không hợp lệ'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=1048576: raise ValueError('Dữ liệu quá lớn.')
            data=json.loads(self.rfile.read(n)); self.reply(200,action(data))
        except Exception as e: self.reply(400,{'error':str(e)})

def main():
    global SERVER
    SERVER=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    url=f'http://127.0.0.1:{SERVER.server_port}/?token={TOKEN}'
    print('3DS AI Movie Converter v0.1.0'); print('Giu cua so nay mo trong khi convert.'); print(url,flush=True)
    if '--no-browser' not in sys.argv: webbrowser.open(url)
    try: SERVER.serve_forever()
    except KeyboardInterrupt: STOP.set()
    finally:
        STOP.set()
        if ACTIVE: stop_process(ACTIVE)
        SERVER.server_close()
if __name__=='__main__': main()
