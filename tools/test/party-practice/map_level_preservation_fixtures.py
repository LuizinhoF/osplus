"""Run the coordinator's real map snapshot/restore functions with the real controls adapter."""
from pathlib import Path
import ast
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

PARTY = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice.lua'
if '--source' in sys.argv:
    PARTY = (ROOT / sys.argv[sys.argv.index('--source') + 1]).resolve()
CONTROLS = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_controls.lua'
PRESETS = ROOT / 'mod/OSPlus/scripts/practice_presets.lua'
MOCKS = ROOT / 'tools/test/party-practice/controls_fixtures.py'
source = PARTY.read_text(encoding='utf-8-sig')
tree = ast.parse(MOCKS.read_text(encoding='utf-8'))
BASE = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == 'SETUP' for t in n.targets))

def between(start, end):
    return source[source.index(start):source.index(end, source.index(start))]

CHUNK = (between('function M.queueChanging()', 'function M.requireSetupReleased()')
         + between('local function botRuleSpec(', 'function M.readContentRotation(')
         + between('function M.progressBotTransition(', 'function M.progressBotSelection(')
         + between('local function mapCharacterProgression(', 'local function mapPlayerControllers(')
         + between('function M.chooseMap(', 'progressFullMap = function()')
         + between('local function restoreOneMapPlayer(', 'progressLoadingPresentation = function()')
         + between('progressLoadingPresentation = function()', 'local function applyTeam(').replace('end -- map restoration','')
         + '\nlocal function finishMap(world,pc,gm,gs)\n'
         + between('    if entry.mapSelection then\n        -- Phase, goals and camera callbacks',
                   'local function restorePracticeSelections(')
         + '\nreturn {snapshotBots=snapshotMapBots,snapshotPlayers=snapshotMapPlayers,restorePlayer=restoreOneMapPlayer,'
           'restorePlayers=restoreMapPlayer,restoreBots=restoreMapBots,issueTravel=issueFullMapTravel,finishMap=finishMap,'
           'captureRows=captureLayoutRows}\n')

