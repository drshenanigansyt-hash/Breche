"""Continuous orbital and labial topology. Ring coordinates follow the lid margins."""
import bpy,numpy as np
from math import pi
import lot4_faces as f

def head(i,mat):
    wide,jaw,nose,eye,mouth,cant,*_=f.TRAITS[i]
    # Dense anterior sampling, with explicit columns at both canthi and the alae.
    front=np.arcsin(np.array([0,2.4,5,8,11,14,eye-14.2,eye-11,eye-7,eye-3,eye,eye+4,eye+8,eye+11,eye+14.2,51,58,66,72])/(79*wide))
    angles=np.unique(np.r_[-pi,-2.62,-2.20,-1.88,-1.62,-1.43,-front[::-1],front,1.43,1.62,1.88,2.20,2.62,pi])
    levels=np.array([0,2,6,12,19,27,34,40,44,47,49,51,54,58,64,70,75,78,81,85,90,96,103,109,115,119,122,124,125,127,129,132,136,140,146,153,162,174,186,197,208,218,228,237,244,248],dtype=float)
    a,z=np.meshgrid(angles,levels)
    _,_,nose,eye,mouth,cant,*_=f.TRAITS[i]
    ex=abs(np.sin(a))*79*wide
    u=(ex-eye)/14.2
    arch=np.clip(1-u*u,0,1)
    w=np.exp(-((ex-eye)/19)**6)*np.maximum(0,np.cos(a))**.1
    line=125+cant*u
    lo=line-3.1*arch; hi=line+(3.6+.6*(i%2))*arch
    for j,key in enumerate(levels):
        if 119<=key<=132:
            target={119:lo-3.6,122:lo-.9,124:lo,125:(hi+lo)/2,127:hi,129:hi+1.4,132:hi+4.0}[int(key)]
            z[j]=(1-w[j])*z[j]+w[j]*target[j]
    x,y,zz=f.surface(i,a,z)
    xx=abs(x); u=(xx-eye)/14.2; arch=np.clip(1-u*u,0,1)
    line=125+cant*u; hi=line+(3.6+.6*(i%2))*arch; lo=line-3.1*arch
    g=lambda cx,cz,rx,rz:f.gaussian(xx,z,cx,cz,rx,rz)*np.clip(np.cos(a)*3,0,1)
    # Continuous convex globe, upper lid, lower roll and recessed tarsal crease.
    y+=2.6*g(eye,line,12,4)+2.4*g(eye,hi+1.4,13,1.9)+1.6*g(eye,lo-.9,11,1.4)-1.4*g(eye,hi+4.0,12,1.4)
    # Forehead, chin, cheek and nose have character-specific profiles.
    y+=[3,-1,6,1,1,-2][i]*g(0,20,32,14)+[2,0,3,-2,-1,1][i]*g(eye,140,23,9)
    y+=(1 if i in (1,3,5) else 4)*g(47,102,19,14)
    y+=[0,5,0,3,-2,4][i]*g(44,76,21,24)
    y+=[1,3,-1,2,-1,2][i]*g(eye,129,20,12)
    y+=3*g(8,53,8,2.7)+3.6*g(0,46,19,2.7)-2*g(0,49,22,1.3)
    # Give the hair a raised, swept crown and a broken edge at the temples.
    roots=f.sigmoid((z-f.hairline(i,a))/1.8)
    growth=roots*(2.5+.65*np.sin(15*a+z*.045))
    x+=growth*np.sin(a); y+=growth*np.cos(a); zz+=roots*np.clip((z-165)/78,0,1)*4
    x*=1+np.array([.032,-.026,.080,-.045,.013,-.012])[i]*np.exp(-((z-46)/26)**2)
    zz+=(np.array([-2,2,-5,1,3,-2])[i]*np.exp(-((z-48)/25)**2))
    zz+=[2,10,1,5,2,7][i]*np.exp(-(z/67)**2)
    n=len(angles); indices=[]; slots=[]
    scalp=mat.copy(); scalp.name=mat.name.replace('Skin_','Hair_')
    scalp.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.84
    eye_mat=mat.copy(); eye_mat.name=mat.name.replace('Skin_','Eyes_')
    eye_mat.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.46
    eye_mat.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.23
    for j in range(len(levels)-1):
        for k in range(n-1):
            p=j*n+k; indices.append((p,p+n,p+n+1,p+1))
            av=(angles[k]+angles[k+1])*.5; h=(z[j,k]+z[j+1,k+1])*.5
            hairline=f.hairline(i,av)
            slots.append(2 if h>hairline+3 else int(levels[j] in (124,125) and abs((ex[j,k]+ex[j,k+1])*.5-eye)<14.4 and abs(av)<1.1))
    # Close polar rings; the UV seam has coincident positions.
    for j in (0,len(levels)-1):
        ids=tuple(range(j*n,j*n+n-1))
        indices.append(ids if j==0 else ids[::-1]); slots.append(2 if j else 0)
    pts=np.column_stack([x.ravel()*.001,y.ravel()*.001+.012,zz.ravel()*.001+1.494])
    me=bpy.data.meshes.new('Portrait'); me.from_pydata(pts,[],indices)
    for m in (mat,eye_mat,scalp): me.materials.append(m)
    me.polygons.foreach_set('material_index',slots)
    uv=me.uv_layers.new(name='PortraitUV')
    coords=np.stack(((i%3+(a/pi+1)*.5)/3,(i//3+z/248)/2),axis=-1).reshape(-1,2)
    for p in me.polygons:
        p.use_smooth=True
        for j in p.loop_indices: uv.data[j].uv=coords[me.loops[j].vertex_index]
    return me


def hair_details(c, mesh, i, hair):
    """Seat individual locks against the finished cheek, brow and scalp surfaces."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    bvh=BVHTree.FromPolygons([v.co for v in mesh.vertices],
                             [p.vertices[:] for p in mesh.polygons])
    def point(a,h,lift):
        direction=Vector((np.sin(a),np.cos(a),0))
        origin=Vector((0,.012,1.494+h*.001))+direction*.25
        pos,normal,_,_=bvh.ray_cast(origin,-direction)
        return pos+direction*lift if pos is not None else origin-direction*.21
    if i in (0,2):
        # Refine the textured quads around the whiskers before displacing them.
        # Interpolating the existing UVs keeps stubble continuous at the borders.
        import bmesh
        bm=bmesh.new(); bm.from_mesh(mesh)
        uv=bm.loops.layers.uv.active
        def coords(loop):
            u,v=loop[uv].uv
            return ((u*3-i%3)*2-1)*np.pi,(v*2-i//3)*248
        edges=set()
        for face in bm.faces:
            a,h=coords(face.loops[0])
            if abs(a)<.46 and 48<h<71:
                edges.update(face.edges)
        bmesh.ops.subdivide_edges(bm,edges=list(edges),cuts=1,use_grid_fill=True)
        for vert in bm.verts:
            if not vert.link_loops: continue
            a,h=coords(vert.link_loops[0])
            x=abs(vert.co.x*1000)
            mid=62-.28*x+2*np.exp(-((x-7)/7)**2)
            wing=4.8*np.exp(-((h-mid)/4.5)**2-(x/25)**6)*max(0,np.cos(a))**3
            beard=0
            if i==0:
                edge=36+.50*x+13*np.exp(-((abs(a)-1.4)/.23)**2)
                beard=5*f.sigmoid((edge-h)/3)*f.sigmoid((1.58-abs(a))*12)
            lift=.001*(wing+beard)
            vert.co+=Vector((lift*np.sin(a),lift*np.cos(a),-.00045*beard*np.exp(-(h/22)**2)))
        bm.to_mesh(mesh); bm.free(); mesh.update()
    if i in (1,3,5):
        for side in (-1,1):
            for k in range(3):
                start=.77+.14*k
                c.cord([point(side*(start+.52*t+.08*np.sin(t*np.pi)),181-66*t-4*k,.0015)
                        for t in np.linspace(0,1,7)],
                       [.002,.0038,.0046,.0046,.0038,.0023,.0005],hair,'head',5)


