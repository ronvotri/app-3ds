"""Local video pipeline. No third-party Python imports; iw3 runs as a subprocess."""
from __future__ import annotations
import json, os, re, shutil, subprocess, tempfile, time
from pathlib import Path
from fractions import Fraction

FAT32_MAX = 4294967295
VIDEO_EXT = {'.mp4','.mkv','.avi','.mov','.m4v','.webm','.ts','.mts','.m2ts','.mpg','.mpeg','.wmv'}

class Cancelled(Exception): pass

def ffprobe(probe, path):
    p=subprocess.run([str(probe),'-v','error','-show_format','-show_streams','-of','json',str(path)], capture_output=True, encoding='utf-8',errors='replace',timeout=45, **hidden())
    if p.returncode: raise RuntimeError(p.stderr.strip() or 'FFprobe không đọc được video.')
    return json.loads(p.stdout)

def hidden():
    return {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}

def video_info(probe, path):
    info=ffprobe(probe,path)
    vid=next((x for x in info.get('streams',[]) if x.get('codec_type')=='video' and not x.get('disposition',{}).get('attached_pic')),None)
    if not vid: raise ValueError('Không có luồng video.')
    audio=[]
    for i,s in enumerate(x for x in info.get('streams',[]) if x.get('codec_type')=='audio'):
        tags=s.get('tags',{}); audio.append({'index':i,'label':f"#{i+1} · {tags.get('language','?')} · {tags.get('title',s.get('codec_name','audio'))}"})
    try: duration=float(info.get('format',{}).get('duration') or vid.get('duration') or 0)
    except ValueError: duration=0
    stereo=vid.get('tags',{}).get('stereo_mode','')
    for side in vid.get('side_data_list',[]):
        if 'Stereo 3D' in side.get('side_data_type','') and not stereo:
            stereo=side.get('type','')
    return {'duration':duration,'width':vid['width'],'height':vid['height'],'fps':vid.get('avg_frame_rate','0/0'),'video_index':vid['index'],'audio':audio,'stereo':stereo}

def find_subtitle(path):
    p=Path(path)
    for ext in ['.vi.srt','.vie.srt','.srt','.vi.ass','.ass','.en.srt']:
        f=p.with_name(p.stem+ext)
        if f.is_file(): return str(f)
    return ''

def rate(fps, limit):
    try: r=Fraction(fps)
    except (ValueError,ZeroDivisionError): r=Fraction(limit)
    if r<=0: r=Fraction(limit)
    r=min(r,Fraction(limit)); return f'{r.numerator}/{r.denominator}'

def num(value, lo, hi):
    v=float(value)
    if not lo<=v<=hi: raise ValueError(f'Giá trị ngoài khoảng {lo}–{hi}.')
    return v

def validate(job):
    p=Path(job['path'])
    if not p.is_file() or p.suffix.lower() not in VIDEO_EXT: raise ValueError('Tệp phim không tồn tại hoặc không được hỗ trợ.')
    if job.get('mode') not in ('ai','full','half'): raise ValueError('Chế độ không hợp lệ.')
    if job.get('profile') not in ('new','old'): raise ValueError('Thiết bị không hợp lệ.')
    num(job.get('depth',1.5),0.3,3)
    if int(job.get('fps',24)) not in (24,30): raise ValueError('Chỉ hỗ trợ giới hạn 24/30 fps.')
    num(job.get('crf',20),14,28)
    if job.get('fit','pad') not in ('pad','crop'): raise ValueError('Cách khớp khung hình không hợp lệ.')
    if job.get('device','auto') not in ('auto','cpu','gpu'): raise ValueError('Thiết bị AI không hợp lệ.')
    if job.get('preset','custom') not in ('custom','anime','live'): raise ValueError('Preset AI không hợp lệ.')
    if job.get('model','Any_V2_S') not in ('Any_V2_S','Any_S','ZoeD_Any_N','VDA_Stream_S'): raise ValueError('Mô hình không hợp lệ.')
    sub=job.get('subtitle','')
    if sub and (not Path(sub).is_file() or Path(sub).suffix.lower() not in ('.srt','.ass','.ssa')): raise ValueError('Phụ đề cần là SRT hoặc ASS/SSA 2D.')
    if not Path(job['output']).is_dir(): raise ValueError('Chọn thư mục xuất hợp lệ.')

