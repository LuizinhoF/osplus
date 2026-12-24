"""Actual character-event Lua with engine fixtures; no rendered-scene claim."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_presentation.lua'
SETUP = r'''
local serial=0
registry={};hooks={};registers=0;nativeCalls=0;renders=0;deletes=0
function object(kind,p)
 serial=serial+1
 local o={kind=kind,path=p or '/Fixture.Object'..serial,id=serial,alive=true,authority=true}
 function o:IsValid()return self.alive end
 function o:GetAddress()return self.id end
 function o:GetFullName()return self.kind..' '..self.path end
 function o:GetFName()return {ToString=function()return self.kind end}end
 function o:GetClass()return {IsValid=function()return true end,GetFName=function()return {ToString=function()return self.kind end}end}end
 function o:GetWorld()return self.world or world end
 function o:GetOwner()return self.owner end
 function o:HasAuthority()return self.authority end
 function o:IsActorBeingDestroyed()return self.destroying==true end
 function o:IsFullyInitialized()return self.initialized~=false end
 function o:IsDead()return self.dead==true end
 function o:IsLocalController()return self.localControl==true end
 function o:IsLocallyControlled()return self.localControl==true end
 function o:IsInPracticeGameMode()return self.practice~=false end
 function o:IsLocalPlayer()return self.localPlayer==true end
 function o:IsABot()return self.bot==true end
 function o:GetController()return self.controller end
 function o:GetPawn()return self.pawn end
 registry[o.path]=o
 return o
end
function native(fn)
 return setmetatable(object('Function'),{__call=function(_,...)return fn(...)end})
end
world=object('GameMapPractice');pc=object('PlayerController_Practice_C');ps=object('PlayerState_Game_C');pawn=object('C_FlexibleBrawler_C')
gs=object('GameState_Tutorial_C');gs.CurrentMatchPhase=5
pc.localControl=true;pc.PlayerState=ps;pc.Pawn=pawn;ps.localPlayer=true;ps.pawn=pawn;ps.owner=pc
pawn.localControl=true;pawn.PlayerState=ps;pawn.controller=pc
gs.PlayerArray={ps};function gs.PlayerArray:GetArrayNum()return #self end
base='/Game/Prometheus/Blueprints/Core/Character_Base.Character_Base_C'
volumePath='/Game/Prometheus/Blueprints/Gameplay/TeleportVolume.TeleportVolume_C'
registry[base]=object('BlueprintGeneratedClass',base);registry[volumePath]=object('BlueprintGeneratedClass',volumePath)
volume=object('TeleportVolume_C');volume.isVolume=true
local system=object('KismetSystemLibrary');function system:IsStandalone()return true end
local mathlib=object('KismetMathLibrary')
function mathlib:ClassIsChildOf(c,b)
 return b==registry[base] or b==registry[volumePath] and c:GetFName():ToString()=='TeleportVolume_C'
end
registry['/Script/Engine.Default__KismetMathLibrary']=mathlib
registry['/Script/Engine.KismetSystemLibrary:IsValid']=native(function(_,o)return o~=nil and o:IsValid()end)
local view=object('Viewport')
H={GetKismetSystemLibrary=function()return system end,GetGameViewportClient=function()return view end,
 GetGameplayStatics=function()return {GetPlayerController=function()return pc end,GetGameState=function()return gs end}end}
allowed=true
package.loaded.UEHelpers=H;package.loaded.local_practice_reactions={}
package.loaded.practice_adapter_context={validate=function()return allowed end,validateHost=function()return allowed end}
function StaticFindObject(p)return registry[p]end
function RegisterHook(p,pre,post)
 registers=registers+1
 if uncertain then error('uncertain registration')end
 assert(not hooks[p]);hooks[p]=post
end
for _,n in ipairs({'BeginTeleport_Multicast','FailedTeleport_Multicast','TeleportTo_Multicast'})do
 registry['/Script/Prometheus.PMCharacter:'..n]=native(function()end)
end
function component()
 local c=object('NiagaraComponent')
 function c:K2_DestroyComponent(receiver)assert(receiver==self);self.alive=false;deletes=deletes+1 end
 return c
end
local fields={'TeleportDestinationIndicatorVFX','TeleportOriginIndicatorVFX'}
registry[base..':OnBeginTeleport_Event']=native(function(a,l,r,v)
 renders=renders+1;last={actor=a,location=l,rotation=r,volume=v}
 a[fields[1]]=component()
 if duringBegin then duringBegin()end
 if partialFailure then error('partial cosmetic failure')end
 a[fields[2]]=component()
end)
for _,n in ipairs({'OnTeleportFailed_Event','OnTeleportSucceeded_Event'})do
 registry[base..':'..n]=native(function(a,...)
  renders=renders+1
  for _,f in ipairs(fields)do if a[f]and a[f]:IsValid()then a[f]:K2_DestroyComponent(a[f])end;a[f]=nil end
 end)
end
function provider()return world,pc,nil,gs end
function start(host)local ok,err=M.characterEvents.start(provider,host);assert(ok,err)end
function emit(n,a,v)
 nativeCalls=nativeCalls+1
 hooks['/Script/Prometheus.PMCharacter:'..n](a or pawn,{X=12,Y=-23,Z=34},{Pitch=4,Yaw=5,Roll=6},v or volume)
end
function begin(a,v)emit('BeginTeleport_Multicast',a,v)end
function finish(a,v)emit('TeleportTo_Multicast',a,v)end
function remote()
 local p=object('C_EDMOni_C');local s=object('PlayerState_Game_C');local c=object('PlayerController_Practice_C')
 c.PlayerState=s;c.Pawn=p;s.pawn=p;s.owner=c;p.PlayerState=s;p.controller=c
 world.NetDriver=world.NetDriver or object('IpNetDriver')
 local connection=object('IpConnection');connection.Driver=world.NetDriver;connection.PlayerController=c;connection.OwningActor=c
 c.Player=connection;c.NetConnection=connection
 world.NetDriver.ClientConnections={connection};function world.NetDriver.ClientConnections:GetArrayNum()return #self end
 gs.PlayerArray[#gs.PlayerArray+1]=s
 return p,s,c
end
'''

CASES = {
    'native begin and success preserve transforms and clean handles': r'''
        start();begin();assert(last.actor==pawn and last.location.Y==-23 and last.rotation.Roll==6 and last.volume==volume)
        assert(M.characterEvents.status().pending==1);finish()
        assert(nativeCalls==2 and renders==2 and deletes==2 and M.characterEvents.status().pending==0)
    ''',
    'failed teleport cleans original indicators': r'''
        start();begin();emit('FailedTeleport_Multicast');assert(deletes==2 and M.characterEvents.status().failed==1)
    ''',
    'duplicate begin does not overwrite live handles': r'''
        start();begin();begin();assert(renders==1 and M.characterEvents.status().skipped==1);finish();assert(deletes==2)
    ''',
    'preexisting native indicators are not duplicated or owned': r'''
        start();pawn.TeleportOriginIndicatorVFX=component();begin();M.characterEvents.stop();assert(renders==0 and deletes==0)
    ''',
    'nonvolume character teleport is left native': r'''
        start();begin(nil,object('SomeAbility'));assert(renders==0 and nativeCalls==1)
    ''',
    'foreign volume and actor rejected': r'''
        start();volume.world=object('Foreign');begin();volume.world=world;pawn.world=object('Foreign')
        begin();assert(renders==0)
    ''',
    'guest callbacks remain exclusively native': r'''
        start();pawn.authority=false;begin();assert(renders==0 and nativeCalls==1)
    ''',
    'host repairs current remote human without local substitution': r'''
        start(true);local p,s,c=remote();begin(p);assert(last.actor==p);finish(p);assert(deletes==2)
    ''',
    'solo rejects remote and host rejects bots': r'''
        start();local p,s=remote();begin(p);assert(renders==0);M.characterEvents.stop()
        start(true);s.bot=true;begin(p);assert(renders==0)
    ''',
    'host rejects unrostered or replaced remote pawn': r'''
        start(true);local p,s=remote();gs.PlayerArray[2]=nil;begin(p);assert(renders==0)
        gs.PlayerArray[2]=s;s.pawn=pawn;begin(p);assert(renders==0)
    ''',
    'wrong volume end cannot retire another teleport': r'''
        start();begin();local v=object('TeleportVolume_C');finish(nil,v);assert(renders==1 and deletes==0)
        finish();assert(deletes==2)
    ''',
    'stop cleans exact current world receipts and leaves hooks inert': r'''
        start();begin();assert(M.characterEvents.stop());begin();assert(renders==1 and deletes==2)
    ''',
    'world change never destroys old world objects through stale references': r'''
        start();begin();world=object('GameMapPractice');assert(M.characterEvents.stop());assert(deletes==0)
        assert(M.characterEvents.status().cleanupWorldChanged)
    ''',
    'actor replacement cleanup does not need living old pawn': r'''
        start();begin();pawn.alive=false;assert(M.characterEvents.refresh());assert(deletes==2)
    ''',
    'disconnected remote indicators retire at the next readiness edge': r'''
        start(true);local p,s,c=remote();begin(p);c.NetConnection=nil;assert(M.characterEvents.refresh())
        assert(deletes==2 and M.characterEvents.status().pending==0);begin(p);assert(renders==1)
    ''',
    'failed cleanup retains receipts and rejects restart until resolved': r'''
        start();begin();local c=pawn.TeleportDestinationIndicatorVFX;local original=c.K2_DestroyComponent
        c.K2_DestroyComponent=function()error('cleanup fault')end
        assert(not M.characterEvents.stop());assert(not M.characterEvents.start(provider))
        c.K2_DestroyComponent=original;assert(M.characterEvents.stop());start();assert(registers==3)
    ''',
    'component address recycling is rejected': r'''
        start();begin();pawn.TeleportOriginIndicatorVFX.id=999;M.characterEvents.stop();assert(deletes==1)
    ''',
    'reentrant stop during creation collects late component receipts': r'''
        start();duringBegin=function()M.characterEvents.stop()end;begin();assert(deletes==2 and not M.characterEvents.status().active)
    ''',
    'partial callback failure cleans created component and never retries': r'''
        start();partialFailure=true;begin();begin();assert(renders==1 and deletes==1 and M.characterEvents.status().errors==1)
    ''',
    'invalid native POD does not dispatch authored effect': r'''
        start();hooks['/Script/Prometheus.PMCharacter:BeginTeleport_Multicast'](pawn,{X=0/0,Y=1,Z=2},{Pitch=1,Yaw=2,Roll=3},volume)
        assert(renders==0 and M.characterEvents.status().errors==1)
    ''',
    'reentry does not register another hook': r'''
        start();M.characterEvents.stop();start();begin();finish();assert(registers==3 and renders==2)
    ''',
    'uncertain registration never retries': r'''
        uncertain=true;assert(not M.characterEvents.start(provider));uncertain=false
        assert(not M.characterEvents.start(provider));assert(registers==1)
    ''',
}

if __name__ == '__main__':
    results = []
    for label, case in CASES.items():
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SETUP)
        lua.globals().M = lua.execute(SOURCE.read_text(encoding='utf-8-sig'))
        try:
            lua.execute(case)
        except Exception as exc:
            raise AssertionError(label) from exc
        results.append(label)
    report = {'boundary': __doc__, 'passed': len(results), 'cases': results,
              'sourceSha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest()}
    dest = ROOT / '.codex-work/presentation-audit-20260919/character-teleport-fixtures.json'
    dest.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(f'PASS {len(results)} character teleport controls')
