"""Actual Setup projection module: scoped intents, bot readiness and cached rows."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
SOURCE = ROOT / 'mod/OSPlus/scripts/practice_setup_ui.lua'
UI_SOURCE = ROOT / 'mod/OSPlus/scripts/practice_ui.lua'
BOT_SOURCE = ROOT / 'mod/OSPlus/scripts/practice_bot_ui.lua'
SETUP = r'''
snapshots=0;generation=1;rowCalls=0;stateCalls=0;clears=0;requests={};logs={};blocked=false;pt=false
world={GetAddress=function()return 'world1'end};pc={GetAddress=function()return 'pc1'end}
ctx={world=world,pc=pc,revision=4,ready=true,canManageShared=true}
snapshot={canManageShared=true,canSpawnBots=true,defaultBotTeam=2,overtime=false,pending=false,roster={
 {token='self',name='Player',characterId='CD_Era',level=4,minLevel=1,maxLevel=10,isLocal=true,isBot=false,canEdit=true},
 {token='bot1',name='Training bot',characterId='CD_Mako',level=5,minLevel=1,maxLevel=10,isLocal=false,isBot=true,canEdit=true}}}
w={IsOpen=true,ActiveKind=3,SetupPendingAction=0,SetupPendingRevision=4,SetupPendingToken='',SetupPendingValue=0,rows={}}
function w:OSPlus_ClearSetupIntent()self.SetupPendingAction=0;self.SetupPendingToken='';clears=clears+1 end
function w:OSPlus_Navigate(kind)self.ActiveKind=kind end
function w:OSPlus_SetStatus(msg)self.message=msg end
function w:OSPlus_SetSetupBotControls(allowed,team,status)self.spawnAllowed=allowed;self.spawnTeam=team;self.SetupSpawnTeam=team;self.spawnStatus=status end
function w:OSPlus_SetSetupState(allowed,shared,overtime)
 stateCalls=stateCalls+1;self.allowed=allowed;self.shared=shared;self.overtime=overtime
end
function w:OSPlus_SetSetupRow(index,token,name,detail,level,options,editable,bot)
 if failRow==index then error('row refused')end
 rowCalls=rowCalls+1;self.rows[index]={token=token,name=name,detail=detail,level=level,options=options,editable=editable,bot=bot}
end
p={setupGeneration=function()return generation end,
 setupSnapshot=function()snapshots=snapshots+1;if failSnapshot then error('snapshot unavailable')end;return snapshot end,
 setupAction=function(action,token,value,revision)
  if failAction then error(type(failAction)=='string' and failAction or 'action refused')end
  requests[#requests+1]={action=action,token=token,value=value,revision=revision};generation=generation+1
 end,log=function(msg)logs[#logs+1]=msg end}
adapter=M.new(p)
function tick()adapter:tick(ctx,w,blocked,pt)end
function action(kind,token,value,revision)
 w.SetupPendingAction=kind;w.SetupPendingToken=token or '';w.SetupPendingValue=value or 0;w.SetupPendingRevision=revision or ctx.revision;tick()
end
function bot()action(6,'bot1')end
function loadoutPicker()
 integration(nil,true)
 tick()
 ctx.host=true;ctx.canAwakening=true;ctx.setupHeld=true
 w.SessionRevision=ctx.revision;w.ActiveKind=6
 displayState.awakenings={{id="TD_Big"},{id="TD_Haste"}}
 ownEdits=0;botEdits=0;inventoryReads=0;inventory={TD_Big=true}
 function w:OSPlus_SetPersonal(level,team,minus,plus,swap,caption)
  self.caption=caption;self.swap=swap
 end
 function w:OSPlus_SetFilter(value)self.OverlayActiveOnly=value end
 function p.botAwakenings(token,revision)
  assert(token=="bot1" and revision==4 and not retired)
  inventoryReads=inventoryReads+1
  return {TD_Big=inventory.TD_Big,TD_Haste=inventory.TD_Haste}
 end
 function p.chooseBotAwakening(token,id,desired,revision)
  assert(token=="bot1" and revision==4)
  botEdits=botEdits+1
  if not reject then inventory[id]=desired or nil;generation=generation+1 end
  return true
 end
 function p.chooseAwakening()ownEdits=ownEdits+1 end
 function openLoadout()
  adapter:openBotAwakenings("bot1",4,w,ctx,false)
  CONSUME(ctx,w)
 end
 function equip(id,desired)
  w.PendingRevision=4;w.PendingReady=true;w.PendingItemId=id;w.PendingKind=2;w.PendingEquipped=desired
  CONSUME(ctx,w)
 end
end
function enableStudio()
 studioBegins=0;studioAdds=0;studioDetails=0;studioSelections=0
 selectedUI={select=function(self,token)self.token=token;studioSelections=studioSelections+1 end}
 snapshot.roster[2].team=2;snapshot.roster[2].characterName='Mako';snapshot.roster[2].characterData={native='Mako'}
 function w:OSPlus_BeginStudioRoster()studioBegins=studioBegins+1;self.studioRows={};self.studioDetail=nil end
 function w:OSPlus_AddStudioBot(index,token,name,data,selected)
  if failStudio==index then error('studio row refused')end
  studioAdds=studioAdds+1;self.studioRows[index]={token=token,name=name,data=data,selected=selected}
 end
 function w:OSPlus_DescribeStudioBot(index,team,level,name)
  local row=assert(self.studioRows[index]);row.shortName=name;row.team=team;row.level=level
 end
 function w:OSPlus_SetStudioPending(message)self.pending=message;self.StudioWaiting=message~='' end
 function w:OSPlus_SetStudioBotDetails(token,character,team,level,minimum,maximum,data,editable)
  studioDetails=studioDetails+1;self.studioDetail=token~='' and {token=token,character=character,team=team,level=level,minimum=minimum,maximum=maximum,data=data,editable=editable} or nil
 end
 adapter=M.new(p,selectedUI)
end
function enableScenePlacement()
 sceneContexts={};scenePlaces={};sceneClears=0;sceneSerial=0
 sceneActor={native='current actor'};sceneData={native='current character'}
 p.scenePlacementContext=function(token,revision)
  if failSceneBegin then error('scene context unavailable')end
  sceneSerial=sceneSerial+1;sceneContexts[#sceneContexts+1]={token=token,revision=revision}
  local core=token=='core' or token=='coreAim'
  return {kind=core and 13 or 12,token=token,receipt=sceneSerial,pawn=sceneActor,
   originX=core and 112,originY=core and -333,originZ=core and 110,
   characterData=not core and sceneData or nil,radius=core and 25 or 45}
 end
 p.placeScene=function(kind,token,point,revision)
  if failScenePlace then error(failScenePlace)end
  scenePlaces[#scenePlaces+1]={kind=kind,token=token,point=point,revision=revision}
 end
 function w:OSPlus_SetStudioPlacementContext(actor,radius,data)self.scenePreview={actor=actor,radius=radius,data=data}end
 function w:OSPlus_SetLaunchOrigin(x,y,z)self.origin={x,y,z}end
 function w:OSPlus_BeginStudioScenePlacement(kind,token)
  self.BotPlacing=not refuseSceneBegin;self.BotPlacementKind=kind;self.sceneBegin={kind=kind,token=token}
 end
 function w:OSPlus_ClearBotIntent()self.BotPendingAction=0;sceneClears=sceneClears+1 end
 function confirmScene(kind,token,x,y,z,revision)
  w.BotPendingAction=kind;w.BotPendingToken=token;w.BotPendingRevision=revision or ctx.revision
  w.BotPendingX=x or 100;w.BotPendingY=y or 200;w.BotPendingZ=z or 30;w.BotPlacing=false;tick()
 end
end
function enableScenario()
 scenarioGeneration=1;scenarioSnapshots=0;scenarioPublications=0;scenarioClears=0;scenarioCloses=0;scenarioRequests={}
 scenario={canSave=true,canRetry=false,busy=false,status='',readyToStart=false}
 w.ScenarioPendingAction=0;w.ScenarioPendingRevision=ctx.revision
 function w:OSPlus_ClearScenarioIntent()self.ScenarioPendingAction=0;scenarioClears=scenarioClears+1 end
 function w:OSPlus_SetScenarioState(...)scenarioPublications=scenarioPublications+1;self.scenario={...}end
 function w:OSPlus_Close(restore)assert(restore);self.IsOpen=false;scenarioCloses=scenarioCloses+1 end
 p.scenarioGeneration=function()return scenarioGeneration end
 p.scenarioSnapshot=function()scenarioSnapshots=scenarioSnapshots+1;return scenario end
 p.scenarioAction=function(kind,revision,value)
  if failScenario then error(type(failScenario)=='string'and failScenario or 'scenario request rejected')end
  scenarioRequests[#scenarioRequests+1]={kind=kind,revision=revision,value=value};scenarioGeneration=scenarioGeneration+1
  if onScenario then local ok,why=onScenario(kind,revision,value);if ok==false then return false,why end end
  return true
 end
 function scenarioAction(kind,revision)w.ScenarioPendingAction=kind;w.ScenarioPendingRevision=revision or ctx.revision;tick()end
end
function integration(realBotUI,realSelection)
 package.preload.UEHelpers=function()return {FindOrAddFName=function(s)return s end}end
 package.preload.practice_catalog=function()return {}end
 local ui=assert(load(UI_SOURCE,'practice_ui.lua','t'))()
 local function up(fn,name,replacement)
  for i=1,100 do local key,value=debug.getupvalue(fn,i)
   if key==name then if replacement~=nil then debug.setupvalue(fn,i,replacement)end;return value,i end
   if not key then break end
  end
  error('Missing actual closure '..name)
 end
 local pump=up(ui.tick,'tick');CONSUME=up(pump,'consume')
 up(CONSUME,'setupUI',adapter);up(CONSUME,'provider',p)
 displayState={characters={},language='en'}
 up(CONSUME,'state',displayState)
 spawnChoices={};botSelections={};up(CONSUME,'botUI',realBotUI or {beginSpawn=function(self,c,widget,id,name,team,pt)spawnChoices[#spawnChoices+1]={id=id,team=team};widget.ActiveKind=6 end,
  select=function(self,token)botSelections[#botSelections+1]=token end})
 up(CONSUME,'nativeInputBlocked',function()return false end)
 if realSelection then
  function characterData(id)
   return {valid=true,GetCharacterId=function()return id end}
  end
  ctx.ps={ChosenCharacterData=characterData('CD_Era'),EquippedTrainings={GetArrayNum=function()return 0 end}}
  up(CONSUME,'valid',function(asset)return asset and asset.valid==true end)
  function remount()
   local fresh={};for k,v in pairs(displayState)do if k~='strikerId' then fresh[k]=v end end
   displayState=fresh;up(CONSUME,'state',fresh)
  end
  displayState.characters={{id='CD_Era'},{id='CD_Mako'},{id='CD_Dubu'}}
  displayState.selected='CD_Era';displayState.awakenings={};displayState.equipped={}
 else
  up(CONSUME,'readSelection',function()return 'own',{}end)
  up(CONSUME,'refreshSelection',function()end)
 end
 ownChoices=0;botChoices=0;confirms=0;cancels=0
 p.chooseCharacter=function()ownChoices=ownChoices+1 end
 p.chooseBotCharacter=function(token,id,revision)botChoices=botChoices+1;assert(token=='bot1');return {timeoutSeconds=45}end
 ctx.canCharacter=true
 marks={CD_Era=true}
 function w:OSPlus_ConfirmItem(id,value)confirms=confirms+1;marks[id]=value end
 function w:OSPlus_CancelPending()cancels=cancels+1 end
 function w:OSPlus_Open(kind)self.IsOpen=true;self.ActiveKind=kind end
 function openPersonalCharacter()
  w.OpenRequestReady=true;w.OpenRequestKind=1;CONSUME(ctx,w)
 end
 function choose(id)
  w.PendingReady=true;w.PendingRevision=ctx.revision;w.PendingKind=1;w.PendingItemId=id;w.PendingEquipped=true
  CONSUME(ctx,w)
 end
 function pending()return up(CONSUME,'pending')end
 if realBotUI then
  menuBusy=up(CONSUME,'menuBusy')
  local juliette={InGameName='Juliette'}
  function StaticFindObject(path)assert(path=='JuliettePath');return juliette end
  up(CONSUME,'valid',function(asset)return asset==juliette end)
  up(CONSUME,'state',{characters={{id='CD_FlexibleBrawler',asset_path='JuliettePath'}},language='en'})
 end
end
-- Exercise the same order as practice_ui.tick: Setup publishes first, Bot
-- consumes spatial actions second, then the shared catalog consumes choices.
function spawnFlow()
 enableStudio()
 selectedUI=assert(load(BOT_SOURCE,'practice_bot_ui.lua','t'))().new(p)
 adapter=M.new(p,selectedUI);integration(selectedUI)
 w.BotPendingAction=0;w.ActiveKind=6
 pages={};preparations=0;cancelled=0
 function w:OSPlus_Navigate(page)pages[#pages+1]=page;self.ActiveKind=page end
 function w:OSPlus_ClearBotIntent()self.BotPendingAction=0 end
 function w:OSPlus_SetBotState(token,name)self.shownToken=token;self.shownName=name end
 function w:OSPlus_SetBotAdvancedState()end
 function w:OSPlus_SetBotSpawn(id,name,team)self.spawnId=id;self.spawnName=name;self.spawnSide=team end
 function w:OSPlus_ClearBotSpawn()self.spawnId=nil end
 function w:OSPlus_BeginBotPlacement(kind)self.BotPlacing=true;self.BotPlacementKind=kind end
 p.prepareBotSpawn=function(id,team,revision)
  assert(id=='CD_FlexibleBrawler' and team==2 and revision==ctx.revision)
  preparations=preparations+1;generation=generation+1
 end
 p.cancelBotSpawn=function()cancelled=cancelled+1;generation=generation+1 end
 p.botRuleGeneration=p.setupGeneration
 p.botRuleSnapshot=function(token)
  for _,row in ipairs(snapshot.roster)do if row.token==token and row.isBot then
   return {token=token,name=row.characterName,allowed=true,team=row.team}
  end end
  error('Stale inspector token '..tostring(token))
 end
 p.botRuleAction=function(kind,token,rule,revision)
  assert(kind==6 and token=='' and rule.characterId=='CD_FlexibleBrawler' and rule.team==2 and revision==ctx.revision)
  assert(rule.x==100 and rule.y==200 and rule.z==0)
  requests[#requests+1]=rule;generation=generation+1;snapshot.pending=true;ctx.canManageShared=false
 end
 function pump()
  tick();selectedUI:tick(ctx,w,blocked,pt);CONSUME(ctx,w)
 end
 function floorClick()
  w.BotPlacing=false;w.BotPendingAction=6;w.BotPendingToken='';w.BotPendingCharacterId='CD_FlexibleBrawler'
  w.BotPendingRevision=ctx.revision;w.BotPendingTeam=2;w.BotPendingX=100;w.BotPendingY=200;w.BotPendingZ=0
  pump()
 end
 function finishSpawn()
  snapshot.pending=false;ctx.canManageShared=true;snapshot.newBotToken='new'
  snapshot.roster[#snapshot.roster+1]={token='new',name='Juliette',characterName='Juliette',characterId='CD_FlexibleBrawler',level=1,maxLevel=10,team=2,isBot=true,canEdit=true,ready=true}
  generation=generation+1;snapshot.status='Bot ready';pump()
 end
 function beginJuliette()
  pump();action(8,'',2);assert(w.ActiveKind==1)
  choose('CD_FlexibleBrawler');pump()
  assert(w.ActiveKind==6 and w.BotPlacing and w.spawnName=='Juliette' and preparations==1 and #requests==0)
 end
end
-- Overlay → shared catalog → spatial editor → delayed roster → live recipe.
-- spawnFlow loads the three production modules, including the real consume
-- closure. Only the widget, catalog assets and host responses are simulated.
function drillFlow()
 spawnFlow();enableScenario()
 ctx.host=true;ctx.setupHeld=false;scenario.canEdit=true;scenario.paused=false
 snapshot.roster[1].team=1;snapshot.roster[2].ready=true
 w.IsOpen=false;w.SessionRevision=ctx.revision;w.OverlayPendingAction=0;w.SequencePendingAction=0
 recipes={};edits={}
 function w:OSPlus_ClearOverlayIntent()self.OverlayPendingAction=0 end
 function w:OSPlus_SetOverlayState(...)self.overlay={...}end
 function w:OSPlus_BeginSequence(token,name,allowed,count,index,status,version)
  self.recipeToken=token;self.stepCount=count;self.SequenceGeneration=version
 end
 function w:OSPlus_AddSequenceStep(index,name,detail)self.stepLabel=name;self.stepAim=detail end
 function w:OSPlus_SetSequenceEditor(...)self.editor={...}end
 function w:OSPlus_SetBotBehavior(...)self.behavior={...}end
 function w:OSPlus_SetSequenceProgress(index,status)self.progress=status end
 function w:OSPlus_ClearSequenceIntent()self.SequencePendingAction=0 end
 function pause(value)
  scenario.paused=value;scenario.readyToStart=value;ctx.setupHeld=value;scenarioGeneration=scenarioGeneration+1
 end
 onScenario=function(kind)assert(kind=='edit');pause(true)end
 local inspect=p.botRuleSnapshot
 p.botRuleSnapshot=function(token)
  local row=inspect(token)
  row.configured=recipes[token]~=nil;row.canManageShared=snapshot.canManageShared
  row.coreEnterAvailable=true;row.coreExitAvailable=true
  for k,v in pairs(recipes[token] or {})do row[k]=v end
  return row
 end
 local spawn=p.botRuleAction
 p.botRuleAction=function(kind,token,rule,revision)
  if kind==6 then
   spawn(kind,token,rule,revision)
   pause(false);scenario.busy=true;scenario.canEdit=false
   return
  end
  assert((kind==1 or kind==12) and token=='new' and revision==ctx.revision)
  assert(scenario.paused and not scenario.busy and not snapshot.pending)
  edits[#edits+1]=kind;generation=generation+1
  if rejectRecipe then error('runtime.lua:391: Step 1: Hold/release bot actions are not supported yet',0)end
  if kind==1 then recipes[token]=rule else recipes[token]=nil end
 end
 function overlay(kind)
  w.OverlayPendingAction=kind;w.OverlayPendingRevision=ctx.revision;pump()
  assert(w.OverlayPendingAction==0)
 end
 function beginDrill(id)
  overlay(10);assert(w.IsOpen and w.ActiveKind==7 and #scenarioRequests==0)
  overlay(10+id);assert(w.ActiveKind==1 and adapter:spawnSelection()==2 and adapter:spawnTemplate()==id)
  assert(scenario.paused and #scenarioRequests==1 and w.overlay[10]:find('Team 2'))
  w.PendingReady=true;w.PendingRevision=ctx.revision;w.PendingKind=1
  w.PendingItemId='CD_FlexibleBrawler';w.PendingEquipped=true;pump()
  assert(w.ActiveKind==6 and w.BotPlacing and selectedUI.spawn.template==id and preparations==1)
  assert(not w.PendingReady and ownChoices==0 and botChoices==0)
  pump();assert(not adapter:spawnTemplate())
 end
 function delayedSpawn(id)
  beginDrill(id);floorClick()
  assert(not selectedUI.spawn and selectedUI.operation.template==id and not scenario.paused)
  for i=1,20 do pump()end
  assert(#requests==1 and #edits==0 and not selectedUI.token and selectedUI.operation.template==id)
 end
 function resumeSetup()
  scenario.busy=false;scenario.canEdit=true;pause(true)
 end
 function sequenceAction(action)
  w.SequencePendingAction=action;w.SequencePendingRevision=ctx.revision;w.SequencePendingToken=w.recipeToken
  w.SequencePendingGeneration=w.SequenceGeneration;w.SequencePendingIndex=w.editor[1];pump()
 end
 function undo()sequenceAction(8)end
end
function backControls()
 w.SessionRevision=ctx.revision;w.OverlayPendingAction=0;w.OverlayCanBack=false;backChanges=0
 function w:OSPlus_SetBackAvailable(value)
  self.OverlayCanBack=value;backChanges=backChanges+1
 end
 function w:OSPlus_ClearOverlayIntent()
  self.OverlayPendingAction=0;self.OverlayBackKind=0;self.OverlayPendingRevision=0
 end
 function goBack(source,revision)
  w.OverlayBackKind=source or w.ActiveKind;w.OverlayPendingRevision=revision or ctx.revision
  w.OverlayPendingAction=28;tick();assert(w.OverlayPendingAction==0)
 end
end
function personal(kind)
 ctx.canPersonal=true;ctx.host=true;ctx.pawnPath='world.pawn'
 own=snapshot.roster[1];own.token='target_1_4';own.team=1;own.ready=true
 w.ActiveKind=kind or 1;w.SessionRevision=ctx.revision;w.OverlayPendingAction=0
 w.publishes=0;w.consumed=0;swaps=0
 function w:OSPlus_ClearOverlayIntent()self.OverlayPendingAction=0;self.consumed=self.consumed+1 end
 function w:OSPlus_SetPersonal(level,team,minus,plus,swap,caption)
  self.publishes=self.publishes+1
  self.lv=level;self.team=team;self.minus=minus;self.plus=plus;self.swap=swap;self.caption=caption
 end
 function edit(which,revision)
  w.OverlayPendingAction=which;w.OverlayPendingRevision=revision or ctx.revision;tick()
  assert(w.OverlayPendingAction==0)
 end
 local setup=p.setupAction
 p.setupAction=function(action,token,value,revision)
  assert(w.OverlayPendingAction==0,'uncleared intent')
  setup(action,token,value,revision)
  if ctx.host then own.level=value end
 end
 p.swapTeam=function(revision,expected)
  assert(w.OverlayPendingAction==0 and revision==ctx.revision and own.team==expected)
  swaps=swaps+1
  if ctx.host then own.team=3-own.team end
 end
 tick()
end
'''

CASES = {
    'retry preview names the edited bot and refreshes only for new prompts or language':r'''
        function w:OSPlus_SetRetrySummary(text)self.summary=text end
        function w:OSPlus_SetRetryPending(value)self.confirm=value end
        snapshot.roster[2].characterName='Kai'
        local s={generation=3,retryChanges={count=3,{token='bot1',kind='wait',now=450,restored=300},{token='self',kind='position'}}}
        adapter:showRetry(w,false,6,s);adapter:showRetry(w,false,6,s)
        assert(w.confirm and snapshots==1 and w.summary=='Discard changes?  (+1)\nKai · Wait 450 to 300 ms\nYou · Position')
        adapter:showRetry(w,true,6,s);assert(w.summary:find('Kai · Espera 450 para 300 ms') and w.summary:find('Você · Posição'))
        s.generation=4;failSnapshot=true;adapter:showRetry(w,true,6,s)
        assert(w.confirm and w.summary=='')
        adapter:showRetry(w,true,nil);assert(not w.confirm)
    ''',
    'library Back unwinds confirmation then detail then original bot editor': """
      enableStudio();personal(3);backControls();action(7,'bot1');assert(w.ActiveKind==6)
      local levels=2;local calls=0;local forwarded={}
      adapter.presets={tick=function(_,widget,owner,rev,context,intent)
        if intent~=0 then forwarded[#forwarded+1]=intent;widget:OSPlus_ClearOverlayIntent() end
      end,back=function(_,widget,owner,rev,context,pt)
        assert(widget==w and owner==p and rev==4 and context==ctx and pt)
        calls=calls+1
        if levels==0 then return false end
        levels=levels-1;return true
      end}
      pt=true;w:OSPlus_Navigate(8);tick()
      for _,n in ipairs({35,40,32,33,34,31})do edit(n);assert(forwarded[#forwarded]==n)end
      goBack(6);goBack(8,3);blocked=true;goBack();blocked=false
      ctx.host=false;goBack();ctx.host=true
      w.OverlayPresetBusy=true;goBack();w.OverlayPresetBusy=false
      assert(w.ActiveKind==8 and calls==0)
      goBack();assert(w.ActiveKind==8 and calls==1)
      goBack();assert(w.ActiveKind==8 and calls==2)
      goBack();assert(w.ActiveKind==6 and calls==3)
      goBack();assert(w.ActiveKind==3 and not w.OverlayCanBack and #requests==0)
    """,
    'stale library row cannot mount the controller or modify a different page': """
      personal(3);backControls();enableScenario();p.captureBotLayout=function()error('unrequested capture')end
      w.OverlayPendingAction=35;w.OverlayPendingRevision=3;tick()
      assert(not adapter.presets and w.ActiveKind==3 and w.OverlayPendingAction==0 and #requests==0)
    """,
    'Back cancels bot striker without a selection or a personal change': """
      personal(3);integration(nil,true);backControls();bot();CONSUME(ctx,w)
      assert(w.ActiveKind==1 and w.caption=='Change striker · Training bot' and w.OverlayCanBack and marks.CD_Mako)
      goBack();CONSUME(ctx,w)
      assert(w.ActiveKind==3 and not w.OverlayCanBack and w.caption=='' and w.message=='')
      assert(not adapter:characterTarget() and not pending() and marks.CD_Era and not marks.CD_Mako)
      assert(ownChoices==0 and botChoices==0 and #requests==0)
      openPersonalCharacter();choose('CD_Dubu');assert(ownChoices==1 and botChoices==0)
    """,
    'Back retains selected bot and sequence index before returning to Setup': """
      enableStudio();personal(3);backControls();action(7,'bot1')
      assert(w.ActiveKind==6 and w.OverlayCanBack)
      selectedUI.selectedIndex=3;w.StudioDetailsOpen=true;bot()
      assert(w.ActiveKind==1 and w.caption=='Change striker · Mako')
      goBack();assert(w.ActiveKind==6 and selectedUI.token=='bot1' and selectedUI.selectedIndex==3 and w.OverlayCanBack)
      goBack();assert(w.ActiveKind==3 and not w.OverlayCanBack and #requests==0)
      goBack();assert(w.ActiveKind==3 and not w.OverlayCanBack)
    """,
    'Back from bot awakenings restores the inspector and personal equipment readback': """
      loadoutPicker();backControls();openLoadout();assert(w.OverlayCanBack)
      equip('TD_Haste',true);goBack();CONSUME(ctx,w)
      assert(w.ActiveKind==6 and not adapter:powerTarget() and w.caption=='' and inventory.TD_Haste)
      assert(not marks.TD_Big and not marks.TD_Haste and botEdits==1 and ownEdits==0)
      goBack();assert(w.ActiveKind==3 and not w.OverlayCanBack)
    """,
    'both Add Bot pickers cancel to their actual sources with localized team': """
      enableStudio();pt=true;personal(3);backControls();integration()
      action(8,'',1);assert(w.caption=='Adicionar bot · Time 1' and w.OverlayCanBack)
      goBack();assert(w.ActiveKind==3 and not w.OverlayCanBack and not adapter:spawnSelection())
      action(7,'bot1');pt=false;action(8,'',2);assert(w.caption=='Add bot · Team 2' and w.OverlayCanBack)
      goBack();assert(w.ActiveKind==6 and w.OverlayCanBack and not adapter:spawnSelection())
      assert(selectedUI.token=='bot1' and #spawnChoices==0 and #requests==0)
    """,
    'Back from Map and Saved honors their sources and leaves idle ticks untouched': """
      enableStudio();backControls();tick();w:OSPlus_Navigate(4);tick()
      for i=1,120 do tick()end
      assert(w.OverlayCanBack and backChanges==1);goBack();assert(w.ActiveKind==3 and not w.OverlayCanBack)
      w:OSPlus_Navigate(8);tick();goBack();assert(w.ActiveKind==3 and not w.OverlayCanBack)
      action(7,'bot1');w:OSPlus_Navigate(8);tick();goBack()
      assert(w.ActiveKind==6 and w.OverlayCanBack);goBack();assert(w.ActiveKind==3 and not w.OverlayCanBack)
    """,
    'Back cancels only unsent catalog clicks and never consumes a stale source or revision': """
      personal(3);backControls();integration();bot()
      goBack(2);goBack(1,3);blocked=true;goBack();blocked=false;w.PendingBusy=true;goBack()
      assert(w.ActiveKind==1 and adapter:characterTarget()=='bot1' and w.OverlayCanBack and cancels==0)
      function w:OSPlus_CancelPending()cancels=cancels+1;self.PendingReady=false;self.PendingBusy=false end
      w.PendingReady=true;w.PendingRevision=ctx.revision;w.PendingKind=1;w.PendingItemId='CD_Dubu';w.PendingEquipped=true
      goBack();CONSUME(ctx,w)
      assert(w.ActiveKind==3 and not w.OverlayCanBack and cancels==1 and not pending() and botChoices==0 and ownChoices==0)
    """,
    'confirmed replacement returns to Bots and Back skips the committed picker': """
      personal(3);backControls();integration();bot();choose('CD_Dubu')
      snapshot.roster[2].characterId='CD_Dubu';CONSUME(ctx,w)
      assert(w.ActiveKind==6 and w.OverlayCanBack and botSelections[1]=='bot1' and not pending())
      goBack();assert(w.ActiveKind==3 and not adapter:characterTarget() and not w.OverlayCanBack and botChoices==1)
    """,
    'direct HUD entry and X each retire nested return paths': """
      personal(3);backControls();integration();bot();openPersonalCharacter();tick()
      assert(w.ActiveKind==1 and not adapter:characterTarget() and not w.OverlayCanBack)
      w:OSPlus_Open(3);tick();bot();assert(w.OverlayCanBack)
      w.IsOpen=false;w.OverlayCanBack=false;tick();w:OSPlus_Open(6);tick()
      assert(not w.OverlayCanBack and not adapter:characterTarget() and #requests==0)
    """,
    'Back through a drill cancels the template without starting or releasing setup': """
      drillFlow();backControls();w:OSPlus_Open(3);pump();overlay(10);overlay(11)
      assert(w.ActiveKind==1 and w.OverlayCanBack and adapter:spawnTemplate()==1)
      goBack();assert(w.ActiveKind==7 and w.OverlayCanBack and not adapter:spawnTemplate())
      goBack();assert(w.ActiveKind==3 and not w.OverlayCanBack and scenario.paused and #scenarioRequests==1)
      assert(preparations==0 and #requests==0 and #edits==0)
    """,
    'cancelling drill placement returns to the drill list without a second setup request': """
      drillFlow();backControls();beginDrill(3);w.BotPlacing=false;pump()
      assert(w.ActiveKind==7 and not w.OverlayCanBack and scenario.paused and #scenarioRequests==1)
      assert(cancelled==1 and not selectedUI.spawn and not adapter:spawnSelection() and #requests==0)
    """,
    'cancelling a floor placement returns to Setup when Add Bot began there': """
      spawnFlow();backControls();w.ActiveKind=3;beginJuliette();w.BotPlacing=false;pump()
      assert(w.ActiveKind==3 and not w.OverlayCanBack and cancelled==1 and not selectedUI.spawn)
      assert(#requests==0 and not adapter:spawnSelection())
    """,
    'a rejected placement returns to setup and keeps its localized reason until the next action': """
      spawnFlow();backControls();w.ActiveKind=3;beginJuliette()
      p.botRuleAction=function()error('party_practice.lua:2821: Invalid bot placement',0)end
      floorClick();pump();pump()
      assert(w.ActiveKind==3 and cancelled==1 and #requests==0 and not selectedUI.spawn)
      assert(w.message=='Choose a point on the arena floor.',tostring(w.message))
      action(8,'',2);assert(w.ActiveKind==1 and not w.message:find('arena floor'))
    """,
    'drill placement failure keeps the localized reason with the original drill list': """
      drillFlow();backControls();beginDrill(3);pt=true
      p.botRuleAction=function()error('party_practice.lua:2791: Practice supports up to six bots and twelve participants',0)end
      floorClick();pump();pump()
      assert(w.ActiveKind==7 and not selectedUI.spawn and not selectedUI.operation and #requests==0)
      assert(w.message=='Limite atingido. Remova um bot para abrir espaço.',tostring(w.message))
    """,
    'successful placement keeps the new editor and Back goes straight to Setup': """
      spawnFlow();backControls();w.ActiveKind=3;beginJuliette();floorClick();finishSpawn()
      assert(w.ActiveKind==6 and w.OverlayCanBack and selectedUI.token=='new')
      goBack();assert(w.ActiveKind==3 and not w.OverlayCanBack and #requests==1)
    """,
    'own native token only, both pages and no idle roster reads': '''
      personal();assert(w.lv==4 and w.team==1 and w.minus and w.plus and w.swap and w.caption=='')
      for i=1,120 do tick()end;assert(snapshots==1 and w.publishes==1)
      edit(26);assert(w.lv==5 and #requests==1 and requests[1].action==1 and requests[1].token==own.token and requests[1].revision==4)
      w.ActiveKind=2;tick();edit(25);assert(w.lv==4 and #requests==2)
      edit(27);assert(w.team==2 and swaps==1 and w.consumed==3)
      generation=generation+1;own.level=8;own.team=1;tick();assert(w.team==1 and w.lv==8)
    ''',
    'level bounds include zero and refuse forged values': '''
      personal(2);own.minLevel=0;own.level=0;generation=generation+1;tick()
      assert(not w.minus and w.plus and w.lv==0);edit(25);assert(#requests==0)
      own.level=10;generation=generation+1;tick();assert(not w.plus and w.minus);edit(26);assert(#requests==0)
      own.maxLevel=101;generation=generation+1;tick();assert(not w.plus and not w.minus and not w.swap)
    ''',
    'guest updates wait for owner acknowledgement without polling': '''
      personal();ctx.host=false;ctx.canManageShared=false;ctx.setupHeld=true;edit(26)
      assert(w.lv==4 and not w.plus and not w.swap and #requests==1)
      local old=snapshots;for i=1,120 do tick()end;assert(snapshots==old)
      edit(26);edit(27);assert(#requests==1 and swaps==0)
      generation=generation+1;own.level=5;tick();assert(w.lv==5 and w.swap)
      edit(27);assert(swaps==1 and w.team==1 and not w.swap)
      ctx.requestRejected=true;tick();assert(w.team==1 and w.swap and w.message:find('declined'))
    ''',
    'blocked and pending input, stale session, pawn or token cannot change a player': '''
      personal();blocked=true;edit(26);blocked=false;tick()
      edit(25,3);ctx.pawnPath='other';edit(26);own.token='another';edit(26)
      own.team=2;edit(27);own.level=5;edit(25);own.canEdit=false;edit(27)
      own.canEdit=true;generation=generation+1;tick();w.PendingBusy=true;edit(26)
      w.PendingBusy=false;w.OpenRequestReady=true;edit(26)
      w.OpenRequestReady=false;w.IsOpen=false;edit(27)
      assert(#requests==0 and swaps==0 and w.consumed==10)
    ''',
    'bot draft captions arrive in the first frame and do not authorize personal actions': '''
      personal();integration();local navigate=w.OSPlus_Navigate
      function w:OSPlus_Navigate(kind)
       if kind==1 then assert(self.caption~='' and not self.swap and not self.plus) end
       navigate(self,kind)
      end
      local open=w.OSPlus_Open
      function w:OSPlus_Open(kind)
       if kind==1 then assert(self.caption=='') end
       open(self,kind)
      end
      w.ActiveKind=3;bot()
      assert(w.caption=='Change striker · Training bot' and not w.plus and not w.swap)
      blocked=true;edit(25);assert(w.caption=='Change striker · Training bot');blocked=false;edit(27)
      openPersonalCharacter();assert(w.caption=='' and w.lv==4 and w.swap and not adapter:characterTarget())
      w.ActiveKind=3;action(8,'',2);assert(w.caption=='Add bot · Team 2' and not w.plus and not w.swap)
      pt=true;blocked=true;tick();assert(w.caption=='Adicionar bot · Time 2');blocked=false
      w.ActiveKind=2;edit(26);assert(#requests==0 and swaps==0 and w.caption=='')
    ''',
    'a missing or duplicate owner fails closed and native generation allows recovery': '''
      personal();snapshot.roster[2].isLocal=true;edit(25);assert(not w.plus and not w.minus and not w.swap)
      snapshot.roster[2].isLocal=false;own.isLocal=false;edit(26);assert(not w.plus and #requests==0)
      own.isLocal=true;generation=generation+1;tick();assert(w.swap and w.plus)
      failSnapshot=true;edit(26);assert(not w.plus and #requests==0 and #logs==1)
      failSnapshot=false;generation=generation+1;tick();assert(w.plus)
    ''',
    'reentrant dispatch is consumed once and rejected provider leaves prior readback': '''
      personal();local inner=p.swapTeam;p.swapTeam=function(...)edit(27);inner(...)end
      edit(27);assert(swaps==1 and w.team==2 and w.consumed==2)
      failAction=true;edit(25);assert(w.lv==4 and w.plus and w.message:find('right now') and #requests==0)
    ''',
    'visibility, localization and editability follow native state without erasing the local team': '''
      personal();local count=w.publishes;pt=true;tick();assert(w.publishes==count+1)
      snapshot.pending=true;generation=generation+1;tick();assert(w.team==1 and w.lv==4 and not w.plus and not w.swap)
      edit(25);edit(27);assert(#requests==0 and swaps==0)
      snapshot.pending=false;generation=generation+1;tick();assert(w.plus)
      ctx.canPersonal=false;edit(27);assert(swaps==0 and not w.plus)
      w.ActiveKind=3;bot();assert(w.caption~='')
      w.IsOpen=false;tick();assert(w.caption=='' and not w.plus)
    ''',
    'transition during callback cannot publish into the replacement screen': '''
      personal();local count=w.publishes
      p.swapTeam=function()w.SessionRevision=5 end;edit(27)
      assert(w.publishes==count and w.consumed==1)
      ctx.revision=5;tick();assert(w.publishes==count+1)
      w.SessionRevision=6;edit(26);assert(#requests==0)
    ''',
    **{f'overlay drill {id} configures only the delayed spawn and supports Undo': 'id='+str(id)+r'''
       drillFlow();delayedSpawn(id);resumeSetup();finishSpawn()
       assert(not selectedUI.operation and selectedUI.token=='new' and w.recipeToken=='new')
       assert(w.studioDetail.token=='new' and w.studioRows[1].selected and not w.studioRows[0].selected)
       assert(#edits==1 and edits[1]==1 and #logs==0)
       local rule=recipes.new;local step=rule.steps[1]
       assert(rule.trigger==({3,4,2})[id] and #rule.steps==1 and step.action_slot==(id==3 and 3 or 1))
       assert(step.target_kind=='participant' and step.target_token=='self')
       generation=generation+1;for i=1,20 do pump()end
       assert(#edits==1 and #requests==1 and #scenarioRequests==1)
       if id==3 then
         assert(rule.triggerSlot==0 and rule.reactionMs==500 and rule.delay==.5 and not rule.ai)
       else
         assert(w.behavior[1]==id and w.behavior[2]==(id==1 and 0 or 125))
         assert(w.stepCount==0 and not w.editor[7])
         sequenceAction(16) -- the original editable one-shot exercise
       end
       assert(w.editor[7] and w.stepCount==1 and w.stepAim=='Toward me')
       assert(w.stepLabel==(id==3 and 'Primary' or 'Strike') and #scenarioRequests==1)
       undo();assert(#edits==(id==3 and 2 or 3) and edits[#edits]==12 and w.stepCount==0 and not w.editor[7])
       pump();assert(not recipes.new and not selectedUI.triggerDrafts.new and selectedUI.token=='new')
    ''' for id in (1,2,3)},
    'drill picker carries compact placement advice in the selected language': r"""
       drillFlow();overlay(10);overlay(11)
       assert(w.message:find("clear lane") and w.overlay[10]:find("Strike rally") and w.overlay[10]:find("Team 2"))
       w.IsOpen=false;pump();pt=true;overlay(10);overlay(13)
       assert(w.message:find("toque único") and w.overlay[10]:find("Esquiva") and w.overlay[10]:find("time 2"))
       assert(#scenarioRequests==1 and #requests==0)
    """,
    'host refusing edit leaves drill browser open with no placement or spawn': r"""
       drillFlow();overlay(10)
       p.scenarioAction=function()return false,"Practice setup is busy" end
       overlay(11)
       assert(w.IsOpen and w.ActiveKind==7 and not scenario.paused and not adapter:spawnSelection())
       assert(not selectedUI.spawn and #requests==0 and #edits==0)
    """,
    'closing the inspector finishes a delayed drill before field Start without reopening': r'''
       drillFlow();delayedSpawn(1);w:OSPlus_Close(true);pump()
       local rendered,sampled=studioBegins,snapshots
       for i=1,10 do pump()end
       assert(w.StudioWaiting and menuBusy(w) and selectedUI.operation and snapshots==sampled)
       resumeSetup();finishSpawn()
       assert(not w.IsOpen and not menuBusy(w) and not selectedUI.operation and studioBegins==rendered)
       assert(#edits==1 and recipes.new.ai==1 and w.overlay[4] and not w.overlay[7])
       onScenario=function(kind)assert(kind=='start' and recipes.new.ai==1);pause(false)end
       overlay(2);assert(#scenarioRequests==2 and not scenario.paused and #logs==0)
    ''',
    **{f'a stale field {name} cannot overtake the delayed drill': f'actionId={actionId};'+r'''
       drillFlow();delayedSpawn(2);w:OSPlus_Close(true);pump();resumeSetup()
       w.OverlayPendingAction=actionId;w.OverlayPendingRevision=ctx.revision
       finishSpawn();pump()
       assert(not w.IsOpen and not menuBusy(w) and #scenarioRequests==1 and scenario.paused)
       assert(not selectedUI.operation and #edits==1 and recipes.new.ai==2 and #logs==0)
    ''' for name,actionId in [('Start',2),('Retry',3)]},
    'a hidden drill survives native input interruption and reopens with one editable recipe': r'''
       drillFlow();delayedSpawn(3);blocked=true;w:OSPlus_Close(true);pump();resumeSetup();finishSpawn()
       assert(#edits==0 and w.StudioWaiting)
       blocked=false;pump();pump()
       assert(not w.IsOpen and not w.StudioWaiting and #edits==1 and recipes.new.trigger==2)
       w:OSPlus_Open(6);pump();pump()
       assert(#edits==1 and w.recipeToken=='new' and #scenarioRequests==1 and w.editor[7])
       undo();assert(not recipes.new and #edits==2 and edits[2]==12)
    ''',
    'a rejected hidden drill reports its reason on the field until the next interaction': r'''
       drillFlow();delayedSpawn(3);w:OSPlus_Close(true);pump();resumeSetup();rejectRecipe=true;finishSpawn()
       for i=1,4 do pump()end
       assert(not selectedUI.operation and not w.StudioWaiting and not w.IsOpen and not recipes.new)
       assert(#edits==1 and #logs==1 and w.overlay[10]:find('single press'))
       w:OSPlus_Open(6);pump();assert(w.recipeToken=='new' and not w.overlay[10]:find('single press') and #edits==1)
    ''',
    'a closed drill never applies after travel': r'''
       drillFlow();delayedSpawn(2);w:OSPlus_Close(true);pump()
       ctx.revision=5;w.SessionRevision=5;resumeSetup();finishSpawn();pump()
       assert(not w.StudioWaiting and not selectedUI.operation and not w.IsOpen and #edits==0 and #logs==0)
    ''',
    'a closed drill ignores an unrelated completed spawn': r'''
       drillFlow();delayedSpawn(2);w:OSPlus_Close(true);pump();resumeSetup()
       snapshot.pending=false;ctx.canManageShared=true;snapshot.newBotToken='bot1';snapshot.status='Bot ready'
       generation=generation+1;pump();pump()
       assert(not selectedUI.operation and not w.StudioWaiting and not w.IsOpen and #edits==0 and #logs==0)
       assert(w.overlay[10]:find('Check the roster'))
    ''',
    'placement cancellation retires the template without leaving a character request': r'''
       drillFlow();beginDrill(3);w.BotPlacing=false;pump();pump()
       assert(not selectedUI.spawn and not selectedUI.operation and not adapter:spawnTemplate())
       assert(cancelled==1 and #edits==0 and #requests==0 and ownChoices==0 and botChoices==0)
    ''',
    'a rejected template leaves the new bot editable and reports why without retrying': r'''
       drillFlow();delayedSpawn(3);resumeSetup();rejectRecipe=true;pt=true;finishSpawn();pump()
       assert(not selectedUI.operation and selectedUI.token=='new' and w.stepCount==0)
       assert(w.overlay[10]:find('Bot adicionado.') and w.overlay[10]:find('segurar e soltar'))
       assert(#edits==1 and #logs==1 and not recipes.new and not selectedUI.histories.new)
    ''',
    'rejected Primary feedback clears when the host begins a new edit': r"""
       drillFlow();delayedSpawn(3);resumeSetup();rejectRecipe=true;finishSpawn();pump()
       assert(w.overlay[10]:find("single press") and not recipes.new)
       rejectRecipe=false;sequenceAction(3);pump()
       assert(recipes.new and w.stepCount==1 and not w.overlay[10]:find("single press"))
    """,
    'closing a rejected drill does not leave a stale error in the HUD': r"""
       drillFlow();delayedSpawn(3);resumeSetup();rejectRecipe=true;finishSpawn();pump()
       assert(w.overlay[10]:find("single press") and not recipes.new)
       w.IsOpen=false;pump()
       assert(not w.overlay[10]:find("single press") and not selectedUI.operation and not recipes.new)
    """,
    'fail closed if host pause is missing after spawn, keep bot editable, never replay intent': r'''
       -- Defensive case. The production coordinator normally reacquires the
       -- pause within progressBotSpawn, before publishing the new roster.
       drillFlow();delayedSpawn(2);scenario.busy=false;scenario.canEdit=true;finishSpawn();pump()
       assert(not selectedUI.operation and selectedUI.token=='new' and w.studioDetail.editable)
       assert(w.stepCount==0 and w.editor[6] and not w.editor[7] and #edits==0)
       assert(w.overlay[10]=='Bot added. Pause practice to set up the bot.')
       resumeSetup();generation=generation+1;pump();pump()
       assert(w.recipeToken=='new' and w.editor[6] and #edits==0 and #logs==0)
    ''',
    'a blocked spawn point never converts a partially placed bot to a drill': r'''
       drillFlow();delayedSpawn(1);resumeSetup();blocked=true;finishSpawn()
       snapshot.status='Bot spawned, but placement was blocked. Use Place Bot to choose a clear position.'
       blocked=false;pump();pump()
       assert(not selectedUI.operation and selectedUI.token=='new' and w.studioDetail.editable)
       assert(w.spawnStatus==snapshot.status and #edits==0 and #logs==0 and w.stepCount==0)
    ''',
    'no free slot or guest may begin a template spawn': r'''
       drillFlow();overlay(10);snapshot.canSpawnBots=false;overlay(11)
       assert(w.ActiveKind==7 and w.overlay[10]:find('No free bot slot') and #scenarioRequests==0)
       snapshot.canSpawnBots=true;ctx.host=false;ctx.canManageShared=false;overlay(13)
       assert(not adapter:spawnTemplate() and #scenarioRequests==0 and #requests==0)
    ''',
    'repeated native bot labels reserve the user choice and retain distinct identities': r'''
      enableStudio()
      for i=2,4 do snapshot.roster[i+1]={token='bot'..i,name='Native '..i,characterName='Mako',level=5,maxLevel=10,isBot=true,canEdit=true,team=2}end
      snapshot.roster[4].customName='Mako 2';tick()
      assert(w.studioRows[0].shortName=='Mako' and w.studioRows[1].shortName=='Mako 3')
      assert(w.studioRows[2].shortName=='Mako 2' and w.studioRows[3].shortName=='Mako 4')
      assert(w.studioRows[2].name=='Native 3' and w.studioRows[2].token=='bot3')
    ''',
    'leaving practice discards operation state and clears the old busy banner':r'''
      spawnFlow();beginJuliette();floorClick()
      ctx.revision=5;snapshot.pending=false;ctx.canManageShared=true;pump()
      assert(not selectedUI.operation and w.pending=='' and selectedUI.token=='bot1' and #requests==1)
    ''',
    'actual picker and both UI adapters never leave Studio during Juliette placement or delayed receipt': r'''
      spawnFlow();beginJuliette();floorClick()
      assert(w.ActiveKind==6 and w.pending=='Adding Juliette…' and #requests==1 and not w.spawnId)
      floorClick();for i=1,10 do pump()end
      assert(not selectedUI.token and #requests==1 and #pages==2 and pages[1]==1 and pages[2]==6)
      finishSpawn();assert(not selectedUI.operation and w.pending=='' and w.shownToken=='new' and w.studioDetail.token=='new')
      assert(#pages==2 and w.ActiveKind==6 and #requests==1 and cancelled==0 and ownChoices==0)
    ''',
    'Studio restores the only removed bot under its new actor token and retires Undo': r'''
      spawnFlow();ctx.host=true;ctx.setupHeld=true;w.SessionRevision=ctx.revision
      local removed,prior
      function w:OSPlus_SetStudioUndoRemoval(token,name,enabled)self.undo={token=token,name=name,enabled=enabled}end
      local read=p.botRuleSnapshot
      p.botRuleSnapshot=function(token)
        local bot=read(token);bot.canRemove=true;return bot
      end
      p.botRuleAction=function(kind,token,rule,revision)
        assert(kind==8 and token=='bot1' and revision==4)
        generation=generation+1;snapshot.pending=true;ctx.canManageShared=false
      end
      p.removalUndo=function()return removed end
      p.undoRemoval=function(revision,token)
        assert(token=='bot1' and revision==4 and removed.enabled)
        generation=generation+1;snapshot.pending=true;ctx.canManageShared=false
        return true
      end
      pump();assert(selectedUI.token=='bot1' and w.undo.token=='')
      w.BotPendingRevision=4;w.BotPendingToken='bot1';w.BotPendingAction=8;pump();pump()
      assert(not selectedUI.token and selectedUI.operation.kind==8 and w.StudioWaiting)
      prior=table.remove(snapshot.roster,2);snapshot.pending=false;ctx.canManageShared=true
      removed={token='bot1',name='Mako',enabled=true};snapshot.status='Bot removed';generation=generation+1;pump()
      assert(w.undo.enabled and w.undo.name=='Mako' and not next(w.studioRows) and not selectedUI.operation)
      w.BotPendingAction=14;pump();pump()
      assert(w.StudioWaiting and selectedUI.operation.kind==14 and not w.undo.enabled)
      snapshot.pending=false;ctx.canManageShared=true;snapshot.status='Bot ready';removed=nil
      prior.token='restored';snapshot.newBotToken=prior.token;snapshot.roster[2]=prior;generation=generation+1;pump()
      assert(selectedUI.token=='restored' and not selectedUI.operation and not w.StudioWaiting)
      assert(w.undo.token=='' and w.studioDetail.token=='restored' and w.shownToken=='restored')
    ''',
    'first bot arriving between UI callbacks does not leave stale waiting or steal focus': r'''
      spawnFlow();table.remove(snapshot.roster,2);beginJuliette();floorClick();finishSpawn()
      assert(w.ActiveKind==6 and #pages==2 and w.pending=='' and w.studioDetail.token=='new' and not selectedUI.operation)
      assert(w.studioRows[0].shortName=='Juliette' and w.studioRows[0].team==2 and #requests==1)
    ''',
    'cancel after catalog selection restores prior bot with zero requests':r'''
      spawnFlow();beginJuliette();w.BotPlacing=false;pump();pump()
      assert(w.ActiveKind==6 and w.shownToken=='bot1' and cancelled==1 and #requests==0 and not selectedUI.operation)
      assert(w.studioDetail.token=='bot1' and #pages==2)
    ''',
    'scene participant begin only publishes preview and retains scalar receipt': "enableScenePlacement();action(10,'self');assert(#sceneContexts==1 and #scenePlaces==0 and w.BotPlacing and w.scenePreview.actor==sceneActor and w.scenePreview.data==sceneData and w.sceneBegin.kind==12 and adapter.scenePlacement.receipt==1);for _,value in pairs(adapter.scenePlacement)do assert(type(value)~='table' and type(value)~='userdata')end",
    'scene Core begin normalizes target and clears character portrait': "enableScenePlacement();action(11,'');assert(sceneContexts[1].token=='core' and w.sceneBegin.kind==13 and w.sceneBegin.token=='core' and w.scenePreview.data==nil and w.scenePreview.radius==25 and #scenePlaces==0)",
    'scene confirm sends exact point and retained receipt once': "enableScenePlacement();action(10,'self');confirmScene(12,'self',10,20,30);tick();local call=scenePlaces[1];assert(#scenePlaces==1 and sceneClears==1 and call.kind==12 and call.token=='self' and call.point.x==10 and call.point.y==20 and call.point.z==30 and call.point.receipt==1 and call.revision==4 and adapter.scenePlacement==nil and w.IsOpen)",
    'scene Core confirmation is routed before bot controls on secondary setup': "enableScenePlacement();action(11,'core');confirmScene(13,'core');assert(#scenePlaces==1 and scenePlaces[1].kind==13 and w.BotPendingAction==0 and w.ActiveKind==3)",
    'scene placement is scoped to setup and bot inspector pages': "enableScenePlacement();w.ActiveKind=6;action(10,'bot1');confirmScene(12,'bot1');assert(#scenePlaces==1);w.ActiveKind=1;action(10,'self');assert(#sceneContexts==1)",
    'scene cancel expires receipt and rejects late confirmation without overwriting saved scene': "enableScenePlacement();enableScenario();scenario.canRetry=true;scenario.status='Setup saved';action(10,'self');w.BotPlacing=false;for i=1,20 do tick()end;confirmScene(12,'self');assert(#scenePlaces==0 and #scenarioRequests==0 and scenario.status=='Setup saved' and adapter.scenePlacement==nil)",
    'scene next begin replaces receipt and refuses previous target confirmation': "enableScenePlacement();action(10,'self');w.BotPlacing=false;action(11,'');confirmScene(12,'self');assert(#scenePlaces==0 and adapter.scenePlacement==nil and sceneClears==1 and #logs==1)",
    'scene closes and page changes discard pending receipt': "enableScenePlacement();action(10,'self');w.IsOpen=false;tick();w.IsOpen=true;confirmScene(12,'self');assert(#scenePlaces==0 and adapter.scenePlacement==nil);action(10,'self');w.ActiveKind=2;tick();w.ActiveKind=3;confirmScene(12,'self');assert(#scenePlaces==0 and #logs==2)",
    'scene world replacement consumes old confirmation without moving replacement actor': "enableScenePlacement();action(10,'self');ctx.world={GetAddress=function()return 'world2'end};confirmScene(12,'self');assert(#scenePlaces==0 and sceneClears==1 and adapter.scenePlacement==nil and #logs==1)",
    'scene stale revision blocked input and lost host authority are consumed without mutation': "enableScenePlacement();action(10,'self');confirmScene(12,'self',1,2,3,3);action(10,'self');blocked=true;confirmScene(12,'self');blocked=false;action(10,'self');ctx.canManageShared=false;confirmScene(12,'self');assert(#scenePlaces==0 and sceneClears==3 and adapter.scenePlacement==nil)",
    'scene forged target kind or nonfinite point never reaches domain': "enableScenePlacement();action(10,'self');confirmScene(12,'bot1');action(10,'self');confirmScene(13,'self');action(10,'self');confirmScene(12,'self',math.huge);assert(#scenePlaces==0 and sceneClears==3 and #logs==3)",
    'scene guest cannot begin placement and missing context does not retain draft': "enableScenePlacement();ctx.canManageShared=false;action(10,'self');assert(#sceneContexts==0 and adapter.scenePlacement==nil);ctx.canManageShared=true;failSceneBegin=true;action(11,'');assert(adapter.scenePlacement==nil and #scenePlaces==0)",
    'scene rejected native begin cannot retain a confirmable receipt': "enableScenePlacement();refuseSceneBegin=true;action(10,'self');assert(adapter.scenePlacement==nil and #scenePlaces==0);confirmScene(12,'self');assert(#scenePlaces==0)",
    'scene collision failure keeps editor open and shows concise localized guidance': "enableScenePlacement();action(10,'self');failScenePlace='private.lua:10: placement blocked by collision';confirmScene(12,'self');assert(#scenePlaces==0 and w.IsOpen and w.message=='Position blocked. Choose a clear area.' and logs[1]:find('private.lua',1,true));pt=true;action(10,'self');confirmScene(12,'self');assert(w.message=='Posição bloqueada. Escolha uma área livre.')",
    'scene actor replacement refusal never exposes raw domain diagnostics': "enableScenePlacement();action(11,'');failScenePlace='private.lua:27: Core actor identity changed';confirmScene(13,'core');assert(#scenePlaces==0 and w.message=='Placement unavailable. Select the player or Core again.' and not w.message:find('private.lua',1,true))",
    'scene adapter leaves unrelated bot intent untouched': "enableScenePlacement();action(10,'self');w.BotPendingAction=4;tick();assert(w.BotPendingAction==4 and sceneClears==0 and #scenePlaces==0)",
    'studio selects first bot and publishes native identity and exact level bounds': "enableStudio();snapshot.roster[2].minLevel=0;snapshot.roster[2].maxLevel=20;tick();local d=w.studioDetail;assert(studioSelections==1 and selectedUI.token=='bot1' and w.studioRows[0].selected and not w.studioRows[1] and d.token=='bot1' and d.character=='Mako' and d.team==2 and d.level==5 and d.minimum==0 and d.maximum==20 and d.data==snapshot.roster[2].characterData and d.editable)",
    'studio unchanged ticks do not scan or republish roster': "enableStudio();tick();for i=1,100 do tick()end;assert(snapshots==1 and studioBegins==1 and studioAdds==1 and studioDetails==1 and studioSelections==1)",
    'studio selection follows bot owner even without setup generation change': "enableStudio();snapshot.roster[3]={token='bot2',name='Second Mako',characterId='CD_Mako',level=6,minLevel=1,maxLevel=10,isBot=true,canEdit=true,team=1};tick();selectedUI:select('bot2');tick();assert(snapshots==2 and not w.studioRows[0].selected and w.studioRows[1].selected and w.studioDetail.token=='bot2' and w.studioDetail.team==1);tick();assert(snapshots==2 and studioBegins==2)",
    'studio selects asynchronous new bot once without hijacking arena page': "enableStudio();tick();snapshot.roster[3]={token='bot2',name='New bot',characterId='CD_Dubu',level=6,minLevel=1,maxLevel=10,isBot=true,canEdit=true,team=1};snapshot.newBotToken='bot2';generation=2;tick();assert(selectedUI.token=='bot2' and w.ActiveKind==3 and w.studioDetail.token=='bot2');selectedUI:select('bot1');tick();generation=3;tick();assert(selectedUI.token=='bot1' and w.studioDetail.token=='bot1')",
    'studio waits for asynchronous new bot readiness before selecting it': "enableStudio();w.ActiveKind=6;snapshot.newBotToken='bot1';snapshot.pending=true;tick();assert(selectedUI.token==nil and w.studioDetail==nil);snapshot.pending=false;generation=2;tick();assert(selectedUI.token=='bot1' and w.ActiveKind==6 and w.studioDetail.token=='bot1')",
    'studio labels separate native character and custom name from roster tooltip': r'''
      enableStudio();tick()
      assert(w.studioRows[0].shortName=='Mako' and w.studioRows[0].team==2 and w.studioRows[0].level==5)
      snapshot.roster[2].customName='Goalie';generation=2;tick()
      assert(w.studioRows[0].shortName=='Goalie' and w.studioRows[0].name=='Training bot')
    ''',
    'studio busy state blocks stale selection and follows the new token after reopening': r'''
      enableStudio();w.ActiveKind=6;tick();selectedUI.token=nil;selectedUI.operation={kind=6,token='bot1',message='Adding Juliette…'}
      snapshot.pending=true;ctx.canManageShared=false;generation=2;action(7,'bot1')
      assert(w.pending=='Adding Juliette…' and selectedUI.token==nil and w.studioDetail==nil)
      w.IsOpen=false;tick();assert(w.pending=='' and selectedUI.operation)
      w.IsOpen=true;tick();assert(w.pending=='Adding Juliette…' and selectedUI.token==nil)
      snapshot.roster[3]={token='bot2',name='Juliette',characterName='Juliette',level=1,maxLevel=10,isBot=true,canEdit=true,team=2}
      snapshot.newBotToken='bot2';snapshot.pending=false;ctx.canManageShared=true;generation=3;tick()
      assert(w.ActiveKind==6 and selectedUI.token=='bot2' and w.pending=='' and not selectedUI.operation and w.studioDetail.editable)
    ''',
    'failed spawn recovers prior bot and safe localized feedback even on same-frame refusal': r'''
      enableStudio();w.ActiveKind=6;pt=true;snapshot.roster[3]={token='bot2',name='Juliette',level=1,maxLevel=10,isBot=true,canEdit=true,team=2}
      tick();selectedUI.token=nil;selectedUI.operation={kind=11,token='bot2',message='…'}
      snapshot.status='Bot assets could not be prepared. Try again.';generation=2;tick()
      assert(w.pending=='' and w.ActiveKind==6 and selectedUI.token=='bot2' and w.message:find('preparar o personagem',1,true))
    ''',
    'studio discards removed bot history only after confirmed removal': r'''
      enableStudio();w.ActiveKind=6;tick();selectedUI.histories={bot1={}};selectedUI.historyKeys={bot1='v1'};selectedUI.selectionByBot={bot1=3}
      selectedUI.triggerDrafts={bot1={trigger=3},bot2={trigger=4}}
      selectedUI.token=nil;selectedUI.operation={kind=8,token='bot1',message='Removing bot…'}
      snapshot.pending=true;generation=2;tick();assert(selectedUI.histories.bot1 and selectedUI.selectionByBot.bot1==3 and selectedUI.triggerDrafts.bot1.trigger==3)
      snapshot.pending=false;snapshot.status='Bot removal failed. Leave Practice before trying again.';generation=3;tick()
      assert(selectedUI.token=='bot1' and selectedUI.histories.bot1 and selectedUI.historyKeys.bot1=='v1' and selectedUI.selectionByBot.bot1==3)
      assert(selectedUI.triggerDrafts.bot1.trigger==3)
      selectedUI.token=nil;selectedUI.operation={kind=8,token='bot1',message='Removing bot…'}
      table.remove(snapshot.roster,2);snapshot.status='Bot removed';generation=4;tick()
      assert(not selectedUI.operation and not selectedUI.histories.bot1 and not selectedUI.historyKeys.bot1 and not selectedUI.selectionByBot.bot1)
      assert(not selectedUI.triggerDrafts.bot1 and selectedUI.triggerDrafts.bot2.trigger==4)
    ''',
    'studio picker emits existing exact-token selection without gameplay mutation': "enableStudio();tick();snapshot.roster[3]={token='bot2',name='Second bot',characterId='CD_Dubu',level=6,minLevel=1,maxLevel=10,isBot=true,canEdit=true,team=1};action(7,'bot2');assert(selectedUI.token=='bot2' and w.ActiveKind==6 and w.studioDetail.token=='bot2' and #requests==0)",
    'studio details retain existing character and level action routes': "enableStudio();tick();action(1,'bot1',7);assert(#requests==1 and requests[1].action==1 and requests[1].token=='bot1' and requests[1].value==7);action(6,'bot1');assert(adapter:characterTarget()=='bot1' and w.ActiveKind==1 and #requests==1)",
    'studio missing portrait keeps label and details then refreshes on readiness': "enableStudio();snapshot.roster[2].characterData=nil;snapshot.roster[2].ready=false;tick();assert(w.studioRows[0].name=='Training bot' and w.studioRows[0].data==nil and w.studioDetail.character=='Mako' and not w.studioDetail.editable);snapshot.roster[2].characterData={native='Mako'};snapshot.roster[2].ready=true;generation=2;tick();assert(w.studioRows[0].data==snapshot.roster[2].characterData and w.studioDetail.editable and studioBegins==2)",
    'studio does not select another bot while placement spawn draft is active': "enableStudio();selectedUI.spawn={id='CD_Kai'};tick();assert(selectedUI.token==nil and studioSelections==0 and not w.studioRows[0].selected and w.studioDetail==nil)",
    'studio replacement selects remaining bot and clears removed pooled slots': "enableStudio();snapshot.roster[3]={token='bot2',name='Second bot',characterId='CD_Dubu',level=6,minLevel=1,maxLevel=10,isBot=true,canEdit=true};tick();table.remove(snapshot.roster,2);generation=2;tick();assert(selectedUI.token=='bot2' and w.studioRows[0].token=='bot2' and w.studioRows[1]==nil and w.studioDetail.token=='bot2');table.remove(snapshot.roster,2);generation=3;tick();assert(next(w.studioRows)==nil and w.studioDetail==nil)",
    'studio guest can inspect selection but cannot edit shared bot details': "enableStudio();ctx.canManageShared=false;snapshot.canManageShared=false;tick();assert(w.studioRows[0].selected and not w.studioDetail.editable and #requests==0)",
    'studio pending ownership or readiness removes detail edit permission': "enableStudio();tick();snapshot.pending=true;generation=2;tick();assert(not w.studioDetail.editable);snapshot.pending=false;snapshot.roster[2].canEdit=false;generation=3;tick();assert(not w.studioDetail.editable)",
    'studio unrelated status generation does not republish unchanged rows': "enableStudio();tick();snapshot.status='Bot ready';generation=2;tick();assert(snapshots==2 and studioBegins==1 and studioDetails==1)",
    'studio failed publication retries full exact roster without success cache': "enableStudio();failStudio=0;assert(not pcall(tick));failStudio=nil;tick();assert(studioBegins==2 and w.studioRows[0].token=='bot1' and w.studioDetail.token=='bot1');tick();assert(studioBegins==2)",
    'studio six bot picker excludes human rows and keeps names distinct': "enableStudio();for i=2,6 do snapshot.roster[i+1]={token='bot'..i,name='Mako '..i,characterId='CD_Mako',level=i,minLevel=1,maxLevel=10,isBot=true,canEdit=true,team=1}end;tick();assert(studioAdds==6 and w.studioRows[5].token=='bot6' and w.studioRows[5].name=='Mako 6' and not w.studioRows[6])",
    'studio world change republishes validated data without retaining old projection': "enableStudio();tick();ctx.world={GetAddress=function()return 'world2'end};snapshot.roster[2].characterData={native='new Mako'};tick();assert(studioBegins==2 and w.studioDetail.data==snapshot.roster[2].characterData)",
    'paused setup keeps configuration and spawn available with cached rows': '''
      enableScenario();scenario.canRetry=true;scenario.readyToStart=true;tick()
      assert(w.allowed and w.spawnAllowed and w.scenario[2])
      local beforeSnapshots,beforeRows=snapshots,rowCalls
      ctx.setupHeld=true;tick()
      assert(w.allowed and w.spawnAllowed and w.shared and w.scenario[2] and w.scenario[4])
      assert(snapshots==beforeSnapshots and rowCalls==beforeRows)
      local beforeState=stateCalls;for i=1,100 do tick()end
      assert(snapshots==beforeSnapshots and stateCalls==beforeState)
      ctx.setupHeld=false;tick();assert(w.allowed and w.spawnAllowed and snapshots==beforeSnapshots)
    ''',
    'held mutation projection still allows explicit Start and closes afterward': '''
      enableScenario();ctx.setupHeld=true;scenario.canRetry=true;scenario.readyToStart=true
      tick();assert(w.allowed and w.scenario[2])
      scenarioAction(3);assert(#scenarioRequests==1 and scenarioRequests[1].kind=='start' and scenarioCloses==1)
    ''',
    'held setup mutation reports Start with no Lua prefix in both languages': "enableScenario();failAction='private.lua:32: Start the restored setup before changing it';action(1,'self',7);assert(w.message=='Start the restored setup before changing it.');pt=true;action(1,'self',7);assert(w.message=='Inicie o cenário restaurado antes de alterá-lo.' and #requests==0)",
    'unsupported map and active hazard messages are concise and localized': "enableScenario();scenario.unavailableReason='private.lua:81: Saved hazard phases are not supported in this arena yet';tick();assert(w.scenario[5]=='Retry is unavailable on this map.');pt=true;tick();assert(w.scenario[5]=='Não é possível repetir neste mapa.');pt=false;scenarioGeneration=2;scenario.unavailableReason=\"private.lua:4: Wait for Inky's water cannons to stop before saving or retrying\";tick();assert(w.scenario[5]=='Wait for the map effect to finish, then try again.')",
    'cleanup pending takes precedence over original diagnostic fault': "enableScenario();scenario.cleanupPending=true;scenario.error='private.lua:10: Energy restoration did not finish';tick();assert(w.scenario[5]=='Reset is still paused. Select Start to resume Practice.');pt=true;tick();assert(w.scenario[5]=='A restauração ainda está pausada. Selecione Iniciar para retomar o treino.')",
    'post Retry participant changes direct new Start without exposing paths': "enableScenario();for i,reason in ipairs({\"A participant's level changed after Retry\",\"A participant's energy changed after Retry\",'A participant moved after Retry',\"A participant's state changed after Retry\",'Overtime changed after Retry'})do scenario.error='private.lua:12: '..reason;scenarioGeneration=i;tick();assert(w.scenario[5]=='Setup changed after Retry. Start a new attempt.')end",
    'Retry keeps Start visible for a held setup until explicit Start succeeds': "enableScenario();scenario.canRetry=true;w.ActiveKind=6;onScenario=function(kind)if kind=='retry'then scenario.readyToStart=true;scenario.status='Ready to start'elseif kind=='start'then scenario.readyToStart=false end end;scenarioAction(2);assert(w.IsOpen and scenarioCloses==0 and w.ActiveKind==6 and w.scenario[2] and w.scenario[4] and w.scenario[5]=='Setup paused · Start when ready' and #requests==0);scenarioAction(3);assert(scenarioCloses==1 and not w.IsOpen and #scenarioRequests==2 and scenarioRequests[2].kind=='start')",
    'held Setup Start message is localized and does not release on another UI tick': "enableScenario();pt=true;scenario.canRetry=true;onScenario=function(kind)scenario.readyToStart=true;scenario.status='Setup restored. Bot rules are ready.'end;scenarioAction(2);tick();assert(w.IsOpen and scenarioCloses==0 and #scenarioRequests==1 and w.scenario[5]=='Cenário pausado · Inicie quando estiver pronto')",
    'pending Retry keeps the page open and reveals Start when ready': "enableScenario();scenario.canRetry=true;onScenario=function()scenario.busy=true end;scenarioAction(2);assert(w.IsOpen and scenarioCloses==0 and w.scenario[3]);scenario.busy=false;scenario.readyToStart=true;scenarioGeneration=scenarioGeneration+1;tick();assert(w.IsOpen and w.scenario[4] and w.scenario[5]=='Setup paused · Start when ready')",
    'failed Start retains the visible retry controls and never closes the page': "enableScenario();scenario.canRetry=true;scenario.readyToStart=true;failScenario='Wait for the current ability to finish';scenarioAction(3);assert(w.IsOpen and scenarioCloses==0 and #scenarioRequests==0 and w.scenario[4] and w.scenario[5]=='Wait for abilities to finish, then try again.')",
    'scenario projects permission and empty status without scanning hidden pages': "enableScenario();w.IsOpen=false;tick();w.IsOpen=true;w.ActiveKind=1;tick();assert(scenarioSnapshots==0 and scenarioPublications==0);w.ActiveKind=3;tick();assert(not w.scenario[1] and not w.scenario[2] and w.scenario[5]=='')",
    'unchanged scenario state is not rediscovered or republished': "enableScenario();tick();for i=1,80 do tick()end;assert(scenarioSnapshots==1 and scenarioPublications==1)",
    'retired scenario save is consumed once and never changes the setup': "enableScenario();scenarioAction(1);tick();assert(#scenarioRequests==0 and scenarioClears==1 and scenarioCloses==0)",
    'scenario retry closes picker after acceptance without a bot run': "enableScenario();scenario.canRetry=true;w.ActiveKind=6;scenarioAction(2);assert(#scenarioRequests==1 and scenarioRequests[1].kind=='retry' and #requests==0 and scenarioCloses==1)",
    'moving Core setup exposes Start and only explicit Start releases it': "enableScenario();scenario.readyToStart=true;scenario.status='Ready to start';tick();assert(w.scenario[2] and w.scenario[4] and #scenarioRequests==0);scenarioAction(3);assert(#scenarioRequests==1 and scenarioRequests[1].kind=='start' and scenarioCloses==1)",
    'scenario busy projection disables save and retry': "enableScenario();scenario.canRetry=true;scenario.busy=true;tick();assert(not w.scenario[1] and not w.scenario[2] and w.scenario[3])",
    'guest scenario UI rejects forged commands and explains ownership': "enableScenario();ctx.canManageShared=false;scenario.canRetry=true;scenarioAction(2);tick();assert(#scenarioRequests==0 and scenarioClears==1 and not w.scenario[1] and not w.scenario[2] and w.scenario[5]:find('host',1,true))",
    'scenario rejects stale blocked unready and wrong-page intents': "enableScenario();scenarioAction(3,3);blocked=true;scenarioAction(2);blocked=false;ctx.ready=false;scenarioAction(3);ctx.ready=true;w.ActiveKind=1;scenarioAction(3);assert(#scenarioRequests==0 and scenarioClears==4)",
    'scenario rejects unknown and fractional actions': "enableScenario();scenarioAction(4);scenarioAction(1.5);assert(#scenarioRequests==0 and scenarioClears==2)",
    'failed scenario retry stays open and reports actionable feedback': "enableScenario();failScenario=true;scenarioAction(2);assert(#scenarioRequests==0 and scenarioCloses==0 and #logs==1 and w.message:find('unavailable',1,true))",
    'scenario footer refusal opens the exact offending bot and preserves saved setup': r'''
      enableStudio();enableScenario();scenario.canRetry=true;ctx.setupHeld=true
      snapshot.roster[3]={token='bot2',name='Goalkeeper',characterId='CD_Dubu',level=4,minLevel=1,maxLevel=10,isBot=true,canEdit=true,team=1}
      selectedUI.token='bot1';tick()
      p.scenarioFailure=function(revision)return {revision=revision,botToken='bot2',reason='sequence_after_character_change'}end
      failScenario='private.lua:2224: Review this bot\'s sequence before starting: Unsupported action'
      for _,kind in ipairs({2,3})do
       w.ActiveKind=3;scenarioAction(kind)
       assert(w.ActiveKind==6 and selectedUI.token=='bot2' and w.studioDetail.token=='bot2' and w.IsOpen)
       assert(w.message=='Goalkeeper: Review this sequence before starting.' and w.scenario[5]==w.message)
       assert(scenario.canRetry and ctx.setupHeld and #scenarioRequests==0 and #requests==0 and scenarioCloses==0)
      end
    ''',
    'scenario localization follows language without mutating domain state': "enableScenario();scenario.status='Setup saved';tick();pt=true;tick();assert(w.scenario[5]=='Cenário salvo' and scenario.status=='Setup saved' and scenarioPublications==2)",
    'bot editor shares cached roster without rescanning on scenario status': "enableScenario();w.ActiveKind=6;tick();scenario.status='Ready';scenarioGeneration=2;tick();assert(snapshots==1 and scenarioSnapshots==2 and w.scenario[5]=='Ready')",
    'scenario world change discards stale projection cache': "enableScenario();tick();ctx.world={GetAddress=function()return 'world2'end};tick();assert(scenarioSnapshots==2 and scenarioPublications==2)",
    'scenario reopening refreshes even at unchanged generation': "enableScenario();tick();w.IsOpen=false;tick();scenario.status='Setup saved';w.IsOpen=true;tick();assert(scenarioSnapshots==2 and w.scenario[5]=='Setup saved')",
    'changed participants replace stale ready status without hiding Retry': "enableScenario();scenario.canRetry=true;scenario.status='Setup restored. Bot rules are ready.';tick();scenario.unavailableReason='party_practice_scenario_runtime.lua:172: Participants changed; save a new setup';scenarioGeneration=2;tick();assert(w.scenario[5]=='Participants changed. Start a new attempt.' and w.scenario[2] and scenario.status=='Setup restored. Bot rules are ready.')",
    'participant ownership failures use fixed localized status': "enableScenario();pt=true;local reasons={'Participants or their configuration changed; save a new setup','Saved participant left Practice','Saved participant ownership changed','Saved bot ownership changed','Saved participant is no longer connected'};for i,reason in ipairs(reasons)do scenarioGeneration=i;scenario.unavailableReason='file.lua:19: '..reason;tick();assert(w.scenario[5]=='Os participantes mudaram. Inicie uma nova tentativa.')end",
    'map awakening and Practice option changes explain the new Start requirement': "enableScenario();local changes={{'Arena changed','Map changed. Start a new attempt.','O mapa mudou. Inicie uma nova tentativa.'},{'Awakenings changed','Awakenings changed. Start a new attempt.','Os despertares mudaram. Inicie uma nova tentativa.'},{'Practice options changed','Practice options changed. Start a new attempt.','As opções de treino mudaram. Inicie uma nova tentativa.'}};for i,row in ipairs(changes)do scenarioGeneration=i;scenario.unavailableReason='file.lua:12: '..row[1]..'; save a new setup';pt=false;tick();assert(w.scenario[5]==row[2]);pt=true;tick();assert(w.scenario[5]==row[3])end",
    'temporary cast wait keeps Retry actionable for the next preflight': "enableScenario();scenario.canRetry=true;scenario.unavailableReason='file.lua:55: Wait for the current ability to finish';tick();assert(w.scenario[2] and w.scenario[5]=='Wait for abilities to finish, then try again.');failScenario=scenario.unavailableReason;scenarioAction(2);assert(scenarioClears==1 and scenarioCloses==0 and w.scenario[2] and w.message==w.scenario[5]);failScenario=nil;scenario.unavailableReason=nil;scenarioAction(2);assert(scenarioClears==2 and #scenarioRequests==1 and scenarioCloses==1)",
    'delayed cast and respawn waits remain concise and localized': "enableScenario();pt=true;scenario.unavailableReason='file.lua:65: Wait for delayed abilities to finish';tick();assert(w.scenario[5]=='Espere as habilidades terminarem e tente novamente.');scenarioGeneration=2;scenario.unavailableReason='file.lua:133: Wait for all participants to respawn';tick();assert(w.scenario[5]=='Espere todos reaparecerem.')",
    'moved Core start reason replaces old ready message with Retry guidance': "enableScenario();scenario.canRetry=true;scenario.readyToStart=false;scenario.status='Setup restored. Start when ready.';scenario.startUnavailableReason='file.lua:183: Core moved after Retry; retry the setup before starting';tick();assert(w.scenario[2] and not w.scenario[4] and w.scenario[5]=='The Core moved. Retry before starting.');pt=true;tick();assert(w.scenario[5]=='O Núcleo se moveu. Repita antes de iniciar.')",
    'ability after Retry gives distinct start guidance': "enableScenario();scenario.canRetry=true;scenario.startUnavailableReason='file.lua:180: An ability was used after Retry; retry the setup before starting';tick();assert(w.scenario[5]=='An ability was used after Retry. Retry before starting.' and w.scenario[2])",
    'general unavailability takes precedence and guests see only authority': "enableScenario();scenario.unavailableReason='Participants changed; save a new setup';scenario.startUnavailableReason='Core moved after Retry';tick();assert(w.scenario[5]=='Participants changed. Start a new attempt.');ctx.canManageShared=false;tick();assert(w.scenario[5]=='The host starts and retries setups.' and not w.scenario[2])",
    'creation-blocked Start shows useful feedback without replacing the saved baseline': "enableScenario();scenario.canRetry=true;scenario.status='Setup saved';failScenario='C:/Private/party_practice_scenario_runtime.lua:179: Wait for projectiles and creations to clear before saving';scenarioAction(3);assert(#scenarioRequests==0 and scenarioCloses==0 and w.message=='Wait for projectiles and creations to clear before starting.' and w.scenario[5]==w.message and w.scenario[2] and logs[1]:find('C:/Private/',1,true));pt=true;scenarioAction(3);assert(w.message=='Espere os projéteis e as criações desaparecerem antes de iniciar.' and w.scenario[5]==w.message)",
    'Core Flip capture rejection never shows its Lua wrapper': "enableScenario();failScenario='file.lua:160: Wait for Core Flip or temporary Core effects to end';scenarioAction(3);assert(w.message=='Wait for Core Flip and temporary Core effects to end.' and not w.message:find('file.lua',1,true))",
    'unknown scenario reasons and statuses never expose raw diagnostics': "enableScenario();local secret='C:/Private/debug.lua:19: unknown object 0x123';scenario.unavailableReason=secret;tick();assert(w.scenario[5]=='Setup unavailable. Try again.');scenario.unavailableReason=nil;scenario.status=secret;scenarioGeneration=2;pt=true;tick();assert(w.scenario[5]=='Cenário indisponível. Tente novamente.');failScenario=secret;scenarioAction(3);assert(w.message==w.scenario[5] and logs[1]:find(secret,1,true))",
    'bounded diagnostic matching finds the final known reason': "enableScenario();scenario.unavailableReason=string.rep('private/path/',1000)..'file.lua:12: Participants changed; save a new setup';tick();assert(w.scenario[5]=='Participants changed. Start a new attempt.')",
    'request rejection overrides stale snapshot status and clears on fresh inspection': "enableScenario();scenario.status='Setup saved';failScenario='file.lua:55: Wait for the current ability to finish';scenarioAction(3);assert(w.scenario[5]=='Wait for abilities to finish, then try again.');tick();assert(scenarioSnapshots==1);w.IsOpen=false;tick();w.IsOpen=true;tick();assert(w.scenario[5]=='Setup saved' and scenarioSnapshots==2)",
    'reset fault and blocked placement report recovery without raw paths': "enableScenario();scenario.error='file.lua:59: The previous reset was incomplete; save a new setup before retrying';tick();assert(w.scenario[5]=='Reset stopped. Start again before retrying.');scenarioGeneration=2;scenario.error='file.lua:258: Saved player position is blocked; reset stopped';tick();assert(w.scenario[5]=='A saved position is blocked. Move to a clear area and start again.')",
    'only the generic lineup hint is hidden in both locales': """
      local hint='Choose a character, team and floor position'
      snapshot.status=hint;tick();assert(w.spawnStatus=='' and snapshot.status==hint and #logs==0)
      pt=true;tick();assert(w.spawnStatus=='' and snapshot.status==hint and #logs==0)
      snapshot.status='Bot ready';generation=2;tick();assert(w.spawnStatus=='Bot pronto.')
      snapshot.status=hint;generation=3;tick();assert(w.spawnStatus=='' and #logs==0)
    """,
    'known spawn status changes localize only the displayed projection': "local messages={{'Preparing and placing bot','Preparando e posicionando'},{'Bot ready','Bot pronto'},{'Six bots are already in Practice','seis bots'},{'The participant limit has been reached','limite de participantes'},{'Bot spawned, but placement was blocked. Use Place Bot to choose a clear position.','posição estava bloqueada'},{'Bot setup failed. Check the roster before adding another bot.','Confira a lista'},{'Bot assets could not be prepared. Try again.','preparar o personagem'}};pt=true;for i,msg in ipairs(messages)do snapshot.status=msg[1];generation=i;tick();assert(w.spawnStatus:find(msg[2],1,true) and snapshot.status==msg[1])end",
    'English spawn status keeps the provider message': "snapshot.status='Bot assets could not be prepared. Try again.';tick();assert(w.spawnStatus==snapshot.status)",
    'unknown spawn diagnostics stay in logs': "pt=true;snapshot.status='unexpected.lua:2: Another failure';tick();assert(not w.spawnStatus:find('unexpected.lua',1,true) and logs[1]:find(snapshot.status,1,true))",
    'local spawn team draft survives roster and status refresh': "tick();w.SetupSpawnTeam=1;snapshot.status='Bot ready';generation=2;tick();assert(w.SetupSpawnTeam==1 and w.spawnTeam==1 and adapter.spawnTeam==1)",
    'Add Bot opens shared character catalog without spawning': "action(8,'',2);assert(adapter:spawnSelection()==2 and adapter:characterTarget()==nil and w.ActiveKind==1 and #requests==0 and w.message:find('Team 2',1,true))",
    'Add Bot refuses guest forged intent': "ctx.canManageShared=false;action(8,'',2);assert(adapter:spawnSelection()==nil and w.ActiveKind==3 and #logs==1)",
    'Add Bot refuses unavailable capacity and invalid team': "snapshot.canSpawnBots=false;action(8,'',2);snapshot.canSpawnBots=true;action(8,'',3);assert(adapter:spawnSelection()==nil and #logs==2)",
    'Add Bot refuses a nonempty participant token': "action(8,'bot1',2);assert(adapter:spawnSelection()==nil and #logs==1)",
    'closing catalog discards unselected spawn draft': "action(8,'',1);w.IsOpen=false;tick();assert(adapter:spawnSelection()==nil)",
    'spawn character selection routes to floor draft without replacing player': "integration();action(8,'',2);choose('CD_Kai');assert(#spawnChoices==1 and spawnChoices[1].team==2 and spawnChoices[1].id=='CD_Kai' and ownChoices==0 and botChoices==0 and pending()==nil and cancels==1 and w.ActiveKind==6)",
    'setup shows spawn capacity and bot teams': "snapshot.roster[2].team=2;tick();assert(w.spawnAllowed and w.spawnTeam==2 and w.rows[1].detail:find('Team 2',1,true))",
    'setup guest cannot acquire spawn controls': "ctx.canManageShared=false;snapshot.canManageShared=false;tick();assert(not w.spawnAllowed)",
    'bot rules capture exact bot token and open the native rule page': "chosen=nil;local ruleUI={select=function(self,token)chosen=token end};adapter=M.new(p,ruleUI);action(7,'bot1');assert(chosen=='bot1' and w.ActiveKind==6 and #requests==0)",
    'guest can inspect bot rules without acquiring shared permissions': "chosen=nil;ctx.canManageShared=false;snapshot.canManageShared=false;snapshot.roster[2].canEdit=false;adapter=M.new(p,{select=function(self,token)chosen=token end});action(7,'bot1');assert(chosen=='bot1' and w.ActiveKind==6 and #requests==0)",
    'nonbot cannot be selected through a forged rules intent': "adapter=M.new(p,{select=function()error('unexpected selection')end});action(7,'self');assert(w.ActiveKind==3 and #logs==1 and #requests==0)",
    'first snapshot publishes current roster and explicitly clears every spare slot': "tick();assert(rowCalls==12 and w.rows[0].token=='self' and w.rows[2].token=='')",
    'stable open page performs no repeated snapshots or row publication': "tick();local n=snapshots;for i=1,100 do tick()end;assert(snapshots==n and rowCalls==12)",
    'closed page performs no roster discovery': "w.IsOpen=false;for i=1,100 do tick()end;assert(snapshots==0 and rowCalls==0)",
    'other pages perform no roster discovery': "w.ActiveKind=2;tick();assert(snapshots==0 and rowCalls==0)",
    'reopening checks fresh roster even at unchanged generation': "tick();w.IsOpen=false;tick();snapshot.roster[2]=nil;w.IsOpen=true;tick();assert(snapshots==2 and w.rows[1].token=='')",
    'changed generation republishes only changed row': "tick();snapshot.roster[1].level=7;generation=2;tick();assert(rowCalls==13 and w.rows[0].level==7)",
    'minimum level change updates options even if current and max levels match': "tick();snapshot.roster[1].minLevel=0;generation=2;tick();assert(rowCalls==13 and w.rows[0].options:sub(1,3)=='0|1')",
    'language change updates visible detail without requiring domain generation': "tick();pt=true;tick();assert(w.rows[0].detail:find('Você',1,true) and rowCalls==13)",
    'language survives a closed page and publishes on reopening': "tick();w.IsOpen=false;pt=true;tick();w.IsOpen=true;tick();assert(w.rows[0].detail:find('Você',1,true))",
    'new revision clears stale pooled widget rows': "tick();snapshot.roster[2]=nil;ctx.revision=5;tick();assert(w.rows[1].token=='' and rowCalls==24)",
    'new world invalidates bot target and old row cache': "bot();ctx.world={GetAddress=function()return 'world2'end};tick();assert(adapter:characterTarget()==nil)",
    'new controller invalidates bot target': "bot();ctx.pc={GetAddress=function()return 'pc2'end};tick();assert(adapter:characterTarget()==nil)",
    'stop clears scalar target receipts': "bot();adapter:stop();assert(adapter:characterTarget()==nil and adapter:selectedCharacter()==nil)",
    'valid level intent is consumed once with original scope': "action(1,'self',7);tick();assert(#requests==1 and clears==1 and requests[1].token=='self' and requests[1].revision==4 and requests[1].value==7)",
    'cooldown energy core and overtime values route without changing widget native state': "for i=2,5 do action(i,'self',i==5 and 1 or 0)end;assert(#requests==4 and requests[4].action==5 and requests[4].value==1)",
    'old revision intent is cleared without execution': "action(1,'self',7,3);assert(#requests==0 and clears==1)",
    'closed page intent is cleared without execution': "w.IsOpen=false;action(1,'self',7);assert(#requests==0 and clears==1)",
    'wrong page intent is cleared without execution': "w.ActiveKind=1;action(1,'self',7);assert(#requests==0 and clears==1)",
    'blocked and unready intents never reach provider': "blocked=true;action(2);blocked=false;ctx.ready=false;action(3);assert(#requests==0 and clears==2)",
    'invalid fractional action is consumed without provider calls': "action(1.5,'self',7);assert(#requests==0 and clears==1)",
    'invalid fractional or NaN setup values fail closed': "action(1,'self',1.5);action(1,'self',0/0);assert(#requests==0 and #logs==2)",
    'failed action invalidates display for fresh readiness and reports once': "tick();failAction=true;action(1,'self',7);assert(#requests==0 and #logs==1 and snapshots==2 and w.message:find('unavailable'))",
    'guest display respects own row and shared permissions': "ctx.canManageShared=false;snapshot.canManageShared=false;snapshot.roster[2].canEdit=false;tick();assert(not w.shared and w.rows[0].editable and not w.rows[1].editable)",
    'blocked setup disables controls without scanning roster': "blocked=true;tick();assert(not w.allowed and snapshots==0)",
    'host bot action captures exact row token and navigates character catalog': "bot();assert(adapter:characterTarget()=='bot1' and adapter:selectedCharacter()=='CD_Mako' and w.ActiveKind==1 and w.message:find('Training bot'))",
    'nonbot or removed target cannot enter bot character mode': "action(6,'self');action(6,'missing');assert(adapter:characterTarget()==nil and #logs==2)",
    'guest cannot enter bot character mode from forged intent': "snapshot.canManageShared=false;action(6,'bot1');assert(adapter:characterTarget()==nil and #logs==1)",
    'unready bot cannot enter character mode': "snapshot.roster[2].canEdit=false;bot();assert(adapter:characterTarget()==nil)",
    'bot target persists on character page and clears on other pages': "bot();tick();assert(adapter:characterTarget()=='bot1');w.ActiveKind=2;tick();assert(adapter:characterTarget()==nil)",
    'closing clears bot target before subsequent own character choices': "bot();w.IsOpen=false;tick();assert(adapter:characterTarget()==nil)",
    'changed chosen character while native replacement is pending is not confirmation': "bot();snapshot.roster[2].characterId='CD_Dubu';snapshot.pending=true;assert(not adapter:botReady('CD_Dubu') and adapter:selectedCharacter()=='CD_Mako')",
    'missing row ready field cannot confirm a still uneditable bot': "bot();snapshot.roster[2].characterId='CD_Dubu';snapshot.roster[2].canEdit=false;assert(not adapter:botReady('CD_Dubu'))",
    'native completion confirms exact matching editable bot and updates selection': "bot();snapshot.roster[2].characterId='CD_Dubu';assert(adapter:botReady('CD_Dubu') and adapter:selectedCharacter()=='CD_Dubu')",
    'replacement target or nonbot row cannot confirm old bot selection': "bot();snapshot.roster[2].token='new';assert(not adapter:botReady('CD_Mako'));snapshot.roster[2].token='bot1';snapshot.roster[2].isBot=false;assert(not adapter:botReady('CD_Mako'))",
    'lost shared ownership prevents bot confirmation': "bot();snapshot.canManageShared=false;assert(not adapter:botReady('CD_Mako'))",
    'capacity overflow fails before publishing roster': "for i=3,13 do snapshot.roster[i]=snapshot.roster[1]end;assert(not pcall(tick));assert(rowCalls==0)",
    'invalid native level range fails visibly': "snapshot.roster[1].level=11;assert(not pcall(tick));assert(rowCalls==0)",
    'failed row publication is retried without recording success': "failRow=0;assert(not pcall(tick));failRow=nil;tick();assert(w.rows[0].token=='self' and rowCalls==12)",
    'closed picker completion can validate an explicit operational token': "bot();local token=adapter:characterTarget();w.IsOpen=false;tick();snapshot.roster[2].characterId='CD_Dubu';assert(adapter:characterTarget()==nil and adapter:botReady('CD_Dubu',token) and adapter:characterTarget()==nil)",
    'closed picker token still cannot confirm pending native replacement': "bot();local token=adapter:characterTarget();w.IsOpen=false;tick();snapshot.roster[2].characterId='CD_Dubu';snapshot.pending=true;assert(not adapter:botReady('CD_Dubu',token))",
    'Back to Setup clears bot target before revisiting Characters': "bot();w.ActiveKind=3;tick();w.ActiveKind=1;tick();assert(adapter:characterTarget()==nil and adapter:selectedCharacter()==nil)",
    'actual picker routes own character after Back to Setup then Characters': "integration();bot();w.ActiveKind=3;tick();w.ActiveKind=1;tick();choose('CD_Dubu');assert(ownChoices==1 and botChoices==0 and pending().kind==1)",
    'explicit personal Character entry exits bot character context without changing bot': "integration();bot();assert(adapter:characterTarget()=='bot1');openPersonalCharacter();assert(adapter:characterTarget()==nil and w.ActiveKind==1 and w.message=='');choose('CD_Dubu');assert(ownChoices==1 and botChoices==0 and pending().kind==1)",
    'return via character tab after rapid map detour targets player': "enableStudio();w.IsOpen=true;w.ActiveKind=6;tick();bot();integration();w:OSPlus_Navigate(4);openPersonalCharacter();tick();choose('CD_Dubu');assert(botChoices==0 and ownChoices==1)",
    'return via character tab after rapid awakening detour discards spawn': "integration();action(8,'',2);w:OSPlus_Navigate(2);openPersonalCharacter();tick();choose('CD_Kai');assert(ownChoices==1 and #spawnChoices==0)",
    'bot awakening caption keeps the same duplicate striker suffix as the roster': """
      loadoutPicker()
      snapshot.roster[2].characterName="Mako"
      snapshot.roster[3]={token='other',isBot=true,name='Mako',customName='Mako'}
      openLoadout();tick()
      assert(w.caption=='Mako 2  ·  Awakenings' and adapter:powerTarget().token=='bot1')
    """,
    'bot picker identifies its owner and projects its inventory once': """
      loadoutPicker();w.EquippedOnly=false;w.OverlayActiveOnly=true;openLoadout();tick();tick()
      assert(w.caption=='Training bot  ·  Awakenings' and w.ActiveKind==2 and not w.swap and not w.OverlayActiveOnly)
      assert(marks.TD_Big and inventoryReads==1 and not adapter:characterTarget())
    """,
    'Back restores equipped-only on the personal catalog after a bot edit': """
      loadoutPicker();backControls();w.OverlayActiveOnly=true;openLoadout()
      assert(w.OverlayActiveOnly==false);equip('TD_Haste',true);goBack();CONSUME(ctx,w)
      assert(w.OverlayActiveOnly and not adapter:powerTarget() and not marks.TD_Haste and botEdits==1)
    """,
    'bot equipped-only does not leak to a new personal menu via X or HUD': """
      for _,close in ipairs({true,false})do
       loadoutPicker();w.OverlayActiveOnly=false;openLoadout();w:OSPlus_SetFilter(true)
       if close then w.IsOpen=false;tick()end
       w.OpenRequestReady=true;w.OpenRequestKind=2;CONSUME(ctx,w)
       assert(w.ActiveKind==2 and w.IsOpen and not adapter:powerTarget() and not w.OverlayActiveOnly)
      end
    """,
    'bot inventory toggle uses bot readback and leaves player untouched': """
      loadoutPicker();openLoadout();equip('TD_Haste',true);tick();equip('TD_Big',false);tick()
      assert(not marks.TD_Big and marks.TD_Haste and botEdits==2 and ownEdits==0 and not pending() and cancels==0)
    """,
    'bot picker rejects unconfirmed equips instead of marking success': """
      loadoutPicker();openLoadout();reject=true;equip('TD_Haste',true)
      assert(cancels==1 and not marks.TD_Haste and not pending() and ownEdits==0)
    """,
    'an obsolete bot can never equip a personal awakening': """
      loadoutPicker();openLoadout();retired=true;generation=2;tick();equip('TD_Haste',true)
      assert(cancels==1 and botEdits==0 and ownEdits==0)
    """,
    'back to behavior retires target and restores the player catalog': """
      loadoutPicker();openLoadout();w.ActiveKind=6;tick();CONSUME(ctx,w)
      assert(not adapter:powerTarget() and not marks.TD_Big)
    """,
    'personal hotkey reclaims a shared awakening catalog': """
      loadoutPicker();openLoadout();w.OpenRequestReady=true;w.OpenRequestKind=2;CONSUME(ctx,w)
      assert(not adapter:powerTarget() and not marks.TD_Big);equip('TD_Haste',true)
      assert(ownEdits==1 and botEdits==0)
    """,
    'unauthorized or unpaused bot picker never reads inventory': """
      loadoutPicker();ctx.host=false;assert(not pcall(openLoadout));ctx.host=true;ctx.setupHeld=false
      assert(not pcall(openLoadout) and inventoryReads==0 and not adapter:powerTarget())
    """,
    'bot picker refuses pending catalog change and unready bot': """
      loadoutPicker();w.PendingReady=true;assert(not pcall(openLoadout));w.PendingReady=false
      snapshot.roster[2].ready=false;assert(not pcall(openLoadout) and inventoryReads==0)
    """,
    'explicit personal Character entry abandons unsubmitted Add Bot choice': "integration();action(8,'',2);assert(adapter:spawnSelection()==2);openPersonalCharacter();assert(adapter:spawnSelection()==nil);choose('CD_Kai');assert(ownChoices==1 and botChoices==0 and #spawnChoices==0 and pending().kind==1)",
    'direct bot catalog navigation preserves its explicit target': "integration();bot();choose('CD_Kai');assert(ownChoices==0 and botChoices==1 and pending().kind==6 and pending().botToken=='bot1')",
    'actual picker returns to exact bot inspector after target display clears': "integration();bot();choose('CD_Dubu');assert(botChoices==1 and pending().botToken=='bot1');w.ActiveKind=3;tick();snapshot.roster[2].characterId='CD_Dubu';CONSUME(ctx,w);assert(confirms==1 and pending()==nil and w.ActiveKind==6 and adapter:characterTarget()==nil and #botSelections==1 and botSelections[1]=='bot1')",
    'bot character completion preserves roster and new bot consumption state': "integration();bot();adapter.studioCreatedToken='previous-created';adapter.studioSignature='published-roster';choose('CD_Dubu');snapshot.roster[2].characterId='CD_Dubu';CONSUME(ctx,w);assert(w.ActiveKind==6 and botSelections[1]=='bot1' and adapter:characterTarget()==nil and adapter.studioCreatedToken=='previous-created' and adapter.studioSignature=='published-roster')",
    'actual picker cannot confirm bot while replacement remains pending': "integration();bot();choose('CD_Dubu');snapshot.roster[2].characterId='CD_Dubu';snapshot.pending=true;CONSUME(ctx,w);assert(confirms==0 and pending().kind==6)",
    'bot replacement never leaves two personal character tiles selected': """
      integration(nil,true);bot();CONSUME(ctx,w)
      assert(marks.CD_Mako and not marks.CD_Era)
      choose('CD_Dubu');snapshot.roster[2].characterId='CD_Dubu';CONSUME(ctx,w)
      assert(w.ActiveKind==6 and not pending());openPersonalCharacter()
      assert(marks.CD_Era and not marks.CD_Mako and not marks.CD_Dubu)
    """,
    'HUD portrait only receives local player data on mount and actual character changes': """
      integration(nil,true)
      local pushes={}
      function w:OSPlus_SetPracticeStriker(data)pushes[#pushes+1]=data end
      local era=ctx.ps.ChosenCharacterData
      CONSUME(ctx,w);assert(#pushes==1 and pushes[1]==era)
      for i=1,120 do CONSUME(ctx,w)end
      ctx.ps.ChosenCharacterData=characterData('CD_Era');CONSUME(ctx,w)
      bot();CONSUME(ctx,w);choose('CD_Dubu');snapshot.roster[2].characterId='CD_Dubu';CONSUME(ctx,w)
      assert(#pushes==1 and not pending())
      action(8,'',2);CONSUME(ctx,w);openPersonalCharacter();assert(#pushes==1)
      choose('CD_Mako');CONSUME(ctx,w);assert(#pushes==1)
      local mako=characterData('CD_Mako');ctx.ps.ChosenCharacterData=mako;ctx.characterHudReady=true
      CONSUME(ctx,w);CONSUME(ctx,w);assert(#pushes==2 and pushes[2]==mako and not pending())
      remount();CONSUME(ctx,w);assert(#pushes==3 and pushes[3]==mako)
    """,
    'unavailable character data cannot clear or republish the last valid portrait': """
      integration(nil,true);local count=0
      function w:OSPlus_SetPracticeStriker(data)assert(data.valid);count=count+1 end
      local own=ctx.ps.ChosenCharacterData;ctx.ps.ChosenCharacterData=nil;CONSUME(ctx,w)
      ctx.ps.ChosenCharacterData=characterData('None');CONSUME(ctx,w);assert(count==0)
      ctx.ps.ChosenCharacterData=own;CONSUME(ctx,w);assert(count==1)
      own.valid=false;CONSUME(ctx,w);own.valid=true;CONSUME(ctx,w);assert(count==1)
    """,
    'replacing a bot with your own character leaves only the matching tile selected': """
      integration(nil,true);bot();CONSUME(ctx,w);choose('CD_Era')
      snapshot.roster[2].characterId='CD_Era';CONSUME(ctx,w);openPersonalCharacter()
      assert(marks.CD_Era and not marks.CD_Mako and not marks.CD_Dubu)
    """,
    'personal entry during a pending bot change keeps the target and the original selection': """
      integration();bot();choose('CD_Dubu');w.PendingBusy=true
      openPersonalCharacter();assert(not w.OpenRequestReady and adapter:characterTarget()=='bot1')
      snapshot.roster[2].characterId='CD_Dubu';CONSUME(ctx,w)
      assert(not pending() and w.ActiveKind==6 and botChoices==1 and ownChoices==0)
    """,
    'leaving the picker before consumption cannot retarget a bot choice to the player': """
      integration();bot();w.ActiveKind=6;tick();choose('CD_Dubu')
      assert(cancels==1 and not pending() and ownChoices==0 and botChoices==0)
      action(8,'',2);w.ActiveKind=5;tick();choose('CD_Dubu')
      assert(cancels==2 and not pending() and ownChoices==0 and #spawnChoices==0)
    """,
    'closing before personal replacement completes retires the progress label': """
      integration();w.ActiveKind=1;choose('CD_Dubu')
      assert(pending() and w.message~='');w.IsOpen=false;CONSUME(ctx,w)
      assert(w.message=='' and not pending() and ownChoices==1)
    """,
    'leaving the bot picker removes its prompt before a personal selection': """
      integration();bot();assert(w.message:find('Training bot'));w.ActiveKind=2;tick()
      assert(w.message=='' and not adapter:characterTarget());w.ActiveKind=1;tick();choose('CD_Dubu')
      assert(botChoices==0 and ownChoices==1)
    """,
    'Brazilian Portuguese character progress and failure stay localized': """
      integration();displayState.language='pt-BR';w.ActiveKind=1;choose('CD_Dubu')
      assert(w.message=='Trocando de personagem…');ctx.requestRejected=true;CONSUME(ctx,w)
      assert(not pending() and w.message:find('líder'))
    """,
}

results=[]
for name,case in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    lua.globals().M=lua.execute(SOURCE.read_text(encoding='utf-8-sig'))
    lua.globals().UI_SOURCE=UI_SOURCE.read_text(encoding='utf-8-sig')
    lua.globals().BOT_SOURCE=BOT_SOURCE.read_text(encoding='utf-8-sig')
    lua.execute(SETUP)
    try:
        lua.execute(case)
        results.append({'name':name,'passed':True})
    except Exception as exc:
        results.append({'name':name,'passed':False,'error':str(exc)})
receipt={'source':str(SOURCE),'sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
         'integration_source':str(UI_SOURCE),'integration_sha256':hashlib.sha256(UI_SOURCE.read_bytes()).hexdigest(),
         'bot_source':str(BOT_SOURCE),'bot_sha256':hashlib.sha256(BOT_SOURCE.read_bytes()).hexdigest(),
         'passed':sum(r['passed']for r in results),'total':len(results),'cases':results}
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if receipt['passed']==receipt['total'] else 1)
