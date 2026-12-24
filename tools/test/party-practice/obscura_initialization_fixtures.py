"""Run the actual one-shot Obscura initializer, including native delayed enable."""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
SOURCE=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_obscura.lua'
SETUP=r'''
serial=0;calls=0;scans=0;REV=7
ROOT='/Game/Prometheus/Blueprints/Gameplay/'
CTRL=ROOT..'TeleportVolumeController.TeleportVolumeController_C'
BASE=ROOT..'TeleportVolume.TeleportVolume_C';CHILD=ROOT..'TeleportVolume_Child.TeleportVolume_Child_C'
function object(path)
 serial=serial+1;local o={path=path,address=serial,valid=true,authority=true}
 function o:IsValid()return self.valid end
 function o:GetAddress()return self.address end
 function o:GetFullName()return 'Object '..self.path end
 function o:GetFName()return {ToString=function()return self.name or self.path:match('([^./]+)$')end}end
 function o:GetClass()return self.class end
 function o:GetWorld()return self.world end
 function o:GetLevel()return self.level end
 function o:HasAuthority()return self.authority end
 function o:IsActorBeingDestroyed()return self.destroyed==true end
 function o:IsLocalController()return self.localPC==true end
 function o:IsInPracticeGameMode()return self.practice==true end
 return o
end
function array(t)t=t or{};function t:GetArrayNum()return #self end;return t end
WORLD=object('/GameMapObscura');LEVEL=object('/MapObscura.PersistentLevel');LEVEL.OwningWorld=WORLD
PC=object('/PC');PC.world=WORLD;PC.localPC=true;PC.practice=true
GM=object('/GM');GM.world=WORLD;GM.class=object('/GameMode_Practice_C');GM.CurrentMatchPhase=5
GS=object('/GS');GS.world=WORLD;GS.class=object('/GameState_Tutorial_C');GS.CurrentMatchPhase=5
DRIVER=object('/Driver');WORLD.NetDriver=DRIVER;DRIVER.ClientConnections=array()
TD=object('/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_Obscura.GTD_Obscura');TD.StreamingId='MapObscura';GS.CurrentTerrainData=TD
STREAM=object('/stream');STREAM.loaded=true;STREAM.visible=true
function STREAM:IsLevelLoaded()return self.loaded end
function STREAM:IsLevelVisible()return self.visible end
function STREAM:IsStreamingStatePending()return self.pending==true end
function STREAM:GetLoadedLevel()if boundary then boundary('stream')end;return LEVEL end
function volume(i,cls)
 local v=object('/volume'..i);v.class=object(cls);v.level=LEVEL;v.world=object('/vestigial');v.bIsEnabled=false;return v
end
C=volume(0,CTRL);C.TeleportVolumes=array();C.CornerTeleportVolumes=array();C.EnabledTeleporterVolumes=array();C.OvertimeSelection=false
for i=1,4 do C.TeleportVolumes[i]=volume(i,BASE);C.CornerTeleportVolumes[i]=volume(i+4,CHILD)end
for _,t in ipairs({C.TeleportVolumes,C.CornerTeleportVolumes})do for i=1,4,2 do t[i].PartnerVolume=t[i+1];t[i+1].PartnerVolume=t[i]end end
ACTORS={C}
function C:EnableRandomTeleporter()
 calls=calls+1;if onSelect then onSelect()end
 if failNative then error('uncertain native selector')end
 self.LastSelectedTeleportVolume=self.TeleportVolumes[3]
 self.EnabledTeleporterVolumes=array{self.LastSelectedTeleportVolume,self.LastSelectedTeleportVolume.PartnerVolume}
 -- Native Enable starts a countdown. It need not set bIsEnabled immediately.
 if badReadback then self.EnabledTeleporterVolumes=array{self.TeleportVolumes[1],self.TeleportVolumes[4]}end
end
function FindAllOf(name)assert(name=='TeleportVolumeController_C');scans=scans+1;return ACTORS end
local kismet={};local gameplay={}
function gameplay:GetStreamingLevel(w,id)assert(w==WORLD and id=='MapObscura');return STREAM end
package.loaded.UEHelpers={GetKismetSystemLibrary=function()return kismet end,GetGameplayStatics=function()return gameplay end}
function StaticFindObject(path)
 assert(path=='/Script/Engine.KismetSystemLibrary:IsValid');return function(_,v)return v and v.valid and v.nativeValid~=false end
end
M=assert(load(SOURCE,'party_practice_obscura.lua','t'))()
function provider()return WORLD,PC,GM,GS,REV end
A=M.new(provider,7)
function rejects()local ok=pcall(function()A:prepare()end);assert(not ok);assert(calls==0)end
'''
CASES={
 'native selects once; delayed bIsEnabled is preserved':"assert(A:prepare());assert(calls==1 and scans==1 and A:status().prepared);assert(C.TeleportVolumes[3].bIsEnabled==false);for i=1,20 do A:prepare();A:status()end;assert(calls==1 and scans==1)",
 'native selected existing pair is adopted without another random choice':"C:EnableRandomTeleporter();calls=0;assert(A:prepare());assert(calls==0 and A:status().nativeExisting)",
 'other maps remain inactive with no inventory or mutation':"WORLD.name='GameMapNightMarket';A:prepare();assert(A:status().inactive and calls==0 and scans==0)",
 'guest controller rejected':"PC.authority=false;DRIVER.ServerConnection=object('/server');rejects()",
 'nonlocal host rejected':"PC.localPC=false;rejects()",
 'wrong mode or phase rejected':"GS.CurrentMatchPhase=4;rejects()",
 'wrong selected terrain rejected':"TD.path='/wrong';rejects()",
 'unloaded invisible or pending level rejected':"STREAM.pending=true;rejects()",
 'foreign actual owning world rejected':"LEVEL.OwningWorld=object('/foreign');rejects()",
 'zero or duplicate controller rejected':"ACTORS={C,C};rejects()",
 'absent controller rejected':"ACTORS={};rejects()",
 'wrong native controller class rejected':"C.class=object('/wrong');rejects()",
 'wrong authored pool count rejected':"C.TeleportVolumes[4]=nil;rejects()",
 'wrong corner class rejected':"C.CornerTeleportVolumes[1].class=object(BASE);rejects()",
 'duplicate pool identity rejected':"C.TeleportVolumes[2]=C.TeleportVolumes[1];rejects()",
 'nonreciprocal pair rejected':"C.TeleportVolumes[2].PartnerVolume=C.TeleportVolumes[3];rejects()",
 'foreign partner actor rejected':"C.TeleportVolumes[1].PartnerVolume.level=object('/foreign');rejects()",
 'unrecorded enabled portal rejected':"C.TeleportVolumes[1].bIsEnabled=true;rejects()",
 'unexpected enabled-array shape rejected':"C.EnabledTeleporterVolumes=array{C.TeleportVolumes[1]};rejects()",
 'overtime is not overwritten to start regulation':"C.OvertimeSelection=true;rejects()",
 'changed revision cancels before selection':"REV=8;rejects()",
 'nested native callback cannot reselect':"onSelect=function()local ok=pcall(function()A:prepare()end);assert(not ok)end;A:prepare();assert(calls==1)",
 'stop during selector prevents success and future replay':"onSelect=function()A:stop()end;assert(not pcall(function()A:prepare()end));assert(calls==1 and not A:status().prepared);assert(not pcall(function()A:prepare()end));assert(calls==1)",
 'uncertain native failure cannot be retried':"failNative=true;assert(not pcall(function()A:prepare()end));failNative=false;assert(not pcall(function()A:prepare()end));assert(calls==1)",
 'wrong native selection readback cannot pass':"badReadback=true;assert(not pcall(function()A:prepare()end));assert(calls==1 and not A:status().prepared)",
 'post-selection partner mutation is rejected':"onSelect=function()C.TeleportVolumes[1].PartnerVolume=C.TeleportVolumes[3]end;assert(not pcall(function()A:prepare()end));assert(calls==1 and not A:status().prepared)",
 'stopped completed initializer cannot run':"A:prepare();A:stop();assert(not pcall(function()A:prepare()end));assert(calls==1)",
 'changed completed world cannot be silently reused':"A:prepare();WORLD.name='GameMapAhtenCity';assert(not pcall(function()A:prepare()end));assert(calls==1)",
}
rows=[]
for name,body in CASES.items():
 lua=LuaRuntime(unpack_returned_tuples=True);lua.globals().SOURCE=SOURCE.read_text()
 try:lua.execute(SETUP);lua.execute(body);rows.append({'name':name,'passed':True})
 except Exception as e:rows.append({'name':name,'passed':False,'error':str(e)})
out={'source_sha256_raw':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'passed':sum(r['passed']for r in rows),'total':len(rows),'cases':rows,'limits':'Actual module with native doubles; source-selected pair shape and runtime teleport acceptance require live readback.'}
path=ROOT/'.codex-work/practice-20260927/terrain-r32/arena-audit/obscura-initialization-fixtures.json';path.write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));sys.exit(0 if out['passed']==out['total']else 1)
