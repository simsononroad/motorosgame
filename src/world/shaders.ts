import { SURF, SURF_SCALE } from './types';
/** minden világ-shader közös része: fény, árnyék, ég, köd, lyukak */
export const COMMON = /* glsl */ `
#include <common>
#include <packing>
#include <lights_pars_begin>
#include <shadowmap_pars_fragment>
precision highp sampler2DArray;
uniform vec3 uCam, uSunDir, uSunCol, uSH[4], uFogCol; uniform vec4 uFog; uniform sampler2D uSky; uniform vec3 uSkyP; uniform float uTime, uWet, uNight;
uniform vec4 uHoleA[8], uHoleB[8]; uniform int uHoleN;
uniform vec4 uLamp[12]; uniform int uLampN; uniform vec3 uHeadP, uHeadD, uHeadC;
vec3 ambient(vec3 n){ return max(uSH[0]+uSH[1]*n.x+uSH[2]*n.y+uSH[3]*n.z, vec3(0.)); }
vec3 skyTex(vec3 d, float lod){ float u=atan(d.z,d.x)*.15915494+.5+uSkyP.x, v=acos(clamp(d.y,-1.,1.))*.31830989/uSkyP.y; vec3 c=textureLod(uSky,vec2(u,1.-min(v,.985)),lod).rgb; return c*c*4.*uSkyP.z; }
vec3 skySpec(vec3 r, float rough){ if(rough>.55){ return ambient(r)*1.1; } vec3 up=vec3(r.x,abs(r.y),r.z); vec3 c=skyTex(up,rough*8.+1.); return r.y<0.? c*.35 : c; }
vec3 fogColor(vec3 dir){ vec3 d=normalize(vec3(dir.x,max(dir.y,.02)+.03,dir.z)); return skyTex(d,5.); }
vec3 applyFog(vec3 c, vec3 W){ vec3 d=W-uCam; float L=length(d); vec3 v=d/max(L,1e-3); float h=max(.02,uFog.y); float hh=exp(-max(uCam.y-uFog.z,0.)*h); float t=v.y*h*L; float k=uFog.x*hh*L*(abs(t)>1e-3?(1.-exp(-t))/t:1.); float f=1.-exp(-max(k,0.)); if(f<.03) return mix(c,uFogCol*uSkyP.z,f); return mix(c,fogColor(v),f); }
float ign(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }
float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float vn(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y); }
void holes(vec3 W){ for(int i=0;i<uHoleN;i++){ vec2 d=W.xz-uHoleA[i].xy; vec2 l=vec2(d.x*uHoleA[i].z+d.y*uHoleA[i].w,-d.x*uHoleA[i].w+d.y*uHoleA[i].z); if(abs(l.x)<uHoleB[i].x&&abs(l.y)<uHoleB[i].y&&W.y>uHoleB[i].z-uHoleB[i].w&&W.y<uHoleB[i].z+3.) discard; } }
vec3 localLights(vec3 W, vec3 N){ vec3 e=vec3(0.); if(uNight<=0.) return e; for(int i=0;i<uLampN;i++){ vec3 l=uLamp[i].xyz-W; float d2=dot(l,l); if(d2>1200.) continue; float d=sqrt(d2); l/=d; float cone=smoothstep(.1,.75,l.y); e+=vec3(1.,.72,.42)*max(dot(N,l)*.8+.2,0.)*cone*uLamp[i].w/(d2+22.)*smoothstep(1200.,500.,d2); }
  vec3 h=uHeadP-W; float d2=dot(h,h),d=sqrt(d2); h/=max(d,.01); float ca=dot(-h,uHeadD); float up=-h.y-uHeadD.y; float b=smoothstep(.86,.985,ca)*smoothstep(.05,-.02,up)+.25*smoothstep(.6,.95,ca); e+=uHeadC*b*max(dot(N,h)*.75+.25,0.)/(d2*.012+4.); return e*uNight; }
float sunVis(){
#if defined(USE_SHADOWMAP) && NUM_DIR_LIGHT_SHADOWS > 1 && !defined(NOSH)
  return sunShadow2();
#else
  return 1.;
#endif
}
/** naptól elforduló felületnél nem kell árnyékot keresni */
float sunVis(vec3 n){ return dot(n,uSunDir)<=0.?0.:sunVis(); }
vec3 lit(vec3 alb, vec3 N, vec3 V, vec3 W, float rough, float f0, float ao, float sh){
  float nl=max(dot(N,uSunDir),0.), nv=max(dot(N,V),.02); vec3 H=normalize(V+uSunDir); float nh=max(dot(N,H),0.),vh=max(dot(V,H),0.); float a=max(rough*rough,.02),a2=a*a,d=nh*nh*(a2-1.)+1.;
  float D=a2/(3.14159*d*d), Vis=.25/max((nl*(1.-a*.5)+a*.5)*(nv*(1.-a*.5)+a*.5),.02), F=f0+(1.-f0)*pow(1.-vh,5.);
  vec3 E=uSunCol*(nl*sh); vec3 o=alb*(E*.31831+ambient(N)*ao); o+=E*min(D*Vis*F,40.);
  vec3 R=reflect(-V,N); float Fe=f0+(max(1.-rough,f0)-f0)*pow(1.-nv,5.); o+=skySpec(R,rough)*Fe*ao*(.35+.65*sh); if(uNight>0.) o+=(alb+f0*.5)*localLights(W,N); return o; }
vec3 pertN(vec3 W, vec3 N, vec2 uv, vec2 t){ vec3 p=dFdx(W),q=dFdy(W); vec2 a=dFdx(uv),b=dFdy(uv); vec3 q1=cross(q,N),p1=cross(N,p); vec3 T=q1*a.x+p1*b.x,B=q1*a.y+p1*b.y; float d=max(dot(T,T),dot(B,B)); float s=d==0.?0.:inversesqrt(d); return normalize(T*(t.x*s)+B*(t.y*s)+N*sqrt(max(1.-dot(t,t),.05))); }
`;
/** árnyék nélküli változat (ég, távoli terep, vezeték) */
export const COMMON_NS = '#define NOSH\n' + COMMON.replace('#include <shadowmap_pars_fragment>', '');
export const OUT = /* glsl */ `
#include <tonemapping_fragment>
#include <colorspace_fragment>
`;
export const VSH = /* glsl */ `
#ifdef USE_SHADOWMAP
#if NUM_DIR_LIGHT_SHADOWS > 0
uniform mat4 directionalShadowMatrix[ NUM_DIR_LIGHT_SHADOWS ]; varying vec4 vDirectionalShadowCoord[ NUM_DIR_LIGHT_SHADOWS ];
#endif
#endif
void shadowCoords(vec3 W, vec3 N){
#ifdef USE_SHADOWMAP
#if NUM_DIR_LIGHT_SHADOWS > 1
 vDirectionalShadowCoord[0]=directionalShadowMatrix[0]*vec4(W+N*.03,1.); vDirectionalShadowCoord[1]=directionalShadowMatrix[1]*vec4(W+N*.14,1.);
#elif NUM_DIR_LIGHT_SHADOWS > 0
 vDirectionalShadowCoord[0]=directionalShadowMatrix[0]*vec4(W+N*.05,1.);
#endif
#endif
}`;
const scale = `const float SC[${SURF.length}]=float[${SURF.length}](${SURF_SCALE.map((v) => v.toFixed(5)).join(',')});`;
// ------------------------------------------------------------------ talaj
export const groundV = /* glsl */ `
attribute vec4 w1, w2, tint; varying vec4 vA, vB, vT; varying vec3 vW, vN; ${VSH}
void main(){ vA=w1; vB=w2; vT=tint; vec4 w=modelMatrix*vec4(position,1.); vW=w.xyz; vN=normal; shadowCoords(vW,vN); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`;
export const groundF = COMMON + /* glsl */ `
uniform sampler2DArray tC, tN; varying vec4 vA, vB, vT; varying vec3 vW, vN;
const float GS[8]=float[8](.42,.34,.38,.3,.36,.3,.4,.22);
void main(){ holes(vW);
  vec3 dv=uCam-vW; float dist=length(dv); vec3 V=dv/dist; float w[8]=float[8](vA.x,vA.y,vA.z,vA.w,vB.x,vB.y,vB.z,vB.w);
  int a=0,b=1; float wa=-1.,wb=-1.; for(int i=0;i<8;i++){ if(w[i]>wa){ b=a; wb=wa; a=i; wa=w[i]; } else if(w[i]>wb){ b=i; wb=w[i]; } }
  float fr=smoothstep(8.,95.,dist+(vn(vec2(vW.x*.13+vW.z*.07,vW.z*.13-vW.x*.07))-.5)*70.); vec4 c1,c2; vec2 n1=vec2(0.),n2=vec2(0.); vec2 P=vW.xz; vec2 dx=dFdx(P),dy=dFdy(P);
  #define SMP(l,co,no) { float s=GS[l]; if(fr<1.){ co=textureGrad(tC,vec3(P*s,l),dx*s,dy*s); no=textureGrad(tN,vec3(P*s,l),dx*s,dy*s).xy*2.-1.; } if(fr>0.){ vec4 f=textureGrad(tC,vec3(mat2(.809,.588,-.588,.809)*P*s*.23+.37,l),mat2(.809,.588,-.588,.809)*dx*s*.23,mat2(.809,.588,-.588,.809)*dy*s*.23); co=fr<1.?mix(co,f,fr):f; } }
  SMP(a,c1,n1); float k=wb/(wa+wb+1e-4); vec3 alb=c1.rgb; float rg=c1.a; vec2 nn=n1;
  if(k>.04){ SMP(b,c2,n2); float t=(b>a?k:1.-k)-.5+(vn(mat2(.8,.6,-.6,.8)*P*.9)-.5)*.2+(vn(mat2(.5,.866,-.866,.5)*P*.23)-.5)*.3+(vn(P*4.1)-.5)*.1; float m=smoothstep(0.,1.,t*3.+.5); if(b<a) m=1.-m; m*=smoothstep(.04,.12,k); alb=mix(alb,c2.rgb,m); rg=mix(rg,c2.a,m); nn=mix(nn,n2,m); }
  float mac=.86+.28*vn(P*.09)*(.6+.8*vn(P*.017)); alb*=vT.rgb*mac; { float l=dot(alb,vec3(.3,.6,.1)); alb=mix(vec3(l),alb,.86); }
  vec3 N=normalize(vN); vec3 Ng=N; N=normalize(N+vec3(nn.x,0.,-nn.y)*.9*(1.-fr)); float sh=sunVis(N); float wet=uWet; alb*=1.-.35*wet; rg=mix(rg,.45,wet*.6);
  // fű áteresztés: a nap felé nézve világosabb
  float sss=pow(max(dot(-V,uSunDir),0.),3.)*.35*(wa*step(float(a),1.5)); vec3 o=lit(alb,N,V,vW,clamp(rg,.55,1.),.025,.92,sh)+alb*uSunCol*sh*sss*.31831; o=applyFog(o,vW); gl_FragColor=vec4(o,1.); ${OUT} }`;
