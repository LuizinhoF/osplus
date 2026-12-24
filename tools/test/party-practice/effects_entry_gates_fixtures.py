"""Source-proven actor/character cosmetic entry guards, actual Lua dispatch."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP=WALL_SETUP+r'''
ENTRY={
 x={'/Game/Prometheus/Characters/HulkingBeast/C_HulkingBeast.C_HulkingBeast_C','OnRep_XBrawlVFXState'},
 rune={'/Game/Prometheus/Characters/ManipulatingMastermind/C_ManipulatingMastermind.C_ManipulatingMastermind_C','SetupArrowVFX'},
 kazan={'/Game/Prometheus/Characters/UmbrellaUser/C_UmbrellaUser.C_UmbrellaUser_C','OnRep_IsFormOpen'},
 arena={'/Game/Prometheus/Maps/GameMap/LevelActors/HV_ProjectExpanseHalo.HV_ProjectExpanseHalo_C','OnRep_CurrentRTCP'},
}
for _,r in pairs(ENTRY)do registry[r[1]]=object(900,'BlueprintGeneratedClass',r[1])end
entryCalls={}
for _,r in ipairs({
 {'/Script/Engine.SceneComponent:SetVisibility','visibility'},
 {'/Script/Engine.ActorComponent:Activate','activate'},
 {'/Script/Engine.ActorComponent:Deactivate','deactivate'},
 {'/Script/Niagara.NiagaraComponent:SetAsset','asset'},
 {'/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId','form'},
 {'/Script/AkAudio.AkGameplayStatics:SetRTPCValue','radius'},
})do registry[r[1]]=fn(r[1],function(receiver,...)
 local args={...};entryCalls[#entryCalls+1]={kind=r[2],receiver=receiver,args=args}
 if r[2]=='asset'then receiver.asset=args[1]end
 if entryBoundary then entryBoundary(r[2])end
end)end
for _,p in ipairs({'/Script/Prometheus.Default__PMGameplayStatics','/Script/AkAudio.Default__AkGameplayStatics',
 '/Game/WwiseAudio/Game_Parameters/Default_Work_Unit/cha/cha_atlas_expanse_radius.cha_atlas_expanse_radius'})do
 registry[p]=object(901,'LibraryOrRTPC',p)
end
function character(kind,pawn)
 local p=pawn or PAWN;p.classPath=ENTRY[kind][1];p.XBrawlVFXState=true;p.FormchangeVFXId=name('FormChange')
 function p:IsFullyInitialized()return self.initialized~=false end
 function p:GetCurrentLocalVisibility()return self.shown~=false end
 function p:K2_GetActorLocation()return {X=1,Y=2,Z=3}end
 p.parts={};for _,id in ipairs({'REnergy','LEnergy'})do p.parts[id]=object(920,'StaticMeshComponent',p.path..id);p.parts[id].owner=p end
 function p:GetStaticAttachmentInstance(id,out)out.OutAttachment=self.parts[id:ToString()];return out.OutAttachment~=nil end
 p.XBrawlAttachedVFX=object(921,'NiagaraComponent',p.path..'.XBrawl');p.XBrawlAttachedVFX.owner=p
 p.VFXArrowSystem=object(922,'NiagaraComponent',p.path..'.Arrow');p.VFXArrowSystem.owner=p
 function p.VFXArrowSystem:GetAsset()return self.asset end
 p.arrowTemplate=object(923,'NiagaraSystem','/Skin/'..p.path..'/Arrow')
 function p:GetNiagaraTemplate(id,out)assert(id:ToString()=='Arrow');out.OutTemplate=self.arrowTemplate;return true end
 return p
end
function entry(kind,actor)hooks[ENTRY[kind][1]..':'..ENTRY[kind][2]](actor)end
function arena()
 local a=object(930,'HV_ProjectExpanseHalo_C','/Test/Arena',ENTRY.arena[1]);a.CurrentRTCP=42.5;return a
end
'''
CASES={
 'X applies both authored attachments and activates existing effect':r'''
  wallStarted();local p=character('x');entry('x',p);assert(#entryCalls==3)
  assert(entryCalls[1].args[1] and not entryCalls[1].args[2] and entryCalls[2].args[1])
  assert(entryCalls[3].kind=='activate' and entryCalls[3].args[1] and entryCalls[3].receiver==p.XBrawlAttachedVFX)
 ''',
 'X ending state hides attachments and deactivates instead of spawning':r'''
  wallStarted();local p=character('x');p.XBrawlVFXState=false;entry('x',p)
  assert(#entryCalls==3 and not entryCalls[1].args[1] and entryCalls[3].kind=='deactivate')
 ''',
 'missing one X attachment does not suppress other native cosmetic slices':r'''
  wallStarted();local p=character('x');p.parts.REnergy=nil;entry('x',p);assert(#entryCalls==2)
 ''',
 'Rune arrow uses current skin and does not reset unchanged asset':r'''
  wallStarted();local p=character('rune');entry('rune',p);entry('rune',p)
  assert(#entryCalls==1 and entryCalls[1].kind=='asset' and entryCalls[1].args[1]==p.arrowTemplate and entryCalls[1].args[2])
 ''',
 'ready edge initializes Rune arrow missed before actor readiness':r'''
  wallStarted();local p=character('rune');p.initialized=false;entry('rune',p);assert(#entryCalls==0)
  p.initialized=true;assert(M.refreshOwnedVisuals());assert(#entryCalls==1)
 ''',
 'Kazan form preserves stock local-only flags and current location':r'''
  wallStarted();local p=character('kazan');entry('kazan',p);assert(#entryCalls==1)
  local a=entryCalls[1].args;assert(a[1]:ToString()=='FormChange' and a[2]==PS and a[3].Z==3 and a[6]==-1)
  assert(a[7] and a[8] and a[9] and a[10] and a[11] and a[12]==0)
 ''',
 'Kazan hidden or dead character emits no form burst':r'''
  wallStarted();local p=character('kazan');p.shown=false;entry('kazan',p)
  p.shown=true;function p:IsDead()return true end;entry('kazan',p);assert(#entryCalls==0)
 ''',
 'current world Atlas halo forwards original actor-specific RTPC':r'''
  wallStarted();local a=arena();entry('arena',a);assert(#entryCalls==1 and entryCalls[1].kind=='radius')
  local p=entryCalls[1].args;assert(p[2]==42.5 and p[3]==0 and p[4]==a and p[5]:ToString()=='None')
 ''',
 'foreign world Atlas halo and namesake class cannot change audio':r'''
  wallStarted();local a=arena();a.world=object(99,'World','/Elsewhere');entry('arena',a)
  a.world=WORLD;a.classPath='/Other/HV_ProjectExpanseHalo.HV_ProjectExpanseHalo_C';entry('arena',a);assert(#entryCalls==0)
 ''',
 'foreign component owner stops writes':r'''
  wallStarted();local p=character('rune');p.VFXArrowSystem.owner=PS;entry('rune',p);assert(#entryCalls==0)
 ''',
 'Stop after first X component mutation prevents remaining work':r'''
  wallStarted();local p=character('x');entryBoundary=function()M.stop('edge')end;entry('x',p);assert(#entryCalls==1)
 ''',
 'events add no inventories or per-event logs':r'''
  wallStarted();local p=character('kazan');for i=1,20 do entry('kazan',p)end
  assert(#entryCalls==20 and scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
 ''',
}
HOST_CASES={
 'remote current human character state supported':r'''
  wallStarted();local p=character('x',RPAWN);entry('x',p);assert(#entryCalls==3)
 ''',
 'disconnected remote character excluded':r'''
  wallStarted();local p=character('kazan',RPAWN);REMOTE.NetConnection=nil;entry('kazan',p);assert(#entryCalls==0)
 ''',
}
if __name__=='__main__':
 report=run_cases(SETUP,CASES);host=run_cases(SETUP+'\nhostSetup()\n',HOST_CASES)
 report['cases'].extend(host['cases']);report['passed']+=host['passed'];report['total']+=host['total']
 print(json.dumps(report,indent=2));raise SystemExit(int(report['passed']!=report['total']))
