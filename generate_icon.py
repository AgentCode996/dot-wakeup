"""Generate an original multiresolution Windows icon without third-party dependencies."""
import struct
from pathlib import Path
from math import hypot

def pixel(x,y):
    # Rounded navy tile, teal wake dot and two pairs of wave arcs.
    qx=max(abs(x-.5)-.34,0); qy=max(abs(y-.5)-.34,0)
    if hypot(qx,qy)>.12:return (0,0,0,0)
    dx,dy=x-.5,y-.5;r=hypot(dx,dy)
    if r<.105:return (66,236,205,255)
    if abs(dx)>abs(dy)*.70 and (abs(r-.20)<.024 or abs(r-.33)<.022):
        return (66,236,205,255)
    return (19,42,66,255)

def frame(size):
    pixels=bytearray();mask=bytearray()
    for y in range(size-1,-1,-1):
        row_mask=bytearray(((size+31)//32)*4)
        for x in range(size):
            samples=[pixel((x+sx)/size,(y+sy)/size) for sx in (.25,.75) for sy in (.25,.75)]
            opaque=[p for p in samples if p[3]]
            if opaque:
                r,g,b=[sum(p[i] for p in opaque)//len(opaque) for i in range(3)]
                a=255*len(opaque)//4;pixels.extend((b,g,r,a))
            else:
                pixels.extend((0,0,0,0));row_mask[x//8]|=1<<(7-x%8)
        mask.extend(row_mask)
    return struct.pack("<IiiHHIIiiII",40,size,size*2,1,32,0,len(pixels),0,0,0,0)+pixels+mask

def main():
    sizes=(16,24,32,48,64,128,256);frames=[frame(s) for s in sizes]
    offset=6+16*len(sizes);header=bytearray(struct.pack("<HHH",0,1,len(sizes)))
    for size,data in zip(sizes,frames):
        dim=0 if size==256 else size
        header.extend(struct.pack("<BBBBHHII",dim,dim,0,0,1,32,len(data),offset));offset+=len(data)
    Path(__file__).with_name("app.ico").write_bytes(header+b"".join(frames))
if __name__=="__main__":main()