// ------------------------------------------------------------------ utak
export const surfV = /* glsl */ `
attribute vec4 info, ext, tint; flat varying vec4 vI, vE; varying vec4 vT; varying vec3 vW, vN; varying vec2 vU; ${VSH}
void main(){ vI=info; vE=ext; vT=tint; vU=uv; vec4 w=modelMatrix*vec4(position,1.); vW=w.xyz; vN=normal; shadowCoords(vW,vN); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`;
export const roadF = COMMON + scale + /* glsl */ `
uniform sampler2DArray tC, tN, gC; flat varying vec4 vI, vE; varying vec4 vT; varying vec3 vW, vN; varying vec2 vU;
float ln(float x,float c,float w,float f){ float h=w*.5; return clamp((h+f*.5-abs(x-c))/f,0.,1.)*min(1.,w/f*1.2+.0); }
float dash(float v,float on,float per,float f){ float p=mod(v,per); return clamp((min(p,on-p)+f*.5)/f,0.,1.)*step(f,per) + step(per,f)*on/per; }
void main(){ holes(vW);
  vec3 dv=uCam-vW; float dist=length(dv); vec3 V=dv/dist; int L=int(vI.x+.5), M=int(vI.y+.5), K=int(vI.w+.5); float lanes=max(vI.z,1.); float wl=vE.x*.1, wr=vE.y*.1, wear=vE.z/255., seed=vE.w; float u=vU.x, v=vU.y; vec2 fw=fwidth(vU)+1e-4;
  vec3 N=normalize(vN); bool wld=vE.x>199.; vec2 uv=(L==0?vW.xz:vU)*SC[L]; vec4 c=texture(tC,vec3(uv,float(L))); vec2 n=texture(tN,vec3(uv,float(L))).xy*2.-1.; vec3 alb=c.rgb; float rg=c.a, f0=.035; float big=vn(vW.xz*.07), mid=vn(vW.xz*.6);
  bool asph=L==0;
  if(asph){
    // foltok, repedezett szakaszok, hosszanti kopás
    float useB=smoothstep(.70,.82,vn(vW.xz*.13+17.)+(mid-.5)*.12);
    if(useB>.01){ vec4 c2=texture(tC,vec3(vW.xz*.2,1.)); vec2 n2=texture(tN,vec3(vW.xz*.2,1.)).xy*2.-1.; float m=useB*smoothstep(.15,.55,mid*.5+big*.5); alb=mix(alb,c2.rgb*1.02,m); n=mix(n,n2,m); rg=mix(rg,c2.a,m); }
    alb*=mix(1.05,.97,wear)*(0.86+.3*big); alb*=.96+.1*mid;
    // javított foltok
    vec2 pc=vec2(floor(v/9.),seed); float ph=h21(pc*1.31); if(!wld&&K<8&&ph<wear*.34){ vec2 q=vec2((h21(pc+3.)-.5)*(wl+wr)*.7, (floor(v/9.)+.5)*9.); vec2 hs=vec2(.35+.9*h21(pc+5.),.5+2.6*h21(pc+9.)); vec2 d=abs(vec2(u,v)-q)-hs; float dd=max(d.x,d.y)+ (mid-.5)*.05; float inn=smoothstep(fw.x+.01,-.01,dd); alb*=mix(1.,.72+.22*h21(pc+11.),inn); float seam=smoothstep(.035+fw.x,.01,abs(dd)); alb*=1.-.45*seam; rg=mix(rg,.62,seam); }
    // keréknyom
    if(M>0&&dist<220.){ float lw=M==2?3.75:(wl+wr)/max(lanes,2.); float o=M==2?-wl+1.:-wl; float lp=mod(u-o,lw)-lw*.5; float tr=exp(-pow((abs(lp)-.78)/.32,2.)); alb*=1.-.1*tr; rg-=.08*tr; float oil=exp(-lp*lp*3.)*.07; alb*=1.-oil; }
    // aknafedél
    if(wear>.35&&!wld){ vec2 mc=vec2(floor(v/31.),seed+4.); if(h21(mc)<.55){ vec2 q=vec2((h21(mc+2.)-.5)*(wl+wr)*.5,(floor(v/31.)+.5)*31.); float r=length(vec2(u,v)-q); float f=max(fw.x,fw.y); float d=smoothstep(.33+f,.33,r); float ring=smoothstep(.02+f,.0,abs(r-.31)); float pat=.75+.25*step(.5,fract((u+v)*9.))*step(f,.06); alb=mix(alb,vec3(.09,.085,.08)*pat,d); alb*=1.-.5*ring; rg=mix(rg,.5,d); f0=mix(f0,.3,d);} }
  } else if(L==2){ alb*=.9+.2*big; if(M==2){ float x1=-wl+1.+lanes*3.75; float q=u+wl-1., lp=mod(q,3.75)-1.875; float on=step(0.,q)*step(u,x1+.1); float tr=exp(-pow((abs(lp)-.8)/.42,2.)); alb*=mix(1.02,mix(.66,.56,tr)*(.93+.14*mid),on)*vec3(1.,.985,.95); rg=mix(rg,.62,on*.5); } float j=smoothstep(.012+fw.y,.0,abs(mod(v,5.)-2.5)); alb*=1.-.4*j; }
  else if(L>=3&&L<=6){ alb*=.85+.3*big; }
  // burkolati jelek
  float P=0.; vec3 pc=vec3(.80,.80,.77); float fx=fw.x, fy=fw.y; bool cC=(K&1)==0,cL=(K&2)==0,cR=(K&4)==0;
  if(M==1){ float mu=(wr-wl)*.5*0.; if(cC) P=max(P,ln(u,mu,.12,fx)*dash(v,4.,12.,fy)); if(cL) P=max(P,ln(u,-wl+.22,.13,fx)); if(cR) P=max(P,ln(u,wr-.22,.13,fx)); }
  else if(M==2){ float x0=-wl+1.; if(cL) P=max(P,ln(u,x0,.18,fx)); for(float i=1.;i<lanes-.5;i++) P=max(P,ln(u,x0+i*3.75,.15,fx)*dash(v,6.,18.,fy)); float x1=x0+lanes*3.75; if(cR) P=max(P,ln(u,x1,.2,fx)); else P=max(P,ln(u,x1,.3,fx)*dash(v,3.,6.,fy)); if(u>x1+.1) { alb*=1.22; } }
  else if(M==3){ if(cL) P=max(P,ln(u,-wl+.35,.15,fx)); if(cR) P=max(P,ln(u,wr-.45,.15,fx)); }
  else if(M==4){ if(cC) P=max(P,ln(u,0.,.14,fx)*dash(v,3.,9.,fy)); pc=vec3(.74,.73,.64); }
  else if(M==5){ float lw=(wl+wr)/lanes; for(float i=1.;i<lanes-.5;i++) P=max(P,ln(u,-wl+i*lw,.13,fx)*dash(v,3.,9.,fy)); }
  else if(M==9){ float s=mod(v,.6)-.3; float on=smoothstep(.13+fy,.13-fy,abs(s))*step(abs(u),1.28); float far=smoothstep(.2,.6,fy); vec3 sc=vec3(.42,.4,.37)*(.85+.3*h21(vec2(floor(v/.6),2.))); alb=mix(alb*.85,mix(sc,alb*.9,far*.6),on); if(on>.5){ n*=.2; } alb=mix(alb,vec3(.22,.15,.1),.35*smoothstep(.35,.0,abs(abs(u)-.75))); }
  else if(M==10){ float w0=u<0.?-u-wl:u-wr; float t=clamp(w0/.5,0.,1.); vec3 g=mix(texture(gC,vec3(vW.xz*.3,1.)).rgb,texture(gC,vec3(vW.xz*.34,6.)).rgb,.35+.4*mid)*vec3(.92,.94,.86); float m=smoothstep(.25,.75,t+(mid-.5)*.9); alb=mix(alb*.92,g*1.05,m); f0=.02; rg=.95; }
  else if(M==11){ float ed=1.; } else if(M==21){ float s=mod(u,1.); P=smoothstep(.0,fx,s-.02)*smoothstep(.0,fx,.52-s); if(fx>.5) P=.5; float al=P*(.75+.25*mid)*step(.22,c.a*.5+mid*.6); alb=mix(alb,pc,al); if(al<.04) discard; P=0.; rg=.7; }
  else if(M==22){ float al=.9*(.7+.3*mid); alb=mix(alb,pc,al); }
  else if(M==23){ float s=mod(u,.9)-.45, h=(v+.45)/.45; float al=step(abs(s),.28*h); if(fx>.4) al=.5; if(al<.5) discard; alb=mix(alb,pc,.9); }
  if(P>0.){ float worn=mix(.95,.42,wear); float w=smoothstep(1.-worn-.35,1.-worn+.25,c.a*.45+mid*.35+big*.35); P*=.35+.65*w; alb=mix(alb,pc,P*.92); rg=mix(rg,.62,P); n*=1.-.5*P; }
  if(L==4&&abs(vN.y)<.6) alb=vec3(.5,.49,.46)*(.8+.3*mid); alb*=vT.rgb;
  float nf=1.-smoothstep(40.,140.,dist); N=pertN(vW,N,vU,n*nf*(asph?.75:1.)); float sh=sunVis(N);
  // víz az úton
  if(uWet>0.){ float pud=smoothstep(.52,.72,vn(vW.xz*.33)*.6+vn(vW.xz*1.3)*.25+big*.2)*uWet*smoothstep(.8,.98,vN.y); alb*=1.-.45*uWet; rg=mix(rg,mix(.42,.05,pud),uWet); f0=mix(f0,.04,uWet); N=normalize(mix(N,vN,pud*.95)); }
  vec3 o=lit(alb,N,V,vW,clamp(rg,.04,1.),f0,vT.a,sh); o=applyFog(o,vW); gl_FragColor=vec4(o,1.); ${OUT} }`;
