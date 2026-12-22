"""Create royalty-free synthetic media with known QC events. No downloads."""
from pathlib import Path
import argparse
import av
import numpy as np
from fractions import Fraction

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    if args.output.exists(): parser.error("output already exists")
    fps=16
    with av.open(str(args.output),"w") as c:
        v=c.add_stream("mpeg4",rate=fps);v.codec_context.width=180;v.codec_context.height=320;v.codec_context.pix_fmt="yuv420p"
        a=c.add_stream("aac",rate=16000);a.codec_context.layout="mono"
        for n in range(fps*12):
            t=n/fps
            im=np.zeros((320,180,3),dtype=np.uint8)
            if not 2<=t<3:
                im[:]=[65,110,155]
                x=10+int((t if t<6 or t>=8 else 6)*60)%100
                im[80:240,x:x+65]=[232,180,60]
                if 4.25<=t<4.5:im[:]=np.clip(im.astype(np.int16)+145,0,255)
            f=av.VideoFrame.from_ndarray(im,format="rgb24")
            for packet in v.encode(f):c.mux(packet)
        for packet in v.encode():c.mux(packet)
        for n in range(120):
            data=np.zeros((1,1600),np.float32)
            if not 9<=n/10<10:
                data[:]=.2*np.sin(2*np.pi*440*np.arange(1600)/16000)
            f=av.AudioFrame.from_ndarray(data,format="fltp",layout="mono");f.sample_rate=16000
            f.pts=n*1600;f.time_base=Fraction(1,16000)
            for packet in a.encode(f):c.mux(packet)
        for packet in a.encode():c.mux(packet)

if __name__=="__main__":main()