"""Run actual host presentation Lua against native-call fixtures; no rendering claim."""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
SOURCE=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_host_effects.lua'
SETUP = r'''
local ids=0
function obj(kind,name)
 ids=ids+1
 local o={kind=kind,name=name or kind,address=ids,alive=true,authority=true}
 function o:IsValid() return self.alive end
 function o:GetAddress() return self.address end
 function o:GetFullName() return self.kind.." "..self.name end
 function o:GetFName() return {ToString=function()return self.name end} end
 function o:GetClass() return {IsValid=function()return true end,GetFName=function()return {ToString=function()return self.kind end}end,
  GetFullName=function()return "BlueprintGeneratedClass "..self.classPath end} end
 function o:GetWorld() return self.world end
 function o:GetOwner() return self.owner end
 function o:HasAuthority() return self.authority end
 function o:IsLocalController() return self.localController==true end
 function o:IsInPracticeGameMode() return self.practice~=false end
 function o:IsLocalPlayer() return self.localPlayer==true end
 function o:IsABot() return self.bot==true end
 function o:IsActorBeingDestroyed() return false end
 return o
end
world=obj('World','GameMapPractice');driver=obj('IpNetDriver');world.NetDriver=driver
pc=obj('PlayerController_Practice_C');pc.localController=true;pc.world=world
gm=obj('GameMode_Practice_C');gs=obj('GameState_Tutorial_C');gs.CurrentMatchPhase=5
ps=obj('PlayerState_Game_C');ps.localPlayer=true;ps.owner=pc;ps.world=world;pc.PlayerState=ps
keeper=obj('PMNiagaraKeeper');keeper.owner=gs;keeper.world=world;gs.NiagaraKeeper=keeper
library=obj('PMGameplayStatics');system=obj('KismetSystemLibrary')
function system:IsStandalone(w)return w.NetDriver==nil end
template=obj('NiagaraSystem');unknown=obj('Texture2D');remote=obj('PlayerState_Game_C')
remote.world=world;remote.owner=obj('RemoteController')
gameplay={GetPlayerController=function()return pc end,GetGameMode=function()return gm end,GetGameState=function()return gs end}
hostAllowed=true;soloAllowed=false;hostAdmissions=0;soloAdmissions=0
adapter={validateHost=function(w,c)return hostAllowed and w==world and c==pc and w.NetDriver==driver end,
 validate=function()return soloAllowed end,
 helperPath=function(p)return p end,
 admitHostHelper=function(h,w,c)assert(hostAllowed and w==world and c==pc);hostAdmissions=hostAdmissions+1 end,
 admitHelper=function()soloAdmissions=soloAdmissions+1 end}
H={GetKismetSystemLibrary=function()return system end,GetGameplayStatics=function()return gameplay end,
 FindOrAddFName=function(v)return {value=v,ToString=function()return v end}end,
 GetGameViewportClient=function()return {IsValid=function()return true end,GetWorld=function()return world end}end}
package.loaded.UEHelpers=H;package.loaded.practice_adapter_context=adapter
hooks={};calls={};originals={};registrations=0;throwRoute=nil;registerFailure=nil
WITHID='/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId'
TEMPLATE='/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystem'
function nativeFunction(route)
 local fn=obj('Function',route)
 return setmetatable(fn,{__call=function(_,lib,...)
  assert(lib==library)
  local args={...}
  if hooks[route] then hooks[route](library,table.unpack(args)) end
  if throwRoute==route then error('mock native renderer failure') end
  calls[#calls+1]={route=route,args=args}
 end})
end
functions={}
functions[WITHID]=nativeFunction(WITHID);functions[TEMPLATE]=nativeFunction(TEMPLATE)
validity=setmetatable(obj('Function'),{__call=function(_,lib,o)return o~=nil and o:IsValid() end})
function StaticFindObject(path)
 if path=='/Script/Engine.KismetSystemLibrary:IsValid' then return validity end
 if path=='/Script/Prometheus.Default__PMGameplayStatics' then return library end
 return functions[path]
end
function RegisterHook(path,pre)
 registrations=registrations+1
 if path==registerFailure then error('mock registration failure') end
 assert(hooks[path]==nil,'duplicate native hook')
 hooks[path]=pre
end
function FindAllOf()return {} end
function context()return world,pc,gm,gs end
function arguments(owner,mode)
 return {H.FindOrAddFName('FixtureEffect_3'),owner or ps,{X=11,Y=-22,Z=33},
  {Pitch=7,Yaw=8,Roll=9},{X=.5,Y=2,Z=3},1.75,true,false,true,false,true,mode or 1}
end
function invoke(route,args)
 hooks[route](library,table.unpack(args))
 -- The real engine continues the original call after the PRE observer returns.
 originals[#originals+1]={route=route,args=args}
end
function getup(fn,key)
 for i=1,100 do local k,v=debug.getupvalue(fn,i);if not k then break end;if k==key then return v,i end end
 error('missing upvalue '..key)
end
function startup(M) local ok,err=M.start(context);assert(ok,err) end
print=function()end
'''
CASES = [
    ('WithId local supplement preserves all POD flags and original replication', r'''
 startup(M);local a=arguments();invoke(WITHID,a)
 assert(#calls==1 and #originals==1 and a[12]==1 and originals[1].args==a)
 local b=calls[1].args
 assert(b[1]:ToString()=='FixtureEffect_3' and b[2]==ps and b[12]==0)
 assert(b[3]~=a[3] and b[3].X==11 and b[3].Y==-22 and b[3].Z==33)
 assert(b[4].Pitch==7 and b[4].Yaw==8 and b[4].Roll==9)
 assert(b[5].X==.5 and b[5].Y==2 and b[5].Z==3 and b[6]==1.75)
 for i=7,11 do assert(b[i]==a[i])end
 assert(M.status().withIdCalls==1 and M.status().busySkips==1)
 '''),
    ('Template supplement preserves asset transform and flags', r'''
 startup(M);local a=arguments();table.remove(a,6);a[1]=template;invoke(TEMPLATE,a)
 local b=calls[1].args
 assert(#calls==1 and a[11]==1 and b[11]==0 and b[1]==template and b[2]==ps)
 assert(b[4].Roll==9 and b[5].Y==2)
 for i=6,10 do assert(b[i]==a[i])end
 assert(M.status().templateCalls==1)
 '''),
    ('Remote owners keep only original multicast path', r'''
 startup(M);invoke(WITHID,arguments(remote));assert(#calls==0 and #originals==1 and M.status().ownerSkips==1)
 '''),
    ('LocalOnly and ReplicatedOnly calls are not doubled', r'''
 startup(M);for _,mode in ipairs({0,2,3})do invoke(WITHID,arguments(ps,mode))end
 assert(#calls==0 and #originals==3 and M.status().modeSkips==3)
 '''),
    ('Supplemental failure does not block original or other route', r'''
 startup(M);throwRoute=WITHID;invoke(WITHID,arguments());invoke(WITHID,arguments());throwRoute=nil
 local a=arguments();table.remove(a,6);a[1]=template;invoke(TEMPLATE,a)
 assert(#originals==3 and #calls==1 and M.status().withIdDisabled and not M.status().templateDisabled and M.status().errors==1)
 '''),
    ('Foreign current world disables supplemental route', r'''
 startup(M);world=obj('World','Other');world.NetDriver=driver;invoke(WITHID,arguments())
 assert(#calls==0 and #originals==1 and M.status().withIdDisabled)
 '''),
    ('Native player-state replacement uses current local owner only', r'''
 startup(M);local old=ps;ps=obj('PlayerState_Game_C');ps.localPlayer=true;ps.owner=pc;ps.world=world;pc.PlayerState=ps
 invoke(WITHID,arguments(old));invoke(WITHID,arguments(ps));assert(#calls==1 and calls[1].args[2]==ps and #originals==2)
 '''),
    ('Native current-player provider mismatch is rejected', r'''
 startup(M);gameplay.GetPlayerController=function()return remote.owner end;invoke(WITHID,arguments())
 assert(#calls==0 and M.status().withIdDisabled)
 '''),
    ('Missing keeper ownership rejects startup', r'''
 keeper.owner=gm;local ok=M.start(context);assert(not ok and registrations==0 and not M.status().active)
 '''),
    ('Guest authority and server connection reject startup', r'''
 pc.authority=false;driver.ServerConnection=obj('NetConnection');local ok=M.start(context)
 assert(not ok and registrations==0)
 '''),
    ('Host admission loss does not suppress native original', r'''
 startup(M);hostAllowed=false;invoke(WITHID,arguments());assert(#calls==0 and #originals==1 and M.status().withIdDisabled)
 '''),
    ('Stop makes retained hooks inert; reentry does not duplicate hooks', r'''
 startup(M);assert(registrations==2);M.stop('travel');invoke(WITHID,arguments());assert(#calls==0)
 startup(M);invoke(WITHID,arguments());assert(#calls==1 and registrations==2 and M.status().epoch==2)
 '''),
    ('Reentrant startup cannot replace active epoch', r'''
 startup(M);local ok=M.start(context);assert(not ok and M.status().active and M.status().epoch==1)
 '''),
    ('Invalid boolean and non-finite vector fail only supplemental path', r'''
 startup(M);local a=arguments();a[7]=1;invoke(WITHID,a);assert(#calls==0 and #originals==1)
 M.stop();startup(M);a=arguments();a[3].Z=0/0;invoke(WITHID,a);assert(#calls==0 and #originals==2)
 '''),
    ('Invalid template does not alter original request', r'''
 startup(M);local a=arguments();table.remove(a,6);a[1]=unknown;invoke(TEMPLATE,a)
 assert(#calls==0 and #originals==1 and a[11]==1 and M.status().templateDisabled)
 '''),
    ('Partial hook installation is not retried or duplicated', r'''
 registerFailure=TEMPLATE;local ok=M.start(context);assert(not ok and registrations==2)
 registerFailure=nil;ok=M.start(context);assert(not ok and registrations==2)
 '''),
    ('Same address with changed world identity fails admission', r'''
 startup(M);world.name='RecycledWorld';invoke(WITHID,arguments());assert(#calls==0 and M.status().withIdDisabled)
 '''),
]
MARKER_SETUP=r'''
MARKER='/Script/Prometheus.PMGameplayStatics:SpawnHitIndicator'
functions[MARKER]=nativeFunction(MARKER)
helper=obj('ModActor_C','/Game/Maps/Arena.Arena:PersistentLevel.Effects');helper.world=world
helper.SharedMarkerSerial=0;helper.SharedMarkerReturns=0;helper.SharedMarkerSucceeded=false
local originalFind=StaticFindObject
StaticFindObject=function(path)if path==helper.name then return helper end;return originalFind(path)end
function helper:OSPlus_SharedMarkerBegin(owner)
 self.SharedMarkerSerial=self.SharedMarkerSerial+1;self.SharedMarkerSucceeded=true;self.open=true;self.maps={};self.ownerState=owner
end
for _,field in ipairs({'Color','Scalar','Vector','Texture'})do
 helper['OSPlus_SharedMarkerAdd'..field]=function(self,serial,key,value)
  assert(self.open and serial==self.SharedMarkerSerial)
  if addFault then error('fixture add failure')end
  self.maps[#self.maps+1]={kind=field,key=key:ToString(),value=value}
  if stopOnAdd then M.stop('reentrant stop')end
 end
end
function helper:OSPlus_SharedMarkerCommit(serial,...)
 assert(self.open and serial==self.SharedMarkerSerial)
 local args={...};self.lastMaps=self.maps;self.maps={};self.open=false
 if commitFault then error('fixture commit failure')end
 markerRenders[#markerRenders+1]={args=args,maps=self.lastMaps}
 -- Local-only renderer recursively encounters the same installed native hook.
 local nativeArgs=markerArguments(ps,0);invoke(MARKER,nativeArgs)
 self.SharedMarkerReturns=self.SharedMarkerReturns+1;self.SharedMarkerSucceeded=true
end
function helper:OSPlus_SharedMarkerAbort(serial)
 if serial==self.SharedMarkerSerial then self.maps={};self.open=false end
end
function markerProvider()return helper end
function map(values)
 local m={}
 for k,v in pairs(values or {})do m[#m+1]={k,v}end
 function m:ForEach(fn)for _,pair in ipairs(self)do fn(H.FindOrAddFName(pair[1]),pair[2])end end
 return m
end
function markerArguments(owner,mode)
 materialAsset=obj('MaterialInterface');meshAsset=obj('StaticMesh');textureAsset=obj('Texture2D')
 return {{X=1,Y=-2,Z=3},{Pitch=4,Yaw=5,Roll=6},2,{X=700,Y=80,Z=1},-1,1,
  {Material=materialAsset,ColorParameters=map({Tint={R=.1,G=.2,B=.3,A=.4}}),ScalarParameters=map({Opacity=.75}),
   VectorParameters=map({Direction={X=7,Y=8,Z=9}}),TextureParameters=map({Image=textureAsset})},owner or ps,mode or 1,meshAsset,true,false}
end
markerRenders={}
function startMarkers()local ok,err=M.start(context,markerProvider);assert(ok,err)end
'''
MARKER_CASES=[
 ('All material maps and native flags survive without owning struct marshaling',r'''
 startMarkers();local args=markerArguments();local material=args[7];local texture=textureAsset;local mesh=meshAsset
 invoke(MARKER,args);assert(#markerRenders==1 and args[9]==1 and #calls==0)
 local r=markerRenders[1];assert(#r.maps==4 and r.maps[1].kind=='Color' and r.maps[1].value.A==.4)
 assert(r.maps[2].kind=='Scalar' and r.maps[2].value==.75 and r.maps[3].value.Z==9 and r.maps[4].value==texture)
 local a=r.args;assert(a[1].Y==-2 and a[2].Roll==6 and a[3]==2 and a[4].X==700 and a[5]==-1 and a[6]==1)
 assert(a[7]==material.Material and a[8]==ps and a[9]==mesh and a[10] and a[11]==false)
 assert(not helper.open and #helper.maps==0 and M.status().markerCalls==1 and M.status().busySkips==1)
 assert(#material.ColorParameters==1 and material.ColorParameters[1][2].A==.4)
 '''),
 ('Native remote and non-replicated markers are never doubled',r'''
 startMarkers();invoke(MARKER,markerArguments(remote,1));invoke(MARKER,markerArguments(ps,0));invoke(MARKER,markerArguments(ps,2))
 assert(#markerRenders==0 and #originals==3 and M.status().markerCalls==0)
 '''),
 ('Material map over the bounded limit leaves original call intact',r'''
 startMarkers();local a=markerArguments();local values={};for i=1,65 do values['k'..i]=i end;a[7].ScalarParameters=map(values)
 invoke(MARKER,a);assert(#markerRenders==0 and #originals==1 and helper.SharedMarkerSerial==0 and M.status().markerDisabled)
 '''),
 ('Nonfinite map values fail before opening a native transaction',r'''
 startMarkers();local a=markerArguments();a[7].VectorParameters=map({Invalid={X=0/0,Y=0,Z=0}})
 invoke(MARKER,a);assert(#markerRenders==0 and #originals==1 and helper.SharedMarkerSerial==0)
 '''),
 ('Partial material failure clears staging and does not block original multicast',r'''
 startMarkers();addFault=true;invoke(MARKER,markerArguments());assert(#markerRenders==0 and #originals==1)
 assert(not helper.open and #helper.maps==0 and M.status().markerDisabled)
 local a=arguments();invoke(WITHID,a);assert(#calls==1 and not M.status().withIdDisabled)
 '''),
 ('Commit failure aborts without leaking staged maps',r'''
 startMarkers();commitFault=true;invoke(MARKER,markerArguments());assert(#markerRenders==0 and #originals==1)
 assert(not helper.open and #helper.maps==0 and M.status().markerDisabled)
 '''),
 ('Reentrant Stop cancels a partially populated marker',r'''
 startMarkers();stopOnAdd=true;invoke(MARKER,markerArguments());assert(#markerRenders==0 and #originals==1)
 assert(not helper.open and #helper.maps==0 and not M.status().active)
 '''),
 ('Repeat casts and stop/reentry keep no staging values or duplicate hooks',r'''
 startMarkers();for i=1,100 do invoke(MARKER,markerArguments())end
 assert(#markerRenders==100 and #helper.maps==0 and registrations==3)
 M.stop('travel');invoke(MARKER,markerArguments());assert(#markerRenders==100)
 startMarkers();invoke(MARKER,markerArguments());assert(#markerRenders==101 and registrations==3)
 '''),
 ('Older helpers preserve the existing two Niagara routes',r'''
 local ok,err=M.start(context,function()return nil end);assert(ok,err)
 assert(registrations==2 and M.status().markerDisabled);invoke(WITHID,arguments());assert(#calls==1)
 '''),
 ('Native null material mesh and texture entries remain null',r'''
 startMarkers();local a=markerArguments();a[7].Material=nil;a[7].TextureParameters=map();a[10]=nil
 invoke(MARKER,a);local r=markerRenders[1];assert(r and r.args[7]==nil and r.args[9]==nil and #r.maps==3)
 '''),
]

if __name__=='__main__':
    results=[]
    source=SOURCE.read_text(encoding='utf-8-sig')
    for extra,cases in [('',CASES),(MARKER_SETUP,MARKER_CASES)]:
        for title,case in cases:
            lua=LuaRuntime(unpack_returned_tuples=True)
            lua.execute(SETUP);lua.globals().M=lua.execute(source)
            try:lua.execute(extra+case)
            except Exception as exc:raise AssertionError(title) from exc
            results.append({'name':title,'pass':True})
    report={'boundary':'Actual Lua with mocked native calls; no live-rendering or network acceptance.',
            'sourceSha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'passed':len(results),'cases':results}
    destination=ROOT/'.codex-work/presentation-audit-20260919/host-marker-fixtures.json'
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(f'PASS {len(results)} host-presentation controls; {destination}')