// ------------------------------------------------------------------ épületek, tárgyak
export const instV = /* glsl */ `
#ifdef INST
attribute vec4 iP; attribute vec4 iQ; 
#endif
attribute vec4 info, ext, tint; flat varying vec4 vI, vE; varying vec4 vT; varying vec3 vW, vN; varying vec2 vU; ${VSH}
void main(){ vI=info; vE=ext; vT=tint; vU=uv; vec3 p=position, n=normal;
#ifdef INST
 float s=sin(iP.w),c=cos(iP.w); p*=iQ.x; p=vec3(p.x*c+p.z*s,p.y,-p.x*s+p.z*c)+iP.xyz; n=vec3(n.x*c+n.z*s,n.y,-n.x*s+n.z*c); vE.w=iQ.z*255.; vE.x=iQ.y;
#endif
 vec4 w=modelMatrix*vec4(p,1.); vW=w.xyz; vN=n; shadowCoords(vW,vN); gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.); }`;
export const buildF = COMMON + scale + /* glsl */ `
uniform sampler2DArray tC, tN; uniform float uLit; flat varying vec4 vI, vE; varying vec4 vT; varying vec3 vW, vN; varying vec2 vU;
void main(){ vec3 dv=uCam-vW; float dist=length(dv); vec3 V=dv/dist; int L=int(vI.x+.5); vec3 N=normalize(vN); if(!gl_FrontFacing) N=-N;
  vec2 uv=vU*SC[L]; vec4 c=texture(tC,vec3(uv,float(L))); vec2 n=texture(tN,vec3(uv,float(L))).xy*2.-1.; vec3 alb=c.rgb*vT.rgb; float rg=c.a, f0=.035, ao=vT.a; vec3 em=vec3(0.);
  float nf=1.-smoothstep(50.,160.,dist); float sh=sunVis(N);
  if(L>=20){ float g=c.a; alb=c.rgb; vec3 Nn=pertN(vW,N,vU,n*nf); rg=mix(.6,.06,g); vec2 cell=floor(vU*4.); float id=h21(floor(vW.xz*.37)+cell+floor(vW.y*.4)); vec3 R=reflect(-V,N+vec3(id-.5,(id-.5)*.3,.5-id)*.03); float fr=.05+.6*pow(1.-max(dot(N,V),0.),4.); vec3 o=lit(alb*(1.-.45*g),Nn,V,vW,.7,.03,ao,sh); if(g>.1){ vec3 rc=R.y>-.05?skyTex(normalize(vec3(R.x,max(R.y,.03),R.z)),2.5)*mix(.45,1.,smoothstep(.0,.3,R.y)):ambient(vec3(0.,-1.,0.))*.8; o=mix(o,rc,g*fr*1.4); float s=max(dot(R,uSunDir),0.); o+=uSunCol*sh*g*fr*pow(s,900.)*18.; if(uNight>0.&&uLit>0.){ float on=step(id,.34*uLit); vec3 lc=mix(vec3(1.,.66,.32),vec3(.85,.9,1.),step(.86,fract(id*37.))); o+=lc*on*g*uNight*(.35+.5*c.g); } } o=applyFog(o,vW); gl_FragColor=vec4(o,1.); ${OUT} return; }
  float big=vn(vW.xz*.31+vW.y*.4), st=vn(vec2(dot(vW.xz,vec2(1.3,.9))*2.2,vW.y*.22));
  if(L==8||L==9||L==14){ if(abs(vN.y)<.5){ alb*=.9+.16*big; alb*=mix(1.,.82+.2*st,.55); } } else if(L>=10&&L<=12){ alb*=.84+.32*big; }
  if(vI.y==1.){ alb=vec3(.03,.055,.055); rg=.06; n=vec2(sin(vW.x*9.+uTime*2.),cos(vW.z*8.+uTime*1.7))*.05; }
  if(vI.y==2.){ alb=vT.rgb*(.86+.16*big); f0=.3; rg=.46; n*=.12; } else if(vI.y==3.){ alb=vT.rgb*(.95+.07*big); f0=.045; rg=.34; n*=.06; }
  if(L==13||L==19){ f0=.12; rg=clamp(rg,.35,.7); n*=L==13?1.:.6; }
  alb*=1.-.3*uWet*step(.3,vN.y); if(uWet>0.) rg=mix(rg,.35,uWet*step(.3,vN.y));
  if(vI.y>200.){ em=vT.rgb*uNight*3.; }
  N=pertN(vW,N,vU,n*nf); vec3 o=lit(alb,N,V,vW,clamp(rg,.06,1.),f0,ao,sh)+em; o=applyFog(o,vW); gl_FragColor=vec4(o,1.); ${OUT} }`;