def unique_output(folder, source, preview=False):
    base=Path(source).stem + ('_3DS_3D_TEST' if preview else '_3DS_3D')
    out=Path(folder)/(base+'.mkv'); i=2
    while out.exists():
        out=Path(folder)/(f'{base}_{i}.mkv'); i+=1
    return out

def iw3_command(python, source, output, job, fps):
    preset=job.get('preset','custom')
    cmd=[str(python),'-u','-m','iw3','-i',str(source),'-o',str(output), '--depth-model',job.get('model','Any_V2_S'), '--divergence',str(job.get('depth',1.5)), '--convergence','0.5' if preset=='custom' else '0.25', '--max-fps',str(float(Fraction(fps))), '--video-format','mp4','--video-codec','libx264','--crf','18','--preset','fast','--yes']
    if preset in ('anime','live'):
        cmd+=['--method','mlbw_l2s','--stereo-width','800','--resolution','384' if preset=='anime' else '256','--limit-resolution']
    # Streaming depth models handle temporal consistency internally.
    if preset!='anime' and job.get('model')!='VDA_Stream_S':
        cmd+=['--ema-normalize']
        if preset=='live': cmd+=['--ema-decay','0.9','--ema-buffer','30']
    if job.get('device')=='cpu': cmd+=['--gpu','-1']
    elif job.get('device')=='gpu': cmd+=['--gpu','0']
    if job.get('low_vram'): cmd+=['--low-vram']
    return cmd

def build_filter(index, mode, w,h,fps,fit,subtitle,swap):
    # Explicit pixel dimensions, preserving each eye's source aspect ratio.
    scale=f'scale={w}:{h}:force_original_aspect_ratio={"decrease" if fit=="pad" else "increase"}:force_divisible_by=2'
    fit_filter=f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black' if fit=='pad' else f'crop={w}:{h}'
    normal=f'setsar=1,{scale},{fit_filter},setsar=1'
    if mode=='half': normal='scale=iw*2:ih,'+normal
    # Burn the same subtitle independently into both eyes, at screen depth.
    if subtitle: normal+=",subtitles=filename=subtitle.srt:force_style='FontName=Arial,FontSize=20,Outline=1.5,Shadow=0,MarginV=12,Alignment=2'"
    left,right=('R','L') if swap else ('L','R')
    return (f'[0:{index}]fps={fps},split=2[a][b];'
            f'[a]crop=trunc(iw/4)*2:ih:0:0,{normal}[L];'
            f'[b]crop=trunc(iw/4)*2:ih:iw/2:0,{normal}[R];'
            f'[{left}][{right}]hstack=inputs=2,format=yuv420p,setsar=1[V]')

