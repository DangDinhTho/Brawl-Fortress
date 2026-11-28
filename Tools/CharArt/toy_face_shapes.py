"""Face shapes of the toy characters, written into Tools/CharArt/export/Toy<Name>Rig.json AFTER every export from
Blender (the export numbers its vertices anew, so shapes are never carried over from an older json):

  python Tools/CharArt/toy_face_shapes.py        (from the project folder; then BuildRig in Unity)

  Blink       the eye components squashed to a line, the brows 1 unit lower; with `socket` the paint under the eye
              (a dark socket) closes with it
  MouthClose  the lower lip and chin come up to the upper lip, teeth / tongue go onto the closing line and back
              behind the lips. `amount` < 1 = the mouth only narrows (Heavy: his mouth is modelled wide open, a full
              close breaks the lips)

It also mends the head's mesh: small holes are filled (the far side's outline showed through them as black
triangles) and triangles whose texture area runs over dark texels between two islands get one flat skin texel.
ToyProportions plays both shapes in the menu only (showcase). Previews: scratch images named <rig>_shapes.png."""
import json, os, sys, time, collections
import numpy as np
from PIL import Image, ImageDraw
sp="Tools/CharArt/preview/"
def load(rig, tex):
    j=json.load(open('Tools/CharArt/export/'+rig+'.json')); p=[x for x in j['parts'] if x['name']=='ToyBody'][0]
    pos=np.array(p['pos']).reshape(-1,3); uv=np.array(p['uv']).reshape(-1,2); tri=np.array(p['tri']).reshape(-1,3)
    im=np.asarray(Image.open('Assets/Art/Characters/ToyDemo/'+tex).convert('RGB'),dtype=float)/255
    H,W=im.shape[:2]
    col=im[np.clip(((1-uv[:,1]%1)*H).astype(int),0,H-1),np.clip(((uv[:,0]%1)*W).astype(int),0,W-1)]
    # weld by position
    key={}; wid=np.zeros(len(pos),int)
    for i,q in enumerate(np.round(pos,3)):
        wid[i]=key.setdefault(tuple(q),len(key))
    par=list(range(len(key)))
    def find(x):
        while par[x]!=x: par[x]=par[par[x]]; x=par[x]
        return x
    for a,b,c in wid[tri]:
        for x,y in ((a,b),(b,c)):
            fx,fy=find(x),find(y)
            if fx!=fy: par[fx]=fy
    comp=np.array([find(w) for w in wid])
    hb=p['bones'].index('bip_head'); hw=np.array([sum(w for bi,w in ws if bi==hb) for ws in p['bw']])
    return j,p,pos,uv,tri,col,comp,hw

def ss(t):
    t=np.clip(t,0,1); return t*t*(3-2*t)
