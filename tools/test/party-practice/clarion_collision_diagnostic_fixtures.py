"""Native-entry diagnostic fixtures only; no gameplay/event emulation."""
from pathlib import Path
import hashlib,json,sys
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
P=R/'.codex-work/practice-20260927/terrain-r32/acceptance-clarion-collisions.lua'
SETUP="\nid=0;moves=0;objects={};REV=1;ROLE='host'\nfunction name(v)return {ToString=function()return v end}end\nfunction object(path,kind)\n id=id+1;local a={address=id,path=path,valid=true,kind=kind or'Object',authority=true,visible=true,bHiddenInGame=false}\n objects[path]=a\n function a:IsValid()return self.valid end\n function a:GetAddress()return self.address end\n function a:GetFullName()return self.kind..' '..self.path end\n function a:GetFName()return name(self.short or self.path:match('([^./]+)$'))end\n function a:GetClass()return self.class end\n function a:GetWorld()return self.world end\n function a:GetLevel()return self.level end\n function a:GetOwner()return self.owner end\n function a:GetPawn()return self.pawn end\n function a:HasAuthority()return self.authority end\n function a:IsLocalController()return self.localPC~=false end\n function a:IsInPracticeGameMode()return self.practice~=false end\n function a:IsActorBeingDestroyed()return self.destroyed==true end\n function a:IsFullyInitialized()return self.ready~=false end\n function a:IsDead()return self.dead==true end\n function a:IsLocallyControlled()return self.localPawn~=false end\n function a:IsLocalPlayer()return self.localPS~=false end\n function a:IsBanished()return self.banished==true end\n function a:IsVisible()return self.visible end\n function a:K2_GetActorLocation()return self.position or{X=10,Y=20,Z=30}end\n function a:K2_GetActorRotation()return {Pitch=0,Yaw=60,Roll=0}end\n function a:K2_GetComponentLocation()if boundary then boundary('location')end;return {X=500,Y=600,Z=4}end\n function a:K2_TeleportTo(pos,rot)moves=moves+1;if failMove then return false end;self.position={X=pos.X,Y=pos.Y,Z=pos.Z};if onMove then onMove()end;return true end\n function a:IsOverlappingActor()return self.overlap==true end\n return a\nend\nfunction array(t)t=t or{};function t:GetArrayNum()return #self end;return t end\nW=object('/GameMapNightMarket');PC=object('/pc');GM=object('/gm');GS=object('/gs');PS=object('/ps');PAWN=object('/pawn')\nPC.PlayerState=PS;PC.Pawn=PAWN;PS.owner=PC;PS.pawn=PAWN;PAWN.PlayerState=PS;PAWN.world=W;W.GameState=GS;GS.CurrentMatchPhase=5\nW.NetDriver=object('/driver');W.NetDriver.ClientConnections=array()\nTD=object('/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_NightMarket.GTD_NightMarket');TD.StreamingId=name('MapNightMarket');GS.CurrentTerrainData=TD\nLEVEL=object('/loaded');LEVEL.OwningWorld=W;STREAM=object('/stream')\nfunction STREAM:IsLevelLoaded()return self.loaded~=false end\nfunction STREAM:IsLevelVisible()return self.visible end\nfunction STREAM:IsStreamingStatePending()return self.pending==true end\nfunction STREAM:GetLoadedLevel()return LEVEL end\nG=object('/gate');G.class=object('/Game/Prometheus/Maps/GameMap/LevelActors/GTV_TemporarySplitGateSpeedZone.GTV_TemporarySplitGateSpeedZone_C','BlueprintGeneratedClass');G.level=LEVEL\nG.Enabled=true;G.AllowSpeedUpIfElusive=true;G.GateRechargeTime=4;G.ServerRechargeTimeRemaining=0;G.CurrentLifeTime=0\nfor _,field in ipairs({'Box','StaticMesh7','Plane'})do local c=object('/gate.'..field);c.owner=G;c.world=W;G[field]=c end\nMAT=object('/mat');MAT.class=object('/MaterialInstanceDynamic');function MAT:K2_GetScalarParameterValue(n)assert(n:ToString()=='Dissolve');return .75 end\nfunction G.Plane:GetMaterial(i)assert(i==0);return MAT end\nH={GetKismetSystemLibrary=function()return {}end,FindOrAddFName=name,GetGameplayStatics=function()return {GetStreamingLevel=function(_,w,id)assert(w==W and id:ToString()=='MapNightMarket');return STREAM end}end}\nfunction StaticFindObject(path)assert(path=='/Script/Engine.KismetSystemLibrary:IsValid');return function(_,a)return a.valid end end\nfunction FindAllOf(c)assert(c=='GTV_TemporarySplitGateSpeedZone_C');return INVENTORY or{G}end\nCTX={ready=true,world=W,pc=PC,revision=1}\nM={controlContext=function()return W,PC,GM,GS,ROLE end,uiContext=function()return {ready=true,world=W,pc=PC,revision=REV}end}\nfunction run(verb)return F(M,CTX,H,'night-market-'..verb,'')end\nfunction reject()assert(not pcall(run,'step'));assert(moves==0)end\n\nW.short='GameMapClarionCorp'\nTD.path='/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_ClarionCorpProjectThunderstruck.GTD_ClarionCorpProjectThunderstruck'\nTD.StreamingId=name('MapClarionCorpProjectThunderstruck')\nBP='/Game/Prometheus/Blueprints/Gameplay/'\nART='/Game/Prometheus/Maps/EnvironmentArt/Arenas/ClarionCorp/'\nWALLS={};CORNERS={}\nfunction comp(a,field)\n local c=object(a.path..'.'..field);c.owner=a;c.world=W;a[field]=c\n function c:GetNumMaterials()return 3 end\n function c:GetMaterial(i)assert(i>=0 and i<3);return MAT end\n function c:IsActive()return true end\n return c\nend\nBASEMAT=object(ART..'Materials/M_Arena_VertexStampMap_ClarionCorp_Terrains.M_Arena_VertexStampMap_ClarionCorp_Terrains');BASEMAT.class=object('/Material')\nMAT.Parent=BASEMAT\nfor i=1,2 do\n local a=object('/wall'..i);a.level=LEVEL;a.class=object('/Script/Engine.StaticMeshActor','Class');WALLS[i]=a\n local c=comp(a,'StaticMeshComponent');c.StaticMesh=object(ART..'Meshes/SM_Arena_ClarionCorp_Thunderstruck_Walls.SM_Arena_ClarionCorp_Thunderstruck_Walls')\n local short='Terrain_ProjectThunderstruckCorner'..i..'_C';CORNERS[short]={}\n for j=1,2 do local b=object('/corner'..i..j);b.level=LEVEL;b.class=object(BP..short:sub(1,-3)..'.'..short,'BlueprintGeneratedClass')\n  local c=comp(b,'NS_HitVFX');c.bAutoActivate=true;c.Asset=object('/niagara');CORNERS[short][j]=b\n end\nend\nfunction MAT:K2_GetScalarParameterValue(n)if onMaterial then onMaterial()end;return n:ToString()=='vAnimAmount'and 2 or 0 end\nfunction FindAllOf(c)if c=='StaticMeshActor'then return WALLS end;assert(CORNERS[c],c);return CORNERS[c]end\nfunction run(v)return F(M,CTX,H,v or'bass-idle-status','')end\n"
SETUP+=r'''
H.GetGameplayStatics=function()return {GetStreamingLevel=function(_,w,id)assert(w==W and id:ToString()==TD.StreamingId:ToString());return STREAM end}end
'''
CASES={'two walls all material slots and four hit components read without mutation': 'local s=run();assert(#s.walls==2 and #s.corners==4 and #s.walls[1].materials==3 and s.walls[1].materials[1].scalars.vAnimAmount==2 and moves==0)', 'native material parent chain is preserved': 'local s=run();assert(#s.walls[1].materials[1].parents==2 and MAT.Parent==BASEMAT and moves==0)', 'wrong terrain rejected': "TD.StreamingId=name('MapNightMarket');assert(not pcall(run)and moves==0)", 'guest rejected': "ROLE='guest';assert(not pcall(run))", 'other connected player rejected': "W.NetDriver.ClientConnections=array{object('/guest')};assert(not pcall(run))", 'missing wall rejected': 'WALLS[2]=nil;assert(not pcall(run))', 'foreign wall component rejected': 'WALLS[1].StaticMeshComponent.owner=PAWN;assert(not pcall(run))', 'unloaded terrain rejected': 'STREAM.loaded=false;assert(not pcall(run))', 'context revocation during material read stops': 'onMaterial=function()REV=2 end;assert(not pcall(run)and moves==0)', 'parent cycle rejected': 'BASEMAT.class=MAT.class;BASEMAT.Parent=MAT;assert(not pcall(run))', 'invalid native core is reported without creation': 'local s=run();assert(not s.core.gm.valid and not s.core.gs.valid and moves==0)'}