SETUP = r'''
party={members={'one','two'}};entry={role='host'};LOGS={};ASSETS={};SPAWNED={}
function valid(v)return v and v:IsValid()end
function class(v)return valid(v)and v.kind or 'none'end
function path(v)return valid(v)and v.name or nil end
function text(v)return type(v)=='string'and v or v:ToString()end
function unwrap(v)return v end
function currentMapActor(v,w)return valid(v)and v:GetWorld()==w and not v:IsActorBeingDestroyed()end
local find=StaticFindObject
local trace=object('trace','Function')
local library=object('library','PMGameplayStatics')
setmetatable(trace,{__call=function(_,lib,actor,start,finish,out)
 assert(lib==library and start.Z>finish.Z and actor:GetWorld()==WORLD)
 if TRACE_ERROR then error('trace unavailable')end
 if NO_FLOOR or start.X==BLOCKED_FLOOR_X then return false end
 out.X,out.Y,out.Z=start.X,start.Y,FLOOR_Z or 0;return true
end})
function StaticFindObject(name)
 if name=='/Script/Prometheus.PMGameplayStatics:FindFloorLocation' then return trace end
 if name=='/Script/Prometheus.Default__PMGameplayStatics' then return library end
 return find(name)
end
function movable(p)
 p.position={X=111,Y=-228,Z=92};p.heading=41
 function p:K2_GetActorLocation()return self.position end
 function p:K2_GetActorRotation()return {Pitch=0,Yaw=self.heading,Roll=0}end
 p.CapsuleComponent=object(p.name..'capsule','Capsule')
 function p.CapsuleComponent:GetOwner()return p end
 function p.CapsuleComponent:GetScaledCapsuleHalfHeight()return p.height or 90 end
 p.CharacterMovement=object(p.name..'movement','CharacterMovement')
 function p.CharacterMovement:GetOwner()return p end
 function p.CharacterMovement:StopMovementImmediately()called('stop-bot')end
 function p:K2_TeleportTo(pos,rot)
  called('place-bot');if ON_TELEPORT then ON_TELEPORT(self)end
  if BLOCK_X==pos.X then return false end
  self.position={X=pos.X+(ADJUST_X==pos.X and 48 or 0),Y=pos.Y,Z=pos.Z}
  self.heading=rot.Yaw;return true
 end
end
local awakenings={}
for _,id in ipairs({'TD_SizeIncrease','TD_PrimaryAbilityCooldownReduction'}) do
 local asset=object('/fixture/'..id..'.'..id,'PMTrainingData')
 function asset:GetTrainingId()return word(id)end
 local class=object('/fixture/'..id..'_C','Class')
 awakenings[id]={asset=asset,class=class,id=id,asset_path=asset.name,class_path=class.name}
end
function resolveAwakening(id)
 local row=awakenings[id]
 if row then return row.asset,row end
end
function trainingList(ps)
 ps.EquippedTrainings=array({})
 function ps.EquippedTrainings:Empty()
  called('empty_bot_trainings')
  for i=#self,1,-1 do self[i]=nil end
 end
 function ps:OnRep_EquippedTrainings()
  called('rebuild_bot_trainings')
  local manager=self.BuffManagerComponent
  local instances=array({});manager.ActiveTrainings=instances
  for _,asset in ipairs(self.EquippedTrainings)do
   local id=asset:GetTrainingId():ToString()
   local training=buff(self,id)
   function training:GetOuter()return manager end
   function training:GetClass()return awakenings[id].class end
   table.insert(instances,training)
  end
  if ON_BOT_REBUILD then ON_BOT_REBUILD(self,instances)end
 end
end
trainingList(BPS)
local originalPlayer=player
function player(...)local c,s,p=originalPlayer(...);movable(p);if s.bot then trainingList(s)end;return c,s,p end
function log(v)LOGS[#LOGS+1]=v end
function readyControlledPawn(pc)return valid(pc.Pawn)and pc.Pawn.ready and not pc.Pawn.dead end
readyPawn=readyControlledPawn
function arenaReady()return ARENA_READY~=false end
function sameAwakeningPaths(a,b)
 if #a~=#b then return false end
 for i=1,#a do if a[i]~=b[i]then return false end end;return true
end
function equippedAwakeningPaths(ps)
 if not ps.bot then return ps.awakenings or {} end
 local paths={}
 for i,asset in ipairs(ps.EquippedTrainings)do paths[i]=asset.name end
 return paths
end
function playerConfiguration()return {}end
function configureTeamRespawns()
 local marker={K2_GetActorLocation=function()return {X=1,Y=2,Z=3}end,K2_GetActorRotation=function()return {}end}
 return {[1]=marker,[2]=marker}
end
function currentMapBotActors(w,pc)
 local controllers,pawns={},{}
 for _,ps in ipairs(GS.PlayerArray)do
  if ps.bot and currentMapActor(ps,w)then
   local owner,p=ps:GetOwner(),ps:GetPawn()
   if currentMapActor(owner,w)then controllers[#controllers+1]=owner end
   if currentMapActor(p,w)then pawns[#pawns+1]=p end
  end
 end
 return controllers,pawns
end
function mapPlayerControllers(w)
 local rows={};for _,ps in ipairs(GS.PlayerArray)do
  if not ps.bot then local pc=ps:GetOwner();rows[pc.Player.id]=pc end
 end;return rows
end
for _,pc in ipairs({PC,REMOTE,BOT})do
 pc.NetConnection=pc.Player;pc.Player.OwningActor=pc
 function pc.Pawn:K2_TeleportTo()called('teleport');return true end
 function pc.Pawn:ForceNetUpdate()end
end
movable(BPAWN);movable(PAWN)
BOT.BehaviorTree.name='/Game/Prometheus/AI/BT_Zombie.BT_Zombie'
for _,obj in pairs(CHARACTERS)do ASSETS[obj.name]=obj end
for _,obj in pairs(SKINS)do ASSETS[obj.name]=obj end
ASSETS[BOT.BehaviorTree.name]=BOT.BehaviorTree
function loadAsset(p)return assert(ASSETS[p],'Unprepared fixture asset '..p)end
function PC:PracticeModeSpawnBot_Server(c,s,b,loc,team,respawn)
 called('spawn_bot');assert(respawn==true)
 local pc,ps,p=player(true,false)
 p.position={X=loc.X,Y=loc.Y,Z=loc.Z};p.heading=0
 if SPAWN_REVERSE then pc.id=50000-#SPAWNED end
 pc.BehaviorTree=b;ps.ChosenCharacterData=c;ps.ChosenSkinData=s;ps.AssignedTeam=team;ps.Level=350
 p.ready=not DEFER_NATIVE
 table.insert(GS.PlayerArray,ps);SPAWNED[#SPAWNED+1]={pc=pc,ps=ps,pawn=p}
 if ON_SPAWN_BOT then ON_SPAWN_BOT(pc,ps,p)end
end
for _,pc in ipairs({PC,REMOTE})do
 function pc:PracticeModeRequestChosenCharacter_Server(c)
  called('request_character');self.PlayerState.ChosenCharacterData=c
  local p=pawnFor(self.PlayerState,self)
  function p:K2_TeleportTo()called('teleport');return true end
  function p:ForceNetUpdate()end
 end
end
function make()
 return MODULE.new({context=function()return WORLD,PC,GM,GS,ROLE,REVISION end,
  resolveCharacter=function(id)return CHARACTERS[id],SKINS[id]end,
  resolveAwakening=resolveAwakening,resolveBotBehavior=function()return BOT.BehaviorTree end})
end
local adapter
M={ensureControls=function()if not adapter then adapter=make()end;return adapter end}
package.loaded.practice_presets=PRESETS
package.loaded.practice_catalog={resolveCharacter=function(id)if id=='CD_Healer' then return CHARACTERS.Healer end end}
function checkUIRevision(v)assert(v==state.revision)end
function currentCatalog(world)assert(world==WORLD);return {}end
function M.requireSetupReleased()assert(not BUSY)end
function M.setupHeld()return not UNPAUSED end
savedSetup={}
function M.prepareSetupChange()called('suspend');savedSetup.resumeAfterChange=true end
function M.finishSetupChange()called('edit');savedSetup.resumeAfterChange=nil end
function configurationContext()return WORLD,PC,GM,GS,PS,PAWN end
function stopArenaServices()called('stop-services')end
function stopAssetPreparation()called('stop-assets')end
function stopAbilitySlots()
 called('stop-slots');savedSetup.resumeAfterChange=nil
 if adapter then adapter:stop();adapter=nil end
end
function beginLoadingCover()called('begin-cover')end
function writeContext()return true end
function snapshotLoadingCover()return {display=COVER_DISPLAY or 0}end
function restoreLoadingHold()called('release-cover')end
function travelCatalog()
 ARENAS={GameMapObscura=true};PRACTICE_MODE='mode';ASSETS.mode=object('mode','class')
 local map=object('map','PMGameMapData');map.PersistentLevelName=word('GameMapObscura')
 local terrain=object('terrain','Terrain');ASSETS.map=map;ASSETS.terrain=terrain
 ASSETS['/Game/Prometheus/DataAssets/GameFormatData/GFD_Normal.GFD_Normal']=object('format','format')
 package.loaded.practice_catalog.resolveMap=function(id)
  return terrain,{map_path='map',asset_path='terrain',persistent_level='GameMapObscura'}
 end
 network.beginTravel=function(id)assert(id=='GTD_Obscura'and not TRAVEL_REJECT);return 21 end
end
function M.setupSnapshot()
 local snapshot=M.ensureControls():snapshot()
 snapshot.canSpawnBots=true
 return snapshot
end
function M.botRuleSnapshot(token)
 local _,_,_,_,_,_,pawn=M.ensureControls():resolveTarget(token)
 return {allowed=true,canRemove=true,pawn=pawn}
end
function M.ensureBotRules()return {
 place=function(_,token,p,yaw)
  local _,_,_,_,_,_,target=M.ensureControls():resolveTarget(token)
  assert(target:K2_TeleportTo({X=p.x,Y=p.y,Z=p.z+92},{Yaw=yaw}))
 end,
 configure=function(_,spec)
  called('configure');assert(not REJECT_SPEC,'Rejected in fixture')
  CONFIGURED=spec
 end,
 retireBot=function(_,token)called('clear:'..token)end,
}end
controlsModule=MODULE
assetWarmup={begin=function()return {}end,poll=function()return not WARMING end,retire=function()end}
function gi()return {GetDefaultSkinDataForCharacter=function()return SKINS.Healer end}end
function editLayout()
 TEST_LAYOUT=true;entry.stage='active'
 function CHARACTERS.Healer:GetCharacterId()return word('CD_Healer')end
 SKINS.Healer.CharacterId=word('CD_Healer')
 CHARACTERS.CD_Healer=CHARACTERS.Healer;SKINS.CD_Healer=SKINS.Healer
 local token=row(M.ensureControls()).token
 local rule={actionSlot=1,trigger=3,triggerSlot=0,target=1,delay=.17,reactionMs=170,exitLeadMs=50,
  steps={{kind='action',action_slot=1,target_kind='participant',target_token='self'},
         {kind='wait',seconds=.3},{kind='move',point={x=40,y=65,z=0}}}}
 entry.botNames={[token]='Left'};entry.botRuleSettings={[token]=rule}
 return token,rule
end
function setupSelection()
 local bots=FUN.snapshotBots(WORLD,PC,GS)
 if TEST_LAYOUT then FUN.captureRows(M.ensureControls(),M.setupSnapshot().roster,bots)end
 local players=FUN.snapshotPlayers(WORLD,GS)
 local selected={bots=bots,players=players,playerRestored=true,deadline=190,overtime=false,map='map',terrain='terrain'}
 entry.mapSelection=selected
 GS.CurrentMapData=object('map','Map');GS.CurrentTerrainData=object('terrain','Terrain')
 return selected
end
function destination()
 if TEST_LAYOUT then
  if adapter then adapter:stop();adapter=nil end
  entry.botNames=nil;entry.botRuleSettings=nil;entry.botRulePoints=nil
 end
 GS.PlayerArray=array({PS,RPS});PC.id=PC.id+400;REMOTE.id=REMOTE.id+400
 PS.Level=350;RPS.Level=350
end
function prepareAwakeningRestore(nonempty)
 local s=setupSelection();destination();GS.CurrentMatchPhase=0
 local asset=object('/Game/TD_Fixture.TD_Fixture','PMTrainingData');ASSETS[asset.name]=asset
 s.players[1].awakenings={asset.name};PS.awakenings={};PS.EquippedTrainings=array({})
 function PS.EquippedTrainings:Empty()called('empty_trainings');for i=#self,1,-1 do self[i]=nil end end
 function PS:OnRep_EquippedTrainings()
  called('rebuild_trainings');self.awakenings={self.EquippedTrainings[1].name}
  self.BuffManagerComponent.ActiveTrainings=array({object('fixture_training','PMTraining')})
 end
 if nonempty then PS.BuffManagerComponent.ActiveTrainings=array({object('old_training','PMTraining')})end
 M.ensureControls=function()error('Phase-zero restoration must not construct phase-five controls')end
 assert(not FUN.restorePlayers(WORLD,PC,GM,GS))
 return s
end
function prepareTravel()
 local s=setupSelection()
 s.oldWorld=WORLD:GetAddress();s.driver=WORLD.NetDriver:GetAddress();s.localPlayer=PC.Player:GetAddress()
 s.character=path(PS.ChosenCharacterData);s.skin=path(PS.ChosenSkinData);s.team=PS.AssignedTeam;s.awakenings={}
 ASSETS.map=GS.CurrentMapData;ASSETS.terrain=GS.CurrentTerrainData
 entry.stage='map_cover'
 return s
end
function admitted()return WORLD,PC,GM,GS end
function loadingCoverShown()return COVER_READY~=false end
network={travelCovered=function()return ACK_READY~=false end}
function stopMovement()called('teardown_boundary');error('FIXTURE_TEARDOWN_BOUNDARY')end
function issueAtBoundary(s)
 local ok,reason=pcall(FUN.issueTravel,s)
 assert(not ok and tostring(reason):find('FIXTURE_TEARDOWN_BOUNDARY',1,true),tostring(reason))
 assert(entry.stage=='map_travel'and count('teardown_boundary')==1)
end
state={revision=1}
function reportReadiness(stage,ready)called('ready:'..stage..':'..tostring(ready))end
function prepareCoreRestore()
 PS.Level=100;RPS.Level=375;BPS.Level=702
 local s=setupSelection();s.hadCore=true;s.id='test_terrain';s.overtime=true
 entry.mapName='test_world';destination();GS.CurrentRock=nil;GM.CurrentRock=nil
 function PC:PracticeModeSpawnRock_Server()
  called('core');if BEFORE_CORE then BEFORE_CORE()end
  local rock=object('restored_core','PMRock');GS.CurrentRock=rock;GM.CurrentRock=rock
  -- The shipping spawn awards immediately through IncrementCharacterLevel.
  for _,ps in ipairs(GS.PlayerArray)do ps:IncrementCharacterLevel(2)end
  CORE_TIMER=true
  if AFTER_CORE then AFTER_CORE()end
 end
 return s
end
function finishCoreRestore()FUN.finishMap(WORLD,PC,GM,GS)end
function restoredPreview()
 local selected=prepareCoreRestore()
 party.key='party-a'
 selected.libraryPreview={revision=1,map=selected.id,party=party.key,
     deadline=os.time()+90,slot=4,bytes='portable',creator='Trainer'}
 entry.world,entry.pc=WORLD:GetAddress(),PC:GetAddress()
 finishCoreRestore();finishCoreRestore();finishCoreRestore()
 assert(entry.stage=='active' and entry.libraryPreview==selected.libraryPreview)
 return {revision=1,world=WORLD,pc=PC,mapId=selected.id}
end
function coreTick()
 assert(CORE_TIMER);for _,ps in ipairs(GS.PlayerArray)do ps:IncrementCharacterLevel(2)end
end
'''

