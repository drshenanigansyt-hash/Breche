"""Anatomical surfaces and cylindrical portrait atlas, in millimetres above the chin."""
import numpy as np
import bpy
from math import pi

IDS = ('torche','radar','rempart','grelot','recrue_m','recrue_f')
# breadth, jaw breadth, nose, eye spacing, mouth, eye cant, complexion, hair
TRAITS = [
    (1.01,1.04,1.13,32,28,1,[167,114,86],[49,39,33]),
    (.94,.86,.88,31,25,3,[152,103,79],[31,26,26]),
    (1.08,1.13,1.09,33,29,-1,[194,145,116],[77,74,68]),
    (.96,.91,1.04,30,26,1,[115,77,59],[36,25,22]),
    (1.02,.99,.94,34,27,2,[107,73,56],[34,29,25]),
    (.96,.93,1.01,32,27,0,[203,155,128],[79,53,36])]
LEVEL=[0,3,9,20,36,55,78,101,125,148,174,197,216,231,242,248]
WIDTH=[2,22,36,48,59,68,74,78,79,80,81,79,72,58,37,2]
FRONT=[55,66,79,85,82,84,82,79,78,84,83,75,60,46,26,1]
BACK=[-4,-3,1,16,42,70,89,99,104,108,107,99,85,66,41,2]

def gaussian(x,z,cx,cz,w,h):
    return np.exp(-((x-cx)/w)**2-((z-cz)/h)**2)

def sigmoid(x):
    return 1/(1+np.exp(-np.clip(x,-40,40)))

def contour(z,values):
    # Hermite interpolation rounds the jaw continuously across horizontal sections.
    level=np.array(LEVEL,dtype=float); v=np.array(values,dtype=float)
    slopes=np.gradient(v,level)
    j=np.clip(np.searchsorted(level,z,side='right')-1,0,len(v)-2)
    span=level[j+1]-level[j]; t=(z-level[j])/span
    return (1-3*t*t+2*t**3)*v[j]+(3*t*t-2*t**3)*v[j+1]+span*((t-2*t*t+t**3)*slopes[j]+(t**3-t*t)*slopes[j+1])

def hairline(i,a):
    c=np.maximum(np.cos(a),0)
    front=[185,188,198,181,182,193][i]
    hair=front+4*np.cos(a*3+i)-61*(1-c)**2-51*np.maximum(-np.cos(a),0)
    hair-=18*np.exp(-((abs(a)-1.4)/.15)**2)
    if i in (0,2): hair+=(8+i*4)*np.exp(-((abs(a)-.78)/.28)**2)
    if i in (1,3,5): hair+=9*np.sin(a*2.7+i)*c**2
    return hair

def surface(i,a,z):
    wide,jaw,nose,eye,mouth,cant,*_=TRAITS[i]
    w=contour(z,[5,27,42,52,61,68,74,78,79,80,81,79,72,58,37,2])*wide*(1+(jaw-1)*np.exp(-((z-35)/46)**2))
    x=w*np.sin(a)
    c=np.cos(a)
    front=np.maximum(c,0)
    y=np.where(c>=0,contour(z,FRONT)*front**.63,contour(z,BACK)*c)
    xx=abs(x)
    g=lambda cx,cz,w,h:gaussian(xx,z,cx,cz,w,h)
    eyeline=125+cant*(xx-eye)/14
    mid=49+1.4*np.cos(x/mouth*pi)-1.0*np.exp(-(x/4)**2)
    y+=front**.65*(
        (11+i%3)*g(47,102,24,17)-15*g(eye,128,21,14)+10*g(eye,140,21,8)
        +9*g(eye,eyeline,14,7)+3*g(eye,117,18,4)-3*g(eye,113,16,3)+nose*(19*g(0,110,9,34)+31*g(0,86,13,12)+16*g(13,80,6,6))
        -6*g(10,77,4,3)-4*g(0,74,8,4)+5*g(5,63,3.8,11)+5*g(0,50,33,17)
        +6*g(0,mid+3,mouth*.89,3.8)+7*g(0,mid-3,mouth*.82,4.2)
        +5*g(0,20,24,12)-3*g(0,33,21,5)-3*g(41,63,8,21))
    # Raise jaw into the ramus behind the ear.
    zz=z+(i%3-1)*3*np.exp(-((z-87)/25)**2)+(1-front)**1.4*25*np.exp(-z/48)
    return x,y,zz

