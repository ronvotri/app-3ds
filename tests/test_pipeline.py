import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import engine
FF=shutil.which('ffmpeg'); FP=shutil.which('ffprobe')
@unittest.skipUnless(FF and FP,'FFmpeg required')
class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='3ds-test-'); self.d=Path(self.tmp.name); self.sub=self.d/'Phim thử.vi.srt'
        self.sub.write_text('1\n00:00:00,100 --> 00:00:01,800\nXin chào Việt Nam!\n',encoding='utf-8')
        self.src=self.d/'Phim thử.mkv'
        self.run_cmd([FF,'-hide_banner','-loglevel','error','-f','lavfi','-i','color=red:s=320x180:r=24:d=2','-f','lavfi','-i','color=blue:s=320x180:r=24:d=2','-f','lavfi','-i','sine=frequency=440:duration=2','-filter_complex','[0:v][1:v]hstack=inputs=2[v]','-map','[v]','-map','2:a','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-y',str(self.src)],self.d,'make',2)
    def tearDown(self): self.tmp.cleanup()
    def run_cmd(self,cmd,cwd,phase,dur):
        p=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace',timeout=45)
        if p.returncode: self.fail(phase+'\n'+p.stdout[-3000:])
    def job(self,**kw):
        return {'path':str(self.src),'output':str(self.d),'mode':'full','profile':'new','depth':1.5,'crf':20,'fps':24,'fit':'pad','audio':0,'subtitle':str(self.sub),'swap':False,**kw}
    def convert(self,**kw): return engine.convert(self.job(**kw),{'ffmpeg':FF,'ffprobe':FP},self.run_cmd,lambda *a:None)
    def verify(self,result,w,codec):
        info=engine.ffprobe(FP,result['file']); s=next(x for x in info['streams'] if x['codec_type']=='video'); self.assertEqual((s['width'],s['height']),(w,240)); self.assertEqual(s['codec_name'],codec); self.assertEqual(s['tags']['stereo_mode'],'left_right'); self.assertEqual(s['pix_fmt'],'yuv420p');self.assertEqual(s['avg_frame_rate'],'24/1');
        self.run_cmd([FF,'-v','error','-i',result['file'],'-f','null','-'],self.d,'decode',2)
        return info
    def test_new_with_audio_and_subtitle(self):
        r=self.convert(); i=self.verify(r,800,'h264'); self.assertEqual(next(s for s in i['streams'] if s['codec_type']=='audio')['channels'],2); self.assertEqual(engine.find_subtitle(self.src),str(self.sub))
        # Verify subtitle brightness exists in BOTH halves, using a decoded frame.
        raw=subprocess.check_output([FF,'-v','error','-ss','0.6','-i',r['file'],'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-']); w=800
        for x0 in (0,400):
            pixels=sum(1 for y in range(130,240) for x in range(x0+10,x0+390) if min(raw[(y*w+x)*3:(y*w+x)*3+3])>200)
            self.assertGreater(pixels,50)
    def test_old_profile(self): self.verify(self.convert(profile='old',subtitle=''),400,'mpeg4')
    def test_half_sbs_swap_no_audio(self):
        # Make a genuine half-width SBS test input, with separate red and blue eyes.
        half=self.d/'half.mp4';self.run_cmd([FF,'-v','error','-i',str(self.src),'-vf','scale=320:180','-an','-c:v','libx264','-y',str(half)],self.d,'half',2)
        r=self.convert(path=str(half),mode='half',swap=True,audio='none',subtitle=''); i=self.verify(r,800,'h264'); self.assertFalse(any(x['codec_type']=='audio' for x in i['streams']))
        raw=subprocess.check_output([FF,'-v','error','-i',r['file'],'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-']); l=raw[(120*800+200)*3:(120*800+200)*3+3]; rr=raw[(120*800+600)*3:(120*800+600)*3+3];self.assertGreater(l[2],l[0]);self.assertGreater(rr[0],rr[2])
    def test_no_overwrite(self):
        a=self.convert(subtitle=''); b=self.convert(subtitle=''); self.assertNotEqual(a['file'],b['file']);self.assertTrue(Path(a['file']).exists())
    def test_ai_command(self):
        c=engine.iw3_command('python','in.mp4','out.mp4',self.job(device='cpu',low_vram=True),'24000/1001'); self.assertIn('--ema-normalize',c);self.assertIn('--low-vram',c);self.assertEqual(c[c.index('--gpu')+1],'-1');self.assertNotIn('--half-sbs',c)
    def test_ai_presets(self):
        a=engine.iw3_command('python','in.mp4','out.mp4',self.job(preset='anime',depth=2),'24/1')
        l=engine.iw3_command('python','in.mp4','out.mp4',self.job(preset='live',depth=1.8),'24/1')
        self.assertEqual(a[a.index('--resolution')+1],'384'); self.assertEqual(l[l.index('--resolution')+1],'256')
        self.assertNotIn('--ema-normalize',a); self.assertIn('--ema-normalize',l)
        self.assertEqual(l[l.index('--ema-decay')+1],'0.9'); self.assertEqual(a[a.index('--method')+1],'mlbw_l2s')
        v=engine.iw3_command('python','in.mp4','out.mp4',self.job(preset='live',model='VDA_Stream_S'),'24/1'); self.assertNotIn('--ema-normalize',v)
if __name__=='__main__': unittest.main(verbosity=2)