// ------------------------------------------------------------------ rácsok, drótháló (analitikus átlátszóság)
export const cutF = COMMON + /* glsl */ `
flat varying vec4 vI, vE; varying vec4 vT; varying vec3 vW, vN; varying vec2 vU;
float bar(float x,float per,float w,float f){ float p=abs(mod(x+per*.5,per)-per*.5); return clamp((w*.5+f*.5-p)/f,0.,1.)*min(1.,w/f+.0)*step(f,per)+step(per,f)*w/per; }
void main(){ int L=int(vI.x+.5); vec2 f=fwidth(vU)+1e-4; float u=vU.x,v=vU.y,a=0.; vec3 alb=vT.rgb*vT.rgb; float rg=.55,f0=.05;
  if(L==0){ a=bar(u,.115,.016,f.x); a=max(a,bar(v-.08,.84,.04,f.y)); a=max(a,bar(v-.8,1.,.03,f.y)); }
  else if(L==1){ vec2 q=vec2(u+v*1.,u-v*1.); vec2 g=f.xx+f.yy; a=max(bar(q.x,.07,.0045,g.x),bar(q.y,.07,.0045,g.y)); a=max(a,.0+bar(v-.98,1.,.012,f.y)); alb*=1.2; }
  else if(L==2){ a=bar(u,.125,.085,f.x)*step(v,.93+.05*cos(u*50.265)); a=max(a,bar(v-.2,.55,.07,f.y)*.98); rg=.85; f0=.03; }
  else if(L==4){ a=bar(u,.1,.02,f.x)*step(v,.95); a=max(a,bar(v-.96,2.,.07,f.y)); a=max(a,bar(v-.1,2.,.04,f.y)); a=max(a,bar(u,1.,.05,f.x)); f0=.12; rg=.5; }
  if(a<.02) discard; vec3 N=normalize(vN); vec3 V=normalize(uCam-vW); if(dot(N,V)<0.) N=-N; vec3 o=lit(alb,N,V,vW,rg,f0,.9,sunVis(N)); o=applyFog(o,vW); gl_FragColor=vec4(o,a); ${OUT} }`;