SETUP+=r"""
ROCK=object('/core');ROCK.class=object('/Game/Prometheus/Blueprints/Core/Rock_Base.Rock_Base_C','BlueprintGeneratedClass');ROCK.world=W;ROCK.level=LEVEL
function ROCK:GetVelocity()return self.CharacterMovement.Velocity end
function ROCK:IsA(c)return c.path=='/Script/Prometheus.PMRockCharacter'end
local mc=comp(ROCK,'CharacterMovement');mc.Velocity={X=100,Y=200,Z=0};function mc:IsA(c)return c.path=='/Script/Engine.CharacterMovementComponent'end
local cc=comp(ROCK,'CapsuleComponent');function cc:GetScaledCapsuleRadius()return 30 end
GM.CurrentRock=ROCK;GS.CurrentRock=ROCK
local pc=comp(PAWN,'CapsuleComponent');function pc:GetScaledCapsuleRadius()return 45 end
for _,group in pairs(CORNERS)do for _,a in ipairs(group)do
 local b=comp(a,'Box1');function b:IsA(c)return c.path=='/Script/Engine.BoxComponent'end
 function b:GetScaledBoxExtent()return {X=100,Y=50,Z=500}end
 function b:K2_GetComponentRotation()return {Pitch=0,Yaw=0,Roll=0}end
end end
local originalFind=FindAllOf
function FindAllOf(c)if c=='HV_ProjectExpanse_Center_C'then return {CENTER}elseif c=='HA_Maelstrom_C'then return {MAELSTROM}end;return originalFind(c)end
local originalStatic=StaticFindObject
function StaticFindObject(p)if p=='/Script/Engine.KismetSystemLibrary:IsValid'then return originalStatic(p)end;return {path=p}end
function variant(v)
 TD.StreamingId=name('MapClarionCorpProject'..v);TD.path='/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_ClarionCorpProject'..v..'.GTD_ClarionCorpProject'..v
end
CENTER=object('/center');CENTER.class=object(BP..'HV_ProjectExpanse_Center.HV_ProjectExpanse_Center_C','BlueprintGeneratedClass');CENTER.level=LEVEL;CENTER.IsOnCooldown=false
comp(CENTER,'Box4');comp(CENTER,'SK_Arena_ClarionCorp_Expanse')
MAELSTROM=object('/maelstrom');MAELSTROM.class=object(BP..'HA_Maelstrom.HA_Maelstrom_C','BlueprintGeneratedClass');MAELSTROM.level=LEVEL;MAELSTROM.bIsAlive=true
local cap=comp(MAELSTROM,'CollisionCapsule');function cap:GetScaledCapsuleRadius()return 70 end
comp(MAELSTROM,'NS_Hit');function MAELSTROM:GetCurrentDamage(o)o.Damage=self.damage or 0 end;function MAELSTROM:GetCurrentMaxDamage(o)o.MaxDamage=100 end
function command(v,arg)return F(M,CTX,H,v,arg or'')end
"""
CASES['native Core status preserves exact identity and velocity']='local s=run();assert(s.core.gs.valid and s.core.gs.velocity.Y==200 and moves==0)'
CASES['invalid native core is reported without creation']='GM.CurrentRock=nil;GS.CurrentRock=nil;local s=run();assert(not s.core.gm.valid and not s.core.gs.valid and moves==0)'
CASES.update({
 'Expanse step only teleports pawn into native Box4':"variant('Expanse');local s=command('clarion-expanse-step');assert(moves==1 and PAWN.position.X==500 and PAWN.position.Y==453 and not CENTER.IsOnCooldown and not CENTER.CurrentExpandingHalo)",
 'Expanse busy native state is not overwritten':"variant('Expanse');CENTER.IsOnCooldown=true;assert(not pcall(command,'clarion-expanse-step')and moves==0)",
 'Expanse existing overlap does not replay':"variant('Expanse');CENTER.overlap=true;assert(not pcall(command,'clarion-expanse-step')and moves==0)",
 'Expanse return uses detached original transform':"variant('Expanse');command('clarion-expanse-step');command('clarion-collision-return');assert(moves==2 and PAWN.position.X==10 and PAWN.position.Y==20)",
 'Bass roll arranges exact current Core native movement':"command('clarion-bass-roll','1');assert(moves==1 and ROCK.position.X<500 and ROCK.CharacterMovement.Velocity.X>0 and ROCK.CharacterMovement.Velocity.Y>0)",
 'Bass return restores exact original transform and velocity':"command('clarion-bass-roll','1');command('clarion-collision-return');assert(moves==2 and ROCK.position.X==10 and ROCK.CharacterMovement.Velocity.X==100 and ROCK.CharacterMovement.Velocity.Y==200)",
 'Bass no native teleport success means no velocity change':"failMove=true;local s=command('clarion-bass-roll','1');assert(moves==1 and ROCK.CharacterMovement.Velocity.X==100 and s.diagnostic.stage=='obstructed')",
 'Bass mismatching GM Core rejected before placement':"GM.CurrentRock=object('/other');assert(not pcall(command,'clarion-bass-roll','1')and moves==0)",
 'Bass replaced movement owner rejected':"ROCK.CharacterMovement.owner=PAWN;assert(not pcall(command,'clarion-bass-roll','1')and moves==0)",
 'Bass invalid index rejected before placement':"assert(not pcall(command,'clarion-bass-roll','5')and moves==0)",
 'Bass role revoked in location read prevents placement':"boundary=function()ROLE='guest'end;assert(not pcall(command,'clarion-bass-roll','1')and moves==0)",
 'Bass replacing Core during teleport prevents velocity write':"onMove=function()GS.CurrentRock=nil end;assert(not pcall(command,'clarion-bass-roll','1')and moves==1 and ROCK.CharacterMovement.Velocity.X==100)",
 'Maelstrom approach leaves damage and lifecycle untouched':"variant('Maelstrom');command('clarion-maelstrom-position');assert(moves==1 and MAELSTROM.bIsAlive and not MAELSTROM.damage)",
 'Maelstrom snapshot reads authored out-parameter damage':"variant('Maelstrom');MAELSTROM.damage=25;local s=command('clarion-collision-status');assert(s.actors[1].damage==25 and s.actors[1].maxDamage==100 and moves==0)",
 'Maelstrom inactive hazard never forced alive':"variant('Maelstrom');MAELSTROM.bIsAlive=false;assert(not pcall(command,'clarion-maelstrom-position')and moves==0)",
 'One arrangement attempt per world':"variant('Expanse');command('clarion-expanse-step');assert(not pcall(command,'clarion-expanse-step')and moves==1)",
 'Expired return cannot replay old transform':"variant('Expanse');command('clarion-expanse-step');M.__clarionCollisionDiagnostic.expires=0;assert(not pcall(command,'clarion-collision-return')and moves==1)",
 'Return rejects changed pawn':"variant('Expanse');command('clarion-expanse-step');PC.Pawn=ROCK;assert(not pcall(command,'clarion-collision-return')and moves==1)",
 'No diagnostic invokes gameplay or presentation handlers':"variant('Expanse');CENTER.TrySpawnHalo=function()error('forbidden')end;CENTER.TurnOnVFX=function()error('forbidden')end;command('clarion-expanse-step');assert(moves==1)",
})
CASES['Return rejects same-world replaced UI revision']="variant('Expanse');command('clarion-expanse-step');CTX.revision=2;REV=2;assert(not pcall(command,'clarion-collision-return')and moves==1)"
SETUP+=r'''
ANIMCLASS=object(ART..'Meshes/Expense/ABP_Arena_ClarionCorp_Expanse.ABP_Arena_ClarionCorp_Expanse_C','AnimBlueprintGeneratedClass')
ANIM=object('/center.anim');ANIM.class=ANIMCLASS;ANIM.Bump=false
function CENTER.SK_Arena_ClarionCorp_Expanse:GetAnimInstance()return ANIM end
GI=object('/gi');GI.ReferencedObjects=array()
DRIVERCLASS=object('/Game/Mods/OSPlusPartyPracticeEffects/VisualScaleDriver.VisualScaleDriver_C','BlueprintGeneratedClass')
DRIVERS={}
local oldGameplay=H.GetGameplayStatics
H.GetGameplayStatics=function()
 local g=oldGameplay();function g:GetGameInstance(w)assert(w==W);return GI end;return g
end
local oldFind=FindAllOf
function FindAllOf(c)if c=='VisualScaleDriver_C'then return DRIVERS end;return oldFind(c)end
function pulse()
 ANIM.Bump=true;GI.ReferencedObjects=array{ANIMCLASS,DRIVERCLASS}
 local d=object('/pulseDriver');d.class=DRIVERCLASS;d.owner=CENTER;d.level=LEVEL;d.bReplicates=false
 d.Mode=7;d.Active=true;d.PulseCompleted=false;d.PulseCompletionCount=0;d.Elapsed=2.5
 d.ExpectedOwner=CENTER;d.TargetComponent=CENTER.SK_Arena_ClarionCorp_Expanse;d.PulseMesh=d.TargetComponent;d.PulseMaterial=MAT
 function d:IsActorTickEnabled()return self.Active end
 DRIVERS={d};return d
end
'''
CASES.update({
 'Expanse idle read avoids unretained animation private field':"variant('Expanse');ANIM.Bump=nil;setmetatable(ANIM,{__index=function(_,k)if k=='Bump'then error('unretained Bump read')end end});local r=command('clarion-collision-status').actors[1].pulse;assert(r.driverCount==0 and r.bump==nil and not r.animationClassRetained and moves==0)",
 'Expanse active pulse exposes only scalar state and owned identities':"variant('Expanse');local d=pulse();local r=command('clarion-collision-status').actors[1].pulse;assert(r.bump and r.driverCount==1 and r.drivers[1].active and not r.drivers[1].completed and r.drivers[1].elapsedSeconds==2.5 and r.drivers[1].completionCount==0 and moves==0)",
 'Expanse completed sample has no driver and Bump false':"variant('Expanse');pulse();ANIM.Bump=false;DRIVERS={};local r=command('clarion-collision-status').actors[1].pulse;assert(r.bump==false and r.driverCount==0 and r.emissiveOpacity==0 and moves==0)",
 'Expanse driver private state requires retained class':"variant('Expanse');local d=pulse();GI.ReferencedObjects=array{ANIMCLASS};d.Mode=nil;setmetatable(d,{__index=function(_,k)if k=='Mode'then error('unretained Mode read')end end});local ok,err=pcall(command,'clarion-collision-status');assert(not ok and tostring(err):find('private fields were not read')and moves==0)",
 'Expanse ignores another owner visual driver':"variant('Expanse');local d=pulse();d.owner=PAWN;local r=command('clarion-collision-status').actors[1].pulse;assert(r.driverCount==0 and moves==0)",
 'Expanse mismatching MID rejects without mutation':"variant('Expanse');local d=pulse();d.PulseMaterial=BASEMAT;assert(not pcall(command,'clarion-collision-status')and moves==0)",
 'Expanse duplicate owned driver rejects':"variant('Expanse');local d=pulse();DRIVERS[2]=d;assert(not pcall(command,'clarion-collision-status')and moves==0)",
 'Expanse changed scope during scalar read rejects':"variant('Expanse');pulse();onMaterial=function()REV=2 end;assert(not pcall(command,'clarion-collision-status')and moves==0)",
})
SETUP+=r"""
function CENTER.Box4:IsA(c)return c.path=='/Script/Engine.BoxComponent'end
function CENTER.Box4:GetScaledBoxExtent()if onExtent then onExtent()end;return {X=110,Y=110,Z=500}end
function CENTER.Box4:K2_GetComponentRotation()return {Pitch=0,Yaw=BOX_YAW or 0,Roll=BOX_ROLL or 0}end
function PAWN.CapsuleComponent:GetScaledCapsuleHalfHeight()return 62 end
"""
CASES.update({
 'Expanse status includes native oriented trigger geometry':"variant('Expanse');local b=command('clarion-collision-status').actors[1].components.box;assert(b.extent.X==110 and b.rotation.Yaw==0 and moves==0)",
 'Expanse rotated outer face is capsule-overlapping without center placement':"variant('Expanse');BOX_YAW=45;command('clarion-expanse-step');local p=PAWN.position;assert(math.abs(p.X-(500-147/math.sqrt(2)))<.001 and math.abs(p.Y-(600-147/math.sqrt(2)))<.001 and p.Z==30)",
 'Expanse nonplanar trigger rejects before placement':"variant('Expanse');BOX_ROLL=5;assert(not pcall(command,'clarion-expanse-step')and moves==0)",
 'Expanse geometry role revocation rejects before placement':"variant('Expanse');onExtent=function()ROLE='guest'end;assert(not pcall(command,'clarion-expanse-step')and moves==0)",
 'Expanse failed teleport permits one explicit same-scope retry':"variant('Expanse');failMove=true;command('clarion-expanse-step');failMove=false;local s=command('clarion-expanse-step');assert(moves==2 and s.diagnostic.attempts==2 and s.diagnostic.stage=='placed')",
 'Expanse twice obstructed caps all further retries':"variant('Expanse');failMove=true;command('clarion-expanse-step');command('clarion-expanse-step');assert(not pcall(command,'clarion-expanse-step')and moves==2)",
 'Expanse obstructed attempt rejects moved pawn retry':"variant('Expanse');failMove=true;command('clarion-expanse-step');PAWN.position={X=99,Y=20,Z=30};assert(not pcall(command,'clarion-expanse-step')and moves==1)",
 'Expanse roll uses actual native Core movement only':"variant('Expanse');local s=command('clarion-expanse-roll');assert(moves==1 and ROCK.position.X<500 and ROCK.position.Y<600 and ROCK.CharacterMovement.Velocity.X>0 and s.diagnostic.stage=='moving_toward_native_expanse'and not CENTER.IsOnCooldown)",
 'Expanse roll return restores native velocity and location':"variant('Expanse');command('clarion-expanse-roll');command('clarion-collision-return');assert(moves==2 and ROCK.position.X==10 and ROCK.CharacterMovement.Velocity.X==100 and ROCK.CharacterMovement.Velocity.Y==200)",
 'Expanse Core rejected when already overlapping':"variant('Expanse');CENTER.overlap=true;assert(not pcall(command,'clarion-expanse-roll')and moves==0)",
 'Expanse failed Core teleport leaves velocity unchanged':"variant('Expanse');failMove=true;command('clarion-expanse-roll');assert(moves==1 and ROCK.CharacterMovement.Velocity.X==100)",
 'Expanse replaced Core after teleport prevents velocity write':"variant('Expanse');onMove=function()GS.CurrentRock=nil end;assert(not pcall(command,'clarion-expanse-roll')and moves==1 and ROCK.CharacterMovement.Velocity.X==100)",
 'Expanse failed pawn attempt may switch to one bounded Core roll':"variant('Expanse');failMove=true;command('clarion-expanse-step');failMove=false;command('clarion-expanse-roll');assert(moves==2 and M.__clarionCollisionDiagnostic.kind=='expanse_core'and M.__clarionCollisionDiagnostic.attempts==2)",
})
rows=[]
for label,body in CASES.items():
 l=LuaRuntime(unpack_returned_tuples=True)
 try:l.execute(SETUP);l.globals().F=l.execute(P.read_text());l.execute(body);rows.append({'name':label,'passed':True})
 except Exception as e:rows.append({'name':label,'passed':False,'error':str(e)})
out={'source_sha256_raw':hashlib.sha256(P.read_bytes()).hexdigest(),'passed':sum(x['passed']for x in rows),'total':len(rows),'cases':rows,'limits':'Diagnostic native doubles only. No live read, placement or collision dispatch performed.'}
(R/'.codex-work/practice-20260927/terrain-r32/arena-audit/clarion-collision-diagnostic-fixtures.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));sys.exit(0 if out['passed']==out['total']else 1)