CFG={
 'ToyHeavyRig': dict(by_colour=True, socket=True, amount=0.55, tex='ToyHeavy_red.png', eyes=[(6,8.8,133.6,139.3),(-8.9,-6.1,133.6,139.3)], brows=[(2.3,11.4,138.6,145.3),(-11.5,-2.3,138.6,145.3)], box=(-13.5,13.5,119,130.2,-12), chin=9.0, view=(-18,18,112,148)),
 'ToyDemomanRig': dict(socket=True, tex='ToyDemoman_red.png', eyes=[(-16.8,-6.9,141.0,151.5)], brows=[(-19.2,-4.8,146.2,155.8)], box=(-12.5,12.5,122.5,132.8,-14), chin=6.5, view=(-26,26,116,160)),
}
for rig,c in CFG.items():
    j,p,pos,uv,tri,col,comp,hw=load(rig,c['tex'])
    im=np.asarray(Image.open('Assets/Art/Characters/ToyDemo/'+c['tex']).convert('RGB'),dtype=float)/255; TH,TW=im.shape[:2]
    fixed=0; add_pos=[]; add_nrm=[]; add_uv=[]; add_bw=[]
    nrm=np.array(p['nrm']).reshape(-1,3)
    for k,t in enumerate(tri):
        if hw[t].min()<0.5 or col[t].max(1).min()<0.4: continue
        cc=pos[t].mean(0)
        # dark paint under the eyes and in the mouth is meant
        if any(b[0]-2.5<cc[0]<b[1]+2.5 and b[2]-2.5<cc[2]<b[3]+2.5 for b in c['eyes']) and cc[1]<0: continue
        if c['box'][0]-2<cc[0]<c['box'][1]+2 and c['box'][2]-2<cc[2]<c['box'][3]+2 and cc[1]<c['box'][4]+6: continue
        u=uv[t]*[TW,TH]; u[:,1]=TH-u[:,1]
        x0,x1=int(np.floor(u[:,0].min())),int(np.ceil(u[:,0].max())); y0,y1=int(np.floor(u[:,1].min())),int(np.ceil(u[:,1].max()))
        if x1<=x0 or y1<=y0: continue
        straddles=(x1-x0)*(y1-y0)>4000   # a triangle over two texture islands (a filled hole)
        bad=straddles
        den=(u[1,1]-u[2,1])*(u[0,0]-u[2,0])+(u[2,0]-u[1,0])*(u[0,1]-u[2,1])
        if not straddles and abs(den)>=1e-9:
            gx,gy=np.meshgrid(np.arange(x0,x1+1)+0.5,np.arange(y0,y1+1)+0.5)
            a_=((u[1,1]-u[2,1])*(gx-u[2,0])+(u[2,0]-u[1,0])*(gy-u[2,1]))/den
            b_=((u[2,1]-u[0,1])*(gx-u[2,0])+(u[0,0]-u[2,0])*(gy-u[2,1]))/den
            ins=(a_>=0)&(b_>=0)&(a_+b_<=1)
            if ins.sum()>=4:
                pix=im[np.clip(gy.astype(int),0,TH-1),np.clip(gx.astype(int),0,TW-1)][ins]
                dark=(pix.max(1)<0.3)
                bad=dark.sum()>=2 and dark.mean()>0.03
        if bad:
            best=t[int(np.argmax(col[t].max(1)))]
            base=len(pos)+len(add_pos)
            for q in t:
                add_pos.append(pos[q]); add_nrm.append(nrm[q]); add_uv.append(uv[best]); add_bw.append(p['bw'][q])
            tri[k]=[base,base+1,base+2]; fixed+=1
    if fixed:
        p['pos']=np.vstack([pos,add_pos]).round(4).reshape(-1).tolist(); p['nrm']=np.vstack([nrm,add_nrm]).round(4).reshape(-1).tolist()
        p['uv']=np.vstack([uv,add_uv]).round(5).reshape(-1).tolist(); p['bw']=p['bw']+add_bw; p['tri']=tri.reshape(-1).tolist()
    print(rig,'dark-sliver triangles given one flat skin texel:',fixed)
    # small holes in the head's skin (a few triangles missing at a temple): the far side's outline shows through as
    # black triangles. Every closed loop of up to 6 open edges on the head is filled with a fan.
    pos=np.array(p['pos']).reshape(-1,3); tri=np.array(p['tri']).reshape(-1,3)
    hbi=p['bones'].index('bip_head'); hwv=np.array([sum(w for bi,w in ws if bi==hbi) for ws in p['bw']])
    wkey={}; wid=np.array([wkey.setdefault(tuple(q),len(wkey)) for q in np.round(pos,3)])
    edge={}
    for t in tri:
        for a,b in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])): edge[(wid[a],wid[b])]=(a,b)
    bnd={k:v for k,v in edge.items() if (k[1],k[0]) not in edge}
    nxt={}
    for (a,b),(ia,ib) in bnd.items(): nxt.setdefault(a,[]).append((b,ia,ib))
    done=set(); filled=0; extra=[]
    for (a,b) in list(bnd):
        if (a,b) in done: continue
        loop=[]; cur=a; okk=True
        while True:
            if cur not in nxt or len(nxt[cur])!=1 or len(loop)>6: okk=False; break
            b2,ia,ib=nxt[cur][0]; loop.append(ia); done.add((cur,b2)); cur=b2
            if cur==a: break
        if not okk or len(loop)<3 or any(hwv[v]<0.5 for v in loop): continue
        for q in range(1,len(loop)-1): extra.append([loop[0],loop[q+1],loop[q]])
        filled+=1
    # holes that share a corner (the loop walk stops there): every triangle of three open edges is one hole
    if extra: tri=np.vstack([tri,np.array(extra)])
    edge={}
    for t in tri:
        for x,y in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])): edge[(wid[x],wid[y])]=(x,y)
    bnd={k:v for k,v in edge.items() if (k[1],k[0]) not in edge and hwv[v[0]]>0.5 and hwv[v[1]]>0.5}
    out={}
    for (x,y),v in bnd.items(): out.setdefault(x,[]).append((y,v))
    more=[]; used=set()
    for (x,y),(ix,iy) in bnd.items():
        if (x,y) in used: continue
        for z,(iy2,iz) in out.get(y,[]):
            if (z,x) in bnd and (y,z) not in used and (z,x) not in used:
                more.append([ix,iz,iy]); used.update({(x,y),(y,z),(z,x)}); break
    if more: tri=np.vstack([tri,np.array(more)])
    if extra or more: p['tri']=tri.reshape(-1).tolist()
    print(rig,'small holes in the head filled:',filled+len(more),'with',len(extra)+len(more),'triangles')
    uv=np.array(p['uv']).reshape(-1,2)
    hb=p['bones'].index('bip_head'); hw=np.array([sum(w for bi,w in ws if bi==hb) for ws in p['bw']])
    col=im[np.clip(((1-uv[:,1]%1)*TH).astype(int),0,TH-1),np.clip(((uv[:,0]%1)*TW).astype(int),0,TW-1)]
    comp=np.concatenate([comp,np.full(len(pos)-len(comp),-1)])
    n=len(pos); shapes={}
    cs=collections.Counter(comp.tolist())
    def comp_of(b):
        out=[]
        for k,cnt in cs.items():
            m=comp==k; lo,hi=pos[m].min(0),pos[m].max(0)
            if cnt<600 and abs(lo[0]-b[0])<0.3 and abs(hi[0]-b[1])<0.3 and abs(lo[2]-b[2])<0.3 and abs(hi[2]-b[3])<0.3: out.append(k)
        assert len(out)==1,(rig,b,out); return comp==out[0]
    # ---- Blink: the eyes squashed to a line, the brows a little lower
    d=np.zeros((n,3))
    for b in c['eyes']:
        m=comp_of(b); zc=(pos[m][:,2].min()+pos[m][:,2].max())/2; d[m,2]=(zc-pos[m][:,2])*0.92
        # what is painted on the face under the eye (a dark socket) closes with it
        xc=(b[0]+b[1])/2; rx=(b[1]-b[0])/2; rz=(b[3]-b[2])/2
        rho=np.sqrt(((pos[:,0]-xc)/rx)**2+((pos[:,2]-zc)/rz)**2)
        under=(~m)&(hw>0.5)&(rho<1.5)&(pos[:,1]<pos[m][:,1].max()+3.0)&c.get('socket',False)
        for bb in c['brows']: under&=~comp_of(bb)
        d[under,2]=((zc-pos[:,2])*0.9*(1-ss((rho-1.0)/0.5)))[under]
    for b in c['brows']:
        d[comp_of(b),2]=-1.0
    shapes['Blink']=d
    # ---- MouthClose
    x0,x1,z0,z1,yf=c['box']
    inbox=(pos[:,0]>x0)&(pos[:,0]<x1)&(pos[:,2]>z0)&(pos[:,2]<z1)&(pos[:,1]<yf)&(hw>0.5)
    white=inbox&(col.min(1)>0.5)&((col.max(1)-col.min(1))<0.3)
    xs=np.arange(np.floor(pos[white][:,0].min()),np.ceil(pos[white][:,0].max())+1e-6,1.0)
    top=np.full(len(xs),np.nan); bot=np.full(len(xs),np.nan)
    for i,x in enumerate(xs):
        m=white&(np.abs(pos[:,0]-x)<0.9)
        if m.sum()>=2: top[i]=pos[m][:,2].max(); bot[i]=pos[m][:,2].min()
    ok=~np.isnan(top); top=np.interp(xs,xs[ok],top[ok]); bot=np.interp(xs,xs[ok],bot[ok])
    k=np.array([1,2,3,2,1.])/9
    sm=lambda a: np.convolve(np.pad(a,2,mode='edge'),k,mode='valid')
    top,bot=sm(top),sm(bot)
    xl,xr=xs[ok][0],xs[ok][-1]
    T=lambda x: np.interp(x,xs,top); B=lambda x: np.interp(x,xs,bot)
    line=lambda x: T(x)-0.12*(T(x)-B(x))
    lat=lambda x: ss((x-(xl-2.6))/1.6)*ss(((xr+2.6)-x)/1.6)
    X,Y,Z=pos[:,0],pos[:,1],pos[:,2]
    region=(X>xl-3)&(X<xr+3)&(Y<yf+6)&(hw>0.5)
    skinlike=~((col.min(1)>0.5)&((col.max(1)-col.min(1))<0.3))
    inner=region&(X>=xl-0.3)&(X<=xr+0.3)&(((Z<=T(X)+0.05)&(Z>=B(X)-0.05))|(~skinlike&(Z<=T(X)+1.2)&(Z>=B(X)-1.2)))
    frontmost=np.array([Y[region&(np.abs(X-x)<1.2)].min() if (region&(np.abs(X-x)<1.2)).any() else 0 for x in X])
    edge_lo=inner&skinlike&(Z<B(X)+0.6)&(Y<frontmost+2.0)
    edge_hi=inner&skinlike&(Z>T(X)-0.6)&(Y<frontmost+2.5)
    inner&=~edge_lo&~edge_hi
    d=np.zeros((n,3))
    gap=line(X)-B(X)
    # the inside (teeth, tongue, cavity): onto the closing line and back behind the lips
    d[inner,2]=(line(X)-Z)[inner]*lat(X)[inner]; d[inner,1]=7.0*lat(X)[inner]
    # depth of the two lip edges along the mouth: the lower lip tucks just behind the upper one
    def edge_y(mask):
        out=np.full(len(xs),np.nan)
        for i,x in enumerate(xs):
            m=mask&(np.abs(X-x)<1.3)
            if m.sum()>=2: out[i]=np.percentile(Y[m],20)
        okk=~np.isnan(out)
        return sm(np.interp(xs,xs[okk],out[okk])) if okk.any() else None
    yu=edge_y(region&~inner&skinlike&(Z>T(X)-0.8)&(Z<T(X)+1.0)&(Y<frontmost+2.5))
    yl=edge_y(region&~inner&skinlike&(Z<B(X)+0.8)&(Z>B(X)-1.0)&(Y<frontmost+2.5))
    if yl is None: yl=edge_y(region&~inner&(Z<B(X)+0.8)&(Z>B(X)-2.5))
    tuck=(np.interp(X,xs,yu)+0.45-np.interp(X,xs,yl)) if (yu is not None and yl is not None) else np.zeros(n)
    print('   tuck',np.round(np.percentile(tuck[region],[5,50,95]),1))
    # the lower lip and the chin under it come up, less and less down to the chin
    below=region&~inner&(Z<B(X)+0.6)&(Y<yf+6)
    g=1-ss((B(X)-Z)/c['chin'])
    d[below,2]=((gap+0.9)*g*lat(X))[below]
    d[below,1]=(tuck*g*lat(X))[below]
    # the upper lip comes down the little that is left
    above=region&~inner&(Z>T(X)-0.6)&(Z<T(X)+3.0)
    d[above,2]=(-(T(X)-line(X))*(1-ss((Z-T(X))/3.0))*lat(X))[above]
    if c.get('by_colour'):
        # a face whose mouth is the only thing in the box that is not skin: inside = everything not skin-coloured;
        # every skin vertex in the opening is lip and goes to the closing line from its own side
        r_,g_,b_=col[:,0],col[:,1],col[:,2]
        skin=(r_>0.5)&(g_/np.maximum(r_,1e-6)>0.5)&(g_/np.maximum(r_,1e-6)<0.86)&(b_/np.maximum(r_,1e-6)<0.86)
        openx=(X>=xl-1.6)&(X<=xr+1.6)
        inner=region&openx&~skin&(Z<=T(X)+1.5)&(Z>=B(X)-1.5)
        mid=(T(X)+B(X))/2
        lat=lambda x: ss((x-(xl-6.0))/5.0)*ss(((xr+6.0)-x)/5.0)
        region=(X>xl-6.5)&(X<xr+6.5)&(Y<yf+6)&(hw>0.5)
        d=np.zeros((n,3))
        d[inner,2]=(line(X)-Z)[inner]; d[inner,1]=7.0
        lip=region&~inner
        lower=lip&(Z<mid); upper=lip&(Z>=mid)&(Z<T(X)+3.0)
        in_lo=lower&(Z>=B(X)-0.4)
        d[in_lo,2]=((line(X)+0.9-Z)*lat(X))[in_lo]
        out_lo=lower&~in_lo
        d[out_lo,2]=((line(X)+0.9-B(X)+0.4)*(1-ss((B(X)-0.4-Z)/c['chin']))*lat(X))[out_lo]
        in_up=upper&(Z<=T(X)+0.4)
        d[in_up,2]=((line(X)-Z)*lat(X))[in_up]
        out_up=upper&~in_up
        d[out_up,2]=(-(T(X)+0.4-line(X))*(1-ss((Z-T(X)-0.4)/2.6))*lat(X))[out_up]
        print('   by colour: inner',int(inner.sum()),'lower lip',int(in_lo.sum()),'upper lip',int(in_up.sum()))
    shapes['MouthClose']=d*c.get('amount',1.0)
    print(rig,'opening x',xl,xr,'gap at centre',round(float(T(0)-B(0)),1),'inner',int(inner.sum()),'lower lip + chin',int((below&(np.abs(d[:,2])>0.05)).sum()),'white seeds',int(white.sum()),'blink verts',int((np.abs(shapes['Blink'][:,2])>1e-6).sum()))
    out={}
    for name,dd in shapes.items():
        idx=np.where(np.abs(dd).max(1)>1e-5)[0]
        out[name]={'idx':idx.tolist(),'d':np.round(dd[idx],4).reshape(-1).tolist()}
    p['shapes']=out
    import time
    data=json.dumps(j)
    for attempt in range(15):
        try:
            open('Tools/CharArt/export/'+rig+'.json','w').write(data); break
        except OSError:
            time.sleep(1)
    else: raise SystemExit('could not write '+rig)
    # preview: front view, open / closed / blink
    vx0,vx1,vz0,vz1=c['view']; S=22; W=int((vx1-vx0)*S); H=int((vz1-vz0)*S)
    img=Image.new('RGB',(W*3,H),(90,100,125)); dr=ImageDraw.Draw(img)
    for k,dd in enumerate((np.zeros((n,3)),shapes['MouthClose'],shapes['Blink']+shapes['MouthClose'])):
        q=pos+dd
        tr=[t for t in tri if max(t)<n and all(hw[i]>0.5 for i in t) and all(vx0-2<q[i][0]<vx1+2 and vz0-2<q[i][2]<vz1+2 for i in t)]
        tr.sort(key=lambda t:-np.mean([q[i][1] for i in t]))
        for t in tr:
            a,b,cc=q[t[0]],q[t[1]],q[t[2]]
            nrm=np.cross(b-a,cc-a)
            if nrm[1]>0: continue
            sh=0.75+0.25*abs(nrm[1])/(np.linalg.norm(nrm)+1e-9)
            dr.polygon([((q[i][0]-vx0)*S+k*W,(vz1-q[i][2])*S) for i in t],fill=tuple(int(255*min(1,x*sh)) for x in col[list(t)].mean(0)))
    img.save(sp+rig+'_shapes.png')
