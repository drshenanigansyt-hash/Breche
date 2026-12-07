"""Original workwear, headgear and personal accessories."""
from math import sin,cos,pi,tau
import numpy as np
from lot4_tailoring import material

def palette():
    return {k:material(k,c,r,m) for k,c,r,m in [
        ('Cuir_fauve',(.16,.064,.033),.86,0),('Cuir_bords',(.074,.034,.022),.83,0),
        ('Fil_ecru',(.33,.25,.16),.92,0),('Toile_petrole',(.038,.071,.077),.94,0),
        ('Maille_prune',(.095,.044,.060),.96,0),('Maille_cote',(.144,.076,.087),.94,0),
        ('Ceramique',(.075,.089,.092),.81,.06),('Acier_bruni',(.085,.096,.105),.54,.59),
        ('Fil_cuivre',(.27,.128,.057),.56,.63),('Laiton',(.34,.235,.094),.46,.65),
        ('Verre_fumee',(.036,.096,.092),.23,.57),('Joint',(.026,.031,.034),.86,0)]}

def shield(c,top,bottom,width,depth,glass,rim):
    rows=[]
    for v in np.linspace(0,1,7):
        row=[]
        for u in np.linspace(1,-1,21):
            x=u*width*(.88+.12*sin(v*pi/2))
            row.append((x,depth-.068*u*u-.033*v*v,(1-v)*bottom+v*top+.013*u*u*(1-v)))
        rows.append(row)
    c.grid(rows,glass,'head')
    for line in (rows[0],rows[-1],[r[0] for r in rows],[r[-1] for r in rows]):
        c.cord(line,.004,rim,'head')
    for s in (-1,1):
        c.cord([(s*width,.026,bottom+.025),(s*width,.059,bottom+.027),rows[2][0 if s==1 else -1]],.009,rim,'head')
        c.oval((s*width,.032,bottom+.028),(.011,.017,.017),rim,'head')

