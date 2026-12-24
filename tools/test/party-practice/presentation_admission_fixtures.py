"""Fresh presentation admission and actual stable coordinator passes, without UE."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

PATHS = {
    'admission': ROOT / 'mod/OmegaStrikersExplorer/scripts/practice_adapter_context.lua',
    'presentation': ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice_presentation.lua',
}
SOURCES = {key: path.read_text(encoding='utf-8') for key, path in PATHS.items()}
SETUP = r'''
local function name(value)return {ToString=function()return value end}end
function object(id,full,kind)
 local o={id=id,full=full,kind=kind,alive=true,authority=true}
 function o:IsValid()return self.alive end
 function o:GetAddress()return self.id end
 function o:GetFullName()return self.full end
 function o:GetFName()return name(self.kind)end
 function o:GetClass()return {GetFName=function()return name(self.kind)end}end
 function o:GetWorld()return WORLD end
 function o:HasAuthority()return self.authority end
 return o
end
H={GetKismetSystemLibrary=function()return {}end}
function StaticFindObject(path)
 assert(path=='/Script/Engine.KismetSystemLibrary:IsValid')
 return function(_,value)return value~=nil and value:IsValid()end
end
refreshCalls={}
local function refresh(label,result)
 return function()refreshCalls[label]=(refreshCalls[label]or 0)+1;return true,result or {}end
end
local modules={
 local_practice_core_bridge={status=function()return {}end},
 local_practice_core_presentation={status=function()return {}end},
 local_practice_effects={start=refresh('effectsStart'),refreshOwnedVisuals=function()
  assert(refreshCalls.player or refreshCalls.host,'owned visuals preceded skin readiness')
  refreshCalls.owned=(refreshCalls.owned or 0)+1;return true,{inspected=1}
 end},
 local_practice_presentation={refresh=refresh('player'),refreshCoreSpawns=refresh('pads'),
  refreshBots=refresh('bots',{pendingCount=0}),refreshPartyHost=refresh('host',{pendingCount=0}),
  refreshPartyGuestReactions=refresh('guest')},
 local_practice_energy={refreshCurrentWidget=refresh('energy')},
 local_practice_ready_audio={refresh=refresh('audio')},
 party_practice_terrain_presentation={new=function(dependencies)
  terrainDependencies=dependencies
  return {start=refresh('terrainStart'),stop=function()return true end,status=function()return {}end}
 end},
}
function require(module)
 if module=='UEHelpers'then return H end
 if module=='practice_adapter_context'then return A end
 if not modules[module] and module:match('^party_practice_.*_presentation$')then error('Optional adapter not loaded')end
 return modules[module]or {}
end
function put(fn,key,value)
 for i=1,100 do local k=debug.getupvalue(fn,i);if not k then break end
  if k==key then debug.setupvalue(fn,i,value);return end
 end
 error('missing actual closure upvalue '..key)
end
function path(o)return o and o:GetFullName():match('^[^ ]+ (.+)$')or 'none'end
function provider()
 providerCalls=providerCalls+1
 if onProvider then local action=onProvider;onProvider=nil;action()end
 assert(providerAllowed and GS.CurrentMatchPhase==5,'native session/phase revoked')
 local mode=GM;if ROLE=='guest'then mode=nil end
 return WORLD,PC,mode,GS
end
function setup(role,mapName)
 ROLE=role;providerCalls=0;providerAllowed=true;onProvider=nil
 WORLD=object(1,'World /Test.World',mapName or 'GameMapPractice')
 PC=object(2,'Controller /Test.PC','PlayerController_Practice_C')
 GS=object(3,'GameState /Test.GS','GameState_Tutorial_C');GS.CurrentMatchPhase=5
 GM=object(4,'GameMode /Test.GM','GameMode_Practice_C')
 DRIVER=object(5,'NetDriver /Test.Driver','IpNetDriver')
 DRIVER.ClientConnections={count=role=='host'and 1 or 0,GetArrayNum=function(self)return self.count end}
 WORLD.NetDriver=DRIVER
 if role=='guest'then DRIVER.ServerConnection=object(6,'Connection /Test.Server','Connection')end
 PC.authority=role~='guest';GS.authority=role~='guest';PC.localController=true;PC.practice=true
 function PC:IsLocalController()return self.localController end
 function PC:IsInPracticeGameMode()return self.practice end
 PS=object(7,'PlayerState /Test.PS','PlayerState');PS.authority=role~='guest'
 PAWN=object(8,'Pawn /Test.Pawn','Character');PAWN.PlayerState=PS
 function PS:IsLocalPlayer()return true end
 function PS:IsABot()return false end
 function PS:GetPawn()return PAWN end
 function PAWN:IsFullyInitialized()return true end
 function PAWN:IsDead()return false end
 function PAWN:IsLocallyControlled()return true end
 PC.PlayerState=PS;PC.Pawn=PAWN;PS.AssignedTeam=1
 PS.ChosenSkinData=object(9,'Skin /Test.Skin','Skin')
 PS.ChosenCharacterData=object(10,'CharacterData /Test.Character','CharacterData')
 PS.EquippedReactions={GetArrayNum=function()return 0 end}
 GS.PlayerArray={PS,GetArrayNum=function()return 1 end}
 local configure=role=='solo'and A.configure or role=='host'and A.configureHost or A.configureGuest
 configure(provider,function()end);providerCalls=0
end
function acquire()
 return (ROLE=='solo'and A.current or ROLE=='host'and A.currentHost or A.currentGuest)()
end
function validate(world,pc)
 return (ROLE=='solo'and A.validate or ROLE=='host'and A.validateHost or A.validateGuest)(world or WORLD,pc or PC)
end
function seedSteady()
 local s={world=WORLD:GetAddress(),started=true,effects=true,energy=true,readyAudio=true,refreshRequested=false,refreshPasses=10,
  core='none|none',corePasses=10,errors={},log=function()end}
 if ROLE=='solo'then s.pawn=path(PAWN)..'|'..path(PS.ChosenSkinData)
 elseif ROLE=='host'then
  s.kind='partyHost';s.roster=path(PS)..'|'..path(PAWN)..'|'..path(PS.ChosenSkinData)..'|1'
 else s.kind='guestReactions';s.pawn=path(PS)..'|'..path(PAWN)..'|'..path(PS.ChosenCharacterData)..'|0'end
 put(P.tick,'session',s)
 return s
end
function tick(observer)
 (ROLE=='solo'and P.tick or ROLE=='host'and P.tickHost or P.tickGuest)(provider,function()end,function()end,observer)
end
'''

CASES = {}
EXPANDED_MAPS = ('GameMapClarionCorp', 'GameMapDrums', 'GameMapObscura',
                 'GameMapRGM', 'GameMapSummerSplash')
for role in ('solo', 'host', 'guest'):
    for map_name in EXPANDED_MAPS:
        CASES[f'{role}_{map_name}_fresh_admission'] = f'''setup('{role}','{map_name}');assert(acquire()==WORLD and validate())'''
    CASES[f'{role}_expanded_map_nonpractice_rejected'] = f'''setup('{role}','GameMapClarionCorp');PC.practice=false;assert(not pcall(acquire) and not validate())'''
    CASES[f'{role}_expanded_map_foreign_actor_world_rejected'] = f'''setup('{role}','GameMapRGM');PC.GetWorld=function()return object(90,'World /Foreign','GameMapRGM')end;assert(not pcall(acquire) and not validate())'''
    admission = {'solo': 'admitHelper', 'host': 'admitHostHelper', 'guest': 'admitGuestHelper'}[role]
    CASES[f'{role}_expanded_map_helper_wrong_owner_rejected'] = f'''setup('{role}','GameMapDrums');local helper=object(91,'ModActor_C /Test.Helper','ModActor_C');helper.bReplicates=false
      function helper:GetClass()return {{IsValid=function()return true end,GetFullName=function()return 'BlueprintGeneratedClass /Game/Mods/OSPlusPartyPracticePresentation/ModActor.ModActor_C'end}}end
      function helper:GetOwner()return object(92,'Controller /Test.ForeignOwner','PlayerController_Practice_C')end
      function helper:SetOwner()error('Wrong owner was mutated')end
      local ok,problem=pcall(A.{admission},helper,WORLD,PC);assert(not ok and tostring(problem):find('belongs to another',1,true),tostring(problem))'''
    CASES[f'{role}_fresh_acquire_one_provider'] = f'''setup('{role}');local w,p,g,s=acquire();assert(w==WORLD and p==PC and s==GS and (ROLE=='guest'and g==nil or ROLE~='guest'and g==GM));assert(providerCalls==1)'''
    CASES[f'{role}_stable_tick_one_provider'] = f'''setup('{role}');seedSteady();for i=1,10 do tick()end;assert(providerCalls==10)'''
    CASES[f'{role}_independent_callback_is_fresh'] = f'''setup('{role}');seedSteady();tick();assert(validate());assert(providerCalls==2);providerAllowed=false;assert(not validate());assert(providerCalls==3)'''
    CASES[f'{role}_next_tick_has_no_cached_authorization'] = f'''setup('{role}');seedSteady();tick();providerAllowed=false;assert(not pcall(tick));assert(providerCalls==2)'''
    CASES[f'{role}_phase_revoked_on_next_tick'] = f'''setup('{role}');seedSteady();tick();GS.CurrentMatchPhase=0;assert(not pcall(tick));assert(providerCalls==2)'''
    refresh_label = {'solo': 'player', 'host': 'host', 'guest': 'guest'}[role]
    CASES[f'{role}_explicit_refresh_callbacks_preserved'] = f'''setup('{role}');seedSteady();P.requestRefresh();tick();assert(refreshCalls.{refresh_label}==1 and refreshCalls.energy==1 and refreshCalls.audio==1);tick();assert(refreshCalls.{refresh_label}==1 and providerCalls==2)'''
    owned_assert = 'refreshCalls.owned==nil' if role == 'guest' else 'refreshCalls.owned==1'
    CASES[f'{role}_owned_visuals_only_on_readiness_edge'] = f'''setup('{role}');seedSteady();P.requestRefresh();tick();assert({owned_assert});for i=1,40 do tick()end;assert({owned_assert} and refreshCalls.{refresh_label}==1)'''
    CASES[f'{role}_not_ready_skips_refresh'] = f'''setup('{role}');seedSteady();P.requestRefresh();PAWN.IsDead=function()return true end;tick();assert(next(refreshCalls)==nil and providerCalls==1)'''

for role in ('solo','host','guest'):
    CASES[f'{role}_reactive_bot_core_change_edges'] = f'''
      setup('{role}');seedSteady()
      local edges=0
      local observer={{reactive=false,coreChanged=function()edges=edges+1 end}}
      GS.CurrentRock=object(101,'Rock /Test.First','Rock')
      tick(observer);assert(edges==0)
      observer.reactive=true
      for i=1,12 do tick(observer)end
      GS.CurrentRock=nil;tick(observer);tick(observer)
      GS.CurrentRock=object(104,'Rock /Test.Replacement','Rock');tick(observer);tick(observer)
      assert(edges=={0 if role=='guest' else 3})
    '''

CASES.update({
    'initial_solo_owned_visuals_follow_skin_and_effects_start': '''setup('solo');local s=seedSteady();s.started=false;s.effects=false;s.keeper=true;s.provider=provider;P.requestRefresh();tick();assert(refreshCalls.player==1 and refreshCalls.effectsStart==1 and refreshCalls.owned==1)''',
    'unregistered_acquire_rejected': '''providerCalls=0;assert(not pcall(A.current));assert(providerCalls==0)''',
    'wrong_mode_rejected_before_provider': '''setup('solo');assert(not pcall(A.currentHost) and not pcall(A.currentGuest));assert(not A.validateHost(WORLD,PC) and not A.validateGuest(WORLD,PC));assert(providerCalls==0)''',
    'cleared_session_rejected': '''setup('solo');assert(A.clear());assert(not pcall(acquire) and not validate());assert(providerCalls==0)''',
    'provider_error_does_not_create_receipt': '''setup('solo');providerAllowed=false;assert(not pcall(acquire));providerAllowed=true;assert(acquire()==WORLD and providerCalls==2)''',
    'world_address_change_rejected': '''setup('solo');WORLD.id=101;assert(not pcall(acquire) and not validate())''',
    'world_identity_change_rejected': '''setup('solo');WORLD.full='World /Test.Replaced';assert(not pcall(acquire) and not validate())''',
    'controller_address_change_rejected': '''setup('solo');PC.id=102;assert(not pcall(acquire) and not validate())''',
    'controller_identity_change_rejected': '''setup('solo');PC.full='Controller /Test.Replaced';assert(not pcall(acquire) and not validate())''',
    'driver_address_change_rejected': '''setup('solo');DRIVER.id=103;assert(not pcall(acquire) and not validate())''',
    'driver_identity_change_rejected': '''setup('solo');DRIVER.full='NetDriver /Test.Replaced';assert(not pcall(acquire) and not validate())''',
    'unsupported_map_rejected': '''setup('solo');WORLD.kind='Home';assert(not pcall(acquire))''',
    'destroyed_world_rejected': '''setup('solo');WORLD.alive=false;assert(not pcall(acquire))''',
    'foreign_actor_world_rejected': '''setup('solo');GS.GetWorld=function()return object(90,'World /Foreign','GameMapPractice')end;assert(not pcall(acquire))''',
    'solo_peer_arrival_rejected': '''setup('solo');DRIVER.ClientConnections.count=1;assert(not pcall(acquire))''',
    'host_peer_disappearance_rejected': '''setup('host');DRIVER.ClientConnections.count=0;assert(not pcall(acquire))''',
    'host_peer_limit_rejected': '''setup('host');DRIVER.ClientConnections.count=3;assert(not pcall(acquire))''',
    'guest_server_disappearance_rejected': '''setup('guest');DRIVER.ServerConnection=nil;assert(not pcall(acquire))''',
    'host_server_connection_rejected': '''setup('host');DRIVER.ServerConnection=object(99,'Server /Wrong','Connection');assert(not pcall(acquire))''',
    'authority_change_rejected': '''setup('solo');PC.authority=false;assert(not pcall(acquire))''',
    'practice_mode_change_rejected': '''setup('solo');PC.practice=false;assert(not pcall(acquire))''',
    'supplied_callback_world_mismatch_rejected': '''setup('solo');local wrong=object(21,'World /Wrong','GameMapPractice');wrong.NetDriver=DRIVER;assert(not validate(wrong,PC) and providerCalls==1)''',
    'supplied_callback_controller_mismatch_rejected': '''setup('solo');assert(not validate(WORLD,object(22,'Controller /Wrong','PlayerController_Practice_C')) and providerCalls==1)''',
    'clear_during_provider_revokes_acquire': '''setup('solo');onProvider=function()A.clear()end;assert(not pcall(acquire) and providerCalls==1)''',
    'clear_during_provider_revokes_callback': '''setup('solo');onProvider=function()A.clear()end;assert(not validate() and providerCalls==1)''',
    'reregister_during_provider_revokes_old_acquire': '''setup('solo');onProvider=function()A.clear();A.configure(provider,function()end)end;assert(not pcall(acquire));assert(acquire()==WORLD and providerCalls==3)''',
})

results = []
for name, code in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP)
    lua.globals().A = lua.execute(SOURCES['admission'])
    lua.globals().P = lua.execute(SOURCES['presentation'])
    try:
        lua.execute(code)
        results.append({'name': name, 'passed': True})
    except Exception as exc:
        results.append({'name': name, 'passed': False, 'error': str(exc)})
result = {
    'sourceSha256': {name: hashlib.sha256(src.encode()).hexdigest() for name, src in SOURCES.items()},
    'passed': sum(case['passed'] for case in results), 'total': len(results), 'cases': results,
}
print(json.dumps(result, indent=2))
sys.exit(0 if result['passed'] == result['total'] else 1)