// ------------------------------------------------------------------ víz
export const waterF = COMMON + /* glsl */ `
varying vec4 vT; varying vec3 vW, vN; varying vec2 vU;
void main(){ vec3 dv=uCam-vW; float dist=length(dv); vec3 V=dv/dist; vec2 p=vW.xz; float t=uTime; vec2 e=vec2(.05,0.);
  #define WH(q) (vn((q)*.9+vec2(t*.35,t*.2))*.5+vn((q)*2.3-vec2(t*.5,-t*.31))*.3+vn((q)*6.1+t*.7)*.12)
  float h=WH(p), hx=WH(p+e.xy), hz=WH(p+e.yx); float k=.18/(1.+dist*.02); vec3 N=normalize(vec3((h-hx)*k/.05*.35,1.,(h-hz)*k/.05*.35)); vec3 R=reflect(-V,N); R.y=abs(R.y); float fr=.03+.97*pow(1.-max(dot(N,V),0.),5.); vec3 sky=skyTex(normalize(R+vec3(0.,.02,0.)),2.); vec3 deep=vec3(.035,.05,.03)*(ambient(vec3(0,1,0))+uSunCol*.2); float sh=sunVis(N); vec3 o=mix(deep,sky,fr); vec3 H=normalize(V+uSunDir); o+=uSunCol*sh*pow(max(dot(N,H),0.),700.)*5.; o=applyFog(o,vW); gl_FragColor=vec4(o,1.); ${OUT} }`;