def costume(c,id,P,accent):
    leather,edge,thread=P['Cuir_fauve'],P['Cuir_bords'],P['Fil_ecru']
    cloth,armor,steel=P['Toile_petrole'],P['Ceramique'],P['Acier_bruni']
    joint=P['Joint']; brass=P['Laiton']
    if id=='torche':
        shield(c,1.814,1.694,.094,.167,P['Ceramique'],edge)
        # Recessed optical filter in the raised welding shield.
        rows=[]
        for t in (0,.12,.88,1):
            level=.33+t*.40
            width=.094*(.88+.12*sin(level*pi/2))
            rows.append([(u*.066,.171-.033*level**2-.068*(u*.066/width)**2,1.694+level*.120+.003*u*u) for u in np.linspace(1,-1,17)])
        c.grid(rows,P['Verre_fumee'],'head')
        for line in (rows[0],rows[-1],[r[0] for r in rows],[r[-1] for r in rows]):
            c.cord(line,.0031,joint,'head',6)
        # Overlapping apron sections allow the hips to bend at the belt.
        c.panel([(1.004,.151,.149,.052),(1.07,.154,.157,.052),(1.17,.145,.203,.049),(1.25,.134,.178,.035),(1.34,.104,.159,.024),(1.405,.076,.139,.016)],leather,'chest',edge)
        for s in (-1,1):
            rows=[[(s*(.006+u*w),y-.029*(2*u-1)**2+.004*cos(11*u+5*z),z+.025*u*u+.021*(1-u)**3) for u in np.linspace(0,1,10)] for z,w,y in [(.716,.133,.137),(.754,.139,.144),(.795,.144,.151),(.844,.149,.158),(.894,.152,.162),(.942,.152,.161),(.99,.149,.157),(1.035,.14,.153)]]
            if s==1: rows=[r[::-1] for r in rows]
            c.grid(rows,leather,'thigh_'+('r' if s==1 else 'l'))
            c.cord(rows[0],.003,edge,'thigh_'+('r' if s==1 else 'l'))
            leg='thigh_'+('r' if s==1 else 'l')
            c.cord([row[0] for row in rows],.0023,edge,leg)
            c.cord([row[-1] for row in rows],.0023,edge,leg)
            for k in range(5):
                x=s*(.028+.021*k)
                c.oval((x,.156-.046*(x/.15)**2,1.016),(.0038,.002,.0038),brass,'hips',8)
            side='r' if s==1 else 'l'
            c.cord([(s*.421,.020,1.157),(s*.45,.032,1.128),(s*.49,.043,1.080),(s*.52,.056,1.049)],[.053,.052,.045,.042],leather,'forearm_'+side,20)
            c.cord([(s*.42,.019,1.158),(s*.427,.022,1.151)],.055,edge,'forearm_'+side,20)
        for s in (-1,1):
            x=s*.059
            c.loft((x,-.157,1.245),[(-.154,.027,.027),(-.143,.047,.048),(-.12,.054,.056),(.095,.054,.056),(.12,.046,.048),(.135,.023,.024),(.147,.015,.016)],armor,'chest',28)
            for z in (-.086,.058):
                c.loft((x,-.157,1.245+z),[(-.009,.055,.057),(.009,.055,.057)],leather,'chest')
            c.oval((x,-.157,1.401),(.021,.017,.008),brass,'chest')
        c.cord([(.059,-.157,1.405),(.095,-.16,1.43),(.12,-.12,1.423),(.13,-.055,1.405)],.007,joint,'chest')
    if id=='radar':
        c.loft((0,.008,1.679),[(-.027,.089,.110),(-.018,.094,.113),(.003,.095,.113),(.027,.090,.105),(.047,.079,.095),(.064,.061,.072),(.074,.041,.049),(.079,.010,.014)],cloth,'head',32)
        rows=[[(u*.088,.057+v*(.094-.041*u*u)+.033*(1-u*u),1.657+.013*(1-u*u)-.015*v) for u in np.linspace(-1,1,20)] for v in np.linspace(0,1,5)]
        c.grid(rows,cloth,'head'); c.cord(rows[-1],.0025,joint,'head')
        for s in (-1,1):
            c.oval((s*.083,-.003,1.617),(.021,.028,.034),joint,'head')
            c.oval((s*.096,-.003,1.617),(.013,.023,.029),cloth,'head')
            c.cord([(s*.096,-.016,1.628),(s*.095,-.038,1.65),(s*.071,-.065,1.68)],.005,steel,'head')
            coords=[(.118,-.09,1.36),(.123,-.042,1.423),(.116,.018,1.45),(.105,.078,1.409),(.090,.114,1.354),(.130,.118,1.230),(.14,.071,1.173)]
            rows=[[(s*(x+d),y,z) for d in (-.018,-.015,.014,.018)] for x,y,z in coords]
            c.grid(rows,cloth,'chest')
            # Side gussets connect the coloured bib to the harness at the ribs.
            rows=[[(s*x,y,z+dz) for dz in (-.014,.014)] for x,y,z in
                  [(.091,.141,1.23),(.119,.116,1.225),(.141,.077,1.21),
                   (.145,.035,1.20),(.143,-.016,1.20),(.116,-.073,1.22),(.080,-.102,1.24)]]
            c.grid(rows,cloth,'chest')
        c.cord([(-.096,.003,1.60),(-.107,.046,1.584),(-.085,.087,1.567),(-.058,.096,1.563)],.0026,steel,'head')
        c.oval((-.056,.096,1.563),(.010,.005,.005),joint,'head')
        c.loft((0,-.116,1.258),[(-.12,.072,.041),(-.099,.098,.057),(.078,.095,.052),(.119,.074,.044),(.135,.055,.03)],cloth,'chest',28)
        for z in (1.200,1.310):
            c.loft((0,-.116,z),[(-.008,.098,.057),(.008,.098,.057)],joint,'chest')
        for k in range(3):
            c.cord([(-.047,-.169,1.255+k*.010),(.047,-.169,1.255+k*.010)],.0027,joint,'chest')
        c.cord([(.075,-.141,1.35),(.088,-.147,1.45),(.093,-.159,1.55),(.088,-.18,1.638)],[.006,.004,.0028,.0018],joint,'chest')
    if id=='rempart':
        shield(c,1.774,1.664,.121,.173,P['Verre_fumee'],armor)
        c.loft((0,-.116,1.248),[(-.151,.081,.030),(-.129,.134,.043),(.073,.151,.049),(.125,.124,.038),(.146,.093,.027)],armor,'chest')
        for z in (1.186,1.236,1.286):
            c.cord([(-.106,-.145,z+.02),(-.071,-.16,z),(0,-.168,z-.006),(.071,-.16,z),(.106,-.145,z+.02)],.004,joint,'chest')
        for s in (-1,1):
            b='upper_arm_'+('r' if s==1 else 'l')
            for k in range(3):
                c.loft((s*(.221+.024*k),-.007,1.386-.025*k),[(-.023,.063,.086),(-.014,.081,.101),(.00,.085,.104),(.034,.076,.090),(.058,.034,.049)],armor if k!=1 else joint,b,24)
        c.loft((0,0,1.446),[(-.037,.124,.102),(-.012,.133,.107),(.031,.101,.089),(.049,.084,.076)],armor,'chest',32,lambda j,a:(0,0,-.033*max(0,sin(a))**2))
        c.panel([(.814,.045,.147,.014),(.845,.072,.151,.021),(.932,.129,.153,.042),(.993,.126,.159,.041)],armor,'hips',joint)
        for s in (-1,1):
            for k in range(3):
                x=s*(.098+k*.022); z=.914+k*.006
                c.cord([(x,.10,z),(x+s*.003,.108,z+.085)],.007,steel,'hips')
                c.cord([(x,.102,z+.038),(x+s*.003,.110,z+.084)],.011,edge,'hips')
    if id=='grelot':
        # Folded asymmetric shoulder cape, shortened on the working arm.
        levels=[(0,.072,.070),(1,.117,.090),(2,.165,.112),(3,.183,.125)]
        rows=[]
        for j,rx,ry in levels:
            row=[]
            for a in np.arange(32)*tau/32:
                dr=1+.025*cos(9*a+.3*j)*j/3
                row.append((rx*dr*cos(a),ry*dr*sin(a)-.007,1.474-j*.022-j*.023*max(0,-cos(a))**2-.006*cos(4*a+j*.3)))
            rows.append(row)
        c.grid(rows,P['Maille_prune'],'chest',True)
        c.cord(rows[-1]+[rows[-1][0]],.0028,P['Maille_cote'],'chest',6)
        base=(0,.010,1.665)
        rings=[(-.025,.086,.099),(-.008,.09,.105),(.023,.090,.105),(.054,.080,.098),(.081,.059,.073),(.099,.032,.044),(.106,.005,.010)]
        c.loft(base,[(z,rx*1.07,ry*1.14) for z,rx,ry in rings],P['Maille_prune'],'head',48,lambda j,a:(0,-.004*j,.0018*cos(9*a+j*.3)))
        c.loft(base,[(-.028,.094,.114),(-.023,.097,.119),(.002,.098,.120),(.009,.097,.119)],P['Maille_cote'],'head',64,lambda j,a:(0,0,-.012*(1-sin(a))))
        for a in np.arange(60)*tau/60:
            c.cord([(.097*cos(a),.010+.119*sin(a),1.641-.012*(1-sin(a))),(.098*cos(a+.025),.010+.120*sin(a+.025),1.670-.012*(1-sin(a)))],.0012,P['Maille_prune'],'head',5)
        for s in (-1,1):
            x=s*.158
            for z,r in [(.922,.040),(.932,.033),(.952,.034),(.965,.040)]:
                c.loft((x,.081,z),[(-.003,r,r),(.003,r,r)],brass if r==.040 else P['Fil_cuivre'],'hips',24)
            for j in range(10):
                a=np.linspace(0,2*pi,32); z=.932+j*.0024
                c.cord([(x+.034*cos(t),.081+.034*sin(t),z+.001*t/tau) for t in a],.0015,P['Fil_cuivre'],'hips',5)
            for k in range(2):
                xx=s*(.099+.031*k); z=.89+.017*k
                c.cord([(xx,.105,.982),(xx,.116,z+.016)],.0023,edge,'hips')
                c.loft((xx,.116,z),[(-.014,.015,.015),(-.009,.014,.014),(.009,.008,.008),(.014,.004,.004)],brass,'hips',16)
        for k in (-1,1):
            c.cord([(-.170+k*.007,.061,.975),(-.178,.067,1.02),(-.174+k*.016,.069,1.065)],.005,steel,'hips')
    bottom,top=(1.225,1.375) if id!='radar' else (1.202,1.349)
    depth={'radar':.159,'torche':.183}.get(id,.166)
    c.panel([(bottom,.083,depth+.003,.018),(bottom+.014,.102,depth+.004,.023),(bottom+.083,.101,depth+.001,.021),(top-.014,.090,depth-.009,.016),(top,.076,depth-.013,.012)],accent,'chest',edge if id=='torche' else joint)





    # Offset stitch row across the top of the identification panel.
    for k in range(-5,6):
        x=k*.0135; z=top-.010+.0035*(x/.085)**2; y=depth-.008-.017*(x/.085)**2+.003
        c.cord([(x-.0034,y,z),(x+.0034,y,z+.0004)],.00085,thread,'chest',4)


