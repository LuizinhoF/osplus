"""Run temporary real-overlap diagnostic with owned native objects doubled."""
from pathlib import Path
import hashlib,json,sys
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
P=R/'.codex-work/practice-20260927/terrain-r32/acceptance-night-market.lua'
SETUP=r'''
id=0;moves=0;objects={};REV=1;ROLE='host'
function name(v)return {ToString=function()return v end}end
function object(path,kind)
 id=id+1;local a={address=id,path=path,valid=true,kind=kind or'Object',authority=true,visible=true,bHiddenInGame=false}
 objects[path]=a
 function a:IsValid()return self.valid end
 function a:GetAddress()return self.address end
 function a:GetFullName()return self.kind..' '..self.path end
 function a:GetFName()return name(self.short or self.path:match('([^./]+)$'))end
 function a:GetClass()return self.class end
 function a:GetWorld()return self.world end
 function a:GetLevel()return self.level end
 function a:GetOwner()return self.owner end
 function a:GetPawn()return self.pawn end
 function a:HasAuthority()return self.authority end
 function a:IsLocalController()return self.localPC~=false end
 function a:IsInPracticeGameMode()return self.practice~=false end
 function a:IsActorBeingDestroyed()return self.destroyed==true end
 function a:IsFullyInitialized()return self.ready~=false end
 function a:IsDead()return self.dead==true end
 function a:IsLocallyControlled()return self.localPawn~=false end
 function a:IsLocalPlayer()return self.localPS~=false end
 function a:IsBanished()return self.banished==true end
 function a:IsVisible()return self.visible end
 function a:K2_GetActorLocation()return self.position or{X=10,Y=20,Z=30}end
 function a:K2_GetActorRotation()return {Pitch=0,Yaw=60,Roll=0}end
 function a:K2_GetComponentLocation()if boundary then boundary('location')end;return {X=500,Y=600,Z=4}end
 function a:K2_TeleportTo(pos,rot)moves=moves+1;if failMove then return false end;self.position={X=pos.X,Y=pos.Y,Z=pos.Z};if onMove then onMove()end;return true end
 function a:IsOverlappingActor()return self.overlap==true end
 return a
end
function array(t)t=t or{};function t:GetArrayNum()return #self end;return t end
W=object('/GameMapNightMarket');PC=object('/pc');GM=object('/gm');GS=object('/gs');PS=object('/ps');PAWN=object('/pawn')
PC.PlayerState=PS;PC.Pawn=PAWN;PS.owner=PC;PS.pawn=PAWN;PAWN.PlayerState=PS;PAWN.world=W;W.GameState=GS;GS.CurrentMatchPhase=5
W.NetDriver=object('/driver');W.NetDriver.ClientConnections=array()
TD=object('/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_NightMarket.GTD_NightMarket');TD.StreamingId=name('MapNightMarket');GS.CurrentTerrainData=TD
LEVEL=object('/loaded');LEVEL.OwningWorld=W;STREAM=object('/stream')
function STREAM:IsLevelLoaded()return self.loaded~=false end
function STREAM:IsLevelVisible()return self.visible end
function STREAM:IsStreamingStatePending()return self.pending==true end
function STREAM:GetLoadedLevel()return LEVEL end
G=object('/gate');G.class=object('/Game/Prometheus/Maps/GameMap/LevelActors/GTV_TemporarySplitGateSpeedZone.GTV_TemporarySplitGateSpeedZone_C','BlueprintGeneratedClass');G.level=LEVEL
G.Enabled=true;G.AllowSpeedUpIfElusive=true;G.GateRechargeTime=4;G.ServerRechargeTimeRemaining=0;G.CurrentLifeTime=0
for _,field in ipairs({'Box','StaticMesh7','Plane'})do local c=object('/gate.'..field);c.owner=G;c.world=W;G[field]=c end
MAT=object('/mat');MAT.class=object('/MaterialInstanceDynamic');function MAT:K2_GetScalarParameterValue(n)assert(n:ToString()=='Dissolve');return .75 end
function G.Plane:GetMaterial(i)assert(i==0);return MAT end
H={GetKismetSystemLibrary=function()return {}end,FindOrAddFName=name,GetGameplayStatics=function()return {GetStreamingLevel=function(_,w,id)assert(w==W and id:ToString()=='MapNightMarket');return STREAM end}end}
function StaticFindObject(path)assert(path=='/Script/Engine.KismetSystemLibrary:IsValid');return function(_,a)return a.valid end end
function FindAllOf(c)assert(c=='GTV_TemporarySplitGateSpeedZone_C');return INVENTORY or{G}end
CTX={ready=true,world=W,pc=PC,revision=1}
M={controlContext=function()return W,PC,GM,GS,ROLE end,uiContext=function()return {ready=true,world=W,pc=PC,revision=REV}end}
function run(verb)return F(M,CTX,H,'night-market-'..verb,'')end
function reject()assert(not pcall(run,'step'));assert(moves==0)end
'''
CASES={
 'status reads exact native state and material without mutation':"local s=run('status');assert(s.gateFields.Enabled and s.dissolve==.75 and moves==0 and not M.__nightMarketDiagnostic)",
 'real step uses box XY and keeps pawn Z':"run('step');assert(moves==1 and PAWN.position.X==500 and PAWN.position.Y==600 and PAWN.position.Z==30);assert(G.Enabled and G.CurrentLifeTime==0)",
 'return restores detached transform once':"run('step');run('return');assert(moves==2 and PAWN.position.X==10 and PAWN.position.Y==20 and PAWN.position.Z==30);assert(not pcall(run,'return'))",
 'second step cannot replay same world':"run('step');assert(not pcall(run,'step')and moves==1)",
 'native movement failure retains attempted receipt':"failMove=true;assert(not pcall(run,'step'));assert(M.__nightMarketDiagnostic.attempted and moves==1);failMove=false;assert(not pcall(run,'step'));run('return');assert(moves==2)",
 'unrelated arena rejected':"W.short='GameMapPractice';reject()",
 'guest rejected':"ROLE='guest';reject()",
 'remote controller rejected':"PC.localPC=false;reject()",
 'nonPractice rejected':"PC.practice=false;reject()",
 'connected other player rejected':"W.NetDriver.ClientConnections=array{object('/client')};reject()",
 'dead or replaced pawn rejected':"PAWN.dead=true;reject()",
 'unloaded selected terrain rejected':"STREAM.loaded=false;reject()",
 'foreign gate component rejected':"G.Box.owner=PAWN;reject()",
 'two matching gates cannot be chosen arbitrarily':"INVENTORY={G,G};reject()",
 'disabled native gate is not overwritten':"G.Enabled=false;reject();assert(not G.Enabled)",
 'banished pawn is not forced eligible':"PS.banished=true;reject()",
 'changed revision during position read rejects teleport':"boundary=function()REV=2 end;reject()",
 'return cannot move replacement pawn':"run('step');local p=object('/replacement');p.world=W;p.PlayerState=PS;PC.Pawn=p;PS.pawn=p;assert(not pcall(run,'return')and moves==1)",
 'native next-frame state changes are reported not manufactured':"onMove=function()G.Enabled=false;G.ServerRechargeTimeRemaining=3;G.CurrentLifeTime=3;G.StaticMesh7.visible=false;G.Plane.visible=true end;local s=run('step');assert(not s.gateFields.Enabled and s.gateFields.CurrentLifeTime==3 and s.recharge.visible and not s.mesh.visible)",
}
rows=[]
for label,body in CASES.items():
 l=LuaRuntime(unpack_returned_tuples=True)
 try:l.execute(SETUP);l.globals().F=l.execute(P.read_text());l.execute(body);rows.append({'name':label,'passed':True})
 except Exception as e:rows.append({'name':label,'passed':False,'error':str(e)})
out={'source_sha256_raw':hashlib.sha256(P.read_bytes()).hexdigest(),'passed':sum(x['passed']for x in rows),'total':len(rows),'cases':rows,'limits':'Diagnostic native doubles only. No live mutation or overlap dispatch was performed.'}
(R/'.codex-work/practice-20260927/terrain-r32/arena-audit/night-market-diagnostic-fixtures.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));sys.exit(0 if out['passed']==out['total']else 1)