CASES = {
    'bot_awakenings_native_readback_toggle_order_idempotence_and_owner_isolation': r'''
        local token=editLayout();local size,cd='TD_SizeIncrease','TD_PrimaryAbilityCooldownReduction'
        assert(next(M.botAwakenings(token,1))==nil)
        assert(M.chooseBotAwakening(token,size,true,1));assert(M.chooseBotAwakening(token,size,true,1))
        assert(M.chooseBotAwakening(token,cd,true,1))
        local selected=M.botAwakenings(token,1);assert(selected[size] and selected[cd])
        selected[size]=nil;local ids=M.botAwakeningIds(token,1)
        assert(#ids==2 and ids[1]==size and ids[2]==cd)
        assert(M.chooseBotAwakening(token,size,false,1));assert(M.chooseBotAwakening(token,size,false,1))
        assert(count('rebuild_bot_trainings')==3 and #BPS.EquippedTrainings==1)
        assert(M.botAwakenings(token,1)[cd] and not M.botAwakenings(token,1)[size])
        assert(not PS.EquippedTrainings and not RPS.EquippedTrainings)
    ''',
    'bot_awakening_rejects_guest_unpaused_stale_humans_busy_caster_unknown_and_bad_flag': r'''
        local token=editLayout();local size='TD_SizeIncrease'
        local function reject(who,id,rev)failed(function()M.chooseBotAwakening(who or token,id or size,true,rev or 1)end)end
        entry.role='guest';reject();entry.role='host';UNPAUSED=true;reject();UNPAUSED=nil
        reject(token,nil,2);reject('self');reject(row(M.ensureControls(),2).token);reject('expired')
        reject(token,'TD_Unknown');failed(function()M.chooseBotAwakening(token,size,1,1)end)
        entry.botSelection={};reject();entry.botSelection=nil
        BPS.AbilitySystemComponent.ActivatableAbilities.Items[1]=spec(1);reject()
        assert(count('empty_bot_trainings')==0 and not M.ensureControls().failed)
    ''',
    'bot_awakening_wrong_rebuild_owner_latches_without_repeating_writes': r'''
        local token=editLayout()
        ON_BOT_REBUILD=function(ps,instances)instances[1].owner=PS end
        failed(function()M.chooseBotAwakening(token,'TD_SizeIncrease',true,1)end)
        assert(M.ensureControls().failed);ON_BOT_REBUILD=nil
        failed(function()M.chooseBotAwakening(token,'TD_SizeIncrease',true,1)end)
        assert(count('empty_bot_trainings')==1)
    ''',
    'bot_awakening_wrong_class_and_reentrant_write_rejected': r'''
        local token=editLayout()
        ON_BOT_REBUILD=function(ps,instances)
            failed(function()M.chooseBotAwakening(token,'TD_PrimaryAbilityCooldownReduction',true,1)end)
            instances[1].GetClass=function()return object('wrong','Class')end
        end
        failed(function()M.chooseBotAwakening(token,'TD_SizeIncrease',true,1)end)
        assert(M.ensureControls().failed and count('empty_bot_trainings')==1)
    ''',
    'bot_character_swap_reapplies_only_if_native_removed_existing_loadout': r'''
        local token=editLayout();local adapter=M.ensureControls()
        assert(M.chooseBotAwakening(token,'TD_SizeIncrease',true,1))
        local receipt=adapter:chooseBotCharacter(token,'DrumOni')
        freshBot();assert(adapter:progress()and adapter:selectionStatus(receipt)=='ready')
        assert(count('rebuild_bot_trainings')==1 and M.botAwakenings(token,1).TD_SizeIncrease)
        receipt=adapter:chooseBotCharacter(token,'CD_Healer')
        freshBot();BPS.EquippedTrainings:Empty();BPS.BuffManagerComponent.ActiveTrainings=array({})
        assert(adapter:progress()and adapter:selectionStatus(receipt)=='ready')
        assert(count('rebuild_bot_trainings')==2 and M.botAwakenings(token,1).TD_SizeIncrease)
    ''',
    'bot_loadout_invalid_asset_or_duplicate_fails_before_any_spawn_or_reposition': r'''
        local token=editLayout();local item=M.captureBotLayout(1)[1]
        for _,ids in ipairs({{'TD_SizeIncrease','TD_Unknown'},{'TD_SizeIncrease','TD_SizeIncrease'}})do
            item.awakenings=ids
            failed(function()M.validateBotLayout({item},1)end)
            failed(function()M.spawnLayoutBot(item,1)end)
            failed(function()M.applyLayoutBot(token,item,1)end)
        end
        assert(#CALLS==0 and not entry.botSpawn)
    ''',
    'bot_loadout_import_legacy_absent_leaves_current_empty_explicitly_clears': r'''
        local token=editLayout();local row=M.captureBotLayout(1)[1]
        assert(#row.awakenings==0 and M.chooseBotAwakening(token,'TD_SizeIncrease',true,1))
        row.awakenings=nil;assert(M.applyLayoutBot(token,row,1))
        assert(M.botAwakenings(token,1).TD_SizeIncrease)
        row.awakenings={};assert(M.applyLayoutBot(token,row,1))
        assert(next(M.botAwakenings(token,1))==nil)
    ''',
    'bot_loadout_rejected_recipe_reverts_awakening_and_position': r'''
        local token=editLayout();assert(M.chooseBotAwakening(token,'TD_SizeIncrease',true,1))
        local row=M.captureBotLayout(1)[1];row.awakenings={'TD_PrimaryAbilityCooldownReduction'}
        row.point.x=255;REJECT_SPEC=true;failed(function()M.applyLayoutBot(token,row,1)end)
        local selected=M.botAwakenings(token,1)
        assert(selected.TD_SizeIncrease and not selected.TD_PrimaryAbilityCooldownReduction and BPAWN.position.X==111)
    ''',
    'bot_loadout_spawn_detaches_and_preserves_selected_ids_across_native_delay': r'''
        local token=editLayout();assert(M.chooseBotAwakening(token,'TD_SizeIncrease',true,1))
        local row=M.captureBotLayout(1)[1]
        assert(M.validateBotLayout({row},1) and row.awakenings[1]=='TD_SizeIncrease')
        WARMING=true;M.spawnLayoutBot(row,1);row.awakenings[1]='TD_PrimaryAbilityCooldownReduction'
        WARMING=false;M.progressBotTransition();M.progressBotTransition()
        assert(entry.lastCreatedBot~=token and M.botAwakenings(entry.lastCreatedBot,1).TD_SizeIncrease)
        assert(count('rebuild_bot_trainings')==2)
    ''',
    'bot_map_travel_same_characters_restore_distinct_loadouts_on_exact_spawn_receipts': r'''
        local token=editLayout();local pc,ps=player(true,false);pc.BehaviorTree=BOT.BehaviorTree;table.insert(GS.PlayerArray,ps)
        local other=row(M.ensureControls(),4).token
        assert(M.chooseBotAwakening(token,'TD_SizeIncrease',true,1))
        assert(M.chooseBotAwakening(other,'TD_PrimaryAbilityCooldownReduction',true,1))
        setupSelection();destination();SPAWN_REVERSE=true
        assert(not FUN.restoreBots(WORLD,PC,GM,GS));assert(FUN.restoreBots(WORLD,PC,GM,GS))
        for i,spawn in ipairs(SPAWNED)do
            assert(#spawn.ps.EquippedTrainings==1)
            assert(spawn.ps.EquippedTrainings[1]:GetTrainingId():ToString()==
                (i==1 and 'TD_SizeIncrease' or 'TD_PrimaryAbilityCooldownReduction'))
        end
        assert(#SPAWNED==2 and count('rebuild_bot_trainings')==4)
    ''',
    'bot_map_travel_refuses_awakening_drift_between_cover_and_teardown': r'''
        local token=editLayout()
        assert(M.chooseBotAwakening(token,'TD_SizeIncrease',true,1))
        local s=prepareTravel();BPS.EquippedTrainings:Empty()
        failed(function()FUN.issueTravel(s)end)
        assert(entry.stage=='map_cover'and count('teardown_boundary')==0)
    ''',
    'bot_layout_loadout_combines_with_reactive_mode_and_suspended_walk': r'''
        local token,rule=editLayout()
        rule.ai=2;rule.aiReactionMs=276;rule.steps[3].overlap=true
        assert(M.chooseBotAwakening(token,'TD_SizeIncrease',true,1))
        assert(CONFIGURED.ai==2 and CONFIGURED.delay==.276 and not CONFIGURED.steps)
        local item=M.captureBotLayout(1)[1]
        rule.ai=0;rule.steps[3].overlap=false
        assert(M.chooseBotAwakening(token,'TD_SizeIncrease',false,1))
        assert(M.validateBotLayout({item},1) and M.applyLayoutBot(token,item,1))
        local restored=entry.botRuleSettings[token]
        assert(restored.ai==2 and restored.aiReactionMs==276 and restored.steps[3].overlap)
        assert(M.botAwakenings(token,1).TD_SizeIncrease and CONFIGURED.ai==2 and not CONFIGURED.steps)
    ''',
    'bot_awakening_duplicate_keeps_original_loadout_without_linking_bots_or_pausing_free_play': r'''
        local token=editLayout();assert(M.chooseBotAwakening(token,'TD_SizeIncrease',true,1))
        UNPAUSED=true
        M.botRuleAction(11,token,{x=600,y=160,z=0},1)
        M.progressBotTransition();M.progressBotTransition()
        local other=entry.lastCreatedBot
        assert(other~=token and M.botAwakenings(other,1).TD_SizeIncrease)
        UNPAUSED=nil;assert(M.chooseBotAwakening(token,'TD_SizeIncrease',false,1))
        assert(M.botAwakenings(other,1).TD_SizeIncrease and not M.botAwakenings(token,1).TD_SizeIncrease)
    ''',
    'bot_map_restore_rebinds_loadout_ai_and_keeps_overlapping_walk_script': r'''
        local token,rule=editLayout();rule.ai=3;rule.aiReactionMs=245;rule.steps[3].overlap=true
        assert(M.chooseBotAwakening(token,'TD_SizeIncrease',true,1))
        setupSelection();destination()
        assert(not FUN.restoreBots(WORLD,PC,GM,GS));assert(FUN.restoreBots(WORLD,PC,GM,GS))
        entry.mapSelection=nil;M.finishMapBotEdits()
        local restored=row(M.ensureControls()).token
        assert(restored~=token and M.botAwakenings(restored,1).TD_SizeIncrease)
        local s=entry.botRuleSettings[restored]
        assert(s.ai==3 and s.aiReactionMs==245 and s.steps[3].overlap)
        assert(CONFIGURED.bot_token==restored and CONFIGURED.ai==3 and CONFIGURED.delay==.245)
    ''',
    'bot_awakening_owner_swap_during_rebuild_fails_before_forced_replication': r'''
        local token=editLayout();ON_BOT_REBUILD=function()freshBot()end
        failed(function()M.chooseBotAwakening(token,'TD_SizeIncrease',true,1)end)
        assert(M.ensureControls().failed and count('rebuild_bot_trainings')==1 and count('net:')==0)
    ''',
    'bot_loadout_blocked_placement_restores_old_loadout_and_exact_progression': r'''
        local token=editLayout();BPS.Level=731;local item=M.captureBotLayout(1)[1]
        item.point.x=455;item.level=6;item.awakenings={'TD_SizeIncrease'};BLOCK_X=item.point.x
        failed(function()M.applyLayoutBot(token,item,1)end)
        assert(BPAWN.position.X==111 and BPS.Level==731 and next(M.botAwakenings(token,1))==nil)
    ''',
    'real_map_request_captures_before_release_and_discards_old_tokens': r'''
        local token,rule=editLayout();travelCatalog();M.chooseMap('GTD_Obscura',1)
        local s=entry.mapSelection;assert(s.travelSerial==21 and entry.stage=='map_cover')
        rule.steps[3].point.x=91;BPAWN.position.X=310;BPS.Level=2367
        assert(s.bots[1].point.x==111 and s.bots[1].layout.settings.steps[3].point.x==40)
        assert(s.bots[1].layout.name=='Left' and not entry.botNames and not entry.botRuleSettings)
        assert(savedSetup.resumeAfterChange and count('suspend')==1 and count('begin-cover')==1)
        issueAtBoundary(s)
        assert(s.bots[1].point.x==111 and s.bots[1].rawProgression==2367)
    ''',
    'library_preview_follows_only_the_confirmed_map_request': r'''
        editLayout();travelCatalog();party.key='party-a'
        local preview={slot=4,bytes='portable',creator='Trainer',world=WORLD,roster={PC}}
        M.chooseMap('GTD_Obscura',1,preview)
        preview.bytes='changed'
        local x=entry.mapSelection.libraryPreview
        assert(x.map=='GTD_Obscura' and x.bytes=='portable' and x.party=='party-a')
        assert(not x.world and not x.roster and not entry.libraryPreview)
    ''',
    'library_preview_appears_once_after_restoration_and_cover_exit': r'''
        local ctx=restoredPreview()
        entry.visualPending=true;assert(not M.takeLibraryPreview(ctx))
        entry.visualPending=false
        local x=M.takeLibraryPreview(ctx)
        assert(x and x.creator=='Trainer' and x.bytes=='portable' and not M.takeLibraryPreview(ctx))
    ''',
    **{'restored_preview_discarded_after_'+reason: """
        local ctx=restoredPreview()
        """+change+"""
        assert(not M.takeLibraryPreview(ctx) and not entry.libraryPreview)
    """ for reason,change in {
        'match_assignment':'assignedTravel=true',
        'native_join':'entry.nativeJoinObserved=true',
        'home_exit':'entry.menuExitRequested=true',
        'party_change':"party.key='party-b'",
        'session_change':'state.revision=2',
        'controller_change':'entry.pc=entry.pc+1',
        'map_change':"ctx.mapId='other'",
        'loss_of_pause':'UNPAUSED=true',
        'timeout':'entry.libraryPreview.deadline=os.time()',
    }.items()},
    'real_map_request_rejected_bot_or_party_preserves_pause_and_settings': r'''
        local token=editLayout();travelCatalog();BPAWN.dead=true
        failed(function()M.chooseMap('GTD_Obscura',1)end)
        assert(count('suspend')==0 and not entry.mapSelection)
        BPAWN.dead=false;TRAVEL_REJECT=true;failed(function()M.chooseMap('GTD_Obscura',1)end)
        assert(count('suspend')==1 and count('edit')==1 and not entry.mapSelection and not savedSetup.resumeAfterChange)
        assert(count('stop-slots')==0 and entry.botNames[token]=='Left'and entry.botRuleSettings[token])
    ''',
    'real_cover_exit_rebinds_before_accepting_input_and_reholds_once': r'''
        editLayout();setupSelection();destination();entry.visualPending=true;entry.visualFinishing=true
        FUN.restoreBots(WORLD,PC,GM,GS);assert(FUN.restoreBots(WORLD,PC,GM,GS))
        entry.deadline=190;entry.mapSelection=nil;savedSetup.resumeAfterChange=true
        COVER_DISPLAY=1;progressLoadingPresentation()
        assert(entry.visualPending and not CONFIGURED and count('edit')==0)
        COVER_DISPLAY=0;progressLoadingPresentation();progressLoadingPresentation()
        assert(not entry.mapBotEdits and not entry.visualPending and CONFIGURED and count('configure')==1)
        assert(count('edit')==1 and count('release-cover')==1)
    ''',
    'map_missing_native_trace_produces_notice_instead_of_exiting': r'''
        setupSelection();destination();TRACE_ERROR=true
        FUN.restoreBots(WORLD,PC,GM,GS);assert(FUN.restoreBots(WORLD,PC,GM,GS))
        assert(entry.mapBotEdits.blocked and count('place-bot')==0 and SPAWNED[1].pawn.position.X==1)
    ''',
    'file_pending_edits_follow_bot_configuration_not_gameplay_or_row_order': r'''
        local token,rule=editLayout()
        local lineup,assignments=M.captureBotLayout(1)
        local item=lineup[1]
        assert(assignments[1].token==token and assignments[1].row==item and not item.token)
        local r={token=token,isBot=true,team=item.team,characterId=item.characterId,customName='Left'}
        local human={token='self',level=4}
        local function changed()return M.layoutChanged('GTD_AhtenCity',{speed=0},{r,human})end
        assert(changed())
        M.rememberLayout(21,'GTD_AhtenCity',{speed=0},assignments)
        assert(not changed())
        BPS.Level=731;BPAWN.position.X=600;r.level=7;human.level=9
        assert(not changed() and not M.layoutChanged('GTD_AhtenCity',{speed=0},{human,r}))
        assert(M.layoutChanged('GTD_AhtenCity',{speed=10},{r,human}))
        assert(M.layoutChanged('GTD_Obscura',{speed=0},{r,human}))
        assert(M.layoutChanged('GTD_AhtenCity',{speed=0},{}))
        rule.steps[3].point.x=65;assert(changed());rule.steps[3].point.x=40;assert(not changed())
        r.team=2;assert(changed());r.team=1;r.customName='Right';assert(changed())
        r.customName='Left';r.characterId='CD_Other';assert(changed());r.characterId=item.characterId
        M.layoutPosition('self',{x=234,y=123});assert(not changed())
        M.layoutPosition(token,{x=400,y=100});assert(changed())
        M.layoutPosition(token,item.point);assert(not changed())
        M.forgetLayout(2);assert(not changed());M.forgetLayout(21);assert(changed())
    ''',
    'retry_restores_authored_positions_and_only_awakenings_that_differ_are_pending': r'''
        local token=editLayout()
        local item=M.captureBotLayout(1)[1]
        local r={token=token,isBot=true,team=item.team,characterId=item.characterId,customName='Left'}
        local function changed()return M.layoutChanged('GTD_AhtenCity',{speed=0},{r})end
        M.rememberLayout(31,'GTD_AhtenCity',{speed=0},{{token=token,row=item}})
        M.layoutCheckpoint(false)
        M.layoutPosition(token,{x=500,y=100});assert(changed())
        M.layoutCheckpoint(true);assert(not changed())
        M.layoutPosition(token,{x=500,y=100});M.layoutCheckpoint(false);assert(changed())
        M.layoutPosition(token,item.point);assert(not changed())
        M.layoutCheckpoint(true);assert(changed())
        M.layoutPosition(token,item.point)
        assert(M.chooseBotAwakening(token,'TD_SizeIncrease',true,1));assert(changed())
        assert(M.chooseBotAwakening(token,'TD_SizeIncrease',false,1));assert(not changed())
    ''',
    'layout_capture_preflight_detaches_positions_steps_and_names': r'''
        local token,rule=editLayout();local rows=M.captureBotLayout(1);assert(#rows==1 and M.validateBotLayout(rows,1))
        local saved=rows[1];assert(saved.name=='Left'and saved.team==1 and saved.level==5 and saved.yaw==41)
        assert(saved.characterId=='CD_Healer'and saved.settings.trigger==3 and saved.settings.delay==.17)
        BPAWN.position.X=0;rule.steps[3].point.x=999;entry.botNames[token]='New'
        assert(saved.point.x==111 and saved.settings.steps[3].point.x==40 and saved.name=='Left'and saved.point.z==0)
        assert(PRESETS.validate({name='Defense',map='GTD_Obscura',bots=rows}))
    ''',
    'layout_capture_detaches_legacy_marked_aim': r'''
        local token,rule=editLayout();rule.steps=nil;rule.target=2;rule.trigger=0
        entry.botRulePoints={[token]={x=88,y=70,z=0}}
        local item=M.captureBotLayout(1)[1];local step=item.settings.steps[1]
        entry.botRulePoints[token].x=99
        assert(step.kind=='action'and step.target_kind=='point'and step.point.x==88 and step.action_slot==3)
    ''',
    'layout_guest_stale_revision_playing_cover_transition_and_busy_rejected': r'''
        editLayout();local function reject()failed(function()M.captureBotLayout(1)end)end
        entry.role='guest';reject();entry.role='host';UNPAUSED=true;reject();UNPAUSED=false
        entry.visualPending=true;reject();entry.visualPending=nil;entry.mapBotEdits={};reject();entry.mapBotEdits=nil
        BUSY=true;reject();BUSY=false;state.revision=2;reject();assert(count('place-bot')==0)
    ''',
    'layout_refuses_stale_target_forged_level_catalog_and_missing_floor_before_change': r'''
        local token,rule=editLayout();rule.steps[1].target_token='target_1_3'
        failed(function()M.captureBotLayout(1)end);rule.steps[1].target_token='self'
        local rows=M.captureBotLayout(1);local item=rows[1]
        local function reject()failed(function()M.validateBotLayout(rows,1)end)end
        item.level=11;reject();item.level=3;item.characterId='CD_Unknown';reject();item.characterId='CD_Healer'
        NO_FLOOR=true;reject();failed(function()M.applyLayoutBot(token,item,1)end)
        assert(count('spawn_bot')==0 and count('place-bot')==0)
    ''',
    'layout_replacement_preflight_rejects_retained_bot_mid_cast_before_removing_others': r'''
        editLayout()
        local item=M.captureBotLayout(1)[1]
        local pc,ps=player(true,false);pc.BehaviorTree=BOT.BehaviorTree;table.insert(GS.PlayerArray,ps)
        local second=row(M.ensureControls(),4).token
        assert(M.validateBotLayout({item},1,{second}))
        BPS.AbilitySystemComponent.ActivatableAbilities.Items=array({spec(1)})
        failed(function()M.validateBotLayout({item},1,{second})end)
        assert(count('destroy-')==0 and count('suspend')==0)
    ''',
    'layout_replacement_preflight_is_read_only_and_checks_every_outgoing_actor': r'''
        local old=editLayout()
        local pc,ps=player(true,false);pc.BehaviorTree=BOT.BehaviorTree;table.insert(GS.PlayerArray,ps)
        local second=row(M.ensureControls(),4).token
        local item=M.captureBotLayout(1)[1]
        local before=M.ensureControls().generation
        assert(M.validateBotLayout({item},1,{old,second}))
        ps.AbilitySystemComponent.ActivatableAbilities.Items=array({spec(1)})
        failed(function()M.validateBotLayout({item},1,{old,second})end)
        failed(function()M.validateBotLayout({item},1,{'self'})end)
        assert(M.ensureControls().generation==before and count('destroy-')==0 and count('suspend')==0)
    ''',
    'layout_uses_guarded_remove_waits_for_native_retirement_and_reclaims_slot': r'''
        local old=editLayout()
        local item=M.captureBotLayout(1)[1];item.team=2;item.name='New'
        assert(M.validateBotLayout({item},1,{old}))
        UNPAUSED=true;failed(function()M.removeLayoutBot(old,1)end);UNPAUSED=false
        failed(function()M.removeLayoutBot(old,2)end)
        entry.role='guest';failed(function()M.removeLayoutBot(old,1)end);entry.role='host'
        queue={snapshot=function()return{busy=true}end};failed(function()M.removeLayoutBot(old,1)end);queue=nil
        assert(not entry.botRemoval and count('destroy-')==0 and count('suspend')==0)
        local receipt=M.removeLayoutBot(old,1)
        assert(receipt.status=='pending' and receipt.token==old and receipt.kind=='remove')
        assert(count('suspend')==1 and entry.botRemoval and entry.botNames[old])
        failed(function()M.spawnLayoutBot(item,1)end)
        M.progressBotTransition();assert(entry.botRemoval and count('edit')==0)
        expireController(BOT);M.progressBotTransition()
        assert(not entry.botRemoval and entry.botSetupStatus=='Bot removed' and count('edit')==1)
        assert(not entry.botNames[old] and not entry.botRuleSettings[old] and not M.ensureControls().tokens[old])
        M.spawnLayoutBot(item,1);M.progressBotTransition();M.progressBotTransition()
        local token=entry.lastCreatedBot
        assert(token and token~=old and entry.botSetupStatus=='Bot ready' and entry.botNames[token]=='New')
        assert(M.finishBotLayout({{token=token,row=item}},1))
        assert(count('destroy-pawn:')==1 and count('spawn_bot')==1 and count('edit')==2)
    ''',
    'layout_spawn_passes_detached_recipe_yaw_and_validated_floor_to_async_path': r'''
        local old=editLayout();local item=M.captureBotLayout(1)[1];FLOOR_Z=77;item.point.z=19400
        WARMING=true;DEFER_NATIVE=true
        assert(M.spawnLayoutBot(item,1).timeoutSeconds==45);item.settings.steps[3].point.x=777
        assert(count('spawn_bot')==0 and count('suspend')==0 and entry.botSpawn.point.z==77)
        WARMING=false;M.progressBotTransition();M.progressBotTransition()
        assert(count('spawn_bot')==1 and count('suspend')==1 and not entry.lastCreatedBot)
        SPAWNED[1].pawn.ready=true;M.progressBotTransition();M.progressBotTransition()
        local token=entry.lastCreatedBot;assert(token and token~=old and entry.botSetupStatus=='Bot ready')
        assert(entry.botNames[token]=='Left'and entry.botRuleSettings[token].steps[3].point.x==40)
        assert(SPAWNED[1].pawn.heading==41 and SPAWNED[1].pawn.position.Z==169 and SPAWNED[1].ps.Level==1750)
        assert(count('edit')==1 and count('spawn_bot')==1 and count('configure')==1 and count('place-bot')==1)
    ''',
    'layout_spawn_rejected_recipe_keeps_new_bot_editable_and_does_not_claim_ready': r'''
        local old=editLayout();local item=M.captureBotLayout(1)[1];REJECT_SPEC=true
        M.spawnLayoutBot(item,1);M.progressBotTransition();M.progressBotTransition()
        local token=entry.lastCreatedBot;assert(token and token~=old and entry.botSetupStatus~='Bot ready')
        assert(entry.botRuleErrors[token] and entry.botRuleSettings[token].steps[3].point.x==40)
        assert(count('edit')==1 and count('spawn_bot')==1 and count('configure')==1)
    ''',
    'layout_completion_fix_first_bot_drift_after_second_native_spawn_without_rearming': r'''
        local old=editLayout();local first=M.captureBotLayout(1)[1];local second=M.captureBotLayout(1)[1]
        second.point.x=450;second.level=8;second.yaw=70;second.name='Right';second.team=2
        M.spawnLayoutBot(second,1);BPS.Level=2222;BPAWN.position.X=-17;BPAWN.heading=-154
        M.progressBotTransition();local token=entry.lastCreatedBot
        local plan={{token=old,row=first},{token=token,row=second}}
        assert(M.finishBotLayout(plan,1));assert(count('configure')==1 and count('spawn_bot')==1)
        assert(BPAWN.position.X==111 and BPAWN.heading==41 and BPS.Level==1750)
        assert(SPAWNED[1].pawn.position.X==450 and SPAWNED[1].ps.Level==2800)
        local writes=#CALLS;assert(M.finishBotLayout(plan,1));assert(#CALLS==writes)
    ''',
    'layout_completion_rejects_changed_roster_before_writing_first_bot': r'''
        local old=editLayout();local first=M.captureBotLayout(1)[1];local second=M.captureBotLayout(1)[1]
        second.name='Right';M.spawnLayoutBot(second,1);M.progressBotTransition()
        local token=entry.lastCreatedBot
        BPS.Level=2222;BPAWN.position.X=-17;local writes=#CALLS
        local plan={{token=old,row=first},{token=token,row=second}}
        entry.botNames[token]='Another';failed(function()M.finishBotLayout(plan,1)end)
        entry.botNames[token]='Right';plan[2].token=old;failed(function()M.finishBotLayout(plan,1)end)
        plan[2].token=token;SPAWNED[1].pawn.dead=true;failed(function()M.finishBotLayout(plan,1)end)
        assert(BPS.Level==2222 and BPAWN.position.X==-17 and #CALLS==writes)
    ''',
    'layout_completion_rejects_unconfirmed_position': r'''
        local token=editLayout();local item=M.captureBotLayout(1)[1];ADJUST_X=111;BPAWN.position.X=515
        failed(function()M.finishBotLayout({{token=token,row=item}},1)end)
        assert(count('place-bot')==1)
    ''',
    'layout_match_applies_name_level_pose_and_recipe': r'''
        local token=editLayout();local item=M.captureBotLayout(1)[1];FLOOR_Z=17
        item.point.x=405;item.name='Guard';item.level=7;item.yaw=-73
        assert(M.applyLayoutBot(token,item,1));item.settings.steps[3].point.x=2222
        assert(BPAWN.position.X==405 and BPAWN.position.Z==109 and BPAWN.heading==-73)
        assert(BPS.Level==2450 and entry.botNames[token]=='Guard'and CONFIGURED.bot_token==token)
        assert(CONFIGURED.steps[3].point.x==40 and CONFIGURED.trigger_kind=='core_enter')
    ''',
    'layout_match_idle_removes_previous_recipe_name_and_mark': r'''
        local token=editLayout();local item=M.captureBotLayout(1)[1];item.settings=nil;item.name=nil
        entry.botRulePoints={[token]={x=17,y=12,z=0}}
        assert(M.applyLayoutBot(token,item,1)and not entry.botNames[token]and not entry.botRuleSettings[token])
        assert(count('clear:'..token)==1 and not entry.botRulePoints[token])
    ''',
    'layout_match_rejected_rule_reverts_pose_and_exact_progression': r'''
        local token=editLayout();BPS.Level=721;local item=M.captureBotLayout(1)[1]
        item.point.x=405;item.name='Guard';item.level=7;item.yaw=-73;REJECT_SPEC=true
        failed(function()M.applyLayoutBot(token,item,1)end)
        assert(count('place-bot')==2 and BPAWN.position.X==111 and BPAWN.heading==41)
        assert(BPS.Level==721 and entry.botNames[token]=='Left'and not CONFIGURED)
    ''',
    'layout_match_wrong_team_identity_or_human_cannot_move': r'''
        local token=editLayout();local item=M.captureBotLayout(1)[1]
        failed(function()M.applyLayoutBot('self',item,1)end)
        item.team=2;failed(function()M.applyLayoutBot(token,item,1)end)
        item.team=1;item.characterId='CD_Other';failed(function()M.applyLayoutBot(token,item,1)end)
        assert(count('place-bot')==0)
    ''',
    'manual_reposition_keeps_heading': r'''
        local token=editLayout();M.botRuleAction(4,token,{x=112,y=56,z=0},1)
        assert(BPAWN.position.X==112 and BPAWN.heading==41 and count('place-bot')==1)
    ''',
    'map_rebinds_detached_name_steps_and_timing_only_after_cover': r'''
        local old,rule=editLayout();local s=setupSelection();rule.steps[3].point.x=777;BPAWN.position.X=999
        destination();entry.visualPending=true
        assert(not FUN.restoreBots(WORLD,PC,GM,GS));assert(FUN.restoreBots(WORLD,PC,GM,GS))
        local token=row(M.ensureControls()).token;assert(token~=old and entry.botNames[token]=='Left'and not entry.botNames[old])
        assert(SPAWNED[1].pawn.position.X==111 and entry.botRuleSettings[token].steps[3].point.x==40)
        M.finishMapBotEdits();assert(not CONFIGURED)
        entry.visualPending=nil;entry.mapSelection=nil;M.finishMapBotEdits();M.finishMapBotEdits()
        assert(CONFIGURED.bot_token==token and CONFIGURED.delay==.17 and CONFIGURED.trigger_kind=='core_enter')
        assert(count('configure')==1 and not entry.mapNotice and not entry.mapBotEdits)
    ''',
    'map_failed_recipe_stays_editable_with_notice': r'''
        editLayout();setupSelection();destination();REJECT_SPEC=true
        FUN.restoreBots(WORLD,PC,GM,GS);assert(FUN.restoreBots(WORLD,PC,GM,GS))
        local token=row(M.ensureControls()).token;entry.mapSelection=nil;M.finishMapBotEdits()
        assert(entry.mapNotice and entry.mapNoticeUntil==os.time()+12 and entry.botRuleErrors[token])
        assert(entry.botRuleSettings[token].steps[3].point.x==40 and not CONFIGURED)
    ''',
    'map_no_floor_keeps_team_spawn_and_warns': r'''
        local s=setupSelection();destination();NO_FLOOR=true
        FUN.restoreBots(WORLD,PC,GM,GS);assert(FUN.restoreBots(WORLD,PC,GM,GS))
        entry.stage='active';entry.mapSelection=nil;M.finishMapBotEdits()
        assert(entry.mapNotice and count('place-bot')==0 and SPAWNED[1].pawn.position.X==1)
    ''',
    'map_teleport_rejection_keeps_team_spawn_without_repeat': r'''
        local s=setupSelection();destination();BLOCK_X=111
        FUN.restoreBots(WORLD,PC,GM,GS);assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(FUN.restoreBots(WORLD,PC,GM,GS))
        assert(entry.mapBotEdits.blocked and count('place-bot')==1 and SPAWNED[1].pawn.position.X==1)
    ''',
    'map_teleport_collision_adjustment_returns_to_team_spawn': r'''
        local s=setupSelection();destination();ADJUST_X=111
        FUN.restoreBots(WORLD,PC,GM,GS);assert(FUN.restoreBots(WORLD,PC,GM,GS))
        local p=SPAWNED[1].pawn
        assert(entry.mapBotEdits.blocked and count('place-bot')==2 and p.position.X==1 and p.position.Y==2 and p.heading==0)
    ''',
    'map_teleport_owner_change_stops_before_more_calls': r'''
        local s=setupSelection();destination();ON_TELEPORT=function()SPAWNED[1].pc.id=33333 end
        FUN.restoreBots(WORLD,PC,GM,GS);failed(function()FUN.restoreBots(WORLD,PC,GM,GS)end)
        assert(count('place-bot')==1 and not entry.mapBotEdits)
    ''',
    'map_keeps_current_xy_yaw_and_uses_new_floor_and_capsule': r'''
        BPAWN.position={X=513,Y=-731,Z=242};BPAWN.heading=-133
        local s=setupSelection();destination();FLOOR_Z=72
        ON_SPAWN_BOT=function(pc,ps,p)p.height=115 end
        assert(not FUN.restoreBots(WORLD,PC,GM,GS));assert(FUN.restoreBots(WORLD,PC,GM,GS))
        local p=SPAWNED[1].pawn
        assert(p.position.X==513 and p.position.Y==-731 and p.position.Z==189 and p.heading==-133,
         'Position lost in destination: '..p.position.X..','..p.position.Y..','..p.position.Z..' yaw='..p.heading)
    ''',
    'reverse_sorted_lookalikes_restore_distinct_xy_yaw_once': r'''
        local pc,ps,p=player(true,false);pc.BehaviorTree=BOT.BehaviorTree;table.insert(GS.PlayerArray,ps)
        p.position={X=661,Y=227,Z=92};p.heading=98;SPAWN_REVERSE=true
        local s=setupSelection();destination();FUN.restoreBots(WORLD,PC,GM,GS)
        assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(FUN.restoreBots(WORLD,PC,GM,GS))
        assert(SPAWNED[1].pawn.position.X==111 and SPAWNED[1].pawn.heading==41)
        assert(SPAWNED[2].pawn.position.X==661 and SPAWNED[2].pawn.heading==98)
        assert(count('spawn_bot')==2 and count('place-bot')==2)
    ''',
    'core_waits_for_player_and_async_bot_readiness': "local s=prepareCoreRestore();DEFER_NATIVE=true;finishCoreRestore();assert(count('core')==0);finishCoreRestore();assert(count('spawn_bot')==1 and count('core')==0 and entry.mapSelection==s);finishCoreRestore();assert(count('core')==0 and not CORE_TIMER and entry.stage=='map_bots');SPAWNED[1].pawn.ready=true;finishCoreRestore();assert(count('core')==1 and entry.mapSelection==nil and state.stage=='active')",
    'core_spawn_awards_only_after_exact_player_bot_and_overtime_restore': "local s=prepareCoreRestore();BEFORE_CORE=function()assert(PS.Level==100 and RPS.Level==375 and SPAWNED[1].ps.Level==702 and GS.CurrentMatchIntensity==1 and s.overtimeRequested)end;finishCoreRestore();finishCoreRestore();finishCoreRestore();assert(count('core')==1 and PS.Level==600 and RPS.Level==600 and SPAWNED[1].ps.Level==704 and entry.mapSelection==nil);local sets=count('set:');coreTick();finishCoreRestore();assert(PS.Level==602 and SPAWNED[1].ps.Level==706 and count('set:')==sets and count('core')==1)",
    'core_with_bot_completion_does_not_reenter_exact_restore_after_native_award': "prepareCoreRestore();finishCoreRestore();finishCoreRestore();finishCoreRestore();assert(entry.mapSelection==nil and count('core')==1 and PS.Level==600 and SPAWNED[1].ps.Level==704)",
    'core_waiting_preserves_strict_progression_rejection': "local s=prepareCoreRestore();DEFER_NATIVE=true;finishCoreRestore();finishCoreRestore();PS.Level=PS.Level+2;failed(finishCoreRestore);assert(count('core')==0 and entry.mapSelection==s and PS.Level==102)",
    'core_rejects_changed_bot_owner_before_spawn': "local s=prepareCoreRestore();finishCoreRestore();finishCoreRestore();SPAWNED[1].pc.id=SPAWNED[1].pc.id+999;failed(finishCoreRestore);assert(count('core')==0 and entry.mapSelection==s)",
    'core_overtime_failure_prevents_spawn': "local s=prepareCoreRestore();finishCoreRestore();finishCoreRestore();ON_OVERTIME=function()GS.CurrentMatchIntensity=0 end;failed(finishCoreRestore);assert(count('core')==0 and entry.mapSelection==s)",
    'core_native_identity_readback_failure_keeps_one_shot_latch': "local s=prepareCoreRestore();finishCoreRestore();finishCoreRestore();AFTER_CORE=function()GM.CurrentRock=nil end;failed(finishCoreRestore);assert(s.coreRestored and count('core')==1 and entry.mapSelection==s);failed(finishCoreRestore);assert(count('core')==1 and count('ready:')==0)",
    'no_core_map_finishes_without_starting_native_earnings': "local s=prepareCoreRestore();s.hadCore=false;finishCoreRestore();finishCoreRestore();finishCoreRestore();assert(entry.mapSelection==nil and count('core')==0 and not CORE_TIMER and PS.Level==100 and SPAWNED[1].ps.Level==702)",
    'core_without_bots_still_follows_overtime': "local s=prepareCoreRestore();s.bots={};BEFORE_CORE=function()assert(GS.CurrentMatchIntensity==1 and PS.Level==100)end;finishCoreRestore();finishCoreRestore();assert(count('core')==1 and count('spawn_bot')==0 and entry.mapSelection==nil)",
    'guest_completion_never_restores_core_or_host_roster': "local s=prepareCoreRestore();entry.role='guest';ROLE='guest';finishCoreRestore();assert(entry.mapSelection==nil and #SPAWNED==0 and count('core')==0 and count('set:')==0 and count('overtime:')==0)",
    'phase_zero_empty_manager_restores_selected_awakenings_without_controls': "local s=prepareAwakeningRestore(false);assert(FUN.restorePlayers(WORLD,PC,GM,GS));assert(PS.awakenings[1]==s.players[1].awakenings[1]and count('rebuild_trainings')==1 and count('empty_trainings')==1)",
    'phase_zero_unexpected_live_training_rejects_before_list_mutation': "prepareAwakeningRestore(true);failed(function()FUN.restorePlayers(WORLD,PC,GM,GS)end);assert(count('empty_trainings')==0 and count('rebuild_trainings')==0)",
    'travel_commits_latest_native_earnings_after_cover_and_retains_original_receipts': "local s=prepareTravel();local player=s.players[1];local bot=s.bots[1];PS.Level=PS.Level+2;RPS.Level=RPS.Level+15;BPS.Level=BPS.Level+2;issueAtBoundary(s);assert(s.players[1]==player and s.bots[1]==bot and player.rawProgression==PS.Level and s.players[2].rawProgression==RPS.Level and bot.rawProgression==BPS.Level)",
    'travel_with_unchanged_points_keeps_exact_partial_progression': "PS.Level=100;RPS.Level=375;BPS.Level=349;local s=prepareTravel();issueAtBoundary(s);assert(s.players[1].rawProgression==100 and s.players[2].rawProgression==375 and s.bots[1].rawProgression==349)",
    'travel_waiting_for_cover_does_not_commit_new_points': "local s=prepareTravel();local before=s.players[1].rawProgression;PS.Level=before+2;COVER_READY=false;assert(FUN.issueTravel(s)==false and s.players[1].rawProgression==before and entry.stage=='map_cover'and #CALLS==0)",
    'travel_waiting_for_party_ack_does_not_commit_new_points': "local s=prepareTravel();s.travelSerial=1;local before=s.players[1].rawProgression;PS.Level=before+2;ACK_READY=false;assert(FUN.issueTravel(s)==false and s.players[1].rawProgression==before and entry.stage=='map_cover'and #CALLS==0)",
    'travel_changed_player_owner_rejects_before_any_progression_commit': "local s=prepareTravel();local before=s.players[1].rawProgression;PS.Level=before+2;REMOTE.id=REMOTE.id+500;failed(function()FUN.issueTravel(s)end);assert(s.players[1].rawProgression==before and entry.stage=='map_cover'and #CALLS==0)",
    'travel_changed_remote_team_rejects_before_any_progression_commit': "local s=prepareTravel();local before=s.players[1].rawProgression;PS.Level=before+2;RPS.AssignedTeam=RPS.AssignedTeam==1 and 2 or 1;failed(function()FUN.issueTravel(s)end);assert(s.players[1].rawProgression==before and entry.stage=='map_cover'and #CALLS==0)",
    'travel_changed_remote_character_rejects_before_any_progression_commit': "local s=prepareTravel();local before=s.players[1].rawProgression;PS.Level=before+2;RPS.ChosenCharacterData=object('OtherCharacter','PMCharacterData');failed(function()FUN.issueTravel(s)end);assert(s.players[1].rawProgression==before and entry.stage=='map_cover'and #CALLS==0)",
    'travel_changed_bot_owner_rejects_before_any_progression_commit': "local s=prepareTravel();local before=s.players[1].rawProgression;PS.Level=before+2;BOT.id=BOT.id+500;failed(function()FUN.issueTravel(s)end);assert(s.players[1].rawProgression==before and entry.stage=='map_cover'and #CALLS==0)",
    'travel_changed_bot_selection_rejects_before_any_progression_commit': "local s=prepareTravel();local before=s.players[1].rawProgression;PS.Level=before+2;BPS.ChosenSkinData=object('OtherSkin','PMSkinData');failed(function()FUN.issueTravel(s)end);assert(s.players[1].rawProgression==before and entry.stage=='map_cover'and #CALLS==0)",
    'travel_snapshot_then_destination_restores_exact_latest_partial_points': "local s=prepareTravel();PS.Level=702;RPS.Level=375;BPS.Level=349;issueAtBoundary(s);destination();FUN.restorePlayers(WORLD,PC,GM,GS);assert(FUN.restorePlayers(WORLD,PC,GM,GS));FUN.restoreBots(WORLD,PC,GM,GS);assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(PS.Level==702 and RPS.Level==375 and SPAWNED[1].ps.Level==349)",
    'shipping_practice_initial_points_below_starting_are_snapshotted': "PS.Level=100;RPS.Level=375;BPS.Level=349;local s=setupSelection();assert(s.players[1].rawProgression==100 and s.players[2].rawProgression==375 and s.bots[1].rawProgression==349)",
    'map_restores_exact_partial_player_progression_not_displayed_level': "PS.Level=100;RPS.Level=375;local s=setupSelection();destination();FUN.restorePlayers(WORLD,PC,GM,GS);assert(FUN.restorePlayers(WORLD,PC,GM,GS));assert(PS.Level==100 and RPS.Level==375 and count('set:')==2)",
    'map_restores_exact_partial_bot_progression_not_displayed_level': "BPS.Level=375;local s=setupSelection();destination();FUN.restoreBots(WORLD,PC,GM,GS);assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(SPAWNED[1].ps.Level==375 and count('increment:')==0 and count('rep:350:375')==1)",
    'map_restores_raw_zero_without_starting_level_floor': "PS.Level=0;BPS.Level=0;local s=setupSelection();destination();FUN.restorePlayers(WORLD,PC,GM,GS);assert(FUN.restorePlayers(WORLD,PC,GM,GS));FUN.restoreBots(WORLD,PC,GM,GS);assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(PS.Level==0 and SPAWNED[1].ps.Level==0)",
    'snapshots_capture_each_native_level': "PS.Level=2450;RPS.Level=1050;BPS.Level=3150;local s=setupSelection();assert(s.players[1].rawProgression==2450 and s.players[2].rawProgression==1050 and s.bots[1].rawProgression==3150)",
    'malformed_native_level_cannot_be_snapshotted': "PS.Level=0/0;failed(function()FUN.snapshotPlayers(WORLD,GS)end);BPS.Level=3850;failed(function()FUN.snapshotBots(WORLD,PC,GS)end);assert(#CALLS==0)",
    'zero_native_starting_level_preserved': "PS.StartingLevel=0;PS.Level=0;local s=setupSelection();assert(s.players[1].rawProgression==0)",
    'phase_zero_restores_character_without_setting_level': "PS.Level=2800;local s=setupSelection();destination();GS.CurrentMatchPhase=0;assert(not FUN.restorePlayers(WORLD,PC,GM,GS));assert(FUN.restorePlayers(WORLD,PC,GM,GS));assert(PS.Level==350 and count('set:')==0 and not s.players[1].levelRequested)",
    'phase_five_restores_player_levels_once': "PS.Level=2800;RPS.Level=1050;local s=setupSelection();destination();GS.CurrentMatchPhase=0;FUN.restorePlayers(WORLD,PC,GM,GS);FUN.restorePlayers(WORLD,PC,GM,GS);GS.CurrentMatchPhase=5;assert(FUN.restorePlayers(WORLD,PC,GM,GS));assert(PS.Level==2800 and RPS.Level==1050 and count('set:')==2);assert(FUN.restorePlayers(WORLD,PC,GM,GS));assert(count('set:')==2)",
    'level_changed_after_restore_is_error_not_replayed': "PS.Level=2800;local s=setupSelection();destination();FUN.restorePlayers(WORLD,PC,GM,GS);FUN.restorePlayers(WORLD,PC,GM,GS);PS.Level=700;failed(function()FUN.restorePlayers(WORLD,PC,GM,GS)end);assert(count('set:')==2)",
    'failed_player_level_readback_is_not_retried': "PS.Level=2800;local s=setupSelection();destination();FUN.restorePlayers(WORLD,PC,GM,GS);ON_LEVEL=function()PS.Level=700 end;failed(function()FUN.restorePlayers(WORLD,PC,GM,GS)end);local n=count('set:');failed(function()FUN.restorePlayers(WORLD,PC,GM,GS)end);assert(count('set:')==n)",
    'guest_restore_never_mutates_levels': "local s=setupSelection();entry.role='guest';ROLE='guest';assert(FUN.restorePlayers(WORLD,PC,nil,GS));assert(#CALLS==0)",
    'zero_bots_still_restores_overtime': "GS.PlayerArray=array({PS,RPS});local s=setupSelection();s.overtime=true;assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(GS.CurrentMatchIntensity==1 and count('overtime:1')==1);assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(count('overtime:1')==1)",
    'normal_play_restoration_is_explicit_and_reversible': "GS.PlayerArray=array({PS,RPS});local s=setupSelection();GS.CurrentMatchIntensity=1;GM.CurrentMatchIntensity=1;assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(GS.CurrentMatchIntensity==0 and count('overtime:0')==1)",
    'bot_restore_waits_for_native_ready_pawn': "BPS.Level=2800;local s=setupSelection();destination();DEFER_NATIVE=true;assert(not FUN.restoreBots(WORLD,PC,GM,GS));assert(not FUN.restoreBots(WORLD,PC,GM,GS));assert(count('increment:')==0);SPAWNED[1].pawn.ready=true;assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(SPAWNED[1].ps.Level==2800 and count('spawn_bot')==1)",
    'identical_bots_different_levels_follow_exact_spawn_receipts': "BPS.Level=2800;local pc,ps=player(true,false);pc.BehaviorTree=BOT.BehaviorTree;ps.Level=700;table.insert(GS.PlayerArray,ps);local s=setupSelection();destination();SPAWN_REVERSE=true;assert(not FUN.restoreBots(WORLD,PC,GM,GS));assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(SPAWNED[1].ps.Level==2800 and SPAWNED[2].ps.Level==700 and count('spawn_bot')==2)",
    'bot_lowering_uses_real_controls_dispatch': "BPS.Level=700;local s=setupSelection();destination();FUN.restoreBots(WORLD,PC,GM,GS);SPAWNED[1].ps.Level=2450;assert(FUN.restoreBots(WORLD,PC,GM,GS));assert(SPAWNED[1].ps.Level==700 and count('rep:2450:700')==1)",
    'overtime_applies_only_after_bot_level_readback': r'''
        BPS.Level=2800;local s=setupSelection();s.overtime=true;destination()
        FUN.restoreBots(WORLD,PC,GM,GS)
        assert(count('overtime:')==0 and count('apply:')==0)
        assert(FUN.restoreBots(WORLD,PC,GM,GS))
        assert(CALLS[#CALLS-1]=='overtime:1' and CALLS[#CALLS]=='apply:2:1' and SPAWNED[1].ps.Level==2800)
        assert(PS.suddenDeath==1 and RPS.suddenDeath==1 and SPAWNED[1].ps.suddenDeath==1)
    ''',
    'foreign_recreated_bot_owner_is_rejected': "local s=setupSelection();destination();FUN.restoreBots(WORLD,PC,GM,GS);SPAWNED[1].pc.id=SPAWNED[1].pc.id+999;failed(function()FUN.restoreBots(WORLD,PC,GM,GS)end);assert(count('increment:')==0)",
    'partial_spawn_failure_never_duplicates_native_spawns': "local s=setupSelection();destination();ON_SPAWN_BOT=function()GS.PlayerArray=array({PS,RPS})end;failed(function()FUN.restoreBots(WORLD,PC,GM,GS)end);assert(not FUN.restoreBots(WORLD,PC,GM,GS));assert(count('spawn_bot')==1)",
    'extra_bot_is_rejected_before_level_mutation': "local s=setupSelection();destination();FUN.restoreBots(WORLD,PC,GM,GS);local pc,ps=player(true,false);pc.BehaviorTree=BOT.BehaviorTree;table.insert(GS.PlayerArray,ps);failed(function()FUN.restoreBots(WORLD,PC,GM,GS)end);assert(count('increment:')==0)",
    'map_restoration_deadline_is_enforced': "local s=setupSelection();destination();TIME=191;failed(function()FUN.restorePlayers(WORLD,PC,GM,GS)end);failed(function()FUN.restoreBots(WORLD,PC,GM,GS)end);assert(#CALLS==0)",
    'bot_restore_rejects_pre_ingame_phase': "local s=setupSelection();destination();GS.CurrentMatchPhase=0;failed(function()FUN.restoreBots(WORLD,PC,GM,GS)end);assert(#CALLS==0)",
}

results = []
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    try:
        lua.execute(BASE)
        lua.globals().MODULE = lua.execute(CONTROLS.read_text(encoding='utf-8-sig'))
        lua.globals().PRESETS = lua.execute(PRESETS.read_text(encoding='utf-8-sig'))
        lua.execute(SETUP)
        lua.globals().FUN = lua.execute(CHUNK)
        lua.execute(body)
        results.append({'name': name, 'passed': True})
    except Exception as exc:
        results.append({'name': name, 'passed': False, 'error': str(exc)})
receipt = {'passed': sum(r['passed'] for r in results), 'total': len(results),
           'sources_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in (PARTY, CONTROLS, PRESETS, MOCKS, Path(__file__).resolve())}, 'cases': results}
if '--output' in sys.argv:
    Path(sys.argv[sys.argv.index('--output')+1]).write_text(json.dumps(receipt, indent=2)+'\n', encoding='utf-8')
print(json.dumps(receipt, indent=2))
raise SystemExit(0 if receipt['passed'] == receipt['total'] else 1)