def paint(i,n):
    _,_,nose,eye,mouth,cant,skin,hair=TRAITS[i]
    a,z=np.meshgrid(((np.arange(n)+.5)/n-.5)*2*pi,(np.arange(n)+.5)/n*248)
    x,y,_=surface(i,a,z)
    xx=abs(x)
    f=np.clip(np.cos(a)*4,0,1)
    rng=np.random.default_rng(413+i)
    noise=rng.normal(size=x.shape)
    wave=np.sin(a*23+z*.13)*np.sin(z*.28-a*17)
    img=np.ones((*x.shape,3))*skin
    img+=(noise*2.7+wave*1.6)[:,:,None]
    def layer(color,alpha):
        q=np.clip(alpha,0,1)[:,:,None]
        img[:]=img*(1-q)+np.asarray(color)*q
    g=lambda cx,cz,w,h:gaussian(xx,z,cx,cz,w,h)*f
    layer([164,79,66],.20*g(50,97,26,21)+.22*g(0,82,21,12))
    layer([92,60,54],.24*g(eye,116,22,7)+.22*g(eye,140,20,9))
    # Scalp hairline, temples and individual strands in a swept growth field.
    old_line=184+3*np.cos(a*3+i)-61*(1-np.maximum(np.cos(a),0))**2-51*np.maximum(-np.cos(a),0)
    old_line-=18*np.exp(-((abs(a)-1.4)/.15)**2)
    roots=sigmoid((z-hairline(i,a)+1.2*wave)*1.5)
    strands=np.sin(143*a+z*.22+2*np.sin(11*a+.029*z))
    layer(np.asarray(hair)+(strands*5+noise*4+wave*2)[:,:,None],roots*.97)
    if i in (0,2):
        layer([142,129,114],roots*(.12+.32*(i==2))*sigmoid((abs(a)-.9)*4)*np.clip(.26*noise+.28*strands,0,1))
    else:
        comb=np.sin(176*a+z*.10+11*np.sin(a*2+i)+5*np.sin(z*.027+i))
        layer(np.array(hair)*1.75,roots*np.clip(.34*comb+.18*wave,0,1))
    line=125+cant*(xx-eye)/14
    u=(xx-eye)/14.2
    arch=np.maximum(0,1-u*u)
    upper=line+(3.6+.6*(i%2))*arch
    lower=line-3.1*arch
    inside=sigmoid((1-abs(u))*29)*f
    # Tarsal fold, lower lid and lash line around almond-shaped sclera.
    layer(np.asarray(skin)*.59,np.exp(-((z-upper-3.2)/1.1)**2)*inside*.65)
    layer(np.asarray(skin)*1.10,np.exp(-((z-lower+1.6)/1.4)**2)*inside*.65)
    aperture=inside*sigmoid((upper-z)*2.5)*sigmoid((z-lower)*2.5)
    layer([164,150,137],aperture)
    layer([188,173,158],aperture*g(eye,line-1,12,4)*.84)
    radius=np.sqrt((xx-eye+.8)**2+(z-line-.4)**2)
    iris=aperture*sigmoid((5.65-radius)*5)
    layer([52,44,35],iris)
    layer([88,77 if i in (0,2,5) else 60,49],iris*sigmoid((4.8-radius)*5))
    layer([15,12,12],iris*sigmoid((2.35-radius)*6))
    layer([232,224,198],aperture*np.exp(-((x-(np.sign(x)*(eye-.8)-1.5))/1.0)**2-((z-line-1.6)/.88)**2))
    layer([56,35,30],inside*np.exp(-((z-upper)/1.1)**2)*.9)
    browz=139+(3+i%3)*np.exp(-((xx-eye-3)/12)**2)-2*(xx-eye)/16
    brow=np.exp(-((z-browz)/(2.3+.7*(i%2==0)))**2-((xx-eye)/18)**4)*f
    layer(hair,brow*np.clip(.83+.12*noise+.15*np.sin(3*x-.8*z),0,1))
    layer([59,35,29],g(10.3,78,3.7,1.85)*.94)
    mid=49+1.4*np.cos(x/mouth*pi)-1.0*np.exp(-(x/4)**2)
    span=np.maximum(0,1-(xx/mouth)**2)
    lips=np.asarray(skin)*[.91,.66,.69]
    bow=(4.5+2.6*np.exp(-((xx-6)/5)**2))*span
    lower=(6.3+1.4*(i%2))*span
    lipmask=sigmoid((mid+bow-z)*1.3)*sigmoid((z-mid+lower)*1.6)*sigmoid((mouth-xx))*f
    layer(lips,lipmask*.82)
    layer(np.minimum(lips*[1.22,1.14,1.15],255),g(0,mid-3,mouth*.72,2.4)*.85)
    layer([69,40,36],np.exp(-((z-mid)/(.68+.5*span))**2)*sigmoid((mouth-xx))*f*.86)
    if i in (0,2):
        mz=62-.28*xx+2*np.exp(-((xx-7)/7)**2)
        moustache=sigmoid((27-xx)*.8)*np.exp(-((z-mz)/(4.2+1.4*(i==2)))**4)*f*(.93-.21*np.exp(-(xx/2.5)**2))
        beard=sigmoid((38+.50*xx-z+wave)/2.6)*sigmoid((1.58-abs(a))*12)
        grain=.5+.5*np.cos(2.5*x+.62*z+2.2*wave)
        layer(hair,np.clip(moustache*(.91+.08*noise+.07*grain)+beard*(.83+.11*noise+.09*grain)*(i==0),0,1))
        silver=np.clip((grain-.82)*4,0,1)*(.5+.5*np.sin(.8*x+.19*z))**4
        layer([144,126,109],silver*(.32*moustache+.42*beard*(i==0)))
        for dz in (151,156,162):
            layer(np.asarray(skin)*.66,g(0,dz+2*np.cos(x/16),45,1.0)*.35)
    # Soft anatomical shadows along the nasolabial and labiomental folds.
    fold=16+.38*(78-z)
    layer(np.asarray(skin)*.58,.26*np.exp(-((xx-fold)/2.4)**2-((z-65)/15)**2)*f)
    layer(np.asarray(skin)*.61,.26*g(0,40,mouth*.67,2.1))
    layer(np.asarray(skin)*.56,.54*g(eye,upper+3.4,15,1.3)+.29*g(eye,lower-2.0,12,1.1))
    layer(np.asarray(skin)*[1.13,.91,.86],.53*g(eye-14,line,2.3,1.9))
    for k in range(165):
        xx0=rng.uniform(-69,69); zz=rng.uniform(48,151)
        if abs(xx0)<17 or abs(abs(xx0)-eye)<16 and abs(zz-125)<9: continue
        r=rng.uniform(.25,1.0)
        # Sparse pigment detail over the cheeks, consistent at every mip level.
        mask=(abs(x-xx0)<3*r)&(abs(z-zz)<3*r)&(f>.9)
        img[mask]*=1-.12*np.exp(-((x[mask]-xx0)/r)**2-((z[mask]-zz)/r)**2)[:,None]
    if i==0:
        scar=np.exp(-((x+44+.31*(z-121))/1.15)**2-((z-122)/13)**4)*f
        layer(np.array(skin)*[1.16,.94,.89],scar*.65*(1-aperture))
    if i in (0,2):
        for k in range(3):
            layer(np.array(skin)*.62,g(eye+19,124-k*2.1+(xx-eye-14)*(.15-.14*k),6.2,.7)*.5)
    # Fine, directional brow hairs and whiskers break up the large painted masses.
    layer(np.array(hair)*.69,brow*.27*(.5+.5*np.sin(3.1*x+.83*z+wave)))
    return np.uint8(np.clip(img,0,255))

def atlas(folder):
    # PNG writer keeps the painted values in display sRGB without a view transform.
    import struct,zlib
    n=1024
    rgb=np.vstack([np.hstack([paint(i,n) for i in row]) for row in ((3,4,5),(0,1,2))])
    # Each tile was painted chin first.
    rgb=np.vstack([rgb[:n][::-1],rgb[n:][::-1]])
    def chunk(t,data):
        return struct.pack('>I',len(data))+t+data+struct.pack('>I',zlib.crc32(t+data))
    path=folder/'Tetes_albedo.png'
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',3*n,2*n,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\0'+r.tobytes() for r in rgb),7))+chunk(b'IEND',b''))
    return bpy.data.images.load(str(path))



