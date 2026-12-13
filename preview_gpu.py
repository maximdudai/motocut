"""Optional OpenCL projection for NV12 frames. No SDK or Python bindings needed."""
import ctypes as c
import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtMultimedia import QVideoFrame, QVideoFrameFormat

P,U,S,I=c.c_void_p,c.c_uint,c.c_size_t,c.c_int
KERNEL=b"""
__kernel void project(__global const uchar *y, __global const uchar *uv,
                      __global const uint *map, __global uchar4 *out,
                      uint width, uint height, uint pitch, uint uvPitch,
                      uint limited) {
    uint i=get_global_id(0);
    uint x=(map[i]*width)>>16;
    uint row=(map[i+get_global_size(0)]*height)>>16;
    float l=y[row*pitch+x];
    uint j=(row>>1)*uvPitch+(x&~1u);
    float u=uv[j]-128.f, v=uv[j+1]-128.f;
    if(limited){l=(l-16.f)*(255.f/219.f);u*=255.f/224.f;v*=255.f/224.f;}
    out[i]=convert_uchar4_sat_rte((float4)(l+1.5748f*v,l-.187324f*u-.468124f*v,
                                           l+1.8556f*u,255.f));
}
"""

def check(code):
    if code:raise RuntimeError(f'OpenCL error {code}')

class Projector:
    def __init__(self):
        self.resources=[]
        self.layout=self.coords=None
        lib=c.WinDLL('OpenCL.dll')
        def bind(name,ret,*args):
            f=getattr(lib,'cl'+name)
            f.restype=ret
            f.argtypes=args
            return f
        self.bind=bind
        platforms=(P*16)()
        count=U()
        check(bind('GetPlatformIDs',I,U,P,P)(16,platforms,c.byref(count)))
        device=P()
        for platform in platforms[:count.value]:
            if not bind('GetDeviceIDs',I,P,c.c_ulonglong,U,P,P)(platform,4,1,c.byref(device),None):
                break
        else:raise RuntimeError('No OpenCL GPU')
        name=c.create_string_buffer(512)
        check(bind('GetDeviceInfo',I,P,U,S,P,P)(device,0x102B,len(name),name,None))
        self.name=name.value.decode(errors='replace')
        dev=c.byref(device)
        self.context=self.create('Context',(P,U,P,P,P),None,1,dev,None,None)
        self.queue=self.create('CommandQueue',(P,P,c.c_ulonglong),self.context,device,0)
        program=self.create('ProgramWithSource',(P,U,P,P),self.context,1,c.byref(c.c_char_p(KERNEL)),None)
        check(bind('BuildProgram',I,P,U,P,P,P,P)(program,1,dev,None,None,None))
        self.kernel=self.create('Kernel',(P,c.c_char_p),program,b'project')
        self.write=bind('EnqueueWriteBuffer',I,P,P,U,S,S,P,U,P,P)
        self.read=bind('EnqueueReadBuffer',I,P,P,U,S,S,P,U,P,P)
        self.arg=bind('SetKernelArg',I,P,U,S,P)
        self.run=bind('EnqueueNDRangeKernel',I,P,P,U,P,P,P,U,P,P)

    def create(self,name,types,*args):
        err=I()
        handle=P(self.bind('Create'+name,P,*types,P)(*args,c.byref(err)))
        check(err.value)
        kind={'ProgramWithSource':'Program','Buffer':'MemObject'}.get(name,name)
        self.resources.append((self.bind('Release'+kind,I,P),handle))
        return handle

    def close(self,keep=0):
        while len(self.resources)>keep:
            release,obj=self.resources.pop()
            release(obj)

    def __del__(self):
        self.close()

    def render(self,frame,coords):
        fmt=frame.surfaceFormat()
        if (frame.pixelFormat()!=QVideoFrameFormat.Format_NV12 or
            fmt.colorSpace()!=QVideoFrameFormat.ColorSpace_BT709 or
            not frame.map(QVideoFrame.ReadOnly)):
            return None
        try:
            h,w=coords.shape[1:]
            sizes=(frame.mappedBytes(0),frame.mappedBytes(1),coords.nbytes,h*w*4)
            if self.layout!=sizes:
                self.close(4)
                self.buffers=[self.create('Buffer',(P,c.c_ulonglong,S,P),self.context,1,n,None)
                              for n in sizes]
                self.layout=sizes
                self.coords=None
            for i in range(2):
                plane=np.frombuffer(frame.bits(i),dtype=np.uint8,count=sizes[i])
                check(self.write(self.queue,self.buffers[i],1,0,sizes[i],plane.ctypes.data,0,None,None))
            if self.coords is not coords:
                assert coords.dtype==np.uint32 and coords.flags.c_contiguous and coords.shape==(2,h,w)
                check(self.write(self.queue,self.buffers[2],1,0,sizes[2],coords.ctypes.data,0,None,None))
                self.coords=coords
            limited=fmt.colorRange()!=QVideoFrameFormat.ColorRange_Full
            args=[*self.buffers,U(frame.width()),U(frame.height()),U(frame.bytesPerLine(0)),
                  U(frame.bytesPerLine(1)),U(limited)]
            for i,v in enumerate(args):
                check(self.arg(self.kernel,i,c.sizeof(v),c.byref(v)))
            check(self.run(self.queue,self.kernel,1,None,c.byref(S(w*h)),None,0,None,None))
            img=QImage(w,h,QImage.Format_RGBA8888)
            check(self.read(self.queue,self.buffers[3],1,0,sizes[3],c.addressof(c.c_char.from_buffer(img.bits())),0,None,None))
            return img
        finally:
            frame.unmap()
