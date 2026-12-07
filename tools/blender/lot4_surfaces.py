"""Tileable relief for the new leather, twill and knitted yarn."""
import bpy,numpy as np
from math import tau

def finish(palette,folder):
    rng=np.random.default_rng(59)
    n=256; y,x=np.mgrid[:n,:n]/n
    leather=(.26*np.sin(tau*(11*x+4*y)+1.4*np.sin(tau*(3*x-5*y)))+
            .12*np.sin(tau*(15*y-8*x)+2*np.sin(tau*5*y))+.09*rng.normal(size=x.shape))
    knit=.6*np.cos(tau*(24*x+.38*np.sin(tau*16*y)))+.28*np.cos(tau*32*y)
    weave=.32*np.sin(tau*32*x)*np.cos(tau*16*y)+.35*np.cos(tau*32*y)
    for name,height,names in [('Fleur',leather,('Cuir_fauve','Cuir_bords')),('Maille',knit,('Maille_prune','Maille_cote')),('Twill',weave,('Toile_petrole','Joint','Ceramique'))]:
        dx=(np.roll(height,1,1)-np.roll(height,-1,1))*.42; dy=(np.roll(height,1,0)-np.roll(height,-1,0))*.42
        normal=np.stack([dx,dy,np.ones_like(x)],axis=-1); normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
        im=bpy.data.images.new('Etoffes_'+name+'_normal',width=n,height=n,alpha=False)
        im.colorspace_settings.name='Non-Color'
        rgba=np.ones((n,n,4),dtype='f'); rgba[:,:,:3]=normal*.5+.5; im.pixels.foreach_set(rgba.ravel())
        im.filepath_raw=str(folder/(im.name+'.png')); im.file_format='PNG'; im.save()
        for key in names:
            nt=palette[key].node_tree; bs=nt.nodes.get('Principled BSDF')
            tex=nt.nodes.new('ShaderNodeTexImage'); tex.image=im
            bump=nt.nodes.new('ShaderNodeNormalMap'); bump.inputs['Strength'].default_value=.48
            nt.links.new(tex.outputs['Color'],bump.inputs['Color']); nt.links.new(bump.outputs[0],bs.inputs['Normal'])

