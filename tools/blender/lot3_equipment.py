"""Sewn panels, bellows and moulded shells, in gear_pieces' local frames."""
import math
from mathutils import Vector
from build_models import Mesh, G

def signed(v,power):
    return math.copysign(abs(v)**power,v)

def skin(c,r,name,material,rings):
    m=Mesh()
    rows=[[m.bm.verts.new(p) for p in row] for row in rings]
    for lower,upper in zip(rows,rows[1:]):
        for i in range(len(lower)):
            j=(i+1)%len(lower)
            m.bm.faces.new((lower[i],lower[j],upper[j],upper[i]))
    for row in (rows[0],rows[-1]):
        m.bm.faces.new(row)
    return m.build(name,G[material],c,r,angle=120 if material in ('main','accent','webbing','leather') else 42)

def piping(c,r,name,points,radius=.0017,mat='webbing'):
    return Mesh().tube(points,radius,6).build(name,G[mat],c,r)

def pad(c,r,name,mat,center,radii,*,bow=0,tilt=0,side=False,power=.67,taper=.13,seam=False):
    """Horizontal sections. A bowed face and biased gathers carry through the gusset."""
    w,d,h=radii
    cx,cy,cz=center
    def section(t,k):
        pts=[]
        for i in range(24):
            a=math.tau*i/24
            u,v=signed(math.cos(a),power),signed(math.sin(a),power)
            fold=1+.022*math.cos(5*a+3*t)+.014*math.sin(9*a-2*t)
            x=w*u*k*(1+taper*t)*fold
            y=d*v*k*fold-bow*u*u+tilt*t
            z=h*(t+.052*u*v*(1-t*t))
            pts.append((cx+y,cy+x,cz+z) if side else (cx+x,cy+y,cz+z))
        return pts
    sections=[(-1,.62),(-.92,.87),(-.66,.99),(-.18,1),(.29,.98),(.66,1),(.91,.87),(1,.61)]
    skin(c,r,name,mat,[section(t,k) for t,k in sections])
    if seam:
        pts=section(.66,1.012)
        piping(c,r,name+'Welt',pts+[pts[0]],min(.002,h*.09))

def band(c,r,name,points,width,depth,mat='webbing',axis=(1,0,0)):
    """Padded ribbon swept along a path with a lenticular cross section."""
    points=list(map(Vector,points))
    rings=[]
    for i,pt in enumerate(points):
        along=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        width_dir=Vector(axis)-along*Vector(axis).dot(along)
        width_dir.normalize()
        normal=along.cross(width_dir)
        ring=[]
        for j in range(8):
            a=math.tau*j/8
            ring.append(pt+width_dir*(width*.5*signed(math.cos(a),.62))+normal*(depth*.5*math.sin(a)))
        rings.append(ring)
    skin(c,r,name,mat,rings)

def buckle(c,r,x,y,z,w=.028,h=.024):
    pts=[(x+u*w,y,z+v*h) for u,v in [(-.38,-.5),(.38,-.5),(.5,-.35),(.5,.35),(.38,.5),(-.38,.5),(-.5,.35),(-.5,-.35),(-.38,-.5)]]
    piping(c,r,'Slider',pts,.0025,'gunmetal2')
    piping(c,r,'Bridge',[(x-w*.5,y,z),(x+w*.5,y,z)],.002,'polymer')

def pocket(c,r,x,y,z,w,d,h):
    pad(c,r,'Bellows','main',(x,y,z),(w,d,h),taper=.09,seam=True)
    pad(c,r,'Overflap','main',(x,y+d*.55,z+h*.47),(w*1.04,d*.77,h*.50),bow=.004,tilt=-.004,taper=.19)
    pts=[(x,y+d*1.2,z+h*.68),(x+.001,y+d*1.37,z+h*.36),(x,y+d*1.3,z+h*.11),(x-.002,y+d*1.02,z-h*.23)]
    band(c,r,'Pull',pts,.014,.0038)
    buckle(c,r,x,y+d*1.38,z+h*.16,.019,.016)

def pouch(c,r):
    pocket(c,r,0,0,-.002,.047,.03,.054)

