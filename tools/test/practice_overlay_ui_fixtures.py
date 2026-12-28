"""Live module tests for persistent Practice HUD commands and pause ownership."""
from pathlib import Path
import ast
import json
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
SOURCE=ROOT/'mod/OSPlus/scripts/practice_setup_ui.lua'
SCENARIO=ROOT/'mod/OmegaStrikersExplorer/scripts/party_practice_scenario.lua'
tree=ast.parse((ROOT/'tools/test/practice_setup_ui_fixtures.py').read_text(encoding='utf-8-sig'))
BASE=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
          and any(isinstance(t,ast.Name) and t.id=='SETUP' for t in n.targets))
SETUP=BASE+r'''
enableScenario();w.IsOpen=false;w.ActiveKind=0;overlayClears=0;overlayPublications=0;friends=0;scenario.saved=false
p.scenarioSnapshot=function()
 scenarioSnapshots=scenarioSnapshots+1
 local result={};for key,value in pairs(scenario)do result[key]=value end;return result
end
w.OverlayPendingAction=0;w.OverlayPendingRevision=4
function w:OSPlus_Open(kind)self.IsOpen=true;self.ActiveKind=kind end
function w:OSPlus_ClearOverlayIntent()overlayClears=overlayClears+1;self.OverlayPendingAction=0;self.OverlayBackKind=0 end
function w:OSPlus_SetBackAvailable(value)self.OverlayCanBack=value end
function w:OSPlus_SetOverlayState(...)overlayPublications=overlayPublications+1;self.overlay={...}end
function w:OSPlus_SetRetryPending(value,pt)
 self.StudioRetryConfirm=value;self.confirmLocale=pt;self.confirmCalls=(self.confirmCalls or 0)+1
end
function w:OSPlus_SetStudioCheckpoint(saved)self.saved=saved;self.checkpointCalls=(self.checkpointCalls or 0)+1 end
p.openFriends=function(revision)assert(revision==4);if failFriends then error('unavailable')end;friends=friends+1 end
queue={state=0,busy=false};p.queue={snapshot=function()return queue end}
onScenario=function(kind,revision,value)
 if kind=='cancelRetry' then scenario.retryPending=false;return true end
 if kind=='retry' and scenario.dirty or kind=='confirmRetry' and scenario.changedAgain then
  scenario.retryPending=true;scenario.changedAgain=false;return false,'confirmRetry'
 end
 if kind=='confirmRetry' then
  if not scenario.retryPending then return false,'retryCancelled' end
  kind='retry';scenario.retryPending=false
 end
 if kind=='start' then scenario.saved=true;scenario.canRetry=true;scenario.retryPending=false;scenario.dirty=false end
 if kind=='retry' then scenario.restoreGeneration=(scenario.restoreGeneration or 0)+1;scenario.dirty=false end
 if kind=='edit' or kind=='retry' and scenario.retryHold then scenario.paused=true;scenario.heldRetry=kind=='retry';scenario.readyToStart=true;scenario.canStart=true;ctx.setupHeld=true
 elseif kind=='start' or kind=='retry' then scenario.paused=false;scenario.heldRetry=false;scenario.readyToStart=false;scenario.canStart=false;ctx.setupHeld=false;scenario.status='Drill running'
 elseif kind=='retryMode' then scenario.retryHold=value
 elseif kind=='coreSpeed' then scenario.coreSpeed=value
 elseif kind=='coreReset' then scenario.coreSpeed=0;scenario.coreAimed=false;scenario.corePositioned=false
 end
end
function overlay(kind,revision,origin)
 w.OverlayPendingAction=kind;w.OverlayPendingRevision=revision or 4;w.OverlayBackKind=origin or w.ActiveKind;tick()
end
function launchSetup()
 enableScenePlacement()
 ctx.host=true;ctx.setupHeld=true;w.IsOpen=true;w.ActiveKind=3;w.SessionRevision=ctx.revision
 scenario.paused=true;scenario.canStart=true;scenario.canEdit=true;scenario.readyToStart=true
 scenario.coreSpeed=1000;scenario.coreAimed=false;scenario.corePositioned=false;scenario.retryHold=false
 launchPaints=0
 function w:OSPlus_SetLaunch(speed,hold,detail)
  assert(type(speed)=='number' and type(hold)=='boolean' and type(detail)=='string')
  self.launch={speed=speed,hold=hold,detail=detail};launchPaints=launchPaints+1
 end
 tick()
end
'''
CASES={
 'Arena, Bots and Drills are peers and keep a single pause':r'''
   enableStudio();launchSetup()
   for _,entry in ipairs({{42,6},{43,7},{41,3},{43,7},{42,6},{41,3}}) do
    overlay(entry[1])
    assert(w.ActiveKind==entry[2] and not w.OverlayCanBack and w.IsOpen and ctx.setupHeld)
    overlay(28);assert(w.ActiveKind==entry[2] and w.IsOpen)
   end
   assert(#scenarioRequests==0 and #requests==0 and overlayClears==12)
 ''',
 'Drills opens a child picker and Back returns to Drills once':r'''
   enableStudio();launchSetup();ctx.canCharacter=true;overlay(43);overlay(11)
   assert(w.ActiveKind==1 and adapter:spawnTemplate()==1 and w.OverlayCanBack)
   overlay(42);assert(w.ActiveKind==1 and w.OverlayCanBack)
   overlay(28);assert(w.ActiveKind==7 and not w.OverlayCanBack and not adapter:spawnTemplate())
   overlay(28);assert(w.ActiveKind==7 and ctx.setupHeld and #scenarioRequests==0 and #requests==0)
 ''',
 'entering Bots from unpaused Drills requests a single edit':r'''
   enableStudio();ctx.host=true;w.SessionRevision=4;scenario.canEdit=true;overlay(10)
   assert(w.ActiveKind==7 and not ctx.setupHeld)
   overlay(42);overlay(41);overlay(43);overlay(42)
   assert(w.ActiveKind==6 and ctx.setupHeld and #scenarioRequests==1 and scenarioRequests[1].kind=='edit')
 ''',
 **{f'tab navigation ignores {reason}':f'''
   enableStudio();launchSetup();{guard}
   overlay(42,{revision},{source})
   assert(w.ActiveKind==3 and overlayClears==1 and #requests==0 and #scenarioRequests==0)
 ''' for reason,guard,revision,source in [
  ('guest','ctx.host=false;ctx.canManageShared=false',4,3),('lost host rights','ctx.host=false',4,3),
  ('blocked input','blocked=true',4,3),('closed panel','w.IsOpen=false',4,3),
  ('stale session','',3,3),('stale page','',4,7),('pending Retry confirmation','w.StudioRetryConfirm=true',4,3),
  ('pending roster update','w.StudioWaiting=true',4,3),('draft placement','w.BotPlacing=true',4,3),
  ('concurrent picker','w.PendingReady=true',4,3),('busy library','w.OverlayPresetBusy=true',4,3),
 ]},
 'live goal fallback remains visible and localized until a stable checkpoint':r'''
    scenario.status='Drill running';scenario.hasSequence=true;scenario.canRetry=true
    scenario.retryKeepsGoals=true;scenarioGeneration=2;tick()
    assert(w.overlay[5] and w.overlay[10]=='Retry keeps goal barriers live.')
    pt=true;tick();assert(w.overlay[10]=='Repetir mantém as barreiras no estado atual.')
    scenario.retryKeepsHazards=true;scenarioGeneration=3;tick();assert(w.overlay[10]:find('obstáculos'))
    scenario.retryKeepsGoals=false;scenario.retryKeepsHazards=false;scenarioGeneration=4;tick()
    assert(w.overlay[5] and w.overlay[10]=='')
 ''',
 'health recovery keeps the trial shortcut clickable in both languages':r'''
    scenario.status='Health is recovering. Retry shortly.';scenario.hasSequence=true;scenario.canRetry=true
    scenario.retryKeepsGoals=true;scenario.retryKeepsHazards=true
    scenarioGeneration=2;tick();assert(w.overlay[5] and w.overlay[10]==scenario.status)
    pt=true;tick();assert(w.overlay[5] and w.overlay[10]=='Vida em recuperação. Repita em instantes.')
 ''',
 'bot reset recovery wins over map hints and clears on the next successful hotkey retry':r'''
    scenario.status='Bot skills are still recovering. Retry shortly.';scenario.hasSequence=true;scenario.canRetry=true
    scenario.retryKeepsGoals=true;scenario.retryKeepsHazards=true
    scenario.generation=2;scenarioGeneration=2;tick();assert(w.overlay[5] and w.overlay[10]==scenario.status)
    pt=true;tick();assert(w.overlay[10]=='Habilidades do bot em recarga. Repita em instantes.')
    failScenario='private.lua:123: Bot cooldown reset did not finish participant=bot'
    overlay(3);tick();assert(w.overlay[5] and w.overlay[10]=='Habilidades do bot em recarga. Repita em instantes.')
    failScenario=nil;scenario.generation=3;scenarioGeneration=3;scenario.status='Drill running'
    scenario.retryKeepsGoals=false;scenario.retryKeepsHazards=false;tick()
    assert(w.overlay[5] and w.overlay[10]=='' and not adapter.overlayError and not adapter.trialFailure)
 ''',
 'a successful Retry hotkey releases a prior refusal without another click':r'''
    scenario.status='Drill running';scenario.hasSequence=true;scenario.canRetry=true
    scenario.generation=2;failScenario='Health restoration did not finish participant=self damage=271.25'
    overlay(3);assert(w.overlay[5] and w.overlay[10]=='Health is recovering. Retry shortly.')
    tick();assert(w.overlay[10]=='Health is recovering. Retry shortly.')
    failScenario=nil;scenario.generation=3;scenarioGeneration=3;tick()
    assert(w.overlay[5] and w.overlay[10]=='' and not adapter.overlayError and not adapter.trialFailure)
 ''',
 'a held Retry refusal is not cleared on the next UI tick':r'''
    scenario.status='Setup restored. Start when ready.';scenario.canRetry=true;scenario.generation=8
    scenario.paused=true;scenario.heldRetry=true;scenario.canStart=true
    failScenario='Wait for the current ability to finish';overlay(3);tick()
    assert(w.overlay[10]=='Wait for abilities to finish, then try again.')
    scenario.generation=9;scenarioGeneration=9;tick()
    assert(w.overlay[10]=='Restored · Press Start to play')
 ''',
 'scripted skill unavailable includes the bot and step without repeating or masking retry errors':r'''
    scenario.status='Drill running';scenario.hasSequence=true;scenario.canRetry=true
    scenario.castFailure={step=2,name='Octavia',slot=3}
    scenarioGeneration=2;tick()
    assert(w.overlay[10]=='Octavia · Step 2 · Primary unavailable',w.overlay[10])
    local n=overlayPublications;for i=1,100 do tick() end;assert(n==overlayPublications)
    scenario.retryUnavailableReason='Core Flip';scenario.canRetry=false;scenarioGeneration=3;tick()
    assert(w.overlay[10]:find('Retry unavailable'))
    scenario.retryUnavailableReason=nil;scenario.canRetry=true;scenario.castFailure=nil;scenarioGeneration=4;tick()
    assert(w.overlay[10]=='')
 ''',
 'trial buttons remain projected on a failed capture until a normal session resumes':r'''
    local sends=0
    function w:OSPlus_SetTrialPresence(visible)sends=sends+1;self.present=visible end
    tick();assert(sends==1 and w.present==false)
    scenario.status='Drill running';scenario.retryUnavailableReason='Core Flip';scenario.canRetry=false
    scenarioGeneration=2;tick();assert(sends==2 and w.present and not w.overlay[5])
    for i=1,100 do tick()end;assert(sends==2)
    scenario.retryUnavailableReason=nil;scenario.hasSequence=true;scenarioGeneration=3;tick()
    assert(w.present and sends==2);ctx.canManageShared=false;ctx.host=false;tick()
    assert(not w.present and sends==3)
 ''',
 'Back dismisses browsing without touching a saved or running setup':r'''
    ctx.host=true;scenario.saved=true;scenario.canEdit=true;scenario.canRetry=true
    overlay(10);assert(w.IsOpen and w.ActiveKind==7)
    overlay(10);assert(not w.IsOpen and not ctx.setupHeld and #scenarioRequests==0 and scenario.saved)
 ''',
 'training library is a non-pausing choice even while queued':r'''
   ctx.host=true;ctx.canCharacter=true;scenario.canEdit=true
   queue.state=2;queue.queue='normal';adapter.queueModeId='normal';adapter.queueModeName='Normal'
   overlay(10);tick();assert(w.IsOpen and w.ActiveKind==7 and #scenarioRequests==0 and not ctx.setupHeld)
   assert(w.overlay[9]=='Queued · Normal')
   queue.queue='changed';tick();assert(w.overlay[9]=='Finding match…')
   w.IsOpen=false;overlay(11);assert(#scenarioRequests==0 and not adapter:spawnSelection())
 ''',
 'three drills route to the opposing team and keep pause on cancel':r'''
   ctx.host=true;ctx.canCharacter=true;scenario.canEdit=true;enableStudio()
   snapshot.roster[1].team=2
   for i=1,3 do
    overlay(10);overlay(i+10)
    assert(w.ActiveKind==1 and adapter:spawnSelection()==1 and adapter:spawnTemplate()==i and ctx.setupHeld)
    assert(w.overlay[10]:find('Team 1',1,true))
    w.IsOpen=false;tick();assert(not adapter:spawnSelection() and not adapter:spawnTemplate())
   end
   assert(#scenarioRequests==1 and scenarioRequests[1].kind=='edit' and #requests==0)
 ''',
 'drill capacity or stale host leaves the current field intact':r'''
   enableStudio();ctx.canCharacter=true;ctx.host=true;scenario.canEdit=true
   overlay(10);snapshot.canSpawnBots=false;overlay(11)
   assert(w.overlay[10]:find('slot') and w.ActiveKind==7)
   snapshot.canSpawnBots=true;overlay(11,3);ctx.canManageShared=false;overlay(12);overlay(14)
   assert(#scenarioRequests==0 and not adapter:spawnSelection() and w.ActiveKind==7)
 ''',
 'a drill only configures a newly confirmed bot once':r'''
   enableStudio();ctx.canCharacter=true;ctx.host=true;scenario.canEdit=true
   local count=0
   function selectedUI:applyTemplate(c,widget,lang,key,template)
    assert(key=='new' and self.token==key and not self.operation and template==2 and ctx==c and widget==w)
    count=count+1;return true
   end
   overlay(10);overlay(12);local selected=adapter:spawnTemplate()
   w.ActiveKind=6;selectedUI.operation={kind=6,template=selected,token='bot1',characterId='CD_FlexibleBrawler',team=1}
   snapshot.pending=true;generation=2;tick();assert(count==0)
   snapshot.pending=false;snapshot.status='Bot ready';snapshot.newBotToken='new'
   snapshot.roster[3]={name='New',characterId='CD_FlexibleBrawler',team=1,token='new',level=2,maxLevel=10,canEdit=true,isBot=true,ready=true}
   generation=3;tick();generation=4;tick();assert(count==1 and ctx.setupHeld and #scenarioRequests==1)
 ''',
 'failed placement with assigned token does not install a rule':r'''
   enableStudio();ctx.canCharacter=true;ctx.host=true;scenario.canEdit=true
   function selectedUI:applyTemplate()error('unexpected rule')end
   overlay(10);overlay(11);w.ActiveKind=6
   selectedUI.operation={kind=6,template=1}
   snapshot.roster[2].ready=true;snapshot.newBotToken='bot1';snapshot.status='Placement failed'
   generation=2;tick();assert(not selectedUI.operation and #scenarioRequests==1)
 ''',
 'Arena and Studio retain direct setup and do not launch drills':r'''
   scenario.canEdit=true;overlay(10);overlay(14);assert(w.ActiveKind==3 and ctx.setupHeld)
   overlay(10);overlay(1);assert(w.ActiveKind==6 and not adapter:spawnSelection() and #requests==0)
 ''',
 'closing Studio during spawn never locks the persistent editor after completion':r'''
   enableStudio();overlay(1)
   snapshot.pending=true;generation=2;ctx.canManageShared=false;scenario.busy=true
   selectedUI.token=nil;selectedUI.operation={kind=6,token='bot1',message='Adding Juliette…'}
   tick();w.IsOpen=false;tick();assert(w.pending=='' and selectedUI.operation)
   snapshot.pending=false;ctx.canManageShared=true;scenario.busy=false;generation=3
   snapshot.newBotToken='bot1';snapshot.status='Bot ready';tick()
   overlay(1);assert(w.ActiveKind==6 and w.IsOpen and not selectedUI.operation and selectedUI.token=='bot1')
 ''',
 'a stale trial footer cannot start after the player leaves the editor':r'''
   overlay(1);w.IsOpen=false;overlay(9);assert(#scenarioRequests==1 and not scenario.saved)
   w.IsOpen=true;w.ActiveKind=1;overlay(9);assert(#scenarioRequests==1 and not scenario.saved)
 ''',
 'a placement draft cannot be committed by an old overlay or footer action':r'''
   overlay(1);w.BotPlacing=true
   for _,kind in ipairs({2,3,4,9})do overlay(kind)end
   for _,kind in ipairs({1,2,3})do scenarioAction(kind)end
   assert(ctx.setupHeld and w.BotPlacing and w.IsOpen and #scenarioRequests==1 and not scenario.saved)
 ''',
 'a missing Core on Start preserves the current setup and existing checkpoint':r'''
   overlay(1);scenario.saved=true;scenario.canRetry=true
   failScenario='Practice Core is unavailable';overlay(2)
   assert(ctx.setupHeld and w.IsOpen and w.saved and w.overlay[5])
   assert(w.message=='Core missing. Try Respawn Core, then Start.')
   failScenario=nil;overlay(8);assert(requests[1].action==4)
   overlay(2);assert(not w.IsOpen and not ctx.setupHeld and w.saved)
 ''',
 'checkpoint is distinct from Retry availability and published only when changed':r'''
   tick();assert(w.saved==false and w.checkpointCalls==1)
   overlay(1);blocked=true;tick();blocked=false;tick();assert(w.checkpointCalls==1)
   overlay(2);assert(w.saved and w.checkpointCalls==2)
   scenario.canRetry=false;scenario.busy=true;scenarioGeneration=25;tick()
   assert(w.saved and w.checkpointCalls==2 and not w.overlay[5])
   scenario.busy=false;scenarioGeneration=26;tick();assert(w.saved and w.checkpointCalls==2)
   ctx.revision=5;scenario.saved=false;tick();assert(not w.saved and w.checkpointCalls==3)
 ''',
 'start immediately displays the live trial even when the callback context still says paused':r'''
   scenario.hasSequence=true;overlay(1);local handle=onScenario
   onScenario=function(k)handle(k);ctx.setupHeld=true end
   overlay(2);assert(not w.overlay[2] and w.overlay[8]=='Trial' and not w.IsOpen)
 ''',
 'overlay and scenario share a single Start baseline with command-time discard validation':r'''
   enableStudio()
   local current,offset,edited,restores,started=500,50,false,0,0
   local function capture()
      return {participants={{token='self'},{token='bot1'}},core={present=true,x=offset,velocity={x=1,y=2,z=0}}}
   end
   local run=SCENARIO.new({
      context=function()return {active=true,role='host',session=4,world='arena',party='host'}end,
      capture=capture,captureRun=capture,validate=function()return true end,
      captureRules=function()return {{token='bot1',delay=current}}end,stopRules=function()end,
      restoreRules=function(rules)current=rules[1].delay;return true end,
      beginEdit=function()ctx.setupHeld=true;return true end,validateEdit=function()return ctx.setupHeld end,
      retryEdits=function()return edited and {position=offset} or {}end,
      resetSceneEdits=function()edited=false end,
      restore=function(data)restores=restores+1;offset=data.core.x;ctx.setupHeld=true;return true end,
      startCore=function()ctx.setupHeld=false;return true end,
      resume=function(before)before();ctx.setupHeld=false;started=started+1;return true end})
   p.scenarioSnapshot=function()return run:snapshot(false)end
   p.scenarioGeneration=function()return run.generation end
   p.scenarioAction=function(kind,rev)assert(rev==4);return run[kind](run)end
   tick();assert(w.overlay[10]=='' and not w.overlay[5])
   overlay(1);assert(w.overlay[10]=='Start saves this setup for Retry')
   overlay(2);assert(w.saved and w.overlay[5] and started==1)
   offset=700;overlay(3);assert(restores==1 and offset==50 and not w.StudioRetryConfirm)
   overlay(1);assert(w.overlay[10]=='Start saves edits · Retry restores the last start')
   pt=true;tick();assert(w.overlay[10]=='Iniciar salva alterações · Repetir volta ao último início')
   pt=false;current=800;overlay(3);assert(w.StudioRetryConfirm and w.IsOpen and restores==1)
   overlay(30);assert(not w.StudioRetryConfirm and current==800 and w.IsOpen)
   overlay(2);assert(started==2 and current==800)
   overlay(1);offset=350;edited=true;overlay(3);assert(w.StudioRetryConfirm and restores==1)
   current=650;overlay(29);assert(w.StudioRetryConfirm and current==650 and restores==1)
   overlay(29);assert(not w.StudioRetryConfirm and current==800 and restores==2 and offset==50)
   assert(not ctx.setupHeld and not w.IsOpen and #logs==0)
 ''',
 'Start captures directly and retired save buttons never issue a domain command':r'''
   scenario.hasSequence=true;overlay(1);assert(w.overlay[4] and not w.overlay[6])
   overlay(4);overlay(9);assert(#scenarioRequests==1 and w.IsOpen)
   overlay(2);assert(#scenarioRequests==2 and scenarioRequests[2].kind=='start')
   assert(not w.IsOpen and w.saved and w.overlay[5] and w.overlay[8]=='Trial' and w.overlay[10]=='')
   overlay(1);scenario.dirty=true;overlay(2);assert(not scenario.dirty and not w.StudioRetryConfirm)
   assert(#scenarioRequests==4 and scenarioRequests[4].kind=='start' and not w.IsOpen)
 ''',
 'Retry can replay a clean Start on HUD even without bots':r'''
   function w:OSPlus_SetTrialPresence(value)self.present=value end
   tick();assert(not w.present);overlay(1);overlay(2)
   assert(w.present and w.overlay[5]);overlay(3)
   assert(scenario.restoreGeneration==1 and not w.StudioRetryConfirm and not w.IsOpen)
 ''',
 'edited setup prompts once, ignores double Retry and preserves edits on Cancel':r'''
   overlay(1);overlay(2);overlay(1);scenario.dirty=true;overlay(3)
   assert(w.IsOpen and w.StudioRetryConfirm and not w.confirmLocale and ctx.setupHeld and #logs==0)
   local n=scenarioSnapshots;local m=w.confirmCalls
   for i=1,100 do tick()end;assert(n==scenarioSnapshots and m==w.confirmCalls)
   pt=true;tick();assert(w.confirmLocale and w.confirmCalls==m+1)
   overlay(3);overlay(2);assert(w.StudioRetryConfirm and #scenarioRequests==4)
   overlay(30);assert(not w.StudioRetryConfirm and w.IsOpen and ctx.setupHeld and scenario.dirty)
   assert(scenarioRequests[5].kind=='cancelRetry' and not scenario.restoreGeneration and #logs==0)
   overlay(29);assert(#scenarioRequests==5 and scenario.dirty)
 ''',
 'discard confirms only the edits shown, then refreshes restored bot once':r'''
   enableStudio();overlay(1);overlay(2);overlay(1);scenario.dirty=true;overlay(3)
   local n=studioSelections;scenario.changedAgain=true;overlay(29)
   assert(w.StudioRetryConfirm and ctx.setupHeld and studioSelections==n and not scenario.restoreGeneration)
   overlay(29);assert(not w.StudioRetryConfirm and not ctx.setupHeld and not w.IsOpen)
   assert(scenario.restoreGeneration==1 and not scenario.dirty and studioSelections==n+1)
   overlay(29);tick();assert(scenario.restoreGeneration==1 and studioSelections==n+1 and #logs==0)
 ''',
 'hotkey Retry confirmation on the HUD never grants stale or unseen consent':r'''
   enableStudio();selectedUI.token='bot1';scenario.dirty=true;scenario.canRetry=true
   local ok,why=p.scenarioAction('retry',4);assert(not ok and why=='confirmRetry')
   overlay(29);assert(#scenarioRequests==1 and not scenario.restoreGeneration)
   tick();assert(w.StudioRetryConfirm and not w.IsOpen)
   overlay(29,3);assert(w.StudioRetryConfirm and not scenario.restoreGeneration)
   scenario.retryHold=true;overlay(29)
   assert(not w.StudioRetryConfirm and not w.IsOpen and scenario.heldRetry and ctx.setupHeld)
   assert(studioSelections==1 and scenario.restoreGeneration==1)
 ''',
 'dirty legacy Retry requests confirmation without closing and cannot bypass it':r'''
   overlay(1);scenario.canRetry=true;scenario.dirty=true;scenarioAction(2)
   tick();assert(w.IsOpen and w.StudioRetryConfirm and #logs==0)
   scenarioAction(2);scenarioAction(3);assert(#scenarioRequests==2 and w.StudioRetryConfirm)
   overlay(30);assert(w.IsOpen and scenario.dirty and not w.StudioRetryConfirm)
 ''',
 'an intent racing a Core edit cannot start or discard an earlier draft':r'''
   launchSetup();scenario.dirty=true;scenario.canRetry=true;overlay(3);assert(w.StudioRetryConfirm)
   w.SetupPendingAction=12;w.SetupPendingValue=1500;w.SetupPendingRevision=4;w.SetupPendingToken=''
   overlay(29);assert(not scenario.restoreGeneration and not scenario.retryPending)
   w.SetupPendingAction=12;w.SetupPendingValue=1200;overlay(2)
   for _,r in ipairs(scenarioRequests)do assert(r.kind~='start' and r.kind~='confirmRetry')end
 ''',
 **{'retry confirmation expires on '+name:r'''
   overlay(1);scenario.canRetry=true;scenario.dirty=true;overlay(3);assert(w.StudioRetryConfirm)
 '''+event+r'''
   tick();assert(not w.StudioRetryConfirm and not scenario.retryPending)
   overlay(29);assert(not scenario.restoreGeneration and scenario.dirty)
 ''' for name,event in [
   ('closing the panel','w.IsOpen=false'),('navigation','w.ActiveKind=3'),
   ('taking over input','blocked=true'),('a placement draft','w.BotPlacing=true'),
   ('host readiness loss','ctx.host=true;ctx.ready=false;ctx.canManageShared=false'),
   ('a sequence edit','w.SequencePendingAction=1'),('opening Friends','overlay(5)')]},
 'transient capture failure explains return to free play even with an old Retry point':r'''
   scenario.startCaptureFailed=true;scenario.canRetry=true;scenario.saved=true
   scenario.status='Free play resumed. Start again when the field is clear.'
   scenario.retryUnavailableReason=scenario.status;scenario.retryKeepsGoals=true
   tick();assert(w.overlay[10]==scenario.status and w.overlay[5])
   pt=true;tick();assert(w.overlay[10]=='Treino livre retomado. Inicie de novo quando o campo estiver livre.')
 ''',
 'no duplicate drill status in free play or PT trial':r'''
   overlay(1);overlay(2);assert(w.overlay[8]=='Free practice' and w.overlay[10]=='')
   scenario.hasSequence=true;pt=true;overlay(1);overlay(2);assert(w.overlay[8]=='Desafio' and w.overlay[10]=='')
 ''',
 'failed Start preserves changes and keeps the editor available':r'''
   overlay(1);failScenario='Wait for all participants to respawn';overlay(2)
   assert(w.IsOpen and ctx.setupHeld and #scenarioRequests==1 and w.message=='Wait for everyone to respawn.')
   scenario.saved=true;scenario.canRetry=true;overlay(2)
   assert(w.IsOpen and ctx.setupHeld and w.saved and w.overlay[4] and w.overlay[5])
 ''',
 'failed discard keeps the editor open and never implies a successful restore':r'''
   overlay(1);scenario.dirty=true;scenario.canRetry=true;overlay(3)
   failScenario='Wait for all participants to respawn';overlay(29)
   assert(w.IsOpen and ctx.setupHeld and scenario.dirty and not scenario.restoreGeneration)
   assert(w.message=='Wait for everyone to respawn.' and w.overlay[5])
 ''',
 'cleanup failure leaves Start usable for resuming free play':r'''
   scenario.cleanupPending=true;scenario.canStart=true;scenario.canEdit=false;scenario.canRetry=false
   tick();assert(w.overlay[4] and not w.overlay[5] and w.overlay[10]=='Reset is still paused. Select Start to resume Practice.')
   pt=true;tick();assert(w.overlay[4] and w.overlay[10]=='A restauração ainda está pausada. Selecione Iniciar para retomar o treino.')
 ''',
 'a transient busy snapshot cannot replay the last successful inspector refresh':r'''
   enableStudio();selectedUI.token='bot1'
   scenario.restoreGeneration=1;tick();local n=studioSelections
   scenario.restoreGeneration=nil;scenario.busy=true;scenarioGeneration=2;tick()
   scenario.restoreGeneration=1;scenario.busy=false;scenarioGeneration=3;tick();assert(studioSelections==n)
   scenario.restoreGeneration=2;scenarioGeneration=4;tick();assert(studioSelections==n+1)
 ''',
 'a non-editor HUD prompt allows cancellation and keeps My Striker open':r'''
   w.IsOpen=true;w.ActiveKind=1;scenario.dirty=true;scenario.canRetry=true
   overlay(3);assert(w.StudioRetryConfirm);overlay(30)
   assert(not w.StudioRetryConfirm and not scenario.restoreGeneration and w.IsOpen and w.ActiveKind==1)
 ''',
 'busy host keeps host identity but no save permissions and no guest instructions':r'''
   ctx.host=true;ctx.canManageShared=false;scenario.busy=true;scenario.setupPending=true;w.IsOpen=true;w.ActiveKind=6
   tick();assert(w.overlay[1] and w.overlay[7] and not w.overlay[4] and w.overlay[8]=='Setting up')
   assert(not w.scenario[5]:find('host',1,true))
 ''',
 'failed goal readiness keeps Setup open and explains recovery without a raw engine error':"""
   pt=true;overlay(1);failScenario='private.lua:1374: Practice goal receiver readback failed';overlay(2)
   assert(w.IsOpen and w.overlay[10]=='Falha ao preparar os gols. Saia do treino e entre novamente.')
 """,
 'free practice omits checkpoint tutorial but keeps failures':"scenario.status='Start a setup to retry it';tick();assert(w.overlay[10]=='');adapter.overlayError='Friends are unavailable right now.';tick();assert(w.overlay[10]=='Friends are unavailable right now.')",
 'closed HUD publishes without discovering roster':"tick();assert(overlayPublications==1 and snapshots==0 and w.overlay[3] and not w.overlay[2])",
 'unchanged closed HUD caches scenario and display':"tick();local n=scenarioSnapshots;for i=1,100 do tick()end;assert(scenarioSnapshots==n and overlayPublications==1 and snapshots==0)",
 'fresh launch readiness releases cached busy HUD without generation change':"ctx.ready=false;scenario.busy=true;scenario.canSave=false;scenario.canEdit=false;scenario.status='Finish the current action before starting';tick();assert(w.overlay[7] and not w.overlay[3]);local n=scenarioSnapshots;ctx.ready=true;scenario={busy=false,canSave=true,canEdit=true,status='',readyToStart=false};tick();assert(scenarioGeneration==1 and scenarioSnapshots==n+1 and not w.overlay[7] and w.overlay[3] and not w.overlay[6] and w.overlay[10]=='');for i=1,100 do tick()end;assert(scenarioSnapshots==n+1 and snapshots==0)",
 'host presentation readiness invalidates cache even when pawn already ready':"ctx.canManageShared=false;ctx.canCharacter=false;scenario.busy=true;scenario.canSave=false;tick();assert(ctx.ready and w.overlay[7]);local n=scenarioSnapshots;ctx.canManageShared=true;ctx.canCharacter=true;scenario={busy=false,canSave=true,canEdit=true,status=''};tick();assert(scenarioGeneration==1 and scenarioSnapshots==n+1 and w.overlay[3] and not w.overlay[6] and not w.overlay[7])",
 'guest presentation readiness releases social and resources without shared permission':"ctx.canManageShared=false;ctx.canCharacter=false;ctx.canAwakening=false;scenario.busy=true;tick();local n=scenarioSnapshots;ctx.canCharacter=true;ctx.canAwakening=true;scenario={busy=false,canSave=false,canRetry=false,status='Only the host controls saved setups'};tick();assert(scenarioSnapshots==n+1 and not w.overlay[7] and not w.overlay[3] and not w.overlay[6] and w.overlay[10]=='');overlay(5);overlay(6);assert(friends==1 and #requests==1 and #scenarioRequests==0)",
 'async preparation entering and leaving refreshes only capability transitions':"ctx.canCharacter=true;tick();local n=scenarioSnapshots;ctx.canManageShared=false;ctx.canCharacter=false;scenario.busy=true;tick();assert(w.overlay[7] and scenarioSnapshots==n+1);for i=1,20 do tick()end;assert(scenarioSnapshots==n+1);ctx.canManageShared=true;ctx.canCharacter=true;scenario.busy=false;tick();assert(not w.overlay[7] and scenarioSnapshots==n+2)",
 'Edit pauses once and opens the bot inspector directly':"enableStudio();overlay(1);assert(#scenarioRequests==1 and scenarioRequests[1].kind=='edit' and w.ActiveKind==6 and w.IsOpen and w.overlay[2] and selectedUI.token=='bot1');tick();assert(#scenarioRequests==1)",
 'Edit opens empty inspector with Add Bot available':"enableStudio();table.remove(snapshot.roster,2);overlay(1);assert(w.ActiveKind==6 and w.IsOpen and w.spawnAllowed and next(w.studioRows)==nil and w.studioDetail==nil)",
 'direct secondary arena navigation retains its page and requests pause once':"enableStudio();w.IsOpen=true;w.ActiveKind=3;tick();tick();assert(w.ActiveKind==3 and #scenarioRequests==1 and scenarioRequests[1].kind=='edit')",
 'direct editor navigation while switching queue cannot leave an unpaused editor behind':r'''
  enableStudio();w.IsOpen=true;w.ActiveKind=6;queue.busy=true
  failScenario='Finish changing queues before saving or retrying';tick()
  assert(w.IsOpen and w.ActiveKind==5 and not ctx.setupHeld and #scenarioRequests==0)
  assert(w.message=='Wait for the queue change to finish.' and snapshots==0)
  for i=1,10 do tick()end
  assert(#scenarioRequests==0 and #logs<=1)
  queue.busy=false;failScenario=nil;w.ActiveKind=3;tick();tick()
  assert(ctx.setupHeld and #scenarioRequests==1 and w.message=='')
 ''',
 'queue change never redirects a held editor or guests':r'''
  overlay(1);queue.busy=true;tick();assert(w.IsOpen and w.ActiveKind==6 and ctx.setupHeld)
  w.IsOpen=false;ctx.setupHeld=false;ctx.canManageShared=false;tick()
  w.IsOpen=true;w.ActiveKind=3;tick();assert(w.IsOpen and w.ActiveKind==3 and #scenarioRequests==1)
 ''',
 'closing setup keeps pause and persistent Start':"overlay(1);w.IsOpen=false;tick();assert(ctx.setupHeld and w.overlay[4] and #scenarioRequests==1)",
 'explicit Start closes setup and never immediately re-pauses':"overlay(1);overlay(2);tick();assert(#scenarioRequests==2 and scenarioRequests[2].kind=='start' and not w.IsOpen and not ctx.setupHeld and not w.overlay[2])",
 'Retry resumes the trial in one request by default':r'''
  launchSetup();scenario.hasSequence=true;scenario.canRetry=true
  overlay(3);tick()
  assert(#scenarioRequests==1 and scenarioRequests[1].kind=='retry' and scenarioRequests[1].revision==4)
  assert(#requests==0 and not ctx.setupHeld and not w.IsOpen and not w.overlay[2] and not w.overlay[4])
  assert(w.overlay[5] and w.overlay[8]=='Trial')
 ''',
 'held Retry exposes Start and waits until the host acts':r'''
  launchSetup();scenario.canRetry=true
  action(14);tick();assert(scenarioRequests[1].kind=='retryMode' and scenarioRequests[1].value==true and w.launch.hold)
  overlay(3);tick()
  assert(#scenarioRequests==2 and scenarioRequests[2].kind=='retry' and ctx.setupHeld and w.overlay[4] and w.overlay[5])
  assert(w.overlay[10]=='Restored · Press Start to play')
  overlay(2);tick();assert(not ctx.setupHeld and not w.IsOpen and #scenarioRequests==3 and scenarioRequests[3].kind=='start')
 ''',
 'Bots footer toggles hold independently of speed and uses fresh state':r'''
  launchSetup();w.ActiveKind=6
  action(14);action(14);tick()
  assert(#scenarioRequests==2 and scenarioRequests[1].value==true and scenarioRequests[2].value==false)
  assert(scenarioRequests[2].kind=='retryMode' and not w.launch.hold and w.launch.speed==1000)
  assert(ctx.setupHeld and w.ActiveKind==6 and #requests==0)
 ''',
 'coreAim keeps a distinct scalar receipt and confirms the exact destination once':r'''
  launchSetup();action(11,'coreAim')
  assert(w.BotPlacing and w.sceneBegin.kind==13 and w.sceneBegin.token=='coreAim')
  assert(sceneContexts[1].token=='coreAim' and sceneContexts[1].revision==4 and w.scenePreview.data==nil)
  assert(w.origin[1]==112 and w.origin[2]==-333 and w.origin[3]==110)
  assert(adapter.scenePlacement.token=='coreAim' and adapter.scenePlacement.receipt==1)
  for _,v in pairs(adapter.scenePlacement)do assert(type(v)~='table' and type(v)~='userdata')end
  confirmScene(13,'coreAim',-130,445,5);tick()
  local dest=scenePlaces[1]
  assert(#scenePlaces==1 and sceneClears==1 and dest.token=='coreAim' and dest.kind==13 and dest.revision==4)
  assert(dest.point.receipt==1 and dest.point.x==-130 and dest.point.y==445 and dest.point.z==5)
  assert(ctx.setupHeld and w.ActiveKind==3 and not adapter.scenePlacement and #requests==0)
 ''',
 'rejected aim is consumed once with an actionable error in either locale':r'''
  launchSetup();failScenePlace='private.lua:123: invalid launch'
  for _,lang in ipairs({false,true})do
   pt=lang;action(11,'coreAim');confirmScene(13,'coreAim');tick()
   assert(w.message:find(pt and 'Escolha uma direção' or 'Aim away',1,true) and not w.message:find('private.lua',1,true))
   assert(not adapter.scenePlacement and ctx.setupHeld and w.IsOpen)
  end
  assert(sceneClears==2 and #scenePlaces==0 and #scenarioRequests==0)
 ''',
 **{f'Core aim expires if {reason} during placement':f'''
  launchSetup();action(11,'coreAim');assert(w.BotPlacing and adapter.scenePlacement)
  {guard}
  confirmScene(13,'coreAim')
  assert(sceneClears==1 and not adapter.scenePlacement and #scenePlaces==0 and #scenarioRequests==0)
 ''' for reason,guard in [
   ('host opens Bots','w.ActiveKind=6'),('panel closes','w.IsOpen=false'),
   ('host rights are lost','ctx.canManageShared=false;ctx.host=false'),
   ('play resumes','ctx.setupHeld=false;scenario.paused=false;scenario.readyToStart=false;scenario.canStart=false'),
   ('a scenario operation starts','scenario.busy=true'),('cleanup starts','scenario.cleanupPending=true'),
 ]},
 'origin and direction confirmations cannot be interchanged even for the same Core actor':r'''
  launchSetup();action(11,'coreAim');confirmScene(13,'core')
  action(11,'core');confirmScene(13,'coreAim')
  action(11,'coreAim');confirmScene(12,'coreAim')
  action(11,'coreAim');confirmScene(13,'coreAim',1,2,3,3)
  action(11,'coreAim');w.BotPlacing=false;tick();confirmScene(13,'coreAim')
  assert(#sceneContexts==5 and #scenePlaces==0 and sceneClears==5 and not adapter.scenePlacement)
 ''',
 'Core speed field publishes exact integer endpoints and intermediate edits':r'''
  launchSetup()
  for i,speed in ipairs({0,1,1250,2999,3000})do
   action(12,'',speed);tick()
   local item=scenarioRequests[i]
   assert(item.kind=='coreSpeed' and item.revision==4 and item.value==speed)
   assert(w.launch.speed==speed and not w.launch.hold and #scenarioRequests==i and #requests==0)
  end
  assert(ctx.setupHeld and w.IsOpen and clears==5 and #scenePlaces==0)
 ''',
 'Core reset leaves retry mode intact and never calls Respawn Core':r'''
  launchSetup();scenario.coreAimed=true;scenario.coreAimX=210;scenario.coreAimY=21
  scenario.corePositioned=true;scenario.coreX=40;scenario.coreY=-30
  action(14);tick();local before=w.launch.detail
  action(13);tick()
  assert(#scenarioRequests==2 and scenarioRequests[2].kind=='coreReset' and scenarioRequests[2].value==nil)
  assert(w.launch.speed==0 and w.launch.hold and before~=w.launch.detail and ctx.setupHeld and #requests==0 and #scenePlaces==0)
 ''',
 'launch panel translates and caches unchanged display across idle ticks':r'''
  launchSetup();assert(launchPaints==1 and w.launch.speed==1000 and not w.launch.hold and #w.launch.detail>0)
  local before=w.launch.detail;local reads=scenarioSnapshots
  for i=1,100 do tick()end
  assert(launchPaints==1 and reads==scenarioSnapshots)
  pt=true;tick();assert(launchPaints==2 and #w.launch.detail>0 and w.launch.detail~=before)
  scenarioGeneration=scenarioGeneration+1;tick();assert(launchPaints==2)
  for i=1,10 do tick()end
  assert(launchPaints==2 and #scenarioRequests==0)
 ''',
 'Start and Retry shortcuts publish once per binding change and after input ownership returns':r'''
  local version,start,retry,writes=0,{key='K'},{key='L'},0
  p.trialKeys=function(previous)if previous~=version then return version,start,retry end end
  function w:OSPlus_SetTrialKeys(s,r)assert(s==start and r==retry);writes=writes+1 end
  launchSetup();for i=1,20 do tick()end;assert(writes==1)
  version=1;start={key='J'};tick();tick();assert(writes==2)
  blocked=true;tick();tick();assert(writes==2)
  blocked=false;tick();tick();assert(writes==3)
  ctx.canManageShared=false;ctx.host=false;version=2;tick();assert(writes==3)
  assert(#scenarioRequests==0 and #requests==0)
 ''',
 'Core speed rejected by game resets the draft without leaking private text or resuming':r'''
  launchSetup();w.launch.speed=2300;failScenario='private.lua:125: setup mutation denied'
  action(12,'',2300);tick()
  assert(w.launch.speed==1000 and not w.launch.hold and ctx.setupHeld and w.IsOpen)
  assert(#scenarioRequests==0 and #requests==0 and #logs==1 and w.message~='' and not w.message:find('private.lua',1,true))
 ''',
 'malformed speed and foreign target cannot reach actor or scenario commands':r'''
  launchSetup()
  for _,value in ipairs({-1,3001,22.5,math.huge,-math.huge,0/0,'500'})do action(12,'',value)end
  for _,kind in ipairs({12,13,14})do action(kind,'bot1',500)end
  assert(clears==10 and #scenarioRequests==0 and #requests==0 and #sceneContexts==0 and scenario.coreSpeed==1000)
 ''',
 'Core settings belong to Setup and cannot be sent from bot or picker pages':r'''
  launchSetup()
  for _,page in ipairs({1,2,4,6,7,8})do
   w.ActiveKind=page;action(12,'',500);action(13);action(11,'coreAim')
  end
  assert(clears==18 and #scenarioRequests==0 and #requests==0 and #sceneContexts==0)
 ''',
 **{f'launch and retry controls reject {reason}':f'''
  launchSetup();{guard}
  for _,kind in ipairs({{12,13,14}})do action(kind,'',500,{revision})end
  action(11,'coreAim',0,{revision})
  assert(clears==4 and #scenarioRequests==0 and #requests==0 and #sceneContexts==0)
 ''' for reason,guard,revision in [
   ('stale revision','',3),('blocked input','blocked=true',4),('closed panel','w.IsOpen=false',4),
   ('unready controller','ctx.ready=false',4),('guest','ctx.canManageShared=false;ctx.host=false',4),
   ('unpaused world','ctx.setupHeld=false;scenario.paused=false;scenario.readyToStart=false;scenario.canStart=false',4),
   ('busy scenario','scenario.busy=true;scenarioGeneration=2',4),('placement draft','w.BotPlacing=true',4),
   ('pending cleanup','scenario.cleanupPending=true;scenarioGeneration=2',4),
   ('pending bot edit',"enableStudio();tick();selectedUI.operation={kind=8,token='bot1'};snapshot.pending=true;generation=generation+1",4)
 ]},
 'retired Save action is inert on HUD':"overlay(4);assert(#scenarioRequests==0 and #requests==0)",
 'rebind refusal keeps setup open and directs recipe repair for Start and Retry':r'''
  overlay(1);scenario.canRetry=true
  failScenario="private.lua:2224: Review this bot's sequence before starting: Step 2: Wait for the current ability to finish"
  local expected="Open the bot's editor and review its sequence before starting."
  for _,kind in ipairs({2,3})do
   overlay(kind);assert(w.IsOpen and ctx.setupHeld and scenario.canRetry and #scenarioRequests==1)
   assert(w.overlay[10]==expected and w.message==expected)
   tick();assert(w.overlay[10]==expected and w.overlay[4])
  end
  assert(#logs==2 and logs[1]:find(failScenario,1,true))
  failScenario=nil;overlay(2);assert(not w.IsOpen and not ctx.setupHeld and w.overlay[10]~=expected)
 ''',
 'rebind refusal has localized recovery without exposing native diagnostics':r'''
  pt=true;overlay(1)
  failScenario="C:/Private/party_practice.lua:2224: Review this bot's sequence before starting: native ability object 0x123 rejected"
  overlay(2)
  local expected="Abra o editor do bot e revise a sequência antes de iniciar."
  assert(w.overlay[10]==expected and w.message==expected and w.IsOpen and ctx.setupHeld)
  tick();assert(w.overlay[10]==expected and #scenarioRequests==1)
 ''',
 'Friends does not request pause from free practice':"overlay(5);assert(friends==1 and #scenarioRequests==0 and not ctx.setupHeld and not w.IsOpen)",
 'sequence refusal selects exact named bot among six without running Edit or altering checkpoint':r'''
  enableStudio();for i=2,6 do snapshot.roster[i+1]={token='bot'..i,name='Defender '..i,characterId='CD_Mako',level=5,maxLevel=10,isBot=true,canEdit=true,team=2}end
  selectedUI.token='bot1';snapshot.newBotToken='bot6';scenario.canRetry=true
  local selectedAtFailure,reads=selectedUI.token,0
  p.scenarioFailure=function(revision)reads=reads+1;return {revision=revision,botToken='bot4',reason='sequence_after_character_change'}end
  failScenario='private.lua:2224: Review this bot\'s sequence before starting: Step 9: Unsupported action'
  overlay(3)
  assert(selectedAtFailure=='bot1' and selectedUI.token=='bot4' and w.IsOpen and w.ActiveKind==6 and w.studioDetail.token=='bot4')
  assert(w.overlay[10]=='Defender 4: Review this sequence before starting.' and w.message==w.overlay[10])
  assert(not ctx.setupHeld and scenario.canRetry and #scenarioRequests==0 and #requests==0 and selectedUI.selectedIndex==nil)
  local inspected=snapshots;for i=1,20 do tick()end
  assert(reads==1 and snapshots==inspected and selectedUI.token=='bot4' and #scenarioRequests==0 and not ctx.setupHeld)
 ''',
 'Start and Retry refusal preserve existing pause and use localized exact identity':r'''
  enableStudio();overlay(1);scenario.canRetry=true;pt=true
  p.scenarioFailure=function(revision)return {revision=revision,botToken='bot1',reason='sequence_after_character_change'}end
  failScenario='private.lua:42: Review this bot\'s sequence before starting: native object 0x123'
  for _,kind in ipairs({2,3})do
   overlay(kind);assert(w.ActiveKind==6 and selectedUI.token=='bot1' and ctx.setupHeld and scenario.canRetry and #scenarioRequests==1)
   assert(w.overlay[10]=='Training bot: Revise a sequência antes de iniciar.' and w.message==w.overlay[10])
  end
  failScenario=nil;overlay(2);assert(not w.IsOpen and not ctx.setupHeld and w.overlay[10]~='Training bot: Revise a sequência antes de iniciar.')
 ''',
 'stale missing or nonbot failure identity never changes editor selection':r'''
  enableStudio();overlay(1);selectedUI.token='bot1'
  failScenario='Review this bot\'s sequence before starting: Unsupported action'
  for _,failure in ipairs({{revision=3,botToken='bot1',reason='sequence_after_character_change'},
   {revision=4,botToken='missing',reason='sequence_after_character_change'},
   {revision=4,botToken='self',reason='sequence_after_character_change'},
   {revision=4,botToken='bot1',reason='unknown'}})do
   p.scenarioFailure=function()return failure end
   local n=studioSelections;overlay(2);assert(selectedUI.token=='bot1' and studioSelections==n and #scenarioRequests==1)
   assert(w.overlay[10]=="Open the bot's editor and review its sequence before starting.")
  end
 ''',
 'unready or noneditable bot and active placement keep current editing context':r'''
  enableStudio();overlay(1);selectedUI.token='bot1'
  p.scenarioFailure=function()return {revision=4,botToken='bot1',reason='sequence_after_character_change'}end
  failScenario='Review this bot\'s sequence before starting: Unsupported action'
  local n=studioSelections;snapshot.roster[2].ready=false;overlay(2);assert(studioSelections==n)
  snapshot.roster[2].ready=true;snapshot.roster[2].canEdit=false;overlay(2);assert(studioSelections==n)
  snapshot.roster[2].canEdit=true;w.BotPlacing=true;overlay(2);assert(studioSelections==n and w.BotPlacing)
 ''',
 'guest refusal routing does not inspect host failure or select a bot':r'''
  enableStudio();ctx.canManageShared=false
  p.scenarioFailure=function()error('Guest must not inspect authoritative failure')end
  failScenario='Review this bot\'s sequence before starting: Unsupported action'
  for _,kind in ipairs({2,3})do overlay(kind)end
  assert(#scenarioRequests==0 and studioSelections==0 and not w.IsOpen and #logs==0)
 ''',
 'Friends preserves existing paused setup':"overlay(1);overlay(5);tick();assert(friends==1 and #scenarioRequests==1 and ctx.setupHeld and not w.IsOpen)",
 'unavailable Friends produces visible safe status':"failFriends=true;overlay(5);assert(w.overlay[10]=='Friends are unavailable right now.' and #logs==1)",
 'resources reuse scoped existing operations':"overlay(6);overlay(7);overlay(8);assert(#requests==3 and requests[1].action==2 and requests[2].action==3 and requests[3].action==4 and requests[3].token=='self')",
 'guest may replenish self but cannot edit start retry save or respawn core':"ctx.canManageShared=false;for _,kind in ipairs({1,2,3,4,8})do overlay(kind)end;overlay(6);overlay(7);assert(#scenarioRequests==0 and #requests==2 and requests[1].action==2 and requests[2].action==3)",
 'guest social is independent of host controls':"ctx.canManageShared=false;overlay(5);assert(friends==1 and #scenarioRequests==0)",
 'stale blocked and unready commands consumed without effects':"overlay(1,3);blocked=true;overlay(6);blocked=false;ctx.ready=false;overlay(5);assert(overlayClears==3 and #scenarioRequests==0 and #requests==0 and friends==0)",
 'queue badge updates without changing drill':"tick();queue.state=2;tick();assert(w.overlay[9]=='Finding match…' and #scenarioRequests==0);pt=true;tick();assert(w.overlay[9]=='Buscando partida…')",
 'missing native banner gets a timer on the existing queue button without redrawing every frame':r'''
  queue.state=2;queue.queue='ranked';queue.elapsed=605;queue.nativeBanner=false
  adapter.queueModeId='ranked';adapter.queueModeName='Competitive'
  tick();assert(w.overlay[9]=='10:05 · Competitive')
  local paints=overlayPublications
  queue.elapsed=605.9;tick();assert(overlayPublications==paints)
  queue.elapsed=606;tick();assert(w.overlay[9]=='10:06 · Competitive' and overlayPublications==paints+1)
  queue.nativeBanner=true;tick();assert(w.overlay[9]=='Queued · Competitive')
  queue.nativeBanner=false;queue.queue='other';queue.elapsed=0;tick();assert(w.overlay[9]=='00:00 · Queued')
  pt=true;queue.elapsed=3633;tick();assert(w.overlay[9]=='60:33 · Na fila')
  queue.state=1;tick();assert(w.overlay[9]=='Buscar partida' and #scenarioRequests==0)
 ''',
 'role requests, recovery, and match handoff supersede a stale timer':r'''
  queue.state=1;queue.busy=true;queue.pending='role';tick();assert(w.overlay[9]=='Updating role…')
  queue.recovering=true;queue.state=2;queue.elapsed=15;tick();assert(w.overlay[9]=='Checking queue…')
  pt=true;tick();assert(w.overlay[9]=='Verificando fila…')
  queue.handoff=true;tick();assert(w.overlay[9]=='Partida encontrada')
 ''',
 'match handoff takes priority over any stale search badge':"""
  queue.state=2;queue.handoff=true;tick();assert(w.overlay[9]=='Match found')
  queue.state=3;queue.handoff=nil;pt=true;tick();assert(w.overlay[9]=='Partida encontrada')
 """,
 'bot page shares cached roster and selected rule navigation':"w.IsOpen=true;w.ActiveKind=6;ctx.setupHeld=true;tick();local n=snapshots;tick();assert(snapshots==n and rowCalls==12 and w.rows[1].token=='bot1')",
}
results=[]
for name,case in CASES.items():
 lua=LuaRuntime(unpack_returned_tuples=True)
 lua.globals().M=lua.execute(SOURCE.read_text(encoding='utf-8-sig'))
 if 'SCENARIO.new(' in case:
  lua.globals().SCENARIO=lua.execute(SCENARIO.read_text(encoding='utf-8-sig'))
 lua.execute(SETUP)
 try:lua.execute(case);results.append({'name':name,'passed':True})
 except Exception as exc:results.append({'name':name,'passed':False,'error':str(exc)})
receipt={'passed':sum(r['passed'] for r in results),'total':len(results),'cases':results}
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if receipt['passed']==receipt['total'] else 1)
