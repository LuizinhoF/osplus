"""Execute the actual Inky module; native gameplay remains outside its adapters."""
from pathlib import Path
import argparse, hashlib, json, sys
R=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(R/'.codex-work/re-python'))
from lupa import LuaRuntime
SOURCE=R/'mod/OmegaStrikersExplorer/scripts/party_practice_splash_presentation.lua'
SETUP=r'''
objects={};hooks={};calls={};loads=0;allowed=true;nextId=100;playing=1000
ROOT='/Game/Prometheus/Maps/GameMap/LevelActors/'
PAD=ROOT..'GTV_ActivationPad.GTV_ActivationPad_C';BLAST=ROOT..'GTV_SummerSplashBlast.GTV_SummerSplashBlast_C'
CORE='/Game/Prometheus/Blueprints/Core/Rock_Base.Rock_Base_C'
ART='/Game/Prometheus/Maps/EnvironmentArt/Arenas/SummerSplash/'
function name(x)return {ToString=function()return x end}end
function hit(k,a,...)calls[#calls+1]={key=k,actor=a,args={...}};if boundary then boundary(k,a)end end
function obj(p,kind)
 nextId=nextId+1;local o={path=p,kind=kind or'Object',address=nextId,valid=true,bHiddenInGame=true}
 objects[p]=o
 function o:GetAddress()return self.address end
 function o:GetFullName()return self.kind..' '..self.path end
 function o:GetFName()return name(self.short or self.path)end
 function o:GetClass()return self.cls end
 function o:GetOwner()return self.owner end
 function o:GetWorld()return self.world end
 function o:GetLevel()return self.level end
 function o:HasAuthority()return self.authority~=false end
 function o:IsLocalController()return self.localPC~=false end
 function o:IsLocalPlayer()return self.localPS~=false end
 function o:IsInPracticeGameMode()return self.practice~=false end
 function o:IsActorBeingDestroyed()return self.destroyed==true end
 function o:SetVisibility(v,p)hit('visibility',self,v,p);self.visible=v end
 function o:SetHiddenInGame(v,p)hit('hidden',self,v,p);self.bHiddenInGame=v end
 function o:SetStaticMesh(m)hit('mesh',self,m);self.mesh=m end
 function o:SetScalarParameterValueOnMaterials(k,v)hit('scalar',self,k:ToString(),v);self.scalar=v end
 function o:SetVectorParameterValueOnMaterials(k,v)hit('vector',self,k:ToString(),v);self.tint=v end
 function o:SetScalarParameterValue(k,v)hit('materialScalar',self,k:ToString(),v);self.scalar=v end
 function o:K2_GetComponentLocation()hit('location',self);return self.position or{X=100,Y=200,Z=8}end
 function o:K2_GetActorRotation()hit('rotation',self);return {Pitch=0,Yaw=90,Roll=0}end
 function o:GetBounds()hit('bounds',self);return {BoxExtent={X=10,Y=20,Z=1}}end
 function o:Activate(reset)hit('activate',self,reset)end
 function o:GetAnimInstance()return self.anim end
 function o:CreateDynamicMaterialInstance(slot,mat,n)hit('material',self,slot,mat,n);return obj(self.path..'.MID')end
 function o:StartBlastAnimation()hit('timeline',self)end
 function o:IsOverlappingActor(other)return self.overlapping==other end
 return o
end
world=obj('/live');world.short='GameMapSummerSplash';world.NetDriver=obj('/driver')
pc=obj('/pc');pc.world=world;pc.PlayerState=obj('/ps');pc.PlayerState.owner=pc;pc.PlayerState.world=world;pc.PlayerState.AssignedTeam=1
gs=obj('/gs');world.GameState=gs;terrain=obj('/terrain');terrain.StreamingId=name('MapSummerSplash');gs.CurrentTerrainData=terrain
level=obj('/loaded-level');level.OwningWorld=world;vestigial=obj('/asset-world');stream=obj('/stream')
function stream:IsLevelLoaded()return self.loaded~=false end
function stream:IsLevelVisible()return self.visible~=false end
function stream:IsStreamingStatePending()return self.pending==true end
function stream:GetLoadedLevel()return self.level or level end
function actor(p,c)
 local a=obj(p);a.cls=obj(c,'BlueprintGeneratedClass');a.world=vestigial;a.level=level;a.Enabled=false
 return a
end
function component(a,f)
 local c=obj(a.path..'.'..f);c.owner=a;c.world=world;a[f]=c;return c
end
function blast(p)
 local a=actor(p,BLAST);a.AllyTeam=1;a.WarningTme=1.25;a.IndicatorMeshOverride=obj('/indicatorMesh')
 for _,f in ipairs({'WaterJetVisuals','BoxCollision','VFX_Channeling','SK_SummerSplash_Cannon','SM_VFX_Arena_SummerSplash_WaterJet_Jet_Outline','SM_VFX_Arena_SummerSplash_WaterJet_Foam'})do component(a,f)end
 a.SK_SummerSplash_Cannon.anim=obj(p..'.anim');a.SK_SummerSplash_Cannon.anim.cls=obj(ART..'Meshes/ABP_SummerSplash_Cannon.ABP_SummerSplash_Cannon_C','AnimBlueprintGeneratedClass')
 return a
end
function pad(p)
 local a=actor(p,PAD);a.OnCooldown=false;a.AffectedTeams={1};a.Cooldown=8;a.ActivationDelay=3;a.CurrentLifeTime=0;a.IsActivating=false
 component(a,'SM_ActivationPad');component(a,'SM_RechargeTimer');return a
end
core=actor('/core',CORE);core.world=world;gs.CurrentRock=core;component(core,'OverlayMesh')
helper=obj('/helper');helper.SharedMarkerSerial=0;helper.SharedMarkerReturns=0
function helper:OSPlus_SharedMarkerBegin(ps)hit('begin',self,ps);self.SharedMarkerSerial=self.SharedMarkerSerial+1;self.SharedMarkerSucceeded=not reject;self.open=true end
function helper:OSPlus_SharedMarkerAddColor(serial,k,v)hit('color',self,serial,k:ToString(),v);self.color=v end
function helper:OSPlus_SharedMarkerCommit(...)hit('commit',self,...);self.SharedMarkerReturns=self.SharedMarkerReturns+1;self.open=false end
function helper:OSPlus_SharedMarkerAbort(serial)hit('abort',self,serial);self.open=false end
function RegisterHook(p,fn)assert(not hooks[p]);hooks[p]=fn;hit('hook',nil,p);if failRegister then error('registration uncertain')end end
function find(p)
 if p==missing then return nil end
 return objects[p]or obj(p)
end
D={current=function()return world,pc end,cleanupWorld=function()return world end,admitted=function()return allowed end,
 valid=function(o)return type(o)=='table'and o.valid~=false end,findObject=find,name=name,
 loadClass=function(p)loads=loads+1;if onLoad then onLoad(p)end;return find(p)end,markerHelper=function()return helper end,
 invoke=function(p,receiver,...)
  hit('invoke',receiver,p,...)
  if p:find('GetStreamingLevel',1,true)then return stream end
  if p:find('AkEventLocation',1,true)then playing=playing+1;return zeroAudio and 0 or playing end
 end}
function fire(a,n,arg)hooks[a.cls.path..':'..n](a,arg)end
function count(k)local n=0;for _,c in ipairs(calls)do if c.key==k then n=n+1 end end;return n end
function last(k)for i=#calls,1,-1 do if calls[i].key==k then return calls[i]end end end
A=blast('/blast');P=pad('/pad');A2=blast('/blast2');P2=pad('/pad2')
function FindAllOf(c)if c=='GTV_ActivationPad_C'then return padActors or{P,P2}else return blastActors or{A,A2}end end
local regularCount=count
function count(k)if k=='hook'then local n=0;for _ in pairs(hooks)do n=n+1 end;return n end;return regularCount(k)end
'''
CASES={
 'missed initial pad and blast state synchronizes once':"keepInitial=true;assert(S.start());assert(P.SM_ActivationPad.visible==false and A.WaterJetVisuals.visible==false and S.status().padReturns==2 and S.status().blastReturns==2);local n=#calls;assert(S.start());assert(#calls==n)",
 'wrong initial exact actor count refuses all rendering':"padActors={P};assert(not S.start());assert(count('visibility')==0)",
 'foreign initial actors cannot satisfy count':"P2.level=obj('/other');P2.level.OwningWorld=world;assert(not S.start());assert(count('visibility')==0)",
 'native pad reset hides button and countdown':"assert(S.start());P.Enabled=true;fire(P,'OnRep_Enabled');P.Enabled=false;P.OnCooldown=false;fire(P,'OnRep_Enabled');assert(not P.SM_ActivationPad.visible and not P.SM_RechargeTimer.visible)",
 'unrelated arena does no asset or hook work':"world.short='GameMapAhtenCity';assert(S.start());assert(loads==0 and count('hook')==0 and not S.status().active)",
 'exact loaded terrain accepts vestigial actor world':"assert(S.start());P.Enabled=true;fire(P,'OnRep_Enabled');assert(P.SM_ActivationPad.visible and S.status().padReturns==3)",
 'guest admission rejected':"pc.authority=false;assert(not S.start());assert(count('hook')==0)",
 'foreign driver rejected':"assert(S.start());world.NetDriver=obj('/newdriver');P.Enabled=true;fire(P,'OnRep_Enabled');assert(count('visibility')==0)",
 'official mode rejected':"pc.practice=false;assert(not S.start())",
 'remote controller rejected':"pc.localPC=false;assert(not S.start())",
 'unloaded terrain rejected':"assert(S.start());stream.loaded=false;fire(P,'OnRep_Enabled');assert(count('visibility')==0)",
 'hidden terrain rejected':"assert(S.start());stream.visible=false;fire(P,'OnRep_Enabled');assert(count('visibility')==0)",
 'pending terrain rejected':"assert(S.start());stream.pending=true;fire(P,'OnRep_Enabled');assert(count('visibility')==0)",
 'foreign level rejected':"assert(S.start());P.level=obj('/foreign');P.level.OwningWorld=world;fire(P,'OnRep_Enabled');assert(count('visibility')==0)",
 'foreign component owner rejected':"assert(S.start());P.SM_ActivationPad.owner=A;fire(P,'OnRep_Enabled');assert(count('visibility')==0 and S.status().errors==1)",
 'client actor left to native replication':"assert(S.start());P.authority=false;fire(P,'OnRep_Enabled');assert(count('visibility')==0)",
 'pad blue ally mesh and native state preserved':"assert(S.start());P.Enabled=true;fire(P,'OnRep_Enabled');assert(P.SM_ActivationPad.mesh.path:find('Button_Blue',1,true));assert(P.Enabled and not P.OnCooldown)",
 'pad red enemy mesh':"assert(S.start());P.AffectedTeams={2};fire(P,'OnRep_Enabled');assert(P.SM_ActivationPad.mesh.path:find('Button_Red',1,true))",
 'cooldown visibility and exact ratio':"assert(S.start());P.OnCooldown=true;fire(P,'OnRep_OnCooldown');assert(P.SM_RechargeTimer.visible and P.CurrentLifeTime==8 and P.SM_RechargeTimer.scalar==1);P.CurrentLifeTime=4;fire(P,'OnRep_ServerRechargeTimeRemaining');assert(P.SM_RechargeTimer.scalar==.5)",
 'activation delay ratio uses authored duration':"assert(S.start());P.OnCooldown=true;P.IsActivating=true;P.CurrentLifeTime=1.5;fire(P,'OnRep_ServerRechargeTimeRemaining');assert(P.SM_RechargeTimer.scalar==.5)",
 'inactive recharge adds no render':"assert(S.start());fire(P,'OnRep_ServerRechargeTimeRemaining');assert(count('visibility')==0 and count('scalar')==0)",
 'warning exact typed marker arguments and color':"assert(S.start());fire(A,'ShowIndicator_Implementation',5);local v=last('commit').args;assert(v[2].Z==4 and v[3].Yaw==90 and v[4]==0 and v[5].X==10 and v[6]==6.25 and v[7]==0 and v[9]==pc.PlayerState and v[10]==A.IndicatorMeshOverride and v[11]==false and v[12]==false);assert(helper.color.G==3.839984893798828 and count('activate')==1 and A.SK_SummerSplash_Cannon.anim.Shoot and not helper.open)",
 'warning enemy color':"assert(S.start());A.AllyTeam=2;fire(A,'ShowIndicator_Implementation',5);assert(helper.color.R==5 and helper.color.G==0)",
 'warning duplicate and fresh native cycle':"assert(S.start());fire(A,'ShowIndicator_Implementation',5);fire(A,'ShowIndicator_Implementation',5);assert(count('commit')==1);A.Enabled=true;fire(A,'OnRep_Enabled');A.Enabled=false;fire(A,'OnRep_Enabled');fire(A,'ShowIndicator_Implementation',5);assert(count('commit')==2)",
 'marker failure is not retried and aborts':"assert(S.start());reject=true;fire(A,'ShowIndicator_Implementation',5);fire(A,'ShowIndicator_Implementation',5);assert(count('begin')==1 and count('commit')==0 and not helper.open and S.status().errors==1)",
 'nonfinite warning rejected':"assert(S.start());fire(A,'ShowIndicator_Implementation',0/0);assert(count('commit')==0)",
 'blast exact visual timeline material and one loop':"assert(S.start());A.Enabled=true;fire(A,'OnRep_Enabled');assert(A.WaterJetVisuals.visible and count('timeline')==1 and last('material').args[1]==2 and last('materialScalar').args[1]=='Water' and last('materialScalar').args[2]==1 and S.status().loops==1);fire(A,'OnRep_Enabled');assert(count('timeline')==1)",
 'native disable fades only owned loop':"assert(S.start());A.Enabled=true;fire(A,'OnRep_Enabled');A.Enabled=false;fire(A,'OnRep_Enabled');assert(not A.WaterJetVisuals.visible and not A.SK_SummerSplash_Cannon.anim.Shoot and S.status().loops==0 and S.status().cleaned==1)",
 'stop cleans owned loop once':"assert(S.start());A.Enabled=true;fire(A,'OnRep_Enabled');assert(S.stop());assert(S.stop());assert(S.status().cleaned==1 and S.status().loops==0)",
 'Core overlay follows actual native overlap and enabled':"assert(S.start());A.Enabled=true;A.overlapping=core;fire(A,'OnRep_Enabled');assert(not core.OverlayMesh.bHiddenInGame);A.overlapping=nil;fire(A,'ReceiveActorEndOverlap',core);assert(core.OverlayMesh.bHiddenInGame)",
 'second enabled blast retains Core overlay':"assert(S.start());B=blast('/blast2');A.Enabled=true;B.Enabled=true;A.overlapping=core;B.overlapping=core;fire(A,'OnRep_Enabled');fire(B,'OnRep_Enabled');A.overlapping=nil;fire(A,'ReceiveActorEndOverlap',core);assert(not core.OverlayMesh.bHiddenInGame)",
 'foreign current Core excluded':"assert(S.start());core.world=vestigial;A.Enabled=true;A.overlapping=core;fire(A,'OnRep_Enabled');assert(count('hidden')==0)",
 'reentrant stop during bounds cancels marker':"assert(S.start());boundary=function(k)if k=='bounds'then S.stop()end end;fire(A,'ShowIndicator_Implementation',5);assert(count('commit')==0 and S.status().cancelled==1)",
 'component replacement during getter cancels marker':"assert(S.start());boundary=function(k,a)if k=='location'and a==A.BoxCollision then component(A,'BoxCollision')end end;fire(A,'ShowIndicator_Implementation',5);assert(count('commit')==0 and S.status().errors==1)",
 'world cancellation while marker staging aborts':"assert(S.start());boundary=function(k)if k=='color'then allowed=false end end;fire(A,'ShowIndicator_Implementation',5);assert(count('commit')==0 and not helper.open)",
 'zero audio ID is not confirmed playback':"assert(S.start());zeroAudio=true;A.Enabled=true;fire(A,'OnRep_Enabled');assert(S.status().loops==0 and S.status().zeroReturns==2)",
 'late loop return after Stop is immediately stopped':"assert(S.start());local n=0;boundary=function(k,a)if k=='invoke'and a.path== '/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C'then n=n+1;if n==2 then S.stop()end end end;A.Enabled=true;fire(A,'OnRep_Enabled');assert(S.status().loops==0 and S.status().cleaned==1)",
 'no idle work or new scheduling':"assert(S.start());local n=#calls;for i=1,50 do S.status()end;assert(#calls==n);assert(count('hook')==7)",
 'no reentry duplicates':"assert(S.start());boundary=function(k)if k=='timeline'then fire(A,'OnRep_Enabled')end end;A.Enabled=true;fire(A,'OnRep_Enabled');assert(count('timeline')==1 and S.status().loops==1)",
 'registration uncertainty is not repeated':"failRegister=true;assert(not S.start());failRegister=false;assert(not S.start());assert(count('hook')==1)",
 'stop during class load cannot arm':"onLoad=function()S.stop()end;assert(not S.start());assert(not S.status().active and count('hook')==0)",
 'role revoked inside streaming lookup rejects write':"assert(S.start());boundary=function(k,a)if k=='invoke'then pc.authority=false end end;fire(P,'OnRep_Enabled');assert(count('visibility')==0 and count('mesh')==0)",
 'locality revoked inside streaming lookup rejects write':"assert(S.start());boundary=function(k,a)if k=='invoke'then pc.localPC=false end end;fire(P,'OnRep_Enabled');assert(count('visibility')==0)",
 'practice revoked inside streaming lookup rejects write':"assert(S.start());boundary=function(k,a)if k=='invoke'then pc.practice=false end end;fire(P,'OnRep_Enabled');assert(count('visibility')==0)",
 'actor authority revoked inside streaming lookup rejects write':"assert(S.start());boundary=function(k,a)if k=='invoke'then P.authority=false end end;fire(P,'OnRep_Enabled');assert(count('visibility')==0)",
 'actor destroyed inside streaming lookup rejects write':"assert(S.start());boundary=function(k,a)if k=='invoke'then P.destroyed=true end end;fire(P,'OnRep_Enabled');assert(count('visibility')==0)",
 'missing stop library retains exact loop for retry':"assert(S.start());A.Enabled=true;fire(A,'OnRep_Enabled');missing='/Script/AkAudio.Default__AkGameplayStatics';assert(not S.stop());assert(S.status().loops==1 and S.status().cleaned==0);missing=nil;assert(S.stop());assert(S.status().loops==0 and S.status().cleaned==1)",
 'pending stop cleanup prevents restart':"assert(S.start());A.Enabled=true;fire(A,'OnRep_Enabled');missing='/Script/AkAudio.Default__AkGameplayStatics';assert(not S.stop());assert(not S.start());assert(not S.status().active and S.status().loops==1)",
 'late loop cleanup lookup failure retains receipt':"assert(S.start());local n=0;boundary=function(k,a)if k=='invoke'and a.path=='/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C'then n=n+1;if n==2 then S.stop();missing='/Script/AkAudio.Default__AkGameplayStatics' end end end;A.Enabled=true;fire(A,'OnRep_Enabled');assert(S.status().loops==1);boundary=nil;missing=nil;assert(S.stop());assert(S.status().loops==0 and S.status().cleaned==1)",
 'uncertain dispatched stop is not repeated':"assert(S.start());A.Enabled=true;fire(A,'OnRep_Enabled');local old=D.invoke;local stops=0;D.invoke=function(p,...)if p:find('ExecuteActionOnPlayingID',1,true)then stops=stops+1;error('uncertain stop')end;return old(p,...)end;assert(not S.stop());assert(S.stop());assert(stops==1 and S.status().loops==0)",
 'same name replacement component is not deduplicated':"assert(S.start());A.Enabled=true;fire(A,'OnRep_Enabled');component(A,'WaterJetVisuals');fire(A,'OnRep_Enabled');assert(count('timeline')==2 and A.WaterJetVisuals.visible)",
 'foreign cannon anim not written on disable':"assert(S.start());A.Enabled=true;fire(A,'OnRep_Enabled');local other=obj('/foreignAnim');other.Shoot=true;other.cls=obj('/foreignClass');A.SK_SummerSplash_Cannon.anim=other;A.Enabled=false;fire(A,'OnRep_Enabled');assert(other.Shoot==true and S.status().errors==1)",
}
def main():
 p=argparse.ArgumentParser();p.add_argument('--output');args=p.parse_args();text=SOURCE.read_text(encoding='utf-8-sig');results=[]
 for label,code in CASES.items():
  L=LuaRuntime(unpack_returned_tuples=True)
  try:L.execute(SETUP);L.globals().Factory=L.execute(text);L.execute('S=Factory.new(D); originalStart=S.start; S.start=function()local ok,err=originalStart();if ok and not keepInitial then calls={} end;return ok,err end');L.execute(code);results.append({'name':label,'passed':True})
  except Exception as ex:results.append({'name':label,'passed':False,'error':str(ex)})
 out={'source':str(SOURCE),'source_bytes_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'passed':sum(r['passed']for r in results),'total':len(results),'cases':results}
 if args.output:Path(args.output).write_text(json.dumps(out,indent=2),encoding='utf-8')
 print(json.dumps(out,indent=2));return 0 if out['passed']==out['total']else 1
if __name__=='__main__':raise SystemExit(main())
