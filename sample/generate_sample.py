"""Generate a synthetic SBS test clip, no copyrighted film assets."""
import subprocess, sys
from pathlib import Path
p = Path(__file__).resolve().parent
ff = sys.argv[1] if len(sys.argv) > 1 else "ffmpeg"
subprocess.run([ff,"-y","-f","lavfi","-i","testsrc2=s=400x240:r=24:d=5","-f","lavfi","-i","sine=frequency=440:duration=5","-filter_complex","[0:v]split=2[a][b];[b]crop=390:240:10:0,pad=400:240:0:0[r];[a][r]hstack=inputs=2[v]","-map","[v]","-map","1:a","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(p / "SBS_TEST.mp4")],check=True)
