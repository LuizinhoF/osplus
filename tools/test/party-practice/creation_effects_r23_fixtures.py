"""Actual creation adapter events against isolated engine doubles."""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa import LuaRuntime
SOURCE=ROOT/'mod/OmegaStrikersExplorer/scripts/local_practice_creation_effects.lua'
SETUP=r'''
objects={};hooks={};calls={};active=true;registers=0;serial=0
function obj(path,class)
 local o={path=path,address=path,valid=true,class=class}
 function o:GetAddress()return self.address end
 function o:GetFullName()return 'Object '..self.path end
 function o:GetClass()return objects[self.class] or {path=self.class}end
 function o:GetWorld()return world end
 function o:GetOwner()return self.owner end
 objects[path]=o;return o
end
world=obj('/world');ps=obj('/ps');pawn=obj('/pawn');other=obj('/other');template=obj('/template')
attributes=obj('/attributes','/Script/Prometheus.PMAttributeSet');attributes.CreationSize={CurrentValue=0.44};ps.AttributeSet=attributes
function pawn:GetNiagaraTemplate(name,bucket)bucket.OutTemplate=missingTemplate and nil or template;return not missingTemplate end
function find(path)if missing==path then return nil end;return objects[path] or obj(path)end
function RegisterHook(path,callback)assert(not hooks[path],'duplicate hook');hooks[path]=callback;registers=registers+1 end
function newactor(family,n)
 local paths={cyclone='GravityMage/Abilities/Cyclone/HV_Cyclone',gale='GravityMage/Abilities/Galeforce/HV_Galeforce',
 bomb='Healer/Abilities/Secondary/HV_SeedBomb',seed='Healer/Abilities/Secondary/HV_Seed',wall='DrumOni/Abilities/Special/HV_DrumTrapWall_Base'}
 local p='/Game/Prometheus/Characters/'..paths[family];local short=p:match('/([^/]+)$');local a=obj('/actor/'..(n or 1),p..'.'..short..'_C')
 a.pawn=pawn;a.allowed=true;a.VolumeSize={X=400,Y=500,Z=1};a.DefaultVFXScale=2
 a.CycloneCastVFXId='CycloneCast';a.CycloneEndVFXId='CycloneEnd';a.NiagaraId='GaleforceEnd';a.AOEVFX='SeedAOE'
 a.DrumTrapVFXId='DrumTrap';a.DrumTrapDestructionVFX='DrumTrapEnd'
 function a:GetOwnerPlayerState()return ps end
 function a:GetInstigator()return pawn end
 function a:K2_GetActorLocation()return {X=10,Y=20,Z=30}end
 function a:K2_GetActorRotation()return {Pitch=1,Yaw=2,Roll=3}end
 function a:GetActorScale3D()return {X=4,Y=5,Z=6}end
 a.VFX=obj(a.path..'/VFX');a.VFX.owner=a
 function a.VFX:K2_GetComponentLocation()return {X=11,Y=22,Z=33}end
 function a.VFX:K2_GetComponentRotation()return {Pitch=4,Yaw=5,Roll=6}end
 a.Capsule=obj(a.path..'/Capsule');a.Capsule.owner=a
 return a
end
function fire(a,event,base)hooks[(base or a.class)..':'..event](a)end
function row(key)for _,r in ipairs(A.status().recipes)do if r.key==key then return r end end end
function count(s)local n=0;for _,c in ipairs(calls)do if c.path:find(s,1,true)then n=n+1 end end;return n end
function call(s)for _,c in ipairs(calls)do if c.path:find(s,1,true)then return c.args end end end
D={valid=function(o)return o and o.valid==true end,objectPath=function(o)return o.path end,
 loadClass=function(p)find(p)end,findObject=find,active=function()return active end,world=function()return world end,name=function(n)return n end,
 resolve=function(a,ending)if boundary then boundary('resolve',a,ending)end;return a.allowed and a.pawn or nil end,
 invoke=function(path,...)
  local args={...};calls[#calls+1]={path=path,args=args}
  if path:find('K2_DestroyComponent',1,true)then args[1].valid=false;return end
  if path:find('GetModifiedCircleSizeByAreaIncrease',1,true)then return {X=args[3].X*math.sqrt(args[2]),Y=args[3].Y*math.sqrt(args[2]),Z=args[3].Z}end
  if path:find('GetOverlappingActors',1,true)then if not emptyOverlap then args[2][1]=other end;return end
  if path:find('AkEventLocation',1,true)then return 12 end
  if path:find('CreateSystemAttached',1,true) or path:find('SpawnNiagaraSystemWithId_Implementation',1,true)then
   serial=serial+1;local c=obj('/niagara/'..serial,'/Script/Niagara.NiagaraComponent')
   if boundary then boundary('spawn',c)end
   return culled and nil or c
  end
  if boundary then boundary('invoke',path,args)end
 end}
'''
CASES={
'cyclone survives until destruction and uses authored transform':r'''
 A.start();local a=newactor('cyclone');fire(a,'ReceiveBeginPlay');local p=call('CreateSystemAttached')
 assert(p[2]==ps and p[3]==template and p[4].X==11 and p[5].Yaw==5 and p[6].X==4 and p[6].Y==5)
 assert(p[7] and p[8] and p[9] and p[10]==false and a.SpawnVFX.valid and A.status().owned==1)
 fire(a,'ReceiveBeginPlay');assert(count('CreateSystemAttached')==1)
 fire(a,'ReceiveDestroyed');assert(count('CreateSystemAttached')==2 and count('K2_DestroyComponent')==1 and A.status().owned==0)
 fire(a,'ReceiveDestroyed');assert(count('CreateSystemAttached')==2)
''',
'cyclone preserves existing native visual':r'''
 A.start();local a=newactor('cyclone');a.SpawnVFX=obj('/native','/Script/Niagara.NiagaraComponent')
 fire(a,'ReceiveBeginPlay');A.stop();assert(#calls==0 and a.SpawnVFX.valid)
''',
'cyclone missing ending skin still cleans persistent circle':r'''
 A.start();local a=newactor('cyclone');fire(a,'ReceiveBeginPlay');missingTemplate=true;fire(a,'ReceiveDestroyed')
 assert(count('CreateSystemAttached')==1 and count('K2_DestroyComponent')==1 and A.status().owned==0)
''',
'stop cleans only exact current world component':r'''
 A.start();local a=newactor('cyclone');fire(a,'ReceiveBeginPlay');local c=a.SpawnVFX
 local replacement=obj(c.path,'/Script/Niagara.NiagaraComponent');replacement.address='replacement'
 A.stop();assert(replacement.valid and c.valid and A.status().owned==0)
''',
'map change does not destroy old world component':r'''
 A.start();local a=newactor('cyclone');fire(a,'ReceiveBeginPlay');local c=a.SpawnVFX
 world=obj('/world2');A.stop();assert(c.valid and count('K2_DestroyComponent')==0)
''',
'reentrant stop retires late spawn receipt':r'''
 A.start();local a=newactor('cyclone');boundary=function(where)if where=='spawn'then A.stop()end end
 fire(a,'ReceiveBeginPlay');assert(A.status().owned==0 and count('K2_DestroyComponent')==1 and not a.SpawnVFX)
''',
'galeforce emits native activation burst and original sound once':r'''
 A.start();local a=newactor('gale');fire(a,'ReceiveBeginPlay');fire(a,'ReceiveBeginPlay')
 local p=call('SpawnNiagaraSystemWithId');assert(p[2]=='GaleforceEnd' and p[3]==ps and p[4].X==10 and math.abs(p[6].X-4)<1e-6)
 assert(p[7]==-1 and p[8]==false and p[9] and p[10] and p[11] and p[12] and p[13]==0)
 local s=call('AkEventLocation');assert(s[4]==pawn and s[5]==a and count('AkEventLocation')==1)
''',
'Nao activation uses current creation area and first overlapping mix owner':r'''
 A.start();local a=newactor('bomb');fire(a,'ReceiveBeginPlay');local p=call('SpawnNiagaraSystemWithId')
 assert(p[2]=='SeedAOE' and math.abs(p[6].X-2.4)<1e-9 and p[6].Z==1 and p[13]==0)
 local s=call('AkEventLocation');assert(s[4]==other and s[5]==a)
''',
'Nao empty overlap preserves nil mix owner':r'''
 A.start();emptyOverlap=true;local a=newactor('bomb');fire(a,'ReceiveBeginPlay');assert(call('AkEventLocation')[4]==nil)
''',
'Nao bad current attribute stops before cosmetic mutation':r'''
 A.start();attributes.CreationSize.CurrentValue=0/0;local a=newactor('bomb');fire(a,'ReceiveBeginPlay')
 assert(#calls==0 and row('nao_seed_activate').failed==1)
''',
'Nao disarm only forwards actual true flag once':r'''
 A.start();local a=newactor('seed');a.bEnemySteppedOnSeed=false;fire(a,'OnRep_bEnemySteppedOnSeed');assert(#calls==0)
 a.bEnemySteppedOnSeed=true;fire(a,'OnRep_bEnemySteppedOnSeed');fire(a,'OnRep_bEnemySteppedOnSeed')
 assert(count('SpawnSteppedOnEffects')==1 and row('nao_seed_disarm').duplicates==1)
''',
'Mako wall retains native field ownership and destruction effect':r'''
 A.start();local a=newactor('wall');fire(a,'ReceiveBeginPlay');local p=call('SpawnNiagaraSystemWithId_Implementation')
 assert(p[1]==ps and p[2]=='DrumTrap' and p[3].X==10 and p[4].Yaw==2 and p[5].X==4 and p[6]==0)
 assert(p[7]==false and p[8] and p[9]==false and p[10] and p[11]==false)
 assert(a['DrumTrapWall VFX Component'].valid and A.status().owned==1)
 a['DrumTrapWall VFX Component'].valid=false;fire(a,'ReceiveDestroyed')
 assert(count('SpawnNiagaraSystemWithId_Implementation')==2 and count('K2_DestroyComponent')==0 and A.status().owned==0)
''',
'both verified Mako wall children admitted, arbitrary descendant rejected':r'''
 A.start();local a=newactor('wall');local base=a.class
 for i,name in ipairs({'InnerTriangle','OuterTriangle'})do
  a=newactor('wall',i);a.class=base:gsub('Base',''..name);fire(a,'ReceiveBeginPlay',base)
 end
 a=newactor('wall',3);a.class='/UnreviewedWall';fire(a,'ReceiveBeginPlay',base)
 assert(count('SpawnNiagaraSystemWithId_Implementation')==2 and row('mako_wall_begin').rejected==1)
''',
'admission rejection and owner change prevent supplements':r'''
 A.start();local a=newactor('gale');a.allowed=false;fire(a,'ReceiveBeginPlay');assert(#calls==0)
 a=newactor('bomb',2);local n=0;boundary=function(where)if where=='resolve'then n=n+1;if n==2 then a.pawn=other end end end
 fire(a,'ReceiveBeginPlay');assert(count('SpawnNiagaraSystemWithId')==0)
''',
'Blueprint hook success is reused across worlds':r'''
 A.start();assert(registers==7);A.stop();world=obj('/world2');A.start();assert(registers==7)
''',
'destruction without a captured begin is not supplemented':r'''
 A.start();fire(newactor('cyclone'),'ReceiveDestroyed');fire(newactor('wall',2),'ReceiveDestroyed');assert(#calls==0)
''',
'owner departure still cleans exact owned circle without new burst':r'''
 A.start();local a=newactor('cyclone');fire(a,'ReceiveBeginPlay');a.allowed=false;fire(a,'ReceiveDestroyed')
 assert(count('CreateSystemAttached')==1 and count('K2_DestroyComponent')==1 and A.status().owned==0)
''',
'failed stop retains scalar cleanup and retries once native path recovers':r'''
 A.start();local a=newactor('cyclone');fire(a,'ReceiveBeginPlay');local original=D.invoke
 D.invoke=function(path,...)if path:find('K2_DestroyComponent',1,true)then error('uncertain destroy')end;return original(path,...)end
 assert(A.stop()==false and A.status().owned==1)
 D.invoke=original;assert(A.stop()==true and A.status().owned==0 and count('K2_DestroyComponent')==1)
''',
'uncertain hook registration is never repeated':r'''
 local original=RegisterHook;RegisterHook=function(path,cb)original(path,cb);error('uncertain registration')end
 assert(A.start()==false and registers==7);A.stop();assert(A.start()==false and registers==7)
''',
}
def run():
    results=[]
    for name,case in CASES.items():
        lua=LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(SETUP);module=lua.execute(SOURCE.read_text(encoding='utf-8-sig'));lua.globals().A=module.new(lua.globals().D);lua.execute(case)
            results.append({'name':name,'ok':True})
        except Exception as exc:results.append({'name':name,'ok':False,'error':str(exc)})
    return {'passed':sum(r['ok']for r in results),'total':len(results),'sourceSha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'cases':results}
if __name__=='__main__':
    result=run();print(json.dumps(result,indent=2));raise SystemExit(result['passed']!=result['total'])
