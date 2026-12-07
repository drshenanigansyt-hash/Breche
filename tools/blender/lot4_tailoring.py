"""Parametric cut panels and turned accessories. Coordinates in armature rest space."""
from math import sin, cos, pi, tau
import bpy
import numpy as np
from mathutils import Vector

def material(name, rgb, rough=.78, metal=0):
    m=bpy.data.materials.new(name)
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*rgb,1)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    m.diffuse_color=(*rgb,1)
    return m

class Cutter:
    def __init__(self):
        self.verts=[]; self.faces=[]; self.uv=[]; self.slots=[]; self.indices=[]; self.bones=[]

    def grid(self, rows, mat, bone, wrap=False, cap=False):
        start=len(self.verts)
        h,w=len(rows),len(rows[0])
        if mat not in self.slots: self.slots.append(mat)
        def face(ids,uv):
            self.faces.append([start+p for p in ids]); self.indices.append(self.slots.index(mat)); self.uv.extend(uv)
        for row in rows:
            self.verts.extend(row); self.bones.extend([bone]*w)
        end=w if wrap else w-1
        for j in range(h-1):
            for i in range(end):
                k=(i+1)%w; a=j*w
                face((a+i,a+k,a+w+k,a+w+i),[(i/end,j/(h-1)),((i+1)/end,j/(h-1)),((i+1)/end,(j+1)/(h-1)),(i/end,(j+1)/(h-1))])
        if cap:
            for j in (0,h-1):
                ids=list(range(w)) if j else list(reversed(range(w)))
                face([j*w+i for i in ids],[(.5+.48*cos(tau*i/w),.5+.48*sin(tau*i/w)) for i in ids])

    def loft(self, center, rings, mat, bone, n=24, detail=None):
        rows=[]
        for j,(z,x,y) in enumerate(rings):
            rows.append([tuple(Vector(center)+Vector((x*cos(a),y*sin(a),z))+Vector(detail(j,a) if detail else (0,0,0))) for a in np.arange(n)*tau/n])
        self.grid(rows,mat,bone,True,True)

    def oval(self,c,r,mat,bone,n=16):
        self.loft(c,[(r[2]*sin(a),r[0]*max(.02,cos(a)),r[1]*max(.02,cos(a))) for a in np.linspace(-pi/2,pi/2,9)],mat,bone,n)

    def cord(self,pts,radius,mat,bone,n=8):
        pts=list(map(Vector,pts)); rows=[]
        for i,p in enumerate(pts):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            a=t.cross(Vector((1,0,0)) if abs(t.x)<.85 else Vector((0,1,0))).normalized()
            b=t.cross(a); r=radius[i] if isinstance(radius,list) else radius
            rows.append([p+float(r)*(a*cos(k*tau/n)+b*sin(k*tau/n)) for k in range(n)])
        self.grid(rows,mat,bone,True,True)

    def panel(self,levels,mat,bone,trim=None,phase=0):
        # Curved sewn textile over the chest. Levels give hem height, width, centre depth and dart.
        rows=[]
        for z,w,y,bow in levels:
            rows.append([(u*w,y-bow*u*u+.0017*cos(2*pi*u+phase),z+.0035*u*u) for u in np.linspace(1,-1,11)])
        self.grid(rows,mat,bone)
        if trim:
            for edge in (rows[0],rows[-1],[r[0] for r in rows],[r[-1] for r in rows]):
                self.cord(edge,.0021,trim,bone,6)

    def object(self,name,arm,swatch=None):
        me=bpy.data.meshes.new(name); me.from_pydata(self.verts,[],self.faces); me.update()
        for m in self.slots: me.materials.append(m)
        me.polygons.foreach_set('material_index',self.indices)
        uv=me.uv_layers.new(name='KitUV')
        coords=np.array(self.uv)
        for p in me.polygons:
            p.use_smooth=True
            if swatch is not None and self.slots[p.material_index].name.startswith('Tint_'):
                l=p.loop_start; sl=slice(l,l+p.loop_total)
                coords[sl]=swatch[0]+coords[sl,0:1]*swatch[1]+coords[sl,1:2]*swatch[2]
        uv.uv.foreach_set('vector',coords.astype('f').ravel())
        ob=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(ob)
        for b in set(self.bones):
            ob.vertex_groups.new(name=b).add([j for j,v in enumerate(self.bones) if v==b],1,'REPLACE')
        ob.parent=arm; ob.modifiers.new('Armature','ARMATURE').object=arm
        return ob