// ------------------------------------------------------------------ vezeték
export const wireV = /* glsl */ `
attribute vec3 iA, iB; uniform vec2 uRes; varying float vAl; varying vec3 vW;
void main(){ vec3 p=mix(iA,iB,position.y); vec4 a=projectionMatrix*modelViewMatrix*vec4(iA,1.), b=projectionMatrix*modelViewMatrix*vec4(iB,1.); vec4 c=mix(a,b,position.y); vW=(modelMatrix*vec4(p,1.)).xyz; if(a.w<.1||b.w<.1){ gl_Position=vec4(2.,2.,2.,1.); return; } vec2 d=(b.xy/b.w-a.xy/a.w)*uRes; float l=length(d); d=l>1e-4?d/l:vec2(1.,0.); vec2 n=vec2(-d.y,d.x); float px=.016*projectionMatrix[1][1]*uRes.y*.5/c.w; float w=max(px,1.1); vAl=min(1.,px/w*1.15); c.xy+=n*position.x*w/uRes*c.w; gl_Position=c; }`;
export const wireF = COMMON_NS + /* glsl */ `varying float vAl; varying vec3 vW; void main(){ vec3 o=applyFog(vec3(.02),vW); gl_FragColor=vec4(o,vAl*.85); ${OUT} }`;
// ------------------------------------------------------------------ ég
export const skyV = /* glsl */ `varying vec3 vD; void main(){ vec4 c=vec4(position.xy,1.,1.); vec4 v=inverse(projectionMatrix)*vec4(position.xy,.5,1.); vD=mat3(inverse(viewMatrix))*(v.xyz/v.w); 
#ifdef USE_REVERSED_DEPTH_BUFFER
 gl_Position=vec4(position.xy,0.,1.);
#else
 gl_Position=vec4(position.xy,1.,1.);
#endif
}`;
export const skyF = COMMON_NS + /* glsl */ `varying vec3 vD; void main(){ vec3 d=normalize(vD); vec3 c=skyTex(d,0.); float s=dot(d,uSunDir); if(uNight<.5) c+=uSunCol*(smoothstep(.99996,.999985,s)*6.+pow(max(s,0.),1800.)*.35+pow(max(s,0.),90.)*.012); if(d.y<.06) c=mix(fogColor(d),c,smoothstep(-.005,.06,d.y)); gl_FragColor=vec4(c,1.); ${OUT} }`;
export const farV = /* glsl */ `attribute vec4 tint; varying vec3 vW, vN; varying vec4 vT; uniform vec4 uNear; void main(){ vec3 p=position; vec4 w=modelMatrix*vec4(p,1.); float d=max(abs(w.x-uNear.x),abs(w.z-uNear.y)); w.y-=smoothstep(uNear.z+400.,uNear.z-200.,d)*60.; vW=w.xyz; vN=normal; vT=tint; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const farF = COMMON_NS + /* glsl */ `varying vec3 vW, vN; varying vec4 vT; void main(){ vec3 V=normalize(uCam-vW); vec3 a=vT.rgb*vT.rgb*(.8+.4*vn(vW.xz*.02)); vec3 o=a*(uSunCol*max(dot(normalize(vN),uSunDir),0.)*.31831+ambient(normalize(vN))); o=applyFog(o,vW); gl_FragColor=vec4(o,1.); ${OUT} }`;
