"""Actual floor adapter scope/order regressions; native rendering remains a live check."""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
SOURCE=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_floor_presentation.lua'
SETUP=r'''
REV=1;NEXT=0;WRITES={};INVS=0;HOOKS={};ENUMS=0
ART='/Game/Prometheus/Maps/EnvironmentArt/Arenas/'
function obj(name)
 NEXT=NEXT+1;local o={name=name,id=NEXT,live=true,authority=true}
 function o:IsValid()return self.live end
 function o:GetAddress()return self.id end
 function o:GetFullName()return self.full or self.name end
 function o:GetFName()return {ToString=function()return self.name end}end
 function o:GetClass()return self.class or self end
 function o:GetLevel()return self.level end
 function o:GetWorld()return self.world end
 function o:GetOwner()return self.owner end
 function o:IsActorBeingDestroyed()return self.destroying==true end
 function o:HasAuthority()return self.authority end
 function o:IsLocalController()return self.localPC~=false end
 function o:IsInPracticeGameMode()return self.practice~=false end
 function o:ActorHasTag(tag)return self.tags and self.tags[tag]==true end
 function o:K2_GetComponentsByClass(class)
  ENUMS=ENUMS+1;if READ then READ('components',self)end
  if class.name=='/Script/Niagara.NiagaraComponent'then return self.niagara or{}end
  return self.components or{}
 end
 return o
end
function bp(folder,name)local c=obj(name..'_C');c.full='BlueprintGeneratedClass '..ART..folder..'/'..name..'.'..name..'_C';return c end
W=obj('GameMapRGM');PERSIST=obj('PersistentLevel');PERSIST.OwningWorld=W
LEVEL=obj('MapAboutFaceXL');LEVEL.OwningWorld=W;SCENE=obj('Arena_ClarionCorp');SCENE.OwningWorld=W
DRIVER=obj('Driver');W.NetDriver=DRIVER
PC=obj('PC');GM=obj('GM');GS=obj('GS');W.GameState=GS
PC.level=PERSIST;GM.level=PERSIST;GS.level=PERSIST;GM.class=obj('GameMode_Practice_C');GS.class=obj('GameState_Tutorial_C')
GS.CurrentMatchPhase=5;T=obj('GTD_AboutFaceXL');T.StreamingId='MapAboutFaceXL';GS.CurrentTerrainData=T
function stream(level)
 local s=obj('Stream'..level.name);s.level=level;s.loaded=true;s.visible=true
 function s:IsLevelLoaded()return self.loaded end
 function s:IsLevelVisible()return self.visible end
 function s:IsStreamingStatePending()return self.pending==true end
 function s:GetLoadedLevel()return self.level end
 return s
end
STREAM=stream(LEVEL);SCENERY=stream(SCENE)
function master(lodName,masterName)
 local m=obj('Master');m.level=LEVEL;m.class=bp('RGM_Finii',masterName or 'BP_Arena_RGM_AboutFaces_Master')
 local a=obj('Lod');a.level=PERSIST;a.class=bp('RGM_Finii',lodName or 'BP_Arena_RGM_Finii_AboutFace');a.owner=m
 -- Actors expose the vestigial asset-world getter; admission must use their level.
 a.world=obj('Vestigial');m.world=obj('Vestigial')
 local c=obj('DefaultFloor');c.owner=a;c.world=W;c.class=obj('SceneComponent');c.bHiddenInGame=false
 function c:SetHiddenInGame(v,p)assert(v==true and p==true);WRITES[#WRITES+1]={'hidden',v,p};self.bHiddenInGame=v;if WRITE then WRITE('hidden',self)end end
 a.components={c};return m,a,c
end
MASTER,LOD,FLOOR=master();ACTORS={LOD};TAGGED={}
MPC=obj('MPC');MPC.full='MaterialParameterCollection '..ART..'ClarionCorp/MPC_ClarionCorp_Transitions.MPC_ClarionCorp_Transitions'
LIB=obj('MaterialLibrary')
function LIB:SetVectorParameterValue(w,m,k,c)assert(w==W and m==MPC);WRITES[#WRITES+1]={'vector',k,c};if WRITE then WRITE('vector',self)end end
function LIB:SetScalarParameterValue(w,m,k,v)assert(w==W and m==MPC and k=='In' and v==1);WRITES[#WRITES+1]={'scalar',k,v};if WRITE then WRITE('scalar',self)end end
STATICS={}
function STATICS:GetStreamingLevel(w,id)assert(w==W);if READ then READ('stream',self)end;return id=='Arena_ClarionCorp'and SCENERY or STREAM end
function STATICS:GetAllActorsWithTag(w,tag,out)assert(w==W);INVS=INVS+1;for i,a in ipairs(TAGGED[tag]or{})do out[i]=a end;if READ then READ('tags',self)end end
package.preload.UEHelpers=function()return{GetKismetSystemLibrary=function()return{}end,GetGameplayStatics=function()return STATICS end,FindOrAddFName=function(x)return x end}end
function StaticFindObject(path)
 if path=='/Script/Engine.KismetSystemLibrary:IsValid'then return function(_,o)return o.live and not o.pendingKill end end
 if path=='/Script/Engine.Default__KismetMaterialLibrary'then return LIB end
 if path:match('MPC_ClarionCorp_Transitions$')then return MPC end
 return obj(path)
end
function RegisterHook(p,f)assert(not HOOKS[p]);HOOKS[p]=f;if REGISTER then REGISTER()end end
function FindAllOf(name)INVS=INVS+1;if READ then READ('inventory',name)end;return ACTORS end
function provider()return W,PC,GM,GS,REV end
function make()A=M.new(provider,REV);return A end
function prepare()make();assert(A:prepare());return A end
function fire(m)for _,f in pairs(HOOKS)do f(m or MASTER)end end
function guest()PC.authority=false;GS.authority=false;GM=nil;DRIVER.ServerConnection=obj('Server')end
function decoration(name,tags,level)
 local a=obj(name);a.level=level or LEVEL;a.tags=tags;a.class=obj('StaticMeshActor')
 local c=obj(name..'Mesh');c.owner=a;c.world=W
 function c:SetScalarParameterValueOnMaterials(k,v)assert(k=='FadeToOut');WRITES[#WRITES+1]={'mesh',name,v};if WRITE then WRITE('mesh',self)end end
 a.components={c};return a,c
end
function clarion(v)
 v=v or 'Expanse';W.name='GameMapClarionCorp';T.name='GTD_ClarionCorpProject'..v;T.StreamingId='MapClarionCorpProject'..v;LEVEL.name=T.StreamingId
 TRANS=obj('Transition');TRANS.level=LEVEL;TRANS.class=bp('ClarionCorp','BP_ClarionCorp_Transition'..v);ACTORS={TRANS}
 SELECTED,SMESH=decoration('Selected',{ClarionCorpTerrain=true,[v]=true})
 OTHER,OMESH=decoration('Other',{ClarionCorpTerrain=true},SCENE)
 TAGGED={ClarionCorpTerrain={SELECTED,OTHER},[v]={SELECTED}}
end
'''
CASES=[
('RGM native terminal visibility only',"prepare();assert(#WRITES==1 and FLOOR.bHiddenInGame and A:status().rgmWrites==1)"),
('RGM guest local scenery repaired',"guest();prepare();assert(#WRITES==1)"),
('repeat prepare has no native reads or writes',"prepare();local n=INVS;local e=ENUMS;A:prepare();assert(INVS==n and ENUMS==e and #WRITES==1)"),
('late native LOD remains bounded caller retry',"ACTORS={};make();assert(not A:prepare()and #WRITES==0);ACTORS={LOD};assert(A:prepare()and #WRITES==1)"),
('quality rebuild gets one replacement floor write',"prepare();MASTER,LOD,FLOOR=master();ACTORS={LOD};fire();assert(#WRITES==2 and A:status().qualityChanges==1)"),
('same LOD callback is idempotent',"prepare();fire();assert(#WRITES==1)"),
('stopped hook does not mutate',"prepare();A:stop();fire();assert(#WRITES==1 and A:status().stopped)"),
('dead prior LOD ignored',"local old=LOD;MASTER,LOD,FLOOR=master();old.live=false;ACTORS={old,LOD};prepare();assert(#WRITES==1)"),
('foreign-world LOD ignored',"local old=LOD;MASTER,LOD,FLOOR=master();old.level=obj('Foreign');old.level.OwningWorld=obj('OtherWorld');ACTORS={old,LOD};prepare();assert(#WRITES==1)"),
('wrong loaded-level owner cannot be adopted',"MASTER.level=SCENE;make();assert(not A:prepare()and #WRITES==0)"),
('RGM lookup never reads borrowed BP properties',"setmetatable(LOD,{__index=function(_,k)if k=='DefaultFloor'then error('BP field forbidden')end end});setmetatable(MASTER,{__index=function(_,k)if k=='SpawnedArenaLOD'then error('BP field forbidden')end end});prepare()"),
('Clarion default source colors and completed curve',"clarion();prepare();assert(#WRITES==5 and A:status().meshWrites==2 and A:status().clarionWrites==3);assert(WRITES[3][3].R==0.0295570008456707 and WRITES[4][3].B==0.011486000381410122)"),
('Clarion selected meshes override inactive fade',"clarion();prepare();local seen={};for _,w in ipairs(WRITES)do if w[1]=='mesh'then seen[w[2]]=w[3]end end;assert(seen.Selected==0 and seen.Other==1)"),
('Clarion native guest untouched',"clarion();guest();prepare();assert(#WRITES==0 and INVS==0 and A:status().nativeGuest)"),
('Clarion late transition returns pending without writes',"clarion();ACTORS={};make();assert(not A:prepare()and #WRITES==0);ACTORS={TRANS};assert(A:prepare())"),
('Clarion unrelated unloaded decoration ignored',"clarion();local a=decoration('Foreign',{ClarionCorpTerrain=true},obj('OldLevel'));a.level.OwningWorld=W;TAGGED.ClarionCorpTerrain[3]=a;prepare();assert(A:status().meshWrites==2)"),
('unrelated terrain requires no catalog scans',"T.name='GTD_Lab';prepare();assert(#WRITES==0 and INVS==0)"),
('stop stores only scalar status and no restoration gameplay',"clarion();prepare();W.live=false;A:stop();local s=A:status();assert(s.stopped and s.meshWrites==2 and #WRITES==5)"),
]
for tid,lod,master in [('BackToBackXL','BackToBack','BackToBack'),('CornerGoalXL','CornerGoal','CornerGoal'),('FlippedXL','Flipped','Flipped')]:
 CASES.append((f'RGM {tid} exact variant',f"T.name='GTD_{tid}';T.StreamingId='Map{tid}';MASTER,LOD,FLOOR=master('BP_Arena_RGM_Finii_{lod}','BP_Arena_RGM_{master}_Master');ACTORS={{LOD}};prepare();assert(#WRITES==1)"))