def convert(job, tools, run, status):
    """run(cmd, cwd, phase, duration) runs process or raises. status(phase,message)."""
    validate(job)
    src=Path(job['path']).resolve(); out_dir=Path(job['output']).resolve()
    ff=tools['ffmpeg']; probe=tools['ffprobe']
    meta=video_info(probe,src); fps=rate(meta['fps'],int(job.get('fps',24)))
    preview=bool(job.get('preview')); duration=min(10,meta['duration']) if preview and meta['duration']>0 else (10 if preview else meta['duration'])
    output=unique_output(out_dir,src,preview)
    # Work files stay alongside destination, no loss of source video.
    with tempfile.TemporaryDirectory(prefix='.3dswork_',dir=out_dir) as td:
        wd=Path(td); sbs=src; vindex=meta['video_index']; mode=job['mode']
        common=[str(ff),'-hide_banner','-nostdin','-y','-progress','pipe:1','-nostats','-loglevel','warning']
        # Convert subtitles to UTF-8 SRT. ASS styles are intentionally flattened.
        has_sub=bool(job.get('subtitle'))
        if has_sub:
            sub=Path(job['subtitle']).resolve()
            run(common+['-i',str(sub),'-map','0:s:0','-c:s','srt',str(wd/'subtitle.srt')],wd,'Chuẩn bị phụ đề',0)
        if mode=='ai':
            if not tools.get('python') or not tools.get('nunif'): raise RuntimeError('Chưa cài engine AI iw3. Chạy SETUP.bat.')
            # Normalize source to CFR and limit processing resolution. Avoid wasting AI compute on high-res originals.
            inp=wd/'ai_input.mp4'; sbs=wd/'ai_sbs.mp4'
            max_w,max_h=(640,480) if job.get('low_vram') or job.get('device')=='cpu' else (1280,720)
            # Bound dimensions without enlarging already-small sources.
            vf=f"scale=trunc(iw*sar/2)*2:ih,setsar=1,scale=w='min(iw,{max_w})':h='min(ih,{max_h})':force_original_aspect_ratio=decrease:force_divisible_by=2,fps={fps}"
            cmd=common+['-i',str(src),'-map',f'0:{vindex}','-an','-sn','-vf',vf,'-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p']
            if preview: cmd+=['-t','10']
            run(cmd+[str(inp)],wd,'Chuẩn bị video AI',duration)
            run(iw3_command(tools['python'],inp,sbs,job,fps),Path(tools['nunif']),'AI tạo hai mắt (iw3)',duration)
            if not sbs.is_file() or sbs.stat().st_size==0: raise RuntimeError('iw3 chưa tạo được file SBS. Xem nhật ký.')
            vindex=video_info(probe,sbs)['video_index']; mode='full'
        w,h=(400,240) if job['profile']=='new' else (200,240)
        # Old 3DS: render full eye geometry first, then horizontally subsample each eye.
        # Each eye is 400x240 before downsampling to 200x240 (Half SBS).
        filtergraph=build_filter(vindex,mode,400,240,fps,job.get('fit','pad'),has_sub,bool(job.get('swap')))
        if job['profile']=='old': filtergraph=filtergraph.replace('setsar=1[V]','scale=400:240,setsar=2/1[V]')
        temp=wd/'final.mkv'
        cmd=common+['-i',str(sbs),'-i',str(src),'-filter_complex_threads','1','-filter_complex',filtergraph,'-map','[V]']
        audio=job.get('audio',0)
        if audio!='none' and meta['audio']:
            a=int(audio)
            if not 0<=a<len(meta['audio']): raise ValueError('Track âm thanh không hợp lệ.')
            cmd+=['-map',f'1:a:{a}','-c:a','aac','-ac','2','-ar','48000','-b:a','128k']
        else: cmd+=['-an']
        if job['profile']=='new':
            cmd+=['-c:v','libx264','-profile:v','high','-level:v','3.1','-preset','medium','-crf',str(int(job.get('crf',20))),'-maxrate','1800k','-bufsize','3600k']
        else:
            # Old 3DS needs easier MPEG-4 Part 2 decoding. Quality slider approximated to q:v.
            q=max(3,min(12,round((int(job.get('crf',20))-14)*0.6+3)))
            cmd+=['-c:v','mpeg4','-q:v',str(q),'-maxrate','1000k','-bufsize','2000k']
        cmd+=['-pix_fmt','yuv420p','-fps_mode','cfr','-map_metadata','-1','-map_chapters','-1','-metadata:s:v:0','stereo_mode=left_right']
        if duration>0: cmd+=['-t',str(duration)]
        run(cmd+[str(temp)],wd,'Xuất MKV cho 3DS',duration)
        # Verify mux metadata, pixel size and codec before exposing the finished file.
        check=ffprobe(probe,temp); vs=next(x for x in check['streams'] if x['codec_type']=='video')
        if (vs['width'],vs['height'])!=(w*2,h): raise RuntimeError('Độ phân giải đầu ra không đúng.')
        if vs.get('tags',{}).get('stereo_mode')!='left_right': raise RuntimeError('Thiếu stereo_mode=left_right sau khi xuất.')
        if vs.get('codec_name')!=('h264' if job['profile']=='new' else 'mpeg4'): raise RuntimeError('Codec không đúng.')
        size=temp.stat().st_size
        if size>FAT32_MAX: status('Cảnh báo','File vượt giới hạn FAT32. Tăng CRF hoặc chia phim trước khi chuyển.')
        if output.exists(): output=unique_output(out_dir,src,preview)
        shutil.move(str(temp),str(output))
    return {'file':str(output),'size':size,'width':w*2,'height':h,'fps':fps,'stereo':'left_right','fat32':size<=FAT32_MAX}