def vest(c,r):
    for sign in (-1,1):
        pad(c,r,'PlateCover','main',(0,sign*.109,.006),(.158,.043,.167),bow=sign*.040,taper=-.17)
        pad(c,r,'Wing','main',(sign*.153,0,-.062),(.119,.038,.080),side=True,seam=True)
        for z in (-.097,-.060,-.022):
            band(c,r,'SideTape',[(sign*.161,-.10,z),(sign*.187,-.061,z+.004),(sign*.192,0,z+.002),(sign*.181,.075,z),(sign*.154,.11,z)],.016,.005,axis=(0,0,1))
        shoulder=[(sign*x,y,z) for x,y,z in [(.091,-.13,.124),(.106,-.091,.173),(.115,-.045,.197),(.118,0,.204),(.113,.058,.191),(.101,.107,.166),(.083,.135,.119)]]
        band(c,r,'Yoke',shoulder,.060,.029,'main')
        band(c,r,'YokeTape',[(x,y,z+.012) for x,y,z in shoulder],.025,.006)
        buckle(c,r,sign*.085,.144,.137)
    for z in (-.028,.006,.040):
        for col in range(-2,3):
            x=col*.048
            pts=[]
            for u,loft in [(-.024,0),(-.018,.003),(0,.006),(.018,.003),(.024,0)]:
                xx=x+u
                pts.append((xx,.152-.045*(xx/.155)**2+loft,z-.007*(xx/.155)**2))
            band(c,r,'WovenLoop',pts,.015,.0038,axis=(0,0,1))
    pad(c,r,'Bib','main',(0,.146,.094),(.082,.010,.030),bow=.009)
    for i in range(3):
        band(c,r,'SignalTab',[(.018*i-.020,.158,.085),(.018*i-.014,.157,.102)],.008,.003,'accent')
    for i in (-1,0,1):
        pocket(c,r,i*.086,.155-abs(i)*.015,-.09+abs(i)*.005,.044,.038,.064)

def backpack(c,r):
    pad(c,r,'PackBag','main',(0,.007,0),(.143,.070,.17),power=.78,taper=-.17,seam=True)
    pad(c,r,'LowerPocket','main',(0,-.055,-.065),(.118,.054,.084),power=.76,taper=.06)
    pad(c,r,'StormHood','main',(0,-.026,.091),(.130,.065,.063),power=.78,taper=-.17,seam=True)
    for s in (-1,1):
        band(c,r,'PackYoke',[(s*.078,.033,.146),(s*.093,.071,.123),(s*.1,.081,.052),(s*.116,.073,-.067),(s*.10,.044,-.137)],.043,.017,'main')
        for z in (-.082,.044):
            band(c,r,'Compression',[(s*.097,.03,z+.019),(s*.130,.008,z+.015),(s*.135,-.027,z+.009),(s*.116,-.061,z),(s*.086,-.080,z-.009)],.016,.005,axis=(0,0,1))
        zipline=[(s*x,y,z) for x,y,z in [(.117,-.073,-.102),(.112,-.084,-.063),(.104,-.091,-.041),(.089,-.098,-.031),(.064,-.105,-.027),(.030,-.110,-.025),(0,-.111,-.024)]]
        piping(c,r,'ZipTape',zipline,.0035)
        piping(c,r,'ZipCord',[(s*.087,-.101,-.032),(s*.092,-.106,-.047),(s*.088,-.110,-.063),(s*.081,-.108,-.050),(s*.087,-.101,-.032)],.0021,'rubber')
        band(c,r,'HoodKeeper',[(s*.077,-.063,.133),(s*.079,-.083,.112),(s*.082,-.087,.082),(s*.085,-.081,.059),(s*.086,-.077,.042)],.014,.004)
        buckle(c,r,s*.082,-.090,.078,.020,.017)
    band(c,r,'LiftHandle',[(-.045,0,.15),(-.039,0,.178),(-.023,0,.188),(.024,0,.188),(.04,0,.175),(.045,0,.15)],.016,.006,axis=(0,1,0))
    for s in (-1,1):
        band(c,r,'ID',[(s*.018,-.094,.082),(s*.011,-.091,.102)],.008,.003,'accent')

def thigh_pocket(c,r):
    pad(c,r,'CargoGusset','main',(-.003,0,-.002),(.062,.025,.073),side=True,seam=True)
    pad(c,r,'CargoLid','main',(-.017,0,.037),(.064,.019,.035),side=True,tilt=.005)
    for y in (-.032,.032):
        band(c,r,'CargoTab',[(-.031,y,.056),(-.037,y,.034),(-.033,y,.013),(-.027,y,.004)],.012,.003,axis=(0,1,0))

def holster(c,r):
    pad(c,r,'MouldedShell','polymer',(.001,0,-.006),(.047,.023,.085),side=True,taper=.29,power=.78)
    pad(c,r,'Grip','gunmetal',(.002,.021,.086),(.019,.016,.047),side=True,tilt=.003)
    for z in (-.038,.023):
        band(c,r,'Retention',[(.006,-.039,z),(.021,-.030,z+.007),(.026,0,z+.008),(.023,.028,z),(.008,.04,z-.006)],.012,.003,axis=(0,0,1))