for v in ['Maelstrom','Obscura','Thunderstruck','Xeno']:
 CASES.append((f'Clarion {v} authored terminal colors',f"clarion('{v}');prepare();assert(#WRITES==5 and A:status().clarionWrites==3)"))
REJECT={
 'wrong world':"W.name='GameMapAhtenCity'",
 'wrong terrain stream':"T.StreamingId='MapBackToBackXL'",
 'wrong native GameMode':"GM.class.name='GameMode_Game_C'",
 'wrong native GameState':"GS.class.name='GameState_Game_C'",
 'official controller':"PC.practice=false",
 'remote controller':"PC.localPC=false",
 'unloaded terrain':"STREAM.loaded=false",
 'hidden terrain':"STREAM.visible=false",
 'pending terrain':"STREAM.pending=true",
 'vestigial owning world rejected':"LEVEL.OwningWorld=obj('OldWorld')",
 'wrong floor owner':"FLOOR.owner=MASTER",
 'wrong floor component world':"FLOOR.world=obj('OtherWorld')",
 'missing scene floor':"LOD.components={}",
 'unexpected LOD class':"LOD.class=bp('RGM_Finii','BP_Unexpected')",
 'unexpected master class':"MASTER.class=bp('RGM_Finii','BP_Arena_RGM_BackToBack_Master')",
 'ambiguous LOD':"local m,a,c=master();ACTORS[2]=a",
 'pending-kill floor':"FLOOR.pendingKill=true",
 'Clarion wrong transition class':"clarion();TRANS.class=bp('ClarionCorp','BP_ClarionCorp_TransitionXeno')",
 'Clarion missing selected tags':"clarion();TAGGED.Expanse={}",
 'Clarion invalid collection':"clarion();MPC.live=false",
 'Clarion stale scenery':"clarion();SCENERY.pending=true",
 'Clarion foreign component':"clarion();SMESH.owner=OTHER",
}
for label,code in REJECT.items():CASES.append((label+' before any write',code+";make();assert(not pcall(function()A:prepare()end));assert(#WRITES==0)"))
CASES += [
 ('travel during component discovery blocks write',"make();READ=function(k)if k=='components'then REV=2 end end;assert(not pcall(function()A:prepare()end));assert(#WRITES==0)"),
 ('post-write stop does not publish successful receipt',"make();WRITE=function()A:stop()end;assert(not pcall(function()A:prepare()end));assert(#WRITES==1 and not A:status().prepared)"),
 ('post-Clarion-write admission revoked stops remaining writes',"clarion();make();WRITE=function()REV=2 end;assert(not pcall(function()A:prepare()end));assert(#WRITES==1 and not A:status().prepared)"),
 ('native write reentry cannot duplicate',"make();WRITE=function()assert(not pcall(function()A:prepare()end))end;assert(A:prepare());assert(#WRITES==1)"),
 ('failure is latched without replay',"make();WRITE=function()error('uncertain write')end;assert(not pcall(function()A:prepare()end));assert(not pcall(function()A:prepare()end));assert(#WRITES==1)"),
 ('stale callback cannot touch new world',"prepare();REV=2;fire();assert(#WRITES==1 and A:status().failed)"),
 ('registration reentrant stop rejects preparation',"make();REGISTER=function()A:stop()end;assert(not pcall(function()A:prepare()end));assert(A:status().stopped)"),
]
def main():
 source=SOURCE.read_text(encoding='utf-8-sig');rows=[]
 for label,code in CASES:
  lua=LuaRuntime(unpack_returned_tuples=True)
  try:lua.execute(SETUP);lua.globals().M=lua.execute(source);lua.execute(code);rows.append({'case':label,'passed':True})
  except Exception as exc:rows.append({'case':label,'passed':False,'error':str(exc)})
 result={'source':str(SOURCE.relative_to(ROOT)),'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'passed':sum(r['passed']for r in rows),'total':len(rows),'cases':rows}
 print(json.dumps(result,indent=2));return 0 if all(r['passed']for r in rows)else 1
if __name__=='__main__':sys.exit(main())
