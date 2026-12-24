"""Actual host refresh and skin repair; unrelated widget/pad work is stubbed."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE_PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_presentation.lua'
SOURCE_BYTES = SOURCE_PATH.read_bytes()
SOURCE = SOURCE_BYTES.decode('utf-8')
SETUP = r'''
function name(s)return {ToString=function()return s end}end
function object(id,kind,path)
 local o={id=id,kind=kind,path=path,alive=true,nativeAlive=true,authority=true,world=WORLD,bHiddenInGame=false}
 function o:IsValid()return self.alive end
 function o:GetAddress()return self.id end
 function o:GetFullName()return self.kind..' '..self.path end
 function o:GetFName()return name(self.fname or self.kind)end
 function o:GetClass()
  return {IsValid=function()return true end,GetFName=function()return name(o.kind)end,
   GetFullName=function()return 'Class /Test/'..o.kind end}
 end
 function o:GetWorld()return self.world end
 function o:HasAuthority()return self.authority end
 function o:IsActorBeingDestroyed()return self.destroying==true end
 function o:GetOwner()return self.owner end
 function o:GetPawn()return self.pawn end
 function o:GetController()return self.controller end
 function o:IsLocalController()return self.localPlayer==true end
 function o:IsLocallyControlled()return self.localPlayer==true end
 function o:IsLocalPlayer()return self.localPlayer==true end
 function o:IsInPracticeGameMode()return self.practice~=false end
 function o:IsFullyInitialized()return self.initialized~=false end
 function o:IsDead()return self.dead==true end
 function o:IsABot()return self.bot==true end
 function o:GetSkinData()return self.skin end
 function o:GetTeamColor()return {R=1,G=0,B=0,A=1}end
 function o:IsVisible()return self.visible~=false end
 function o:ComponentHasTag()return false end
 function o:GetCurrentLocalVisibility()return true end
 function o:GetAttachParent()return self.parent end
 function o:GetAttachSocketName()return name('WeaponSocket')end
 function o:GetSkeletalMeshAsset()return self.meshAsset end
 return o
end
function nativeFunction(path,body)
 return setmetatable(object(9000,'Function',path),{__call=function(_,...)return body(...)end})
end
function map(keys)
 return setmetatable({ForEach=function(_,cb)
  for _,key in ipairs(keys)do cb({get=function()return name(key)end})end
 end},{__len=function()return #keys end})
end
function skin(id)
 local s=object(id,'PMSkinData','/Skin/'..id)
 s.SyncedSkeletalMeshes=map({'Shadow'});s.StaticMeshAttachments=map({'Weapon'});s.SkeletalMeshAttachments=map({'Cape'})
 return s
end
function human(id,isLocal)
 local pc=object(id,'PlayerController_Practice_C','/PC/'..id);pc.localPlayer=isLocal
 local ps=object(id+1,'PlayerState_Game_C','/PS/'..id);ps.localPlayer=isLocal;ps.AssignedTeam=1
 local pawn=object(id+2,'Character_Base_C','/Pawn/'..id);pawn.localPlayer=isLocal
 pc.PlayerState=ps;pc.Pawn=pawn;ps.owner=pc;ps.pawn=pawn;pawn.PlayerState=ps;pawn.controller=pc
 pawn.skin=skin(id+3);pawn.SkinDataManager=object(id+4,'PMSkinDataManagerComponent','/Manager/'..id);pawn.SkinDataManager.owner=pawn
 pawn.Mesh=object(id+5,'SkeletalMeshComponent','/Mesh/'..id);pawn.Mesh.owner=pawn
 pawn.TeamIndicator=object(id+6,'StaticMeshComponent','/Ring/'..id);pawn.TeamIndicator.owner=pawn
 pawn.bShowShadows=true;pawn.bShowOutlines=false;pawn.parts={}
 pawn.bHidden=false;pawn.bMeshVisibility=true;pawn.AlwaysHiddenTag=name('AlwaysHidden')
 function pawn:GetSyncedMeshInstance(key,out)out.OutComponent=self.parts[key:ToString()];return out.OutComponent~=nil end
 function pawn:GetStaticAttachmentInstance(key,out)out.OutAttachment=self.parts[key:ToString()];return out.OutAttachment~=nil end
 function pawn:GetSkeletalAttachmentInstance(key,out)out.OutAttachment=self.parts[key:ToString()];return out.OutAttachment~=nil end
 return pc,ps,pawn
end
WORLD=object(1,'World','/World/Practice');WORLD.fname='GameMapPractice';WORLD.world=WORLD
PC,PS,PAWN=human(10,true);RPC,RPS,RPAWN=human(30,false);RPC2,RPS2,RPAWN2=human(50,false)
GS=object(100,'GameState_Tutorial_C','/GS');GS.CurrentMatchPhase=5
GS.PlayerArray={PS,RPS,RPS2,GetArrayNum=function(self)return #self end}
VIEW=object(101,'GameViewportClient','/Viewport');ADMITTED=true;CATEGORY=1;initCalls={};events={};scans=0;timers=0
LIB=object(102,'KismetSystemLibrary','/Kismet')
function LIB:GetConsoleVariableIntValue(key)return key=='pm.CharacterShadowQuality'and 2 or 1 end
function LIB:IsStandalone()return true end
GAMEPLAY_NATIVE=object(103,'PMGameplayStatics','/Script/Prometheus.Default__PMGameplayStatics')
function GAMEPLAY_NATIVE:GetGameLoadCategory(pawn)if categoryCallback then categoryCallback(pawn)end;return CATEGORY end
INIT=nativeFunction('/Script/Prometheus.PMSkinDataManagerComponent:InitData',function(manager,s,mesh,shadow,outline,idle,category)
 local pawn=manager.owner
 table.insert(initCalls,{manager=manager,pawn=pawn,skin=s,mesh=mesh,shadow=shadow,outline=outline,idle=idle,category=category})
 if initCallback then initCallback(pawn)end
 for i,key in ipairs({'Weapon','Cape'})do
  local part=object(2000+#initCalls*10+i,key=='Weapon'and 'StaticMeshComponent'or 'SkeletalMeshComponent','/Part/'..pawn.id..key)
  part.owner=pawn;part.parent=mesh;part.StaticMesh=object(3000,'StaticMesh','/SkinAsset/'..key);part.meshAsset=part.StaticMesh
  pawn.parts[key]=part
 end
end)
VALID=nativeFunction('/Script/Engine.KismetSystemLibrary:IsValid',function(_,o)return o~=nil and o:IsValid()and o.nativeAlive~=false end)
BASE=object(104,'BlueprintGeneratedClass','/Game/Prometheus/Blueprints/Core/Character_Base.Character_Base_C')
MATH=object(105,'KismetMathLibrary','/Script/Engine.Default__KismetMathLibrary')
function MATH:ClassIsChildOf()return true end
RING=object(106,'Material','/Game/Prometheus/Commons/TeamIndicators/Materials/M_TeamIndicator.M_TeamIndicator')
WIDGET=object(107,'WidgetBlueprintGeneratedClass','/Game/Widget.Widget_C')
HELPER={OSPlusPartyHostPresentation=true,OSPlusParty_ResolveRemotePlayerNameplateClass=function(_,pawn)
 table.insert(events,{kind='widget',pawn=pawn});return WIDGET
end}
function StaticFindObject(path)
 if path==INIT.path then return INIT elseif path==VALID.path then return VALID elseif path==BASE.path then return BASE
 elseif path==GAMEPLAY_NATIVE.path then return GAMEPLAY_NATIVE elseif path==MATH.path then return MATH elseif path==RING.path then return RING end
 return nil
end
H={GetKismetSystemLibrary=function()return LIB end,GetGameViewportClient=function()return VIEW end,
 GetGameplayStatics=function()return {GetPlayerController=function()return PC end,GetGameState=function()return GS end}end,
 FindOrAddFName=name}
ADAPTER={validateHost=function(w,pc)return ADMITTED and w==WORLD and pc==PC end,validate=function()return ADMITTED end,
 helperPath=function(p)return p end}
REACTIONS={refreshRemoteHostListeners=function()return true,{}end}
function require(key)if key=='UEHelpers'then return H elseif key=='practice_adapter_context'then return ADAPTER
 elseif key=='local_practice_reactions'then return REACTIONS end;error(key)end
function FindAllOf()scans=scans+1;error('unrelated inventories must be stubbed')end
function LoopAsync()timers=timers+1;error('unexpected new polling')end
function RegisterHook()error('unexpected new hook')end
function seam(fn,key,replacement,replace)
 for i=1,100 do local n,v=debug.getupvalue(fn,i);if not n then break end
  if n==key then if replace then debug.setupvalue(fn,i,replacement)end;return v end
 end;error('missing actual upvalue '..key)
end
function put(fn,k,v)return seam(fn,k,v,true)end
function prepare()
 local original=seam(M.refreshPartyHost,'refresh')
 restore=seam(original,'restoreSkinManager');nativeValid=seam(original,'nativeValidity')()
 requireLocalGuard=seam(original,'requireLocal')
 -- Isolate skin lifecycle from already-tested nameplate, ring, emote and pad work.
 put(M.refreshPartyHost,'refresh',function(w,pc,host)return restore(w,pc,pc.Pawn,pc.PlayerState,nativeValid,host)end)
 put(M.refreshPartyHost,'resolveHelper',function()return HELPER end)
 put(M.refreshPartyHost,'nameplateComponent',function()return {}end)
 put(M.refreshPartyHost,'attachNameplate',function()return false end)
 put(M.refreshPartyHost,'refreshRing',function()return false,false end)
 put(M.refreshPartyHost,'inspectNameplate',function()return {widgetValid=true,widgetOwnerPCMatches=true,
  widgetNetOwnerPSMatches=true,widgetClassPath=WIDGET.path}end)
 put(M.refreshPartyHost,'coreSpawnPads',function()return {hidden=3}end)
end
function hostRefresh()return M.refreshPartyHost(WORLD,PC)end
function good()
 local ok,result=hostRefresh();assert(ok,result);assert(scans==0 and timers==0);return result
end
function callsFor(pawn)local n=0;for _,c in ipairs(initCalls)do if c.pawn==pawn then n=n+1 end end;return n end
'''

CASES = {
    'local plus two remote human targets initialize exactly once': r'''
        local r=good();assert(#initCalls==3 and callsFor(PAWN)==1 and callsFor(RPAWN)==1 and callsFor(RPAWN2)==1)
        assert(r.remoteSkinManagersInitialized==2 and r.remoteSkinPartsDeclared==6 and r.remoteSkinPartsResolved==4)
        for _,c in ipairs(initCalls)do
          assert(c.skin==c.pawn.skin and c.mesh==c.pawn.Mesh and c.manager==c.pawn.SkinDataManager)
          assert(c.shadow==true and c.outline==false and c.idle==nil and c.category==1)
        end
    ''',
    'ten repeated refreshes do not rebuild local or remote attachments': r'''
        good();local weapon=RPAWN.parts.Weapon
        for i=1,10 do local r=good();assert(r.remoteSkinManagersInitialized==0)end
        assert(#initCalls==3 and RPAWN.parts.Weapon==weapon)
    ''',
    'local standalone target path retains default local validation': r'''
        local r=restore(WORLD,PC,PAWN,PS,nativeValid,false)
        assert(r.skinManagerInitializedNow and #initCalls==1 and initCalls[1].pawn==PAWN)
        restore(WORLD,PC,PAWN,PS,nativeValid,false);assert(#initCalls==1)
    ''',
    'remote skin change creates one new exact target': r'''
        good();RPAWN.skin=skin(400);good();good()
        assert(#initCalls==4 and callsFor(RPAWN)==2)
    ''',
    'remote manager change creates one new exact target': r'''
        good();RPAWN.SkinDataManager=object(400,'PMSkinDataManagerComponent','/Manager/New');RPAWN.SkinDataManager.owner=RPAWN
        good();assert(#initCalls==4)
    ''',
    'remote root mesh change creates one new exact target': r'''
        good();RPAWN.Mesh=object(400,'SkeletalMeshComponent','/Mesh/New');RPAWN.Mesh.owner=RPAWN
        good();assert(#initCalls==4)
    ''',
    'remote pawn replacement initializes only the new target': r'''
        good();local old=RPAWN;local unusedPC,unusedPS,pawn=human(400,false)
        RPAWN=pawn;RPAWN.PlayerState=RPS;RPAWN.controller=RPC;RPS.pawn=RPAWN;RPC.Pawn=RPAWN
        good();assert(#initCalls==4 and callsFor(old)==1 and callsFor(RPAWN)==1)
    ''',
    'same address new pawn full name creates a fresh target receipt': r'''
        good();RPAWN.path=RPAWN.path..'_NewLifetime';good();assert(#initCalls==4)
    ''',
    'same address new skin full name creates a fresh target receipt': r'''
        good();RPAWN.skin.path=RPAWN.skin.path..'_NewLifetime';good();assert(#initCalls==4)
    ''',
    'same address new manager full name creates a fresh target receipt': r'''
        good();RPAWN.SkinDataManager.path=RPAWN.SkinDataManager.path..'_NewLifetime';good();assert(#initCalls==4)
    ''',
    'same address new mesh full name creates a fresh target receipt': r'''
        good();RPAWN.Mesh.path=RPAWN.Mesh.path..'_NewLifetime';good();assert(#initCalls==4)
    ''',
    'new admitted world scope initializes current targets again': r'''
        good();WORLD.path='/World/NewPractice';good();assert(#initCalls==6)
    ''',
    'bot pawn is excluded from remote skin repairs': r'''
        RPS2.bot=true;local r=good();assert(#initCalls==2 and callsFor(RPAWN2)==0 and r.humanCount==2)
    ''',
    'dead remote pawn remains pending until native readiness': r'''
        RPAWN.dead=true;local r=good();assert(#initCalls==2 and r.pendingCount==1)
        RPAWN.dead=false;good();assert(#initCalls==3)
    ''',
    'uninitialized remote pawn is pending without writes': r'''
        RPAWN.initialized=false;local r=good();assert(callsFor(RPAWN)==0 and r.pendingCount==1)
    ''',
    'foreign remote pawn world is rejected before its initialization': r'''
        RPAWN.world=object(400,'World','/World/Other');local ok=hostRefresh()
        assert(not ok and callsFor(RPAWN)==0)
    ''',
    'foreign manager owner is rejected before initialization': r'''
        RPAWN.SkinDataManager.owner=PAWN;local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==0)
    ''',
    'foreign root owner is rejected before initialization': r'''
        RPAWN.Mesh.owner=PAWN;local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==0)
    ''',
    'native invalid manager is rejected despite wrapper validity': r'''
        RPAWN.SkinDataManager.nativeAlive=false;local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==0)
    ''',
    'remote pawn-controller mismatch is rejected before initialization': r'''
        RPC.Pawn=PAWN;local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==0)
    ''',
    'guest-role viewer is rejected before any initialization': r'''
        PC.authority=false;local ok=hostRefresh();assert(not ok and #initCalls==0)
    ''',
    'lost host admission rejects all initialization': r'''
        ADMITTED=false;local ok=hostRefresh();assert(not ok and #initCalls==0)
    ''',
    'remote target changes during preflight and is rejected before dispatch': r'''
        categoryCallback=function(pawn)if pawn==RPAWN then RPC.Pawn=PAWN end end
        local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==0)
    ''',
    'host admission loss during remote preflight prevents dispatch': r'''
        categoryCallback=function(pawn)if pawn==RPAWN then ADMITTED=false end end
        local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==0)
    ''',
    'wrong native load category rejects dispatch': r'''
        categoryCallback=function(pawn)if pawn==RPAWN then CATEGORY=0 end end
        local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==0)
    ''',
    'uncertain remote InitData is latched and never retried for same target': r'''
        initCallback=function(pawn)if pawn==RPAWN then error('native uncertain return')end end
        local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==1)
        initCallback=nil;ok=hostRefresh();assert(not ok and callsFor(RPAWN)==1)
    ''',
    'remote replacement during InitData prevents subsequent UI work for old pawn': r'''
        initCallback=function(pawn)if pawn==RPAWN then RPC.Pawn=PAWN end end
        local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==1 and #events==0)
    ''',
    'native initialization return followed by unchanged refresh is not replayed': r'''
        initCallback=function(pawn)if pawn==RPAWN then ADMITTED=false end end
        local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==1)
        ADMITTED=true;initCallback=nil;good();assert(callsFor(RPAWN)==1 and #initCalls==3)
    ''',
    'remote graphics flags preserve each pawn native choices': r'''
        RPAWN.bShowShadows=false;RPAWN.bShowOutlines=true;good()
        for _,c in ipairs(initCalls)do if c.pawn==RPAWN then assert(not c.shadow and c.outline)end end
    ''',
}

for label, change, recover in (
    ('dead', 'dead=true', 'dead=false'),
    ('destroying', 'destroying=true', 'destroying=false'),
    ('uninitialized', 'initialized=false', 'initialized=true'),
):
    CASES[f'remote becomes {label} during preflight: no initialization or UI work'] = rf'''
        categoryCallback=function(pawn)if pawn==RPAWN then RPAWN.{change} end end
        local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==0 and #events==0)
        categoryCallback=nil;RPAWN.{recover};good();assert(callsFor(RPAWN)==1)
    '''
    CASES[f'remote becomes {label} during InitData: no subsequent UI or initialization replay'] = rf'''
        initCallback=function(pawn)if pawn==RPAWN then RPAWN.{change} end end
        local ok=hostRefresh();assert(not ok and callsFor(RPAWN)==1 and #events==0)
        initCallback=nil;RPAWN.{recover};good();assert(callsFor(RPAWN)==1)
    '''
    CASES[f'local {label} target is rejected before initialization'] = rf'''
        PAWN.{change};local ok=hostRefresh();assert(not ok and #initCalls==0 and #events==0)
    '''
    CASES[f'local becomes {label} during InitData: no subsequent remote work or initialization replay'] = rf'''
        initCallback=function(pawn)if pawn==PAWN then PAWN.{change} end end
        local ok=hostRefresh();assert(not ok and #initCalls==1 and callsFor(PAWN)==1 and #events==0)
        initCallback=nil;PAWN.{recover};good();assert(callsFor(PAWN)==1 and #initCalls==3)
    '''
    CASES[f'local {label} target remains available to read-only inspection'] = rf'''
        PAWN.{change}
        local pawn,ps=requireLocalGuard(WORLD,PC,nativeValid,true,true)
        assert(pawn==PAWN and ps==PS and #initCalls==0 and #events==0)
    '''

if __name__ == '__main__':
    results = []
    for title, case in CASES.items():
        lua = LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(SETUP)
            lua.globals().M = lua.execute(SOURCE)
            lua.execute('prepare()\n' + case)
            results.append({'case': title, 'pass': True})
        except Exception as exc:
            results.append({'case': title, 'pass': False, 'error': str(exc)})
    output = {'source': str(SOURCE_PATH), 'sha256': hashlib.sha256(SOURCE_BYTES).hexdigest(),
              'passed': sum(r['pass'] for r in results), 'total': len(results), 'cases': results}
    print(json.dumps(output, indent=2))
    sys.exit(0 if output['passed'] == output['total'] else 1)