def belt(c,r):
    rings=[]
    for z,f in [(-.023,.97),(-.019,1),(0,1.012),(.019,1),(.023,.97)]:
        rings.append([(.166*f*math.cos(i*math.tau/40),.108*f*math.sin(i*math.tau/40),z-.006*math.cos(i*math.tau/40)**2) for i in range(40)])
    # Annular strap, open around the waist.
    m=Mesh()
    rows=[[m.bm.verts.new(pt) for pt in row] for row in rings+[[(x*.94,y*.94,z) for x,y,z in rings[-1]],[(x*.94,y*.94,z) for x,y,z in rings[0]]]]
    for a,b in zip(rows,rows[1:]+[rows[0]]):
        for i in range(40):
            j=(i+1)%40
            m.bm.faces.new((a[i],a[j],b[j],b[i]))
    m.build('WaistWeb',G['webbing'],c,r)
    for s in (-1,1):
        for a in (.28,.72,2.4):
            x,y=s*.167*math.sin(a),.110*math.cos(a)
            band(c,r,'BeltLoop',[(x,y,-.021),(x*1.024,y*1.024,-.014),(x*1.024,y*1.024,.016),(x,y,.021)],.012,.004,'main')
    buckle(c,r,0,.113,0,.058,.036)
    pad(c,r,'Release','polymer',(0,.114,0),(.015,.006,.012))

def kneepad(c,r):
    pad(c,r,'KneeBacking','main',(0,-.013,0),(.057,.025,.068),power=.83)
    pad(c,r,'KneeCup','polymer',(0,.008,0),(.048,.026,.057),power=.86,taper=.13)
    for z in (-.033,-.012,.013):
        piping(c,r,'FlexRidge',[(-.035,.021,z),(-.021,.031,z+.007),(0,.035,z+.005),(.021,.031,z+.007),(.035,.021,z)],.0024,'rubber')
    for z in (-.04,.038):
        pts=[(.052*math.cos(i*math.tau/16),-.033+.049*math.sin(i*math.tau/16),z) for i in range(17)]
        band(c,r,'KneeElastic',pts,.014,.004,axis=(0,0,1))

def boot(c,r):
    sections=[(-.134,.034,.078),(-.123,.047,.106),(-.093,.052,.113),(-.068,.054,.113),(-.045,.051,.096),(-.023,.048,.067),(.012,.049,.043),(.051,.055,.022),(.085,.056,.014),(.112,.051,.009),(.132,.037,.001),(.139,.021,-.012)]
    def shoe(name,mat,rows):
        skin(c,r,name,mat,rows)
    rows=[]; soles=[]
    for y,width,top in sections:
        rows.append([(width*signed(math.cos(a),.67),y,-.046+(top+.046)*(.5+.5*signed(math.sin(a),.58))) for a in [i*math.tau/16 for i in range(16)]])
        soles.append([((width+.003)*signed(math.cos(a),.40),y,-.042+.0185*signed(math.sin(a),.40)+max(0,y-.095)*.14) for a in [i*math.tau/16 for i in range(16)]])
    shoe('StitchedUpper','leather',rows)
    shoe('Outsole','sole',soles)
    for s in (-1,1):
        piping(c,r,'Welt',[(s*w,y,-.040+max(0,y-.095)*.14) for y,w,_ in sections],.002,'rubber')
        band(c,r,'Quarter',[(s*.043,-.119,.064),(s*.052,-.083,.048),(s*.05,-.049,.030),(s*.048,-.019,.005),(s*.052,.04,-.021)],.014,.003,'webbing',axis=(0,0,1))
    for i,(y,w,top) in enumerate(sections[3:9]):
        for s in (-1,1):
            piping(c,r,'Lace',[(s*.028,y,top-.006),(0,y+.004,top+.001),(-s*.026,y+.010,top-.009)],.0024)
    for i in range(9):
        y=-.114+.028*i
        width=.043 if i in (0,8) else .050
        for s in (-1,1):
            band(c,r,'Tread',[(s*.007,y-.005,-.059),(s*.024,y,-.060),(s*width,y+.004,-.057)],.012,.0028,'sole',axis=(0,1,0))
    band(c,r,'BootLoop',[(0,-.124,.077),(0,-.132,.105),(0,-.127,.122),(0,-.115,.11)],.014,.004)

def finish_helmet(c,r):
    for s in (-1,1):
        pts=[(s*.042,.104,.047),(s*.054,.084,.063),(s*.064,.051,.071),(s*.064,.012,.079),(s*.060,-.035,.077),(s*.053,-.08,.063)]
        band(c,r,'CoverTape',pts,.012,.004,'webbing')
        for y in (-.039,0,.040):
            Mesh().cyl(.0036,.003,(s*.12,y,.032),(0,90,0),10).build('RailStud',G['gunmetal2'],c,r)
    band(c,r,'CrownID',[(-.032,-.035,.088),(-.031,-.018,.092),(-.031,0,.092)],.010,.003,'accent')

def finish_glove(c,r):
    for s in (-1,1):
        piping(c,r,'BackSeam',[(s*.022,.013,-.018),(s*.030,.031,-.021),(s*.032,.057,-.019),(s*.027,.074,-.021)],.0018)
