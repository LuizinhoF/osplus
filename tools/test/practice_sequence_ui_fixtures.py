"""Exercise the real sequence adapter with scoped native-widget mailboxes."""
from pathlib import Path
import ast
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE = ROOT / 'mod/OSPlus/scripts/practice_bot_ui.lua'
SETUP_SOURCE = SOURCE.with_name('practice_setup_ui.lua').read_text(encoding='utf-8-sig')


def fixture(name, variable='SETUP'):
    """Reuse fixture declarations without executing other suites."""
    tree = ast.parse((ROOT / 'tools/test' / name).read_text(encoding='utf-8-sig'))
    return next(ast.literal_eval(node.value) for node in tree.body
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == variable for t in node.targets))


BASE = fixture('practice_bot_ui_fixtures.py')
SETUP = BASE + r'''
sequenceBuilds=0;sequenceRows={};sequenceProgress=0;sequenceClears=0
function w:OSPlus_BeginSequence(token,name,allowed,count,selected,status,version)
 sequenceBuilds=sequenceBuilds+1;sequenceRows={};self.SequenceGeneration=version;self.SequenceSelectedIndex=selected
 self.SequencePendingGeneration=version;self.sequenceAllowed=allowed;self.sequenceCount=count;self.sequenceName=name
end
function w:OSPlus_AddSequenceStep(index,label,detail,selected,executing)sequenceRows[index]={label=label,detail=detail,selected=selected,executing=executing}end
function w:OSPlus_SetSequenceEditor(...)self.editor={...}end
function w:OSPlus_SetBotBehavior(...)self.behavior={...};self.behaviorUpdates=(self.behaviorUpdates or 0)+1 end
function compactEditor()
 function w:OSPlus_SetStudioStepContext(overlap,timing)
   self.canOverlap=overlap;self.timing=timing;self.contextUpdates=(self.contextUpdates or 0)+1
 end
 function w:OSPlus_SetStudioWait(index,ms)
   assert(sequenceRows[index]);sequenceRows[index].wait=ms
 end
end
function w:OSPlus_SelectSequenceStep(index,status)
 assert(index==0 or sequenceRows[index]);self.selectionUpdates=(self.selectionUpdates or 0)+1
 assert(type(status)=='string');self.progress[2]=status
 if self.SequenceSelectedIndex>0 then sequenceRows[self.SequenceSelectedIndex].selected=false end
 self.SequenceSelectedIndex=index
 if index>0 then sequenceRows[index].selected=true end
end
function w:OSPlus_SetSequenceProgress(index,status)sequenceProgress=sequenceProgress+1;self.progress={index,status}end
function w:OSPlus_ClearSequenceIntent()sequenceClears=sequenceClears+1;self.SequencePendingAction=0 end
local originalAction=p.botRuleAction
p.botRuleAction=function(action,token,rule,revision)
 originalAction(action,token,rule,revision)
 if action==12 then
  snapshot.steps=nil;snapshot.hasRecipe=false;snapshot.configured=false
  snapshot.ai=nil;snapshot.aiReactionMs=nil
  snapshot.trigger=0;snapshot.reactionMs=0;snapshot.delay=0;snapshot.target=0;snapshot.triggerSlot=0
  return
 end
 if action==10 then
  local i=rule.sequenceIndex==0 and #rule.steps+1 or rule.sequenceIndex
  local old=rule.steps[i]
  rule.steps[i]={kind='move',point={x=rule.x,y=rule.y,z=rule.z},overlap=old and old.kind=='move' and old.overlap or nil}
 elseif action==5 then
  local step=rule.steps[rule.sequenceIndex];step.target_kind='point';step.target_token=nil
  step.point={x=rule.x,y=rule.y,z=rule.z}
 end
 if rule.steps then
  snapshot.steps=rule.steps;snapshot.configured=true;snapshot.hasRecipe=true
  for _,key in ipairs({'trigger','triggerSlot','actionSlot','reactionMs','delay','target','exitLeadMs','ai','aiReactionMs'})do snapshot[key]=rule[key]end
 end
 if action==9 then snapshot.name=rule.name end
end
function sequence(action,index)
 w.SequencePendingAction=action;w.SequencePendingIndex=index or adapter.selectedIndex
 w.SequencePendingToken=adapter.token;w.SequencePendingRevision=4
 w.SequencePendingGeneration=w.SequenceGeneration
 tick()
end
function pick(action,index)
 w.BotPendingSequenceIndex=index;w.BotPendingSequenceGeneration=w.SequenceGeneration
 w.BotPendingAction=action;tick()
end
function pauseForTemplate()
 w.SessionRevision=ctx.revision
 ctx.host=true
 scenario={paused=true,canEdit=true}
 setup={canManageShared=true,roster={{token='bot1',isBot=true,canEdit=true,ready=true,name='Juliette'}}}
 p.scenarioSnapshot=function()return scenario end
 p.setupSnapshot=function()return setup end
 snapshot.configured=false;snapshot.canManageShared=true
 snapshot.coreEnterAvailable=true;snapshot.coreExitAvailable=true
end
function apply(id)return adapter:applyTemplate(ctx,w,pt,'bot1',id)end
function scripted()
 pauseForTemplate()
 ctx.setupHeld=true
 snapshot.configured=true;snapshot.hasRecipe=true;snapshot.trigger=2;snapshot.reactionMs=140
 snapshot.steps={
    {kind='move',point={x=18,y=25,z=9},overlap=true},
    {kind='wait',seconds=.3},
    {kind='action',action_slot=1,target_kind='point',point={x=88,y=15,z=4}},
    {kind='wait',seconds=.3}}
 tick()
end
function drag(source,destination)
 w.SequencePendingDestinationIndex=destination
 sequence(24,source)
end
'''
CASES = {
    'direct final bot removal clears the field once and Undo restores the route under a fresh token': r'''
       compactEditor()
       local points,retirements={},0
       function w:OSPlus_ClearStudioStepPoints()points={}end
       function w:OSPlus_SetStudioStepPoint(i,kind,x,y,z)points[i]=x end
       function w:OSPlus_ClearStudioContext()retirements=retirements+1;points={}end
       snapshot.canRemove=true;scripted();undoWidget()
       assert(points[1]==18 and points[3]==88)
       failRequest=true;action(8);assert(retirements==0 and points[1]==18)
       failRequest=false;action(8)
       assert(adapter.operation.kind==8 and not adapter.token and retirements==1 and not next(points))
       local reads=snapshots;tick();adapter.operation=nil;removed={token='bot1',name='Kai',enabled=true};tick();tick()
       assert(w.IsOpen and w.ActiveKind==6 and retirements==1 and not next(points) and snapshots==reads)
       action(14);assert(adapter.operation.kind==14 and #undoRequests==1 and not next(points))
       adapter.operation=nil;removed=nil;snapshot.token='bot2';adapter:select('bot2');tick()
       assert(points[1]==18 and points[3]==88 and retirements==1 and w.undo.token=='')
    ''',
    'widget with only a route reset still clears removed waypoints': r'''
       local clears=0
       function w:OSPlus_ClearStudioStepPoints()clears=clears+1 end
       scripted();assert(clears==1);action(8);tick();assert(clears==2 and not adapter.token)
    ''',
    'context separates aim and timing, follows selection and preserves row widgets': r'''
       compactEditor();scripted()
       assert(sequenceRows[1].label=='Move' and sequenceRows[1].detail=='While moving')
       assert(sequenceRows[3].detail=='Aim · Marked point' and sequenceRows[2].wait==300)
       local reads,builds=snapshots,sequenceBuilds
       sequence(1,1);assert(w.canOverlap and w.timing=='' and w.behavior[3])
       sequence(1,3);assert(not w.canOverlap and w.timing=='300 ms after movement starts')
       assert(reads==snapshots and builds==sequenceBuilds)
       sequence(1,1);sequence(15);assert(not w.behavior[3] and sequenceRows[1].detail=='Wait for arrival')
       sequence(1,3);assert(w.timing=='300 ms after arrival')
       pt=true;tick();assert(w.timing=='300 ms após a chegada' and sequenceRows[3].detail=='Mira · Ponto marcado')
       sequence(1,3);assert(not w.canOverlap and w.timing=='')
    ''',
    'a second move always waits and keeps saved overlap for future steps': r'''
       compactEditor();scripted();sequence(1,1)
       sequence(5);assert(snapshot.steps[1].overlap and snapshot.steps[2].kind=='move')
       sequence(1,1);assert(not w.canOverlap and sequenceRows[1].detail=='Wait for arrival')
       sequence(15);assert(#requests==1 and snapshot.steps[1].overlap)
       sequence(8);assert(w.canOverlap and snapshot.steps[1].overlap and sequenceRows[1].detail=='While moving')
    ''',
    'inline wait buttons preserve selection, respect bounds and support undo': r'''
       compactEditor();scripted();sequence(1,3)
       sequence(25,2);assert(snapshot.steps[2].seconds==.25 and w.editor[1]==3 and sequenceRows[2].wait==250)
       assert(w.timing=='250 ms after movement starts')
       sequence(26,2);assert(snapshot.steps[2].seconds==.3 and w.editor[1]==3)
       sequence(8);assert(snapshot.steps[2].seconds==.25 and w.editor[1]==3)
       sequence(1,3);sequence(26,4);assert(w.editor[1]==0 and snapshot.steps[4].seconds==.35)
       snapshot.steps[2].seconds=.01;snapshot.steps[4].seconds=59.99;generation=generation+1;tick()
       sequence(25,2);sequence(26,4);assert(sequenceRows[2].wait==0 and sequenceRows[4].wait==60000)
       local count=#requests;sequence(25,2);sequence(26,4);assert(#requests==count)
    ''',
    'inline waits ignore wrong type, stale, competing, unpaused and unauthorized edits': r'''
       compactEditor();scripted();sequence(25,1);sequence(26,3)
       ctx.setupHeld=false;sequence(25,2);ctx.setupHeld=true;ctx.host=false;sequence(26,2)
       ctx.host=true;w.SetupPendingAction=1;sequence(25,4);w.SetupPendingAction=0
       setup.pending=true;sequence(25,2);setup.pending=false
       w.SequenceGeneration=w.SequenceGeneration-1;sequence(26,4)
       assert(#requests==0 and snapshot.steps[2].seconds==.3 and snapshot.steps[4].seconds==.3)
       ctx.canManageShared=false;tick();assert(not sequenceRows[2].wait)
    ''',
    'first action reflects WHEN changes without rebuilding the sequence': r'''
       compactEditor();snapshot.target=1;snapshot.trigger=3;snapshot.reactionMs=120;tick()
       sequence(1,1);assert(w.timing=='120 ms after Core enters range' and sequenceRows[1].detail=='Aim · Core')
       local builds=sequenceBuilds
       snapshot.trigger=4;snapshot.exitLeadMs=180;generation=generation+1;tick()
       assert(w.timing=='180 ms before predicted Core exit' and builds==sequenceBuilds)
       snapshot.trigger=2;snapshot.triggerSlot=1;generation=generation+1;tick()
       assert(w.timing=='120 ms after I use Primary')
       snapshot.trigger=1;generation=generation+1;tick();assert(w.timing=='120 ms after Start')
       snapshot.trigger=0;generation=generation+1;tick();assert(w.timing=='On Start')
       local updates=w.contextUpdates;generation=generation+1;tick();assert(updates==w.contextUpdates and builds==sequenceBuilds)
    ''',
    'overview is the default and reselecting the open step collapses without touching gameplay or progress': r'''
       scripted()
       assert(w.editor[1]==0 and w.SequenceSelectedIndex==0 and w.sequenceCount==4)
       for _,row in ipairs(sequenceRows)do assert(not row.selected)end
       local builds,reads,version=sequenceBuilds,snapshots,w.SequenceGeneration
       sequence(1,2)
       assert(w.editor[1]==2 and w.editor[2]==2 and sequenceRows[2].selected)
       sequence(1,2)
       assert(w.editor[1]==0 and not sequenceRows[2].selected and w.selectionUpdates==2)
       assert(reads==snapshots and sequenceBuilds==builds and w.SequenceGeneration==version and #requests==0)
       sequence(1,3);snapshot.step_index=3;snapshot.state='running';generation=generation+1
       sequence(1,3)
       assert(w.editor[1]==0 and w.progress[1]==3 and not sequenceRows[3].selected and sequenceRows[3].executing)
       assert(#requests==0 and not w.editor[7])
    ''',
    'collapse survives republish, mode switches and changing bots with distinct selections': r'''
       scripted();sequence(1,3);sequence(1,3)
       generation=generation+1;pt=true;tick()
       assert(w.editor[1]==0 and w.sequenceCount==4)
       sequence(16);sequence(16)
       assert(w.editor[1]==0 and w.sequenceCount==4)
       snapshot.token='bot2';adapter:select('bot2');tick();sequence(1,4)
       snapshot.token='bot1';adapter:select('bot1');tick();assert(w.editor[1]==0)
       snapshot.token='bot2';adapter:select('bot2');tick();assert(w.editor[1]==4)
       w.IsOpen=false;tick();w.IsOpen=true;tick();assert(w.editor[1]==4)
       assert(#requests==2)
    ''',
    'overview fallback works without an incremental widget and reselect clears rejected editor state first': r'''
       w.OSPlus_SelectSequenceStep=nil;scripted()
       sequence(1,2);assert(w.editor[1]==2 and sequenceRows[2].selected)
       w.SequencePendingKind=2;w.SequencePendingDurationMs=99999;sequence(2)
       assert(adapter.sequenceError and w.editor[1]==2)
       sequence(1,2);assert(not adapter.sequenceError and w.editor[1]==2 and w.editor[5]==300)
       sequence(1,2);assert(w.editor[1]==0 and not sequenceRows[2].selected and #requests==0)
    ''',
    'overview can add steps and undo directly back into a collapsed script': r'''
       scripted()
       sequence(3);assert(w.editor[1]==5);sequence(8)
       assert(w.editor[1]==0 and w.sequenceCount==4)
       sequence(4);assert(w.editor[1]==5);sequence(8)
       assert(w.editor[1]==0 and w.sequenceCount==4)
       pick(10,0);assert(w.editor[1]==5);sequence(8)
       assert(w.editor[1]==0 and w.sequenceCount==4 and #requests==6)
    ''',
    'drag from the overview preserves overlap aim delay trigger route and Undo while keeping rows collapsed': r'''
       local points,clears={},0
       function w:OSPlus_ClearStudioStepPoints()points={};clears=clears+1 end
       function w:OSPlus_SetStudioStepPoint(i,kind,x,y,z)points[i]={x=x,kind=kind}end
       scripted();local old=w.SequenceGeneration
       drag(1,4)
       assert(#requests==1 and requests[1].action==1 and w.editor[1]==0 and w.editor[7])
       assert(w.SequenceGeneration~=old and clears==2 and points[4].x==18 and points[2].x==88)
       assert(snapshot.steps[4].overlap and snapshot.steps[2].action_slot==1 and snapshot.steps[1].seconds==.3)
       assert(snapshot.trigger==2 and snapshot.reactionMs==140)
       sequence(8)
       assert(#requests==2 and w.editor[1]==0 and not w.editor[7] and clears==3)
       assert(points[1].x==18 and points[3].x==88 and snapshot.steps[1].overlap)
    ''',
    'dragging up down or across identical waits always follows the originally open row': r'''
       scripted();sequence(1,2)
       drag(1,4);assert(w.editor[1]==1 and w.editor[2]==2 and sequenceRows[1].selected)
       drag(4,1);assert(w.editor[1]==2 and sequenceRows[2].selected)
       drag(2,4);assert(w.editor[1]==4 and sequenceRows[4].selected and w.editor[5]==300)
       drag(2,1);assert(w.editor[1]==4 and w.editor[2]==2)
       sequence(8);sequence(8);assert(w.editor[1]==2 and w.editor[2]==2)
       w.SequencePendingDestinationIndex=3;sequence(7,2)
       assert(w.editor[1]==3 and sequenceRows[3].selected)
    ''',
    'each source destination and open-row combination tracks step identity and undoes to the original selection': r'''
       scripted()
       for open=0,4 do
           if open>0 then sequence(1,open) end
           for from=1,4 do
               for dest=1,4 do
                   local count=#requests
                   drag(from,dest)
                   local position=open
                   if open==from then position=dest
                   elseif from<open and open<=dest then position=open-1
                   elseif dest<=open and open<from then position=open+1 end
                   assert(w.editor[1]==position and adapter.selectedIndex==position)
                   for i,row in ipairs(sequenceRows)do assert(row.selected==(i==position))end
                   if from~=dest then
                       assert(#requests==count+1 and w.editor[7]);sequence(8)
                       assert(w.editor[1]==open and not w.editor[7] and #requests==count+2)
                   else assert(#requests==count)end
               end
           end
       end
    ''',
    'two hundred steps support endpoint drag and collapse with no idle reconfiguration': r'''
       scripted();snapshot.steps={}
       for i=1,200 do snapshot.steps[i]={kind='wait',seconds=i/1000}end
       generation=generation+1;tick()
       sequence(1,200);drag(200,1)
       assert(w.editor[1]==1 and w.editor[5]==200 and sequenceRows[1].selected)
       sequence(1,1);drag(1,200)
       assert(w.editor[1]==0 and w.sequenceCount==200 and snapshot.steps[200].seconds==.2)
       local builds,reads=sequenceBuilds,snapshots
       for i=1,200 do tick() end
       assert(builds==sequenceBuilds and reads==snapshots and #requests==2)
    ''',
    'drag ignores invalid endpoints same slot and identical sequences without rewriting or shifting selection': r'''
       scripted();local builds,version=sequenceBuilds,w.SequenceGeneration
       for _,i in ipairs({0,-1,5,1.5,"2",false,math.huge})do drag(i,3);drag(1,i)end
       drag(3,3)
       assert(w.editor[1]==0 and sequenceBuilds==builds and w.SequenceGeneration==version and #requests==0)
       drag(3,4);sequence(1,2)
       drag(2,3)
       assert(#requests==1 and w.editor[1]==2 and #adapter.histories.bot1==1 and #logs==0)
    ''',
    'drag rejects stale identity at each boundary and external replacement invalidates editor selection': r'''
       scripted();sequence(1,1);local version=w.SequenceGeneration
       for _,test in ipairs({{4,'bot2',version},{3,'bot1',version},{4,'bot1',version-1}})do
           w.SequencePendingRevision=test[1];w.SequencePendingToken=test[2];w.SequencePendingGeneration=test[3]
           w.SequencePendingAction=24;w.SequencePendingIndex=1;w.SequencePendingDestinationIndex=4;tick()
       end
       w.SessionRevision=3;drag(1,4);w.SessionRevision=4
       snapshot.steps[2].seconds=.9;generation=generation+1;drag(1,4)
       assert(#requests==0 and w.editor[1]==0 and not w.editor[7] and sequenceClears==6)
       assert(w.SequenceGeneration~=version and snapshot.steps[1].kind=='move' and snapshot.steps[2].seconds==.9)
    ''',
    'drag refuses disabled ownership pending operations unavailable rows blocked input and reactive mode': r'''
       scripted()
       ctx.host=false;drag(1,4);ctx.host=true
       ctx.canManageShared=false;drag(1,4);ctx.canManageShared=true;tick()
       for _,v in ipairs({'isBot','canEdit','ready'})do setup.roster[1][v]=false;drag(1,4);setup.roster[1][v]=true end
       setup.pending=true;drag(1,4);setup.pending=false
       scenario.busy=true;drag(1,4);scenario.busy=false
       setup.canManageShared=false;drag(1,4);setup.canManageShared=true
       snapshot.allowed=false;drag(1,4);snapshot.allowed=true
       for _,key in ipairs({'StudioWaiting','BotPlacing','PendingReady','PendingBusy','OverlayBusy','OverlayPresetBusy','OpenRequestReady'})do
           w[key]=true;drag(1,4);w[key]=false
       end
       blocked=true;drag(1,4);blocked=false;tick()
       w.IsOpen=false;drag(1,4);w.IsOpen=true;tick()
       assert(#requests==0 and not w.editor[7] and snapshot.steps[1].kind=='move')
       sequence(16);drag(1,4)
       assert(#requests==1 and snapshot.ai==1 and snapshot.steps[1].kind=='move')
    ''',
    'failed drag leaves current selection and accepted history intact': r'''
       scripted();sequence(1,3);failRequest=true
       drag(1,3)
       assert(#requests==0 and w.editor[1]==3 and not w.editor[7] and snapshot.steps[1].kind=='move')
       failRequest=false;drag(1,3)
       assert(#requests==1 and w.editor[1]==2 and w.editor[7] and snapshot.steps[3].kind=='move')
    ''',
    'reactive returns never seed an empty script and keep a draft WHEN': r'''
       pauseForTemplate();tick()
       assert(w.sequenceCount==0 and w.behavior[1]==0 and w.behavior[2]==180 and w.behavior[4])
       w.BotPendingTrigger=3;w.BotPendingReactionMs=123;action(1)
       assert(#requests==0)
       sequence(16)
       assert(snapshot.ai==1 and snapshot.aiReactionMs==180 and #snapshot.steps==0 and snapshot.trigger==3)
       assert(w.behavior[1]==1 and w.sequenceCount==0 and not w.editor[7])
       sequence(18);sequence(22);sequence(17);sequence(17)
       assert(snapshot.ai==3 and snapshot.aiReactionMs==155 and snapshot.reactionMs==123)
       sequence(16)
       assert(requests[#requests].action==12 and not snapshot.configured and w.sequenceCount==0)
       assert(w.display[7]==3 and w.advanced[2]==123 and w.behavior[1]==0)
       sequence(16);assert(snapshot.aiReactionMs==155);sequence(16)
       sequence(4)
       assert(#snapshot.steps==1 and snapshot.steps[1].kind=='wait' and snapshot.trigger==3 and snapshot.reactionMs==123)
    ''',
    'active range projection follows Strike rather than the dormant script': r'''
       pauseForTemplate();tick();sequence(4)
       snapshot.trigger=0;snapshot.actionSlot=3;snapshot.target=0;generation=generation+1
       sequence(16)
       assert(w.display[5]==0 and w.display[6]==1 and w.display[7]==3 and w.advanced[2]==180)
       assert(snapshot.trigger==0 and snapshot.actionSlot==3)
       sequence(16)
       assert(w.display[5]==3 and w.display[6]==0 and w.display[7]==0)
    ''',
    'empty reactive bot clears to a stationary target without an invented draft': r'''
       pauseForTemplate();snapshot.ai=2;snapshot.aiReactionMs=0;snapshot.steps={}
       snapshot.configured=true;snapshot.hasRecipe=true;snapshot.status='Watching for the Core'
       tick();assert(w.sequenceCount==0 and w.behavior[2]==0 and w.progress[2]=='Watching for the Core')
       sequence(16);assert(w.sequenceCount==0 and w.progress[2]:find('Stationary target',1,true))
       assert(requests[1].action==12 and not adapter.triggerDrafts.bot1)
       for _,action in ipairs({17,18,20,21,22,23})do sequence(action)end
       assert(#requests==1)
    ''',
    'direct reaction input accepts exact integers and restores the prior delay after rejected values': r'''
       pauseForTemplate();tick();sequence(16)
       for _,ms in ipairs({0,1000,627})do
           w.SequencePendingDurationMs=ms;sequence(23)
           assert(snapshot.aiReactionMs==ms and w.behavior[2]==ms)
       end
       local saved=#requests
       for _,ms in ipairs({-1,1001,22.5,math.huge,'4',false})do
           w.SequencePendingDurationMs=ms;sequence(23)
           assert(#requests==saved and snapshot.aiReactionMs==627 and w.behavior[2]==627)
           assert(w.message=='Enter a whole number from 0 to 1000 ms.')
       end
       w.SequencePendingDurationMs=627;sequence(23)
       assert(#requests==saved and not adapter.sequenceError and w.message=='')
       sequence(17);assert(snapshot.aiReactionMs==602)
       failRequest=true;w.SequencePendingDurationMs=102;sequence(23)
       assert(w.behavior[2]==602 and snapshot.aiReactionMs==602)
    ''',
    'reaction buttons clamp and inactive frames do not recreate the editor': r'''
       pauseForTemplate();tick();sequence(16)
       for i=1,8 do sequence(17)end
       assert(snapshot.aiReactionMs==0)
       local before=#requests;sequence(17);sequence(20);assert(#requests==before)
       for i=1,40 do sequence(18)end
       assert(snapshot.aiReactionMs==1000)
       before=#requests;sequence(18);assert(#requests==before)
       sequence(21);assert(snapshot.ai==2 and w.behavior[2]==1000)
       sequence(22);assert(snapshot.ai==3);sequence(20);assert(snapshot.ai==1)
       local updates,reads=w.behaviorUpdates,snapshots
       for i=1,100 do tick()end
       assert(updates==w.behaviorUpdates and reads==snapshots)
    ''',
    'stale Run cannot replace an active policy and omitted delays always use the host default': r'''
       pauseForTemplate();tick();sequence(3);sequence(16);sequence(17);sequence(16)
       assert(w.behavior[2]==155)
       local before=#requests
       snapshot.ai=3;snapshot.aiReactionMs=nil
       action(2)
       assert(#requests==before and closes==0 and snapshot.ai==3 and w.behavior[2]==180)
       snapshot.configured=false;snapshot.status="Review the bot's range after changing awakenings"
       pt=true;adapter:select('bot1');tick()
       assert(w.progress[2]=='Confira o alcance do bot após trocar os despertares.')
    ''',
    'move overlap survives point replacement, row selection, duplication and undo': r'''
       pauseForTemplate();tick();pick(10,0)
       assert(not w.behavior[3] and sequenceRows[1].detail=='Continue on arrival')
       local version=w.SequenceGeneration
       sequence(15)
       assert(version~=w.SequenceGeneration and snapshot.steps[1].overlap and w.behavior[3])
       assert(sequenceRows[1].detail=='Continue while walking')
       sequence(3);assert(not w.behavior[3])
       sequence(1,1);assert(w.behavior[3] and w.selectionUpdates==1)
       w.BotPendingX=375;pick(10,1)
       assert(snapshot.steps[1].overlap and snapshot.steps[1].point.x==375)
       sequence(5)
       assert(snapshot.steps[2].overlap and w.SequenceSelectedIndex==2)
       sequence(15)
       assert(snapshot.steps[1].overlap and not snapshot.steps[2].overlap and not w.behavior[3])
       sequence(8);assert(snapshot.steps[2].overlap and w.behavior[3])
       pt=true;tick();assert(sequenceRows[2].detail=='Continuar em movimento')
    ''',
    'turning reactive returns on and off keeps selection and Undo but hides the route': r'''
       local points={}
       function w:OSPlus_ClearStudioStepPoints()points={}end
       function w:OSPlus_SetStudioStepPoint(i,kind,x,y,z)points[i]={kind=kind,x=x}end
       pauseForTemplate();tick();sequence(4);w.BotPendingX=400;pick(10,0);sequence(15)
       assert(points[2].x==400 and w.editor[7])
       sequence(16);assert(w.sequenceCount==0 and w.SequenceSelectedIndex==0 and not points[2] and not w.editor[7])
       assert(snapshot.steps[2].overlap and #snapshot.steps==2)
       local before=#requests
       for _,i in ipairs({1,2,3,4,5,6,7,8,15})do sequence(i,2)end
       action(1);pick(10,2);assert(#requests==before and snapshot.ai==1)
       w.SequencePendingName='Goalie';sequence(9)
       assert(snapshot.name=='Goalie' and snapshot.ai==1)
       sequence(16)
       assert(w.sequenceCount==2 and w.SequenceSelectedIndex==2 and w.editor[7] and points[2].x==400)
       sequence(8);assert(not snapshot.steps[2].overlap and #snapshot.steps==2)
    ''',
    'overlap requires the selected Move and rejected behavior edits retain published values': r'''
       pauseForTemplate();tick();pick(10,0);sequence(3)
       sequence(15,1);sequence(15,2)
       assert(#requests==2 and not snapshot.steps[1].overlap and not snapshot.steps[2].overlap)
       sequence(1,1);failRequest=true
       sequence(15);sequence(16)
       assert(#requests==2 and not snapshot.ai and not w.behavior[3] and w.behavior[1]==0)
       failRequest=false;sequence(8);assert(#snapshot.steps==1 and snapshot.steps[1].kind=='move')
    ''',
    'behavior commands refuse stale identity, old generations, guests and disabled bots': r'''
       pauseForTemplate();tick()
       local old=w.SequenceGeneration
       sequence(16)
       w.SequencePendingAction=16;w.SequencePendingGeneration=old;tick()
       assert(#requests==1 and snapshot.ai==1)
       ctx.host=false
       for i=15,23 do sequence(i)end
       ctx.host=true;blocked=true;sequence(16)
       blocked=false;w.IsOpen=false;sequence(16)
       w.IsOpen=true;tick();snapshot.allowed=false;sequence(16)
       assert(#requests==1 and snapshot.ai==1 and not w.behavior[4])
       snapshot.allowed=true;generation=generation+1;tick()
       snapshot.ai=3;sequence(17)
       assert(#requests==1 and w.behavior[1]==3)
    ''',
    'bot awakenings hand off the exact inspected bot to the paused host picker': r'''
       pauseForTemplate();tick()
       local opens=0
       p.openBotAwakenings=function(token,revision,widget,context,portuguese)
           assert(token=='bot1' and revision==4 and widget==w and context==ctx and portuguese==pt)
           opens=opens+1;widget:OSPlus_Navigate(2)
       end
       sequence(19);assert(opens==0 and w.message:find('Pause practice',1,true))
       ctx.setupHeld=true;ctx.host=false;sequence(19);assert(opens==0)
       ctx.host=true;pt=true;tick();sequence(19)
       assert(opens==1 and w.ActiveKind==2 and not adapter.visible and #requests==0)
       sequence(19);assert(opens==1)
    ''',
    'awakenings use the setup picker with bot identity, cached loadout and no personal edits': r'''
       pauseForTemplate();ctx.canAwakening=true;ctx.setupHeld=true
       local picker=assert(load(SETUP_SOURCE,'@practice_setup_ui.lua'))().new(p,adapter)
       p.openBotAwakenings=function(...)return picker:openBotAwakenings(...)end
       local reads=0
       p.setupGeneration=function()return generation end
       p.botAwakenings=function(token,revision)
           assert(token=='bot1' and revision==ctx.revision);reads=reads+1
           return {TD_SizeIncrease=reads==1}
       end
       function w:OSPlus_SetPersonal(...)self.personal={...}end
       function w:OSPlus_SetFilter(value)self.OverlayActiveOnly=value end
       w.OverlayActiveOnly=true;tick();sequence(16);sequence(19)
       assert(w.ActiveKind==2 and not w.OverlayActiveOnly and w.personal[6]:find('Juliette',1,true))
       assert(not picker:characterTarget() and picker:powerTarget().token=='bot1')
       assert(picker:powerTarget().equipped.TD_SizeIncrease and not w.personal[3] and not w.personal[5])
       for i=1,50 do picker:personalTick(ctx,w,false,false)end
       assert(reads==1 and #requests==1)
       generation=generation+1;picker:personalTick(ctx,w,false,true)
       assert(reads==2 and not picker:powerTarget().equipped.TD_SizeIncrease)
       w:OSPlus_Navigate(6);tick()
       assert(w.behavior[1]==1 and w.sequenceCount==0 and #requests==1)
    ''',
    'refused bot picker keeps the sequence visible and excludes private diagnostics': r'''
       pauseForTemplate();ctx.setupHeld=true;pt=true
       p.openBotAwakenings=function()error('lookup.lua:4: readback failed')end
       tick();sequence(3);sequence(19)
       assert(w.message=='Os despertares deste bot estão indisponíveis.' and #logs==1)
       assert(w.ActiveKind==6 and w.sequenceCount==1 and not adapter.sequenceError)
    ''',
    'recovery messages retain the failing step and clear a terminal RUN badge': r'''
       snapshot.steps={{kind='action',action_slot=3,target_kind='participant',target_token='self'},
           {kind='move',point={x=400,y=-235,z=0}}}
       snapshot.state='waiting';snapshot.step_index=2;snapshot.status='Step 2: waiting for previous ability'
       tick();assert(w.progress[1]==2 and sequenceRows[2].executing)
       assert(w.progress[2]=='Step 2 · Finishing the previous ability')
       local builds=sequenceBuilds
       snapshot.state='stopped';snapshot.status='Step 2: previous ability timed out';generation=generation+1
       tick();assert(w.progress[1]==0 and w.progress[2]=='Step 2 · Stopped. The previous ability is still active.')
       assert(sequenceBuilds==builds)
       pt=true;tick()
       assert(w.progress[1]==0 and not sequenceRows[2].executing)
       assert(w.progress[2]=='Etapa 2 · Parou. A habilidade anterior ainda está ativa.')
       for _,state in ipairs({'disarmed','armed','scheduled','invalid','complete'})do
           generation=generation+1;snapshot.state=state;snapshot.status=state;tick()
           assert(w.progress[1]==0)
       end
       snapshot.state='moving';snapshot.status='Step 2: walking to destination';generation=generation+1;tick()
       assert(w.progress[1]==2 and w.progress[2]=='Etapa 2 · A caminho do destino')
    ''',
    'HUD failure formatting localizes known cases and does not leak Lua paths': r'''
       assert(M.status('Step 2: previous ability timed out',true)=='Etapa 2 · Parou. A habilidade anterior ainda está ativa.')
       assert(M.status('Step 2: Practice clock unavailable',true)=='Etapa 2 · Cronômetro indisponível. Tente de novo.')
       assert(M.status('Step 1: Practice bot is already casting',true)=='Etapa 1 · Aguarde a habilidade atual do bot terminar.')
       assert(M.status('Step 2: Practice ability activity is unavailable',true):find('Etapa 2 · Falha ao verificar'))
       assert(M.status('...Scripts/test.lua:33: Step 3: Surprise failure',true)=='Etapa 3 · Confira esta etapa.')
       assert(M.status('Step 4: runtime.lua:44: Native bot walking was rejected',false):find('Step 4 · Bot could not move',1,true))
       assert(M.status('runtime.lua:33: Unknown',true)==nil and M.status(nil,false)==nil)
       pt=true;snapshot.state='stopped';snapshot.status='Step 2: runtime.lua:33: Unknown';tick()
       assert(w.progress[2]=='Etapa 2 · Confira esta etapa.' and w.display[10]==w.progress[2])
       snapshot.state='invalid';snapshot.status='runtime.lua:33: Unknown';generation=generation+1;tick()
       assert(w.progress[2]=='Revise a sequência' and w.display[10]==w.progress[2])
    ''',
    'only the current host on an idle paused setup may configure the selected bot': r'''
       pauseForTemplate();tick()
       local function reject(object,key,value)
         local previous=object[key];object[key]=value
         local ok,reason=apply(1)
         assert(not ok and type(reason)=='string' and #reason>0,key)
         object[key]=previous
       end
       reject(ctx,'ready',false);reject(ctx,'host',false);reject(ctx,'canManageShared',false)
       reject(ctx,'host',nil);reject(scenario,'canEdit',nil)
       reject(ctx,'revision',5);reject(w,'SessionRevision',3);reject(adapter,'token','bot2')
       reject(ctx,'world',{GetAddress=function()return 'next_world' end})
       reject(adapter,'spawn',{});reject(adapter,'operation',{});reject(w,'BotPlacing',true)
       reject(w,'SequencePendingAction',4);reject(w,'BotPendingAction',1)
       reject(scenario,'paused',false);reject(scenario,'busy',true);reject(scenario,'cleanupPending',true)
       reject(scenario,'canEdit',false);reject(setup,'pending',true);reject(setup,'canManageShared',false)
       for _,key in ipairs({'isBot','canEdit','ready'})do reject(setup.roster[1],key,false)end
       reject(setup.roster[1],'token','bot2')
       reject(snapshot,'canManageShared',false);reject(snapshot,'allowed',false)
       reject(snapshot,'configured',true);reject(snapshot,'hasRecipe',true)
       reject(snapshot,'steps',{{kind='wait',seconds=.3}})
       reject(snapshot,'coreEnterAvailable',false)
       for _,id in ipairs({0,1.5,4,'1'})do assert(not apply(id))end
       assert(not apply(nil) and not adapter.histories.bot1 and #requests==0 and #logs==0)
       assert(apply(1) and #requests==1)
    ''',
    'spawn passes its template to a single committed operation and cancellation drops it': r'''
       adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false)
       adapter.spawn.template=1
       adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false)
       assert(adapter.spawn.template==nil and #cancellations==1)
       adapter.spawn.template=2
       w.BotPendingToken='';w.BotPendingCharacterId='CD_Kai';w.BotPlacing=false;action(6)
       assert(not adapter.spawn and adapter.operation.template==2 and adapter.operation.kind==6)
       assert(#requests==1 and requests[1].rule.template==nil)
       tick();assert(not adapter.spawn and adapter.operation.template==2 and #requests==1)
       ctx.revision=5;tick();assert(not adapter.operation)
    ''',
    'a refused drill cannot create a phantom step or Undo history': r"""
       pauseForTemplate();tick()
       p.botRuleAction=function()return false,'Player ability triggers are unavailable in this session' end
       local ok,reason=apply(3);tick()
       assert(not ok and reason:find('Ability triggers') and not adapter.histories.bot1)
       assert(#requests==0 and #logs==1 and w.sequenceCount==0 and not w.editor[7])
    """,
    'failed starter drill never writes history or removes a prior draft': r'''
       pauseForTemplate();pt=true;tick();w.BotPendingTrigger=0;action(1)
       local draft=adapter.triggerDrafts.bot1
       failRequest=true;failReason='...unavailable.lua:23: Internal failure'
       local ok,reason=apply(1)
       assert(not ok and reason=='Não foi possível preparar este bot.' and not adapter.histories.bot1)
       assert(#requests==0 and #logs==1 and adapter.triggerDrafts.bot1==draft)
    ''',
    'bare execution states are player-facing in English and Portuguese': r'''
      local labels={
        disarmed={'Ready to start','Pronta para iniciar'},armed={'Waiting for trigger','Aguardando a condição'},
        running={'Running','Em execução'},waiting={'Waiting','Aguardando'},scheduled={'Waiting for action','Aguardando a ação'},
        complete={'Finished','Concluída'},stopped={'Stopped','Interrompida'},invalid={'Review the sequence','Revise a sequência'},
        ['Sequence complete']={'Finished','Concluída'}}
      for state,label in pairs(labels)do
        snapshot.status=state;generation=generation+1;pt=false;tick()
        assert(w.progress[2]==label[1] and w.display[10]==label[1])
        local builds=sequenceBuilds;tick();assert(sequenceBuilds==builds)
        pt=true;tick();assert(w.progress[2]==label[2] and w.display[10]==label[2])
      end
      assert(#requests==0)
    ''',
    'known step messages retain step number, wait duration and recovery in Portuguese': r'''
      pt=true
      local labels={
        ['Step 2: waiting 300 ms']='Etapa 2 · Aguarde 300 ms',
        ['Step 3: walking to destination']='Etapa 3 · A caminho do destino',
        ['Step 3: Path blocked; move the destination or add a waypoint']='Etapa 3 · Caminho bloqueado.',
        ['Step 7: ability still recovering; increase the preceding wait']='Etapa 7 · Habilidade ainda ativa.',
        ['Step 4: runtime.lua:310: Bot timer was rejected']='Etapa 4 · A espera não iniciou.',
        ['Step 2: runtime.lua:286: Native bot walking was rejected']='Etapa 2 · O bot não conseguiu andar.',
        ['Step 3: runtime.lua:273: Movement destination is outside the arena']='Etapa 3 · Marque um destino dentro da arena.',
        ['Step 4: runtime.lua:120: Practice trigger Core changed']='Etapa 4 · O Núcleo mudou.',
        ['file.lua:426: Step 9: runtime.lua:21: Hold/release bot actions are not supported yet']='Etapa 9 · Esta habilidade exige segurar e soltar'}
      for detail,expected in pairs(labels)do
        snapshot.status=detail;generation=generation+1;tick()
        assert(w.progress[2]:find(expected,1,true)==1 and w.display[10]==w.progress[2])
        assert(not w.display[10]:find('.lua',1,true))
      end
    ''',
    'unrecognized step details or diagnostics are preserved': r'''
      snapshot.state='disarmed';pt=true
      for _,detail in ipairs({'Step 2: waiting 300 ms for signal','Step 3: ability still recovering; increase preceding wait.',
          'runtime.lua:8: disarmed','Observer stopped while waiting for Core','Sequence complete; later cleanup failed'})do
        snapshot.status=detail;generation=generation+1;tick()
        assert(w.progress[2]==detail and w.display[10]==detail)
      end
    ''',
    'legacy bot projects one real action': "tick();assert(w.sequenceCount==1 and sequenceRows[1].label=='Strike' and w.editor[2]==1)",
    'unconfigured bot explains stationary behavior without inviting a guest to edit': r'''
       snapshot.configured=false;tick()
       assert(w.sequenceCount==0 and #sequenceRows==0 and w.editor[1]==0 and w.editor[6] and not w.editor[7])
       assert(w.progress[2]=='Stationary target · Add steps to make it react')
       pt=true;tick();assert(w.progress[2]=='Alvo parado · Adicione etapas para fazê-lo reagir')
       ctx.canManageShared=false;snapshot.canManageShared=false;tick()
       assert(w.progress[2]=='O líder configura as ações deste bot.' and not w.editor[6] and #requests==0)
    ''',
    'undo the first action returns to a stationary bot without requiring a Core': "snapshot.configured=false;tick();assert(w.editor[4]==0);sequence(3,0);assert(#requests==1 and #snapshot.steps==1 and snapshot.steps[1].action_slot==1 and snapshot.steps[1].target_kind=='participant' and snapshot.steps[1].target_token=='self' and w.editor[1]==1 and w.editor[7]);sequence(4);sequence(8);assert(#snapshot.steps==1 and w.editor[7]);sequence(8);assert(requests[4].action==12 and w.sequenceCount==0 and not w.editor[7] and adapter.token=='bot1')",
    'injected Core rejection stays visible and preserves accepted recipe until a successful edit': r'''
       snapshot.configured=false;tick();sequence(3,0)
       failRequest=true;failReason='runtime.lua:15: Practice Core is unavailable'
       w.SequencePendingKind=1;w.SequencePendingActionSlot=0;w.SequencePendingTarget=1;sequence(2,1)
       assert(#requests==1 and snapshot.steps[1].target_kind=='participant' and w.progress[2]=='Spawn the Core or choose another aim target.')
       for i=1,20 do tick()end;generation=generation+1;tick();assert(w.progress[2]=='Spawn the Core or choose another aim target.')
       pt=true;tick();assert(w.progress[2]=='Crie o Núcleo ou escolha outro alvo para a mira.')
       failRequest=false;sequence(2,1)
       assert(#requests==2 and snapshot.steps[1].target_kind=='core' and adapter.sequenceError==nil and not w.progress[2]:find('Crie'))
    ''',
    'Core aim can be authored before a Core exists': r'''
       snapshot.core=nil;tick();w.SequencePendingKind=1;w.SequencePendingActionSlot=0;w.SequencePendingTarget=1
       sequence(2,1);sequence(4);assert(#requests==2 and snapshot.steps[1].target_kind=='core' and w.sequenceCount==2)
    ''',
    'legacy non-point aim never creates a phantom marker from a previous point': r'''
       local markers=0;function w:OSPlus_SetStudioStepPoint() markers=markers+1 end
       snapshot.target=1;snapshot.point={x=5,y=6,z=7};tick();sequence(4)
       assert(markers==0 and not snapshot.steps[1].point and snapshot.steps[1].target_kind=='core')
    ''',
    'failed initial add keeps error visible instead of empty hint': "snapshot.configured=false;tick();failRequest=true;failReason='runtime.lua:15: Practice Core is unavailable';sequence(3,0);assert(#requests==0 and w.sequenceCount==0 and w.progress[2]=='Spawn the Core or choose another aim target.');generation=generation+1;tick();assert(w.progress[2]=='Spawn the Core or choose another aim target.');failRequest=false;sequence(3,0);assert(#requests==1 and adapter.sequenceError==nil)",
    'first wait explicitly creates a reversible sequence': "snapshot.configured=false;tick();sequence(4,0);assert(#requests==1 and #snapshot.steps==1 and snapshot.steps[1].kind=='wait' and snapshot.steps[1].seconds==.3 and w.editor[1]==1 and w.editor[7]);sequence(8);assert(w.sequenceCount==0 and requests[2].action==12)",
    'empty step selection editing and deletion cannot invent a recipe': "snapshot.configured=false;tick();for _,kind in ipairs({1,2,5,6,7,8})do sequence(kind,0)end;assert(#requests==0 and w.sequenceCount==0)",
    'WHEN persists before the first step without creating an implicit Strike': r'''
       snapshot.configured=false;tick();w.BotPendingTrigger=3;w.BotPendingTarget=1;action(1)
       assert(w.display[7]==3 and #requests==0 and w.sequenceCount==0 and #logs==0)
       generation=generation+1;tick();assert(w.display[7]==3 and snapshot.trigger==0)
       w.IsOpen=false;tick();w.IsOpen=true;pt=true;tick()
       assert(w.display[7]==3 and w.progress[2]:find('Adicione') and #requests==0)
       local reads=snapshots;for i=1,100 do tick()end;assert(snapshots==reads)
    ''',
    'late trigger from another bot or revision cannot modify the current draft': r'''
       snapshot.configured=false;tick();w.BotPendingTrigger=2;w.BotPendingTriggerSlot=3;action(1)
       local first=snapshot;snapshot={token='bot2',allowed=true,name='Support',configured=false}
       adapter:select('bot2');tick();assert(w.display[7]==0)
       w.BotPendingTrigger=1;action(1);assert(w.display[7]==0 and #requests==0)
       w.BotPendingToken='bot2';action(1);assert(w.display[7]==1)
       snapshot=first;adapter:select('bot1');tick()
       assert(w.display[7]==2 and w.display[8]==3 and #requests==0)
       w.BotPendingToken='bot1';w.BotPendingRevision=3;action(1)
       generation=generation+1;tick();assert(w.display[7]==2)
       ctx.revision=5;tick();adapter:select('bot1');tick()
       assert(w.display[7]==0 and #requests==0)
    ''',
    'failed first add retains draft and undo recovers it without submitting an action': r'''
       snapshot.configured=false;tick();w.BotPendingTrigger=4;w.BotPendingExitLeadMs=200;action(1)
       failRequest=true;sequence(3,0)
       assert(#requests==0 and w.display[7]==4 and w.advanced[3]==200 and not w.editor[7])
       failRequest=false;sequence(4,0)
       assert(snapshot.trigger==4 and snapshot.exitLeadMs==200 and w.editor[7])
       sequence(8);assert(w.display[7]==4 and w.sequenceCount==0 and #requests==2 and requests[2].action==12)
    ''',
    'a newer draft wins over the old condition when undo brings back a deleted sequence': r'''
       snapshot.configured=true;snapshot.trigger=2;snapshot.triggerSlot=1;tick()
       sequence(6,1);w.BotPendingTrigger=3;w.BotPendingTarget=1;action(1)
       sequence(8,0);assert(snapshot.trigger==3 and w.sequenceCount==1 and #requests==2)
    ''',
    'an authoritative recipe supersedes an unused draft': r'''
       snapshot.configured=false;tick();w.BotPendingTrigger=1;w.BotPendingReactionMs=100;action(1)
       snapshot.configured=true;snapshot.hasRecipe=true;snapshot.trigger=2;snapshot.triggerSlot=3
       generation=generation+1;tick();assert(w.display[7]==2 and w.display[8]==3)
       sequence(6,1);assert(w.sequenceCount==0 and w.display[7]==2 and w.display[8]==3)
       sequence(4,0);assert(w.sequenceCount==1 and snapshot.trigger==2 and snapshot.triggerSlot==3)
    ''',
    'late WHEN after a recipe disappears cannot create a phantom action': r'''
       snapshot.configured=true;tick()
       snapshot.configured=false;snapshot.hasRecipe=false;snapshot.steps=nil;generation=generation+1
       w.BotPendingTrigger=2;action(1)
       assert(#requests==0 and w.sequenceCount==0 and w.display[7]==0 and #logs==1)
       assert(w.progress[2]:find('sequence changed'))
    ''',
    'guest cannot draft WHEN on a stationary bot': r'''
       snapshot.configured=false;snapshot.canManageShared=false;ctx.canManageShared=false;tick()
       w.BotPendingTrigger=3;action(1);assert(w.display[7]==0 and #requests==0)
       ctx.canManageShared=true;snapshot.canManageShared=true;tick();sequence(4,0)
       assert(snapshot.trigger==0 and #requests==1)
    ''',
    'malformed timing cannot overwrite a stationary draft': r'''
       snapshot.configured=false;tick();w.BotPendingTrigger=4;w.BotPendingExitLeadMs=300;action(1)
       w.BotPendingExitLeadMs=0;action(1)
       assert(w.display[7]==4 and w.advanced[3]==300 and #requests==0 and #logs==1)
       sequence(4,0);assert(snapshot.trigger==4 and snapshot.exitLeadMs==300)
    ''',
    'empty bot can be renamed without acquiring a recipe': "snapshot.configured=false;tick();w.SequencePendingName='Goalie';sequence(9,0);assert(#requests==1 and requests[1].action==9 and snapshot.configured==false and w.sequenceCount==0)",
    'rejected character rebind keeps submitted sequence editable': "snapshot.configured=false;snapshot.hasRecipe=true;snapshot.steps={{kind='action',action_slot=3,target_kind='core'},{kind='wait',seconds=.4}};snapshot.status='Sequence needs review after character change: runtime.lua:10: unsupported native action';tick();assert(w.sequenceCount==2 and sequenceRows[1].label=='Primary' and w.editor[6] and w.progress[2]=='Review the sequence after changing character.');w.SequencePendingKind=2;w.SequencePendingDurationMs=750;sequence(2,2);assert(#requests==1 and snapshot.configured and snapshot.steps[2].seconds==.75)",
    'legacy rejected single-action recipe remains visible for correction': "snapshot.configured=false;snapshot.hasRecipe=true;snapshot.actionSlot=2;snapshot.target=1;tick();assert(w.sequenceCount==1 and sequenceRows[1].label=='Secondary' and w.editor[1]==0);sequence(1,1);assert(w.editor[3]==2);action(1);assert(#requests==1)",
    'rejected recipe cannot run from legacy button before correction': "snapshot.configured=false;snapshot.hasRecipe=true;tick();action(2);assert(#requests==0 and closes==0 and w.message=='Review the sequence before running it.')",
    'known character rebind reason remains useful and localized': "snapshot.configured=false;snapshot.hasRecipe=true;snapshot.status='Sequence needs review after character change: runtime.lua:10: Hold/release bot actions are not supported yet';pt=true;tick();assert(w.progress[2]:find('Revise a sequência') and w.progress[2]:find('segurar e soltar') and not w.progress[2]:find('.lua',1,true))",
    'append wait preserves existing action and waits 300 ms': "tick();sequence(4);assert(#requests==1 and #snapshot.steps==2 and snapshot.steps[1].action_slot==1 and snapshot.steps[2].seconds==.3 and w.editor[1]==2)",
    'step edits use native action slots and target identity': "tick();sequence(3);w.SequencePendingKind=1;w.SequencePendingActionSlot=1;w.SequencePendingTarget=0;sequence(2,2);assert(snapshot.steps[2].action_slot==3 and snapshot.steps[2].target_kind=='participant' and snapshot.steps[2].target_token=='self')",
    'wait range accepts one minute without truncation': "tick();sequence(4);w.SequencePendingKind=2;w.SequencePendingDurationMs=60000;sequence(2,2);assert(snapshot.steps[2].seconds==60)",
    'invalid wait preserves accepted recipe': "tick();sequence(4);w.SequencePendingKind=2;w.SequencePendingDurationMs=60001;sequence(2,2);assert(#requests==1 and snapshot.steps[2].seconds==.3 and w.message:find('60000'))",
    'aim point cannot be invented by selecting target': "tick();w.SequencePendingKind=1;w.SequencePendingActionSlot=0;w.SequencePendingTarget=2;sequence(2,1);assert(#requests==0 and w.message:find('aim point'))",
    'selected fixed point survives changing action slot': "snapshot.steps={{kind='action',action_slot=1,target_kind='point',point={x=10,y=20,z=30}}};tick();w.SequencePendingKind=1;w.SequencePendingActionSlot=2;w.SequencePendingTarget=2;sequence(2,1);assert(snapshot.steps[1].action_slot==2 and snapshot.steps[1].point.y==20)",
    'duplicate and move preserve step contents': "tick();sequence(4);sequence(5,2);w.SequencePendingDestinationIndex=1;sequence(7,3);assert(#snapshot.steps==3 and snapshot.steps[1].kind=='wait' and snapshot.steps[2].kind=='action' and adapter.selectedIndex==1)",
    'remove the final step and restore its trigger and marked aim': r'''
       snapshot.configured=true;snapshot.trigger=2;snapshot.triggerSlot=3;snapshot.reactionMs=275;snapshot.delay=.275
       snapshot.steps={{kind='action',action_slot=2,target_kind='point',point={x=43,y=17,z=9}}}
       tick();sequence(6,1)
       assert(#requests==1 and requests[1].action==12 and w.sequenceCount==0 and w.editor[1]==0 and w.editor[7])
       sequence(8,0)
       assert(#requests==2 and requests[2].action==1 and w.sequenceCount==1 and not w.editor[7])
       assert(snapshot.trigger==2 and snapshot.triggerSlot==3 and snapshot.reactionMs==275 and snapshot.delay==.275)
       assert(snapshot.steps[1].point.x==43 and snapshot.steps[1].action_slot==2)
    ''',
    'undo reorder returns to original step not current numeric position': r'''
       tick();sequence(4);sequence(3);sequence(1,1)
       w.SequencePendingDestinationIndex=3;sequence(7,1);assert(w.editor[1]==3)
       sequence(8);assert(w.editor[1]==1 and snapshot.steps[1].kind=='action' and snapshot.steps[2].kind=='wait')
    ''',
    'undo remove last row selects restored row and preserves newer trigger': r'''
       tick();sequence(4);sequence(3);sequence(6,3)
       assert(w.editor[1]==2);snapshot.trigger=2;snapshot.triggerSlot=3;generation=generation+1;tick()
       sequence(8);assert(w.editor[1]==3 and snapshot.trigger==2 and snapshot.triggerSlot==3)
    ''',
    'failed undo of last removal stays recoverable': r'''
       tick();sequence(6,1);failRequest=true;sequence(8,0)
       assert(#requests==1 and w.sequenceCount==0 and w.editor[7])
       failRequest=false;sequence(8,0);assert(#requests==2 and w.sequenceCount==1 and not w.editor[7])
    ''',
    'undo window keeps the latest twenty accepted edits in order': r'''
       snapshot.configured=false;tick()
       for i=1,25 do sequence(4) end
       for i=24,5,-1 do sequence(8);assert(w.sequenceCount==i and w.editor[1]==i) end
       assert(not w.editor[7] and #requests==45)
       sequence(8);assert(#requests==45 and w.sequenceCount==5)
    ''',
    'selecting a row clears stale local validation and restores its accepted editor': r'''
       tick();sequence(4);local builds=sequenceBuilds
       w.progress[2]='Enter a whole number from 0 to 60000 ms.';w.editor[5]=-1
       sequence(1,2);assert(w.editor[1]==0 and w.progress[2]=='Ready')
       sequence(1,2);assert(w.editor[1]==2 and w.editor[5]==300)
       snapshot.status='Step 1: action requested';generation=generation+1;tick()
       w.progress[2]='Choose a position within this sequence.';sequence(1,1)
       assert(w.progress[2]=='Step 1 · Action requested' and sequenceBuilds==builds and #requests==1)
    ''',
    'undo the first move preserves selected bot and submits no phantom action': r'''
       snapshot.configured=false;tick();pick(10,0);assert(w.editor[7]);sequence(8,1)
       assert(requests[2].action==12 and w.sequenceCount==0 and adapter.token=='bot1' and not w.editor[7])
    ''',
    'undo and selection stay scoped across bots and remove duplicate after the original': r'''
       tick();sequence(4);sequence(1,1);sequence(5,1);assert(w.editor[1]==2)
       local first=snapshot;snapshot={token='bot2',allowed=true,name='Support',configured=false}
       adapter:select('bot2');tick();assert(w.sequenceCount==0 and not w.editor[7])
       snapshot=first;adapter:select('bot1');tick();assert(w.editor[1]==2 and w.editor[7])
       sequence(8);assert(w.editor[1]==1 and w.sequenceCount==2 and snapshot.steps[2].kind=='wait')
    ''',
    'unchanged wait and reorder do not consume undo or resubmit gameplay': r'''
       tick();sequence(4);local builds=sequenceBuilds
       w.SequencePendingKind=2;w.SequencePendingDurationMs=300;sequence(2,2)
       w.SequencePendingDestinationIndex=2;sequence(7,2)
       assert(#requests==1 and sequenceBuilds==builds);sequence(8);assert(#snapshot.steps==1 and not w.editor[7])
    ''',
    'selection in a long route updates only the editor and existing highlights': r'''
       local points,clears=0,0
       function w:OSPlus_ClearStudioStepPoints()clears=clears+1 end
       function w:OSPlus_SetStudioStepPoint(...)points=points+1 end
       snapshot.steps={};for i=1,200 do snapshot.steps[i]={kind='move',point={x=i,y=12,z=1}}end
       tick();local version=w.SequenceGeneration
       for i=2,200 do sequence(1,i) end
       assert(w.editor[1]==200 and sequenceRows[200].selected and not sequenceRows[1].selected)
       assert(sequenceBuilds==1 and points==200 and clears==1 and snapshots==1 and #requests==0)
       assert(w.SequenceGeneration==version and w.selectionUpdates==199)
    ''',
    'old widget without incremental support still changes the selected editor': r'''
       w.OSPlus_SelectSequenceStep=nil;tick();sequence(4);sequence(1,1);assert(w.editor[1]==1 and sequenceRows[1].selected)
    ''',
    'moving the bot updates saved route origin even if waypoints did not change': r'''
       local origin,projections=0,0
       function w:OSPlus_ClearStudioStepPoints()projections=projections+1;origin=snapshot.x end
       snapshot.x=21;snapshot.steps={{kind='move',point={x=500,y=6,z=8}}};tick();assert(origin==21)
       local send=p.botRuleAction
       p.botRuleAction=function(kind,...)send(kind,...);if kind==4 then snapshot.x=125 end end
       action(4);assert(origin==125 and projections==2 and #requests==1)
    ''',
    'cancel arena placement restores bot preview without a new gameplay generation': r'''
       snapshot.pawn={name='bot'};function w:OSPlus_SetStudioPlacementContext(actor)self.actor=actor end
       tick();assert(w.actor==snapshot.pawn)
       w.BotPlacing=true;w.BotPlacementKind=13;w.actor={name='Core'};tick();assert(w.actor.name=='Core')
       w.BotPlacing=false;tick();assert(w.actor==snapshot.pawn and #requests==0)
    ''',
    'background status changes cannot hide a locked ghost or overwrite the aim draft': r'''
       snapshot.pawn={name='bot'}
       function w:OSPlus_SetStudioPlacementContext(actor)self.actor=actor;self.ghostVisible=false end
       tick()
       for _,kind in ipairs({4,5,10,11})do
          w.BotPlacing=true;w.BotPlacementKind=kind;w.ghostVisible=true
          generation=generation+1;snapshot.status='Step '..kind..': action requested'
          local before=snapshots;tick()
          assert(w.ghostVisible and snapshots==before)
          w.BotPlacing=false;tick()
          assert(w.progress[2]=='Step '..kind..' · Action requested' and snapshots==before+1)
       end
       assert(#requests==0)
    ''',
    'character change and failing step remain visible together': r'''
       snapshot.status='Sequence needs review after character change: runtime.lua:20: Step 3: Hold/release bot actions are not supported yet'
       pt=true;tick()
       assert(w.progress[2]:find('Revise a sequência') and w.progress[2]:find('Etapa 3') and w.progress[2]:find('segurar e soltar'))
    ''',
    'rejected aim or destination restores the accepted editor and gives concrete feedback': r'''
       tick();local builds=sequenceBuilds;failRequest=true
       failReason='runtime.lua:275: Bot placement was blocked; previous position retained'
       pick(10,1);assert(w.editor[2]==1 and sequenceBuilds>builds and w.progress[2]:find('blocked'))
       pt=true;tick();assert(w.progress[2]:find('bloqueada') and not w.progress[2]:find('.lua',1,true))
    ''',
    'undo restores accepted recipe without using world checkpoint': "tick();sequence(4);sequence(3);assert(#snapshot.steps==3 and w.editor[7]);sequence(8);assert(#snapshot.steps==2);sequence(8);assert(#snapshot.steps==1 and not w.editor[7])",
    'failed domain operation creates no undo entry': "tick();failRequest=true;sequence(4);assert(#requests==0 and not w.editor[7] and w.sequenceCount==1)",
    'stale generation cannot edit a different reordered step': "tick();local old=w.SequenceGeneration;sequence(4);w.SequencePendingAction=6;w.SequencePendingIndex=1;w.SequencePendingToken='bot1';w.SequencePendingRevision=4;w.SequencePendingGeneration=old;tick();assert(#requests==1 and #snapshot.steps==2 and sequenceClears==2)",
    'external recipe change invalidates stale index and undo': "tick();sequence(4);snapshot.steps={{kind='action',action_slot=4,target_kind='core'}};generation=generation+1;sequence(6,2);assert(#requests==1 and w.sequenceCount==1 and not w.editor[7])",
    'wrong bot and revision are consumed without mutation': "tick();w.SequencePendingAction=4;w.SequencePendingIndex=1;w.SequencePendingToken='other';w.SequencePendingRevision=4;w.SequencePendingGeneration=w.SequenceGeneration;tick();w.SequencePendingAction=4;w.SequencePendingToken='bot1';w.SequencePendingRevision=3;tick();assert(#requests==0 and sequenceClears==2)",
    'guest selects later steps without gaining edit permission': "snapshot.steps={{kind='action',action_slot=1,target_kind='core'},{kind='wait',seconds=.3}};ctx.canManageShared=false;tick();sequence(1,2);assert(w.editor[1]==2 and not w.editor[6]);sequence(6,2);assert(#requests==0 and #snapshot.steps==2)",
    'paused host edits recipe but cannot run legacy action': "ctx.setupHeld=true;tick();assert(w.sequenceAllowed);sequence(4);action(2);assert(#requests==1 and w.message=='Use Start to run the setup.' and closes==0)",
    'closed menu rejects forged sequence mutation': "tick();w.IsOpen=false;sequence(4);assert(#requests==0 and sequenceClears==1)",
    'large recipe projects without arbitrary action limit': "snapshot.steps={};for i=1,200 do snapshot.steps[i]={kind='wait',seconds=.025}end;tick();assert(w.sequenceCount==200 and #sequenceRows==200)",
    'execution progress never rebuilds unchanged editor': "tick();local count=sequenceBuilds;snapshot.step_index=1;snapshot.status='Action accepted';generation=generation+1;tick();assert(sequenceBuilds==count and w.progress[1]==1 and sequenceProgress==2)",
    'unchanged recipe does no reflected republishing': "tick();for i=1,100 do tick()end;assert(sequenceBuilds==1 and sequenceProgress==1 and snapshots==1)",
    'placement carries captured sequence index': "tick();sequence(4);sequence(3);pick(5,3);assert(requests[#requests].rule.sequenceIndex==3)",
    'move destination appends only after a confirmed point': "snapshot.configured=false;tick();assert(w.sequenceCount==0 and #requests==0);pick(10,0);assert(#requests==1 and snapshot.steps[1].kind=='move' and snapshot.steps[1].point.y==200 and w.editor[2]==3 and w.sequenceCount==1)",
    'move point converts the exact captured step and supports undo': "tick();sequence(4);pick(10,1);assert(snapshot.steps[1].kind=='move' and snapshot.steps[2].kind=='wait' and w.editor[1]==1);sequence(8);assert(snapshot.steps[1].kind=='action' and snapshot.steps[2].kind=='wait')",
    'destination commit uses the captured row despite later selection': "tick();sequence(4);w.BotPendingSequenceIndex=1;w.BotPendingSequenceGeneration=w.SequenceGeneration;adapter.selectedIndex=2;action(10);assert(snapshot.steps[1].kind=='move' and snapshot.steps[2].kind=='wait' and w.editor[1]==1)",
    'stale point after recipe reorder never changes the replacement step': "tick();sequence(4);local old=w.SequenceGeneration;w.SequencePendingDestinationIndex=1;sequence(7,2);local count=#requests;w.BotPendingSequenceIndex=1;w.BotPendingSequenceGeneration=old;action(10);assert(#requests==count and snapshot.steps[1].kind=='wait')",
    'external recipe mutation invalidates pending destination': "tick();w.BotPendingSequenceIndex=1;w.BotPendingSequenceGeneration=w.SequenceGeneration;snapshot.steps={{kind='wait',seconds=.8}};action(10);assert(#requests==0 and snapshot.steps[1].kind=='wait')",
    'nonfinite destination rejected without adding or converting steps': "tick();w.BotPendingX=math.huge;pick(10,1);assert(#requests==0 and w.sequenceCount==1 and sequenceRows[1].label=='Strike')",
    'guest cannot place a sequence destination': "ctx.canManageShared=false;tick();pick(10,0);assert(#requests==0 and w.sequenceCount==1)",
    'move kind cannot manufacture a destination': "tick();w.SequencePendingKind=3;sequence(2,1);assert(#requests==0 and sequenceRows[1].label=='Strike' and w.message=='Choose a destination on the arena.')",
    'existing move step preserves destination during editor publication': "snapshot.steps={{kind='move',point={x=3,y=6,z=9}},{kind='wait',seconds=.2}};tick();assert(w.editor[1]==0 and sequenceRows[1].label=='Move to point');sequence(1,1);assert(w.editor[2]==3);w.SequencePendingKind=3;sequence(2,1);assert(snapshot.steps[1].kind=='move' and snapshot.steps[1].point.y==6)",
    'saved destination publication does not track the cursor through Lua': "local clears,points=0,{};function w:OSPlus_ClearStudioStepPoints()clears=clears+1;points={}end;function w:OSPlus_SetStudioStepPoint(i,kind,x,y,z)points[i]={kind=kind,x=x,y=y,z=z}end;snapshot.steps={{kind='move',point={x=1,y=2,z=3}},{kind='action',action_slot=1,target_kind='point',point={x=4,y=5,z=6}}};tick();assert(clears==1 and points[1].kind==3 and points[2].kind==1);for i=1,40 do w.BotPendingX=i;tick()end;assert(clears==1 and points[1].x==1 and points[2].x==4)",
    'reopening inspector rebuilds cleared native route at unchanged recipe generation': "local points={};function w:OSPlus_ClearStudioStepPoints()points={}end;function w:OSPlus_SetStudioStepPoint(i,kind,x,y,z)points[i]={kind=kind,x=x,y=y,z=z}end;snapshot.steps={{kind='move',point={x=1,y=2,z=3}},{kind='action',action_slot=1,target_kind='point',point={x=4,y=5,z=6}}};adapter.selectedIndex=2;tick();local version=w.SequenceGeneration;assert(points[2].x==4);w.IsOpen=false;points={};tick();assert(adapter.sequenceSignature==nil and adapter.sequenceProgress==nil and adapter.selectedIndex==2);w.IsOpen=true;tick();assert(sequenceBuilds==2 and sequenceProgress==2 and points[1].kind==3 and points[2].x==4 and w.editor[1]==2 and w.SequenceGeneration==version and #requests==0);tick();assert(sequenceBuilds==2 and sequenceProgress==2)",
    'session scope clears recipe undo': "tick();sequence(4);ctx.revision=5;tick();assert(adapter.token==nil and next(adapter.histories)==nil)",
    'rename is scoped to selected bot and not selected step': "tick();w.SequencePendingName='  Goalie right  ';sequence(9,0);assert(requests[1].action==9 and requests[1].rule.name=='Goalie right' and w.sequenceName=='Goalie right' and not w.editor[7])",
    'rename supports accented names and leaves sequence undo intact': "tick();sequence(4);w.SequencePendingName='Defesa ágil';sequence(9);assert(snapshot.name=='Defesa ágil' and w.editor[7]);sequence(8);assert(#snapshot.steps==1 and snapshot.name=='Defesa ágil')",
    'blank overlong and control-character names cannot mutate bot': "tick();for _,name in ipairs({'  ',string.rep('a',33),'First\\nSecond'})do w.SequencePendingName=name;sequence(9)end;assert(#requests==0 and w.message:find('32'))",
    'guest cannot rename bot': "ctx.canManageShared=false;tick();w.SequencePendingName='Other';sequence(9);assert(#requests==0)",
}

# Exercise the UI through the real coordinator routes, runtime and rule engine.
# Only native actors, callbacks, controls and the widget itself are simulated.
# A recorded timer duration proves a scheduling request, not elapsed wall time.
SCRIPTS = ROOT / 'mod/OmegaStrikersExplorer/scripts'
RUNTIME = SCRIPTS / 'party_practice_bot_runtime.lua'
RULES = SCRIPTS / 'party_practice_bot_rules.lua'
SCENARIO = SCRIPTS / 'party_practice_scenario.lua'
COORDINATOR = SCRIPTS / 'party_practice.lua'
ACTORS = fixture('party-practice/bot_rules_runtime_fixtures.py')
MOVE_EVENTS = fixture('party-practice/bot_move_fixtures.py', 'EXTRA')
coordinator = COORDINATOR.read_text(encoding='utf-8-sig')
routes = (coordinator[coordinator.index('function M.botRuleGeneration('):coordinator.index('function M.setupHeld()')]
          + coordinator[coordinator.index('function M.botRuleSnapshot('):coordinator.index('local function botSpawnContext(')])


def connect_runtime(lua, loader):
    lua.execute(ACTORS + MOVE_EVENTS)
    lua.globals().SCENARIO = loader(SCENARIO.read_text(encoding='utf-8-sig'), SCENARIO.name)
    lua.globals().DOMAIN = loader(RULES.read_text(encoding='utf-8-sig'), RULES.name)
    lua.execute("package.preload.party_practice_bot_rules=function()return DOMAIN end")
    lua.globals().MODULE = loader(RUNTIME.read_text(encoding='utf-8-sig'), RUNTIME.name)
    lua.execute(r'''
        M={};botRules=make();entry={role='host',stage='active'};state={revision=ctx.revision};party={key='fixture'};botAbilityTriggerReady=true
        function valid(o)return o and o:IsValid()end
        function M.requireSetupReleased()end
        function M.setupHeld()return false end
        function M.ensureControls()return {resolveTarget=function(_,token)
          local r=ROSTER[token];return WORLD,PC,GM,GS,r.ps,r.controller,r.pawn
        end}end
        function M.ensureBotRules()return botRules end
        function M.setupSnapshot()return {roster={{token='bot1',isBot=true,canEdit=true,ready=true,name='Juliette'}}}end
        function M.setupGeneration()return 4+(entry.botSpawnGeneration or 0)end
        function ROSTER.bot1.pawn.CapsuleComponent:GetScaledCapsuleRadius()return 60 end
    ''')
    lua.execute(routes, name='@' + COORDINATOR.name)
    lua.execute("p.botRuleSnapshot=M.botRuleSnapshot;p.botRuleAction=M.botRuleAction;p.botRuleGeneration=M.botRuleGeneration")
    lua.execute(r'''
        -- Exercise the scenario state machine and host rule snapshots
        -- together. Only native arena capture and pause are simulated.
        function scene()
          local held=false
          local function serve()
             assert(held)
             CORE=object('served'..NEXT,'PMRock')
             CORE.position={X=95,Y=20,Z=101}
             GS.CurrentRock=CORE
             called('serve')
          end
          local function capture()
             assert(held)
             local core={present=GS.CurrentRock~=nil}
             if core.present then core.velocity={x=0,y=0,z=0}end
             return {participants={{token='self'},{token='bot1'}},core=core}
          end
          local scenario=SCENARIO.new({
            context=function()return {active=true,role='host',session=4,world='arena',party='host'} end,
            capture=capture,captureRun=capture,validate=function()return true end,
            captureRules=M.captureScenarioRules,restoreRules=M.restoreScenarioRules,
            stopRules=function(why)botRules:stopRules(why)end,
            beginEdit=function()held=true;return true end,
            validateEdit=function()return held end,
            resume=function(before)assert(held);before();held=false;return true end,
            prepareLaunch=function(required,hasRules)
              assert(held)
              if (required or hasRules)and not GS.CurrentRock then serve()end
              return required or hasRules
            end,
            restore=function(saved,hold)
              assert(hold and #saved.participants==2);held=true
              if saved.core.present then serve()else GS.CurrentRock=nil end
              return true
            end,
            startManualRules=function()
              assert(not held);called('start_manual');return botRules:runManualRules()
            end,
            startCore=function(saved)
              assert(held and (not saved.core.present or GS.CurrentRock==CORE))
              held=false;called('release_retry');return true
            end})
          assert(scenario:edit().paused)
          return scenario
        end
        -- Same UI path as the r41 report. Only the native active-cast flag
        -- and callback times are supplied by the fixture.
        function startPrimaryMove()
          tick();sequence(3,0)
          w.SequencePendingKind=1;w.SequencePendingActionSlot=1;w.SequencePendingTarget=0;sequence(2,1)
          w.BotPendingX=400;w.BotPendingY=-235;pick(10,0)
          assert(w.sequenceCount==2 and row(botRules).spec.steps[1].action_slot==3)
          local native=ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1]
          ON_CAST=function() native.ActiveCount=1 end
          botRules:restoreRules(botRules:captureRules(),true)
          w.IsOpen=false;tick()
          GAME_TIME=0
          assert(botRules:runManualRules());botRules:pump()
          assert(row(botRules).state=='waiting' and row(botRules).step_index==2)
          assert(count('cast')==1 and count('move')==0 and count('schedule')==1)
          return HELPERS[#HELPERS],native
        end
    ''')


INTEGRATION = {
    'default Move then nudged Wait starts timing only on arrival and dispatches one Strike': r'''
       compactEditor();ctx.host=true;ctx.setupHeld=true;w.SessionRevision=ctx.revision
       p.setupSnapshot=function()local s=M.setupSnapshot();s.canManageShared=true;return s end
       tick();w.BotPendingX=400;w.BotPendingY=-235;pick(10,0)
       sequence(4);sequence(3);sequence(25,2)
       assert(w.editor[1]==3 and w.timing=='250 ms after arrival' and not row(botRules).spec.steps[1].overlap)
       local saved=M.captureScenarioRules(true)
       assert(saved[1].steps[2].seconds==.25 and not saved[1].steps[1].overlap)
       ctx.setupHeld=false;action(2);botRules:pump()
       local h=HELPERS[#HELPERS]
       assert(count('move')==1 and count('schedule')==0 and count('cast')==0)
       finish(botRules,h,1);botRules:pump()
       assert(count('schedule')==1 and h.delay==.25 and count('cast')==0)
       botRules:timerElapsed(h,h.generation);botRules:pump()
       assert(count('cast')==1 and row(botRules).state=='complete' and h.LastCommand.slot==1 and #logs==0)
    ''',
    'drag from the collapsed list changes native dispatch order exactly once': r'''
       ctx.host=true;w.SessionRevision=ctx.revision
       p.setupSnapshot=function()local s=M.setupSnapshot();s.canManageShared=true;return s end
       tick();sequence(3,0);sequence(4)
       w.BotPendingX=400;w.BotPendingY=-235;pick(10,0);sequence(1,3)
       assert(w.editor[1]==0)
       drag(1,3)
       assert(w.editor[1]==0 and row(botRules).spec.steps[1].kind=='wait' and #logs==0)
       action(2);botRules:pump()
       local h=HELPERS[#HELPERS]
       assert(count('schedule')==1 and h.delay==.3 and count('cast')==0 and count('move')==0)
       botRules:timerElapsed(h,h.generation);botRules:pump()
       assert(count('move')==1 and h.MoveDestination.x==400 and h.MoveDestination.y==-235 and count('cast')==0)
       finish(botRules,h,1);botRules:pump()
       assert(row(botRules).state=='complete' and count('cast')==1 and count('move')==1 and h.LastCommand.slot==1)
    ''',
    'captured reactive policy carries a detached route and resumes its original timing after Retry': r'''
       ctx.host=true;tick()
       w.BotPendingTrigger=1;w.BotPendingReactionMs=275;action(1)
       w.BotPendingX=400;w.BotPendingY=-235;pick(10,0);sequence(15);sequence(3)
       sequence(16);sequence(18);sequence(21)
       local rules,needsCore=M.captureScenarioRules(true)
       assert(needsCore and rules[1].ai==2 and rules[1].delay==.205)
       entry.botRuleSettings.bot1.steps[1].point.x=42
       assert(rules[1].ui.steps[1].point.x==400)
       assert(M.restoreScenarioRules(rules,false))
       adapter:select('bot1');tick()
       assert(w.behavior[1]==2 and w.behavior[2]==205 and w.sequenceCount==0)
       sequence(16)
       local r=row(botRules).spec
       assert(r.steps[1].point.x==400 and r.steps[1].overlap and r.delay==.275)
       assert(r.steps[2].action_slot==1 and w.sequenceCount==2 and not r.ai)
    ''',
    'reactive Strike commits once per fresh entry, then stays armed at the next receipt': r'''
       ctx.host=true;tick();sequence(16);w.SequencePendingDurationMs=157;sequence(23)
       ROSTER.self.pawn.position={X=510,Y=20,Z=92}
       CORE.position={X=100,Y=20,Z=92}
       action(2);botRules:pump()
       local h=HELPERS[#HELPERS]
       function h:OSPlus_RangeContains(pos,origin,direction)return direction.X>.99 end
       for i=1,2 do
           edge(botRules,h,1);botRules:pump()
           assert(count('cast')==i-1 and count('schedule')==i and h.delay==.157)
           botRules:timerElapsed(h,h.generation);botRules:pump()
           assert(count('cast')==i and h.LastCommand.slot==1 and h.LastCommand.x==510,row(botRules).detail)
           assert(row(botRules).state=='armed')
           edge(botRules,h,3);botRules:pump()
       end
    ''',
    'an unsupported suspended WHEN can be changed without losing the authored step': r'''
       ctx.host=true;tick();sequence(3);w.BotPendingTrigger=2;action(1);sequence(16)
       botAbilityTriggerReady=false;sequence(16)
       assert(not row(botRules) and w.display[7]==2 and w.sequenceCount==1 and entry.botRuleErrors.bot1)
       assert(not pcall(M.captureScenarioRules,true) and entry.scenarioFailure.botToken=='bot1')
       w.BotPendingTrigger=0;action(1)
       assert(row(botRules).spec.trigger_kind=='manual' and not entry.botRuleErrors.bot1)
       assert(#M.captureScenarioRules(true)==1 and count('cast')==0)
    ''',
    'an incompatible suspended sequence can be repaired one step at a time': r'''
       ctx.host=true;tick();sequence(3)
       w.SequencePendingKind=1;w.SequencePendingActionSlot=1;w.SequencePendingTarget=0;sequence(2,1)
       sequence(5);sequence(16)
       ROSTER.bot1.pawn.abilities[3]=nil
       sequence(16)
       assert(not row(botRules) and w.sequenceCount==2 and entry.botRuleErrors.bot1)
       w.SequencePendingActionSlot=0;sequence(2,1)
       local draft=M.botRuleSnapshot('bot1')
       assert(draft.steps[1].action_slot==1 and draft.steps[2].action_slot==3,table.concat(logs,' / '))
       assert(not draft.configured and not row(botRules) and entry.botRuleErrors.bot1)
       assert(w.progress[2]:find('Step 2',1,true))
       sequence(2,2)
       assert(not entry.botRuleErrors.bot1 and row(botRules).spec.steps[2].action_slot==1)
       assert(count('cast')==0)
    ''',
    'returning to an unavailable script leaves it editable and cannot run it before repair': r'''
       ctx.host=true;tick();sequence(3)
       w.SequencePendingKind=1;w.SequencePendingActionSlot=1;w.SequencePendingTarget=0;sequence(2,1)
       sequence(16)
       assert(row(botRules).spec.ai==1 and w.sequenceCount==0)
       ROSTER.bot1.pawn.abilities[3]=nil
       sequence(16)
       local saved=M.botRuleSnapshot('bot1')
       assert((saved.ai or 0)==0 and not saved.configured and saved.hasRecipe,table.concat(logs,' / '))
       assert(not row(botRules) and entry.botRuleErrors.bot1 and w.sequenceCount==1)
       assert(w.progress[2]:find('Ability unavailable',1,true) and not w.progress[2]:find('.lua',1,true))
       action(2)
       assert(closes==0 and count('cast')==0 and not row(botRules))
       w.SequencePendingActionSlot=0;sequence(2,1)
       assert(row(botRules).spec.steps[1].action_slot==1 and not entry.botRuleErrors.bot1)
       action(2);botRules:pump()
       assert(closes==1 and count('cast')==1)
    ''',
    'move while waiting allows Strike before the walk finishes and joins arrival at the end': r'''
       ctx.host=true;tick()
       w.BotPendingX=400;w.BotPendingY=-235;pick(10,0)
       sequence(15);sequence(4);sequence(3)
       action(2);botRules:pump()
       local h=HELPERS[#HELPERS]
       assert(count('move')==1 and count('schedule')==1 and h.delay==.3 and count('cast')==0)
       botRules:timerElapsed(h,h.generation);botRules:pump()
       assert(count('cast')==1 and row(botRules).state=='moving' and row(botRules).detail:find('waiting for arrival',1,true))
       finish(botRules,h,1);botRules:pump()
       assert(row(botRules).state=='complete' and count('cast')==1 and count('move')==1 and #logs==0)
    ''',
    'reactive returns save an empty script and toggle back to an idle pawn through the provider': r'''
       ctx.host=true;tick();sequence(16)
       assert(row(botRules) and row(botRules).spec.ai==1,table.concat(logs,' / '))
       assert(row(botRules).spec.delay==.18 and w.sequenceCount==0)
       sequence(22);sequence(17)
       assert(row(botRules).spec.ai==3 and row(botRules).spec.delay==.155)
       local saved=M.botRuleSnapshot('bot1')
       assert(saved.ai==3 and saved.aiReactionMs==155 and #saved.steps==0)
       adapter:select('bot1');tick()
       assert(w.behavior[1]==3 and w.behavior[2]==155 and w.sequenceCount==0)
       sequence(16)
       assert(not row(botRules) and not entry.botRuleSettings.bot1 and w.sequenceCount==0)
       assert(count('cast')==0 and count('move')==0 and #logs==0,table.concat(logs,' / '))
    ''',
    'provider retains a scripted route, overlap and trigger through AI mode and re-aiming': r'''
       ctx.host=true;tick()
       w.BotPendingTrigger=1;w.BotPendingReactionMs=300;action(1)
       w.BotPendingX=400;w.BotPendingY=-235;pick(10,0)
       sequence(15);sequence(3)
       assert(row(botRules).spec.steps[1].overlap and row(botRules).spec.delay==.3,table.concat(logs,' / '))
       sequence(16);sequence(21)
       assert(row(botRules).spec.ai==2 and not row(botRules).spec.steps and w.sequenceCount==0)
       local saved=M.botRuleSnapshot('bot1')
       assert(saved.ai==2 and saved.trigger==1 and saved.reactionMs==300 and #saved.steps==2)
       assert(saved.steps[1].overlap and saved.steps[1].point.x==400)
       sequence(16)
       assert(w.SequenceSelectedIndex==2 and w.sequenceCount==2 and w.display[7]==1)
       assert(not row(botRules).spec.ai and row(botRules).spec.steps[1].overlap)
       w.BotPendingX=300;pick(10,1)
       assert(row(botRules).spec.steps[1].point.x==300 and row(botRules).spec.steps[1].overlap)
       sequence(8)
       assert(row(botRules).spec.steps[1].point.x==400 and row(botRules).spec.steps[1].overlap)
       assert(count('cast')==0 and count('move')==0 and #logs==0,table.concat(logs,' / '))
    ''',
    'Primary template preserves native restrictions and never retries a refused cast': r'''
       pauseForTemplate();pt=true;tick()
       local pawn=ROSTER.bot1.pawn
       local primary=pawn.abilities[3];pawn.abilities[3]=nil
       local ok,reason=apply(3)
       assert(not ok and reason=='Etapa 1 · Habilidade indisponível. Escolha outra.')
       assert(not row(botRules) and not adapter.histories.bot1 and count('cast')==0)
       pawn.abilities[3]=primary
       assert(apply(3));tick()
       CAST_REJECT=true;botRules:restoreRules(botRules:captureRules(),true)
       assert(botRules:runManualRules());botRules:pump()
       assert(count('cast')==0 and count('schedule')==0)
       botRules:observeCommitted(committedAbility('self',1),true);botRules:pump()
       local h=HELPERS[#HELPERS];assert(h.delay==.5 and count('cast')==0)
       botRules:timerElapsed(h,h.generation);botRules:pump()
       botRules:observeCommitted(committedAbility('self',1),true)
       for i=1,10 do botRules:pump()end
       botRules:stopRules('Editing setup');tick()
       assert(row(botRules).state=='stopped' and count('cast')==1 and count('schedule')==1)
       assert(w.progress[1]==0 and w.progress[2]=='Etapa 1 · A ação falhou. Confira nível, recarga e mira.')
       assert(w.editor[7] and w.sequenceCount==1 and #logs==1)
    ''',
    'Start promises a Core for range drills and the live observer can still wait between serves': r'''
       pauseForTemplate();GS.CurrentRock=nil;tick()
       for _,id in ipairs({1,2,3})do
          assert(apply(id));pt=false;tick()
          if id==3 then
             assert(w.progress[2]:find('Strike') and w.progress[2]:find('500 ms'))
          else
             local capture,needsCore=M.captureScenarioRules(true)
             assert(needsCore and #capture==1 and capture[1].ai==id)
             assert(M.restoreScenarioRules(capture,true) and row(botRules).detail=='Waiting for the next Core')
             assert(M.restoreScenarioRules(capture,false));tick()
             sequence(16) -- switch to the one-shot, Core-bound recipe
             assert(w.progress[2]=='The Core spawns on Start.' and w.display[10]==w.progress[2])
             pt=true;tick();assert(w.progress[2]=='O Núcleo aparece ao iniciar.')
             local before=sequenceBuilds
             CALLS={};for i=1,50 do tick()end
             assert(#CALLS==0 and sequenceBuilds==before)
             botRules:stopRule('bot1','Practice ability range changed')
             tick();assert(w.progress[2]:find('O alcance mudou'))
             botRules:stopRules('Editing setup')
             tick();assert(w.progress[2]=='O Núcleo aparece ao iniciar.')
             GS.CurrentRock=CORE;entry.botSpawnGeneration=(entry.botSpawnGeneration or 0)+1;tick()
             assert(w.progress[2]=='Pronta para iniciar' and sequenceBuilds==before)
             GS.CurrentRock=nil
          end
          sequence(8);assert(not row(botRules))
       end
       assert(count('cast')==0 and #logs==0)
    ''',
    'authored Primary then Move waits for recovery and runs the planned destination once': r'''
       local h,native=startPrimaryMove()
       GAME_TIME=.1
       native.ActiveCount=0;botRules:timerElapsed(h,h.generation);botRules:pump()
       assert(row(botRules).state=='moving' and count('move')==1 and count('cast')==1)
       local point=row(botRules).spec.steps[2].point
       assert(point.x==400 and point.y==-235)
       finish(botRules,h,1);botRules:pump()
       assert(row(botRules).state=='complete' and count('move')==1 and count('cast')==1 and #logs==0)
    ''',
    'if recovery times out entering the studio preserves the stopped step and explains why': r'''
       local h=startPrimaryMove()
       GAME_TIME=5.1;botRules:timerElapsed(h,h.generation);botRules:pump()
       assert(row(botRules).state=='stopped' and count('move')==0 and count('cast')==1)
       botRules:stopRules('Editing setup')
       pt=true;w.IsOpen=true;tick()
       assert(w.progress[1]==0 and not sequenceRows[2].executing)
       assert(w.progress[2]=='Etapa 2 · Parou. A habilidade anterior ainda está ativa.')
       assert(w.display[10]==w.progress[2] and w.sequenceCount==2)
       pt=false;tick()
       assert(w.progress[2]=='Step 2 · Stopped. The previous ability is still active.')
       assert(row(botRules).state=='stopped' and count('move')==0 and count('cast')==1 and #logs==0)
    ''',
    'pending WHEN is preserved, template undo retains a later custom trigger': r'''
       pauseForTemplate();tick();w.BotPendingTrigger=2;w.BotPendingTriggerSlot=3;action(1)
       local ok,reason=apply(2)
       assert(not ok and reason:find('trigger') and not row(botRules) and w.display[7]==2 and w.display[8]==3)
       w.BotPendingTrigger=0;action(1);assert(apply(2));tick();sequence(16)
       assert(w.display[7]==4 and w.editor[7])
       w.BotPendingTrigger=1;w.BotPendingReactionMs=180;action(1)
       sequence(8)
       assert(w.display[7]==1 and w.advanced[2]==180 and w.sequenceCount==0)
    ''',
    'switching Strike rally to Sequence retains an editable single return': r'''
       pauseForTemplate();tick()
       assert(apply(1));tick()
       assert(w.behavior[1]==1 and w.behavior[2]==0 and w.sequenceCount==0 and not w.editor[7])
       sequence(16)
       local r=row(botRules)
       assert(r.state=='disarmed' and r.spec.trigger_kind=='core_enter' and r.spec.range_slot==1 and r.spec.delay==0)
       assert(#r.spec.steps==1 and r.spec.steps[1].target_kind=='participant' and r.spec.steps[1].target_token=='self')
       assert(count('range_arm')==0 and count('cast')==0 and w.editor[7] and w.editor[3]==0 and w.editor[4]==0)
       assert(w.display[7]==3 and w.sequenceCount==1 and not apply(2))
       assert(botRules:arm('bot1'));local h=HELPERS[#HELPERS]
       edge(botRules,h,1);botRules:pump()
       assert(count('cast')==1 and h.LastCommand.slot==1 and h.LastCommand.target==ROSTER.self.pawn and row(botRules).state=='complete')
    ''',
    'exit drill predicts 150 ms ahead, can be undone, and leaves the editor ready for a new drill': r'''
       pauseForTemplate()
       assert(apply(2));tick();sequence(16)
       local r=row(botRules)
       assert(r.state=='disarmed' and r.spec.trigger_kind=='core_exit_warning' and r.spec.range_slot==1)
       assert(r.spec.exit_lead==.15 and r.spec.delay==0 and w.advanced[3]==150 and w.display[7]==4)
       sequence(8);assert(not row(botRules) and w.sequenceCount==0 and not w.editor[7])
       assert(w.display[7]==0 and not adapter.triggerDrafts.bot1)
       assert(apply(2));tick();sequence(16)
       assert(botRules:arm('bot1'));local h=HELPERS[#HELPERS];edge(botRules,h,1);botRules:pump()
       assert(count('cast')==0)
       edge(botRules,h,2);botRules:pump()
       assert(count('cast')==1 and h.LastCommand.slot==1 and h.LastCommand.target==ROSTER.self.pawn and #logs==0)
    ''',
    'Dodge waits for a committed host Strike and rearms once on automatic or held Retry': r"""
       pauseForTemplate();tick();assert(apply(3));tick()
       local r=row(botRules)
       assert(r.state=='disarmed' and r.spec.trigger_kind=='ability' and r.spec.steps[1].action_slot==3)
       assert(r.spec.trigger_token=='self' and r.spec.trigger_slot==1 and r.spec.delay==.5)
       assert(count('cast')==0 and w.display[7]==2 and w.display[8]==0 and w.editor[3]==1 and w.editor[4]==0)
       local run=scene()
       for attempt=1,3 do
          local before=attempt-1
          local started
          if attempt==2 then
             started=run:retry()
             assert(started.retryCount==1 and not started.readyToStart and count('release_retry')==1)
          else
             if attempt==3 then
                run.retryHold=true
                local retry=run:retry()
                assert(retry.paused and retry.readyToStart and retry.retryCount==2)
                botRules:observeCommitted(committedAbility('self',1),true);botRules:pump()
                assert(row(botRules).state=='disarmed' and count('schedule')==before and count('start_manual')==before)
             end
             started=run:start()
          end
          botRules:pump()
          assert(not started.paused and started.canRetry and started.retryFromRun and count('start_manual')==attempt)
          botRules:observeCommitted(committedAbility('guest',1),true)
          botRules:observeCommitted(committedAbility('self',3),true)
          botRules:observeCommitted(committedAbility('self',1),false)
          botRules:pump()
          assert(count('cast')==before and count('schedule')==before and row(botRules).state=='armed')
          botRules:observeCommitted(committedAbility('self',1),true);botRules:pump()
          botRules:observeCommitted(committedAbility('self',1),true);botRules:pump()
          local h=HELPERS[#HELPERS]
          assert(h.delay==.5 and count('schedule')==attempt and count('cast')==before)
          botRules:timerElapsed(h,h.generation);botRules:pump()
          botRules:observeCommitted(committedAbility('self',1),true);botRules:pump()
          assert(count('cast')==attempt and h.LastCommand.slot==3 and h.LastCommand.target==ROSTER.self.pawn)
          assert(count('schedule')==attempt and row(botRules).state=='complete')
       end
       assert(#logs==0)
    """,
    'Retry retires pending Dodge, Cancel keeps edits and Discard restores the delay captured at Start': r"""
       pauseForTemplate();tick();assert(apply(3));tick()
       local run=scene();run.retryHold=true;run:start()
       botRules:observeCommitted(committedAbility('self',1),true);botRules:pump()
       local prior=HELPERS[#HELPERS];local old=prior.generation
       assert(count('schedule')==1 and prior.delay==.5)
       assert(run:retry().paused);botRules:timerElapsed(prior,old);botRules:pump()
       assert(count('cast')==0 and row(botRules).state=='disarmed')
       tick();w.BotPendingTrigger=2;w.BotPendingTriggerSlot=0;w.BotPendingReactionMs=700;action(1)
       local ok,why=run:retry()
       assert(not ok and why=='confirmRetry' and run:snapshot().retryPending and row(botRules).spec.delay==.7)
       assert(run:cancelRetry() and row(botRules).spec.delay==.7)
       assert(run:start().canRetry)
       assert(run:edit().paused)
       tick();w.BotPendingTrigger=2;w.BotPendingTriggerSlot=0;w.BotPendingReactionMs=900;action(1)
       assert(row(botRules).spec.delay==.9)
       ok,why=run:retry()
       assert(not ok and why=='confirmRetry' and row(botRules).spec.delay==.9)
       local reset=run:confirmRetry()
       assert(reset.paused and not reset.retryPending and row(botRules).spec.delay==.7)
       tick();assert(w.advanced[2]==700)
       assert(run:start().canRetry)
       botRules:observeCommitted(committedAbility('self',1),true);botRules:pump()
       local live=HELPERS[#HELPERS];assert(count('schedule')==2 and live.delay==.7 and count('cast')==0)
       botRules:timerElapsed(live,live.generation);botRules:pump()
       assert(count('cast')==1 and row(botRules).state=='complete' and #logs==0)
    """,
    'Dodge rejects an unavailable commit observer and keeps later input changes through Undo': r"""
       pauseForTemplate();tick();botAbilityTriggerReady=false
       local ok,why=apply(3)
       assert(not ok and why:find('Ability triggers') and not adapter.histories.bot1 and not row(botRules))
       botAbilityTriggerReady=true;assert(apply(3));tick()
       w.BotPendingTrigger=2;w.BotPendingTriggerSlot=2;w.BotPendingReactionMs=500;action(1)
       assert(not w.progress[2]:find('Strike'))
       sequence(8)
       assert(not row(botRules) and w.display[7]==2 and w.display[8]==2 and w.advanced[2]==500)
    """,
    'Dodge cue follows edited delay and disappears after editing the action': r"""
       pauseForTemplate();tick();assert(apply(3));tick()
       assert(w.progress[2]:find('500 ms') and w.display[10]==w.progress[2])
       w.BotPendingTrigger=2;w.BotPendingTriggerSlot=0;w.BotPendingReactionMs=775;action(1)
       assert(row(botRules).spec.delay==.775 and w.progress[2]:find('775 ms'))
       pt=true;tick();assert(w.progress[2]:find('Golpe') and w.progress[2]:find('775 ms'))
       w.SequencePendingKind=1;w.SequencePendingActionSlot=0;w.SequencePendingTarget=0;sequence(2,1)
       assert(not w.progress[2]:find('Primária') and row(botRules).spec.steps[1].action_slot==1)
    """,
    'automatic Retry respawns the served Core and reconnects Strike rally exactly once before the next entry': r'''
       pauseForTemplate();GS.CurrentRock=nil;tick();assert(apply(1));tick()
       ROSTER.self.pawn.position={X=610,Y=20,Z=92}
       local run=scene()
       for attempt=1,3 do
          local previous=CORE
          local started=attempt==1 and run:start() or run:retry()
          botRules:pump()
          assert(started.canRetry and not started.paused and started.retryCount==attempt-1)
          assert(GS.CurrentRock==CORE and CORE~=previous and count('serve')==attempt)
          local h=HELPERS[#HELPERS]
          assert(h.RangeCore==CORE and count('range_arm')==attempt and count('cast')==attempt-1)
          edge(botRules,h,1);botRules:pump()
          assert(count('cast')==attempt and h.LastCommand.slot==1 and row(botRules).state=='armed')
          GS.CurrentRock=nil
       end
       assert(count('start_manual')==3 and count('release_retry')==2 and #logs==0)
    ''',
    'Strike rally runs repeatedly on fresh entries, skips a busy cast and waits after a miss': r"""
       pauseForTemplate();tick();assert(apply(1));tick()
       local starts,needsCore=M.captureScenarioRules(true)
       assert(needsCore and starts[1].ai==1 and starts[1].delay==0 and starts[1].steps==nil)
       assert(count('cast')==0 and count('range_arm')==0)
       ROSTER.self.pawn.position={X=610,Y=20,Z=92};CORE.position={X=95,Y=20,Z=101}
       assert(M.restoreScenarioRules(starts,true));assert(botRules:runManualRules());botRules:pump()
       local h=HELPERS[#HELPERS]
       assert(count('cast')==0 and row(botRules).state=='armed')
       for i=1,4 do
          local native=ROSTER.bot1.ps.AbilitySystemComponent.ActivatableAbilities.Items[1]
          native.ActiveCount=i==2 and 1 or 0
          CAST_REJECT=i==3
          edge(botRules,h,1);for j=1,5 do botRules:pump()end
          assert(row(botRules).state=='armed' and count('cast')==(i>1 and i-1 or 1))
          assert(h.LastCommand.slot==1 and h.LastCommand.x==610 and h.LastCommand.y==20)
          edge(botRules,h,3);botRules:pump()
       end
       assert(count('schedule')==0 and count('range_arm')==1 and count('cast')==3 and #logs==0)
    """,
    'Read the angle varies delayed returns, drops early exits, and retains both policies on Retry': r"""
       pauseForTemplate();tick();assert(apply(2));tick()
       assert(w.behavior[1]==2 and w.behavior[2]==125 and w.sequenceCount==0)
       local starts,needsCore=M.captureScenarioRules(true)
       assert(needsCore and starts[1].ai==2 and starts[1].delay==.125 and not starts[1].steps)
       ROSTER.self.pawn.position={X=610,Y=20,Z=92};CORE.position={X=95,Y=20,Z=101}
       assert(M.restoreScenarioRules(starts,true));assert(botRules:runManualRules());botRules:pump()
       local h=HELPERS[#HELPERS];local angles={}
       edge(botRules,h,1);botRules:pump();edge(botRules,h,3);botRules:pump()
       botRules:timerElapsed(h,h.generation);botRules:pump()
       assert(count('cast')==0 and row(botRules).state=='armed')
       for i=1,25 do
          edge(botRules,h,1);botRules:pump()
          assert(count('cast')==i-1 and h.delay==.125 and count('schedule')==i+1)
          botRules:timerElapsed(h,h.generation);botRules:pump()
          assert(count('cast')==i and h.LastCommand.slot==1 and row(botRules).state=='armed')
          local deg=math.deg(math.atan(h.LastCommand.y-20,h.LastCommand.x-10))
          assert(math.abs(deg)>8.9 and math.abs(deg)<23.1)
          angles[math.floor(deg+.5)]=true;edge(botRules,h,3);botRules:pump()
       end
       assert(next(angles,next(angles)) and #logs==0)
       assert(M.restoreScenarioRules(starts,false));tick();sequence(16)
       assert(w.display[7]==4 and w.advanced[3]==150 and w.sequenceCount==1)
       sequence(16)
       assert(w.behavior[1]==2 and w.behavior[2]==125 and row(botRules).spec.ai==2)
       sequence(18);assert(w.behavior[2]==150 and row(botRules).spec.delay==.15)
    """,
    'starter drills respect unsupported ranges and held abilities without replacing a recipe': r'''
       pauseForTemplate();tick()
       ROSTER.bot1.pawn.abilities[1].TargetingInfo.bUseCreationLogic=true
       local ok,reason=apply(1)
       assert(not ok and reason:find('Creation') and not reason:find('.lua',1,true))
       ROSTER.bot1.pawn.abilities[3].InputCastType=2
       ok,reason=apply(3)
       assert(not ok and reason:find('single press') and not reason:find('.lua',1,true))
       assert(not row(botRules) and not adapter.histories.bot1 and count('cast')==0)
       ROSTER.bot1.pawn.abilities[3].InputCastType=1
       assert(apply(3));tick()
       assert(w.sequenceCount==1 and w.editor[7] and #logs==2)
    ''',
    'empty WHEN Core enter becomes the first Strike condition and keeps independent aim': r'''
       tick();w.BotPendingTrigger=3;w.BotPendingTarget=1;w.BotPendingReactionMs=150;action(1)
       assert(w.display[7]==3 and w.advanced[2]==150 and #botRules:snapshot().rules==0 and #logs==0)
       sequence(3,0);local spec=row(botRules).spec
       assert(spec.trigger_kind=='core_enter' and spec.delay==.15 and #spec.steps==1)
       assert(spec.steps[1].action_slot==1 and spec.steps[1].target_kind=='participant')
       action(2);botRules:pump();assert(count('cast')==0)
       edge(botRules,HELPERS[#HELPERS],1);botRules:pump()
       assert(count('schedule')==1 and HELPERS[#HELPERS].delay==.15 and #logs==0)
    ''',
    'WHEN delay before Move survives the placement confirmation': r'''
       tick();w.BotPendingTrigger=1;w.BotPendingReactionMs=350;action(1)
       w.BotPendingTrigger=0;w.BotPendingReactionMs=0;pick(10,0)
       local spec=row(botRules).spec
       assert(spec.trigger_kind=='manual' and spec.delay==.35 and w.display[7]==1)
       assert(#spec.steps==1 and spec.steps[1].kind=='move' and #logs==0)
    ''',
    'Core exit warning before a first action keeps the chosen range and lead': r'''
       tick();w.BotPendingTrigger=4;w.BotPendingActionSlot=1;w.BotPendingTarget=1
       w.BotPendingExitLeadMs=210;w.BotPendingReactionMs=500;action(1)
       assert(w.display[7]==4 and w.advanced[3]==210 and w.advanced[2]==0 and #botRules:snapshot().rules==0)
       sequence(3,0);local spec=row(botRules).spec
       assert(spec.trigger_kind=='core_exit_warning' and spec.delay==0 and spec.exit_lead==.21)
       assert(spec.range_slot==3 and spec.steps[1].action_slot==1 and #logs==0)
    ''',
    'unsupported range rejects the first step without losing the condition, then accepts a supported range': r'''
       ROSTER.bot1.pawn.abilities[3].TargetingInfo.bUseCreationLogic=true
       tick();w.BotPendingTrigger=3;w.BotPendingActionSlot=1;w.BotPendingTarget=1;action(1)
       sequence(3,0)
       assert(w.display[7]==3 and w.display[5]==1 and w.sequenceCount==0 and #logs==1)
       assert(w.progress[2]:find('Creation') and #botRules:snapshot().rules==0)
       w.BotPendingActionSlot=0;action(1);sequence(3,0)
       local spec=row(botRules).spec
       assert(spec.trigger_kind=='core_enter' and spec.range_slot==1 and #spec.steps==1 and #logs==1)
    ''',
    'existing sequence accepts all eight WHEN choices without altering its steps': r'''
       tick();sequence(3,0);sequence(4);pick(10,0)
       local expected={'manual','ability','ability','ability','ability','core_enter','core_exit_warning','manual'}
       for choice,trigger in ipairs({1,2,2,2,2,3,4,0}) do
          w.BotPendingTrigger=trigger;w.BotPendingTriggerSlot=trigger==2 and choice-2 or 0
          w.BotPendingTarget=trigger>=3 and 1 or 0
          w.BotPendingReactionMs=125;w.BotPendingExitLeadMs=150;action(1)
          local spec=row(botRules).spec
          assert(w.display[7]==trigger and spec.trigger_kind==expected[choice])
          assert(#spec.steps==3 and spec.steps[1].target_kind=='participant' and spec.steps[2].seconds==.3)
          assert(spec.steps[3].kind=='move' and spec.steps[3].point.y==200 and #logs==0)
       end
    ''',
    'WHEN player ability before Wait preserves all four trigger slots': r'''
       tick()
       for i,native in ipairs({1,3,2,4}) do
          w.BotPendingTrigger=2;w.BotPendingTriggerSlot=i-1;action(1)
          assert(w.display[7]==2 and w.display[8]==i-1)
          if i==1 then sequence(4,0)end
          local spec=row(botRules).spec
          assert(spec.trigger_kind=='ability' and spec.trigger_slot==native and spec.trigger_token=='self')
          assert(#spec.steps==1 and spec.steps[1].kind=='wait' and #logs==0)
       end
    ''',
    'Start after delay removes hidden reaction before running the existing recipe': r'''
       tick();sequence(3,0);w.BotPendingTrigger=1;w.BotPendingReactionMs=275;action(1)
       assert(row(botRules).spec.delay==.275 and w.display[7]==1)
       w.BotPendingTrigger=0;action(1)
       assert(w.display[7]==0 and w.advanced[2]==0 and row(botRules).spec.delay==0)
       action(2);botRules:pump();assert(count('schedule')==0 and count('cast')==1 and #logs==0)
    ''',
    'unavailable ability trigger cannot overwrite a configured sequence': r'''
       tick();sequence(3,0);botAbilityTriggerReady=false;w.BotPendingTrigger=2;action(1)
       assert(row(botRules).spec.trigger_kind=='manual' and w.display[7]==0 and #logs==1)
       assert(w.progress[2]:find('unavailable') and not w.progress[2]:find('.lua',1,true))
    ''',
    'authored Strike Wait Move survives reorder clear and undo before native dispatch': r'''
       tick();sequence(3,0);sequence(4)
       w.BotPendingX=400;w.BotPendingY=-235;pick(10,0)
       sequence(1,1);w.SequencePendingDestinationIndex=3;sequence(7,1);sequence(8)
       assert(w.editor[1]==1 and w.sequenceCount==3)
       for i=1,3 do sequence(6,1) end
       assert(w.sequenceCount==0 and not row(botRules) and w.editor[7] and count('cast')==0)
       for i=1,3 do sequence(8) end
       assert(w.sequenceCount==3 and #logs==0)
       action(2);botRules:pump()
       local h=HELPERS[#HELPERS]
       assert(h.LastCommand.slot==1 and count('cast')==1 and count('schedule')==1 and h.delay==.3 and count('move')==0)
       botRules:timerElapsed(h,h.generation);botRules:pump()
       assert(count('move')==1 and h.MoveDestination.x==400 and h.MoveDestination.y==-235)
       finish(botRules,h,1);botRules:pump()
       assert(row(botRules).state=='complete' and count('cast')==1 and count('move')==1)
    ''',
    'restored Core enter reaction precedes the authored wait and has its own timer': r'''
       tick();sequence(3,0);sequence(4)
       w.BotPendingTrigger=3;w.BotPendingReactionMs=125;action(1)
       sequence(6,2);sequence(6,1);sequence(8);sequence(8)
       assert(row(botRules).spec.trigger_kind=='core_enter' and row(botRules).spec.delay==.125)
       action(2);botRules:pump();local h=HELPERS[#HELPERS]
       edge(botRules,h,1);botRules:pump()
       assert(count('cast')==0 and count('schedule')==1 and h.delay==.125)
       botRules:timerElapsed(h,h.generation);botRules:pump()
       assert(count('cast')==1 and count('schedule')==2 and h.delay==.3)
       botRules:timerElapsed(h,h.generation);botRules:pump()
       assert(row(botRules).state=='complete' and count('cast')==1 and #logs==0)
    ''',
    'runtime rejects a hold ability without replacing Strike or consuming undo': r'''
       tick();sequence(3,0);sequence(4);sequence(1,1)
       ROSTER.bot1.pawn.abilities[3].InputCastType=2
       w.SequencePendingKind=1;w.SequencePendingActionSlot=1;w.SequencePendingTarget=0;sequence(2,1)
       assert(w.progress[2]:find('Step 1') and w.progress[2]:find('single press') and not w.progress[2]:find('.lua',1,true))
       assert(w.editor[3]==0 and row(botRules).spec.steps[1].action_slot==1 and count('cast')==0)
       sequence(8);assert(w.sequenceCount==1 and row(botRules).spec.steps[1].action_slot==1)
    ''',
    'changed footprint explains the missing range preview until the rule is refreshed': r'''
       function w:OSPlus_SetStudioRangePreview(active,shape,x)self.range=active;self.size=x end
       tick();sequence(3,0);w.BotPendingTrigger=3;action(1)
       assert(w.range and w.size==300)
       ROSTER.bot1.pawn.abilities[1].hitSize.X=800;entry.botSpawnGeneration=1;tick()
       assert(not w.range and w.advanced[8]:find('Range changed') and not w.advanced[8]:find('.lua',1,true))
       pt=true;tick();assert(w.advanced[8]:find('O alcance mudou'))
       action(1);assert(w.range and w.size==400 and not w.advanced[8]:find('O alcance mudou') and #logs==0)
    ''',
}

results=[]
for name, case in {**CASES, **INTEGRATION}.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    loader=lua.eval("function(source,name) return assert(load(source,'@'..name))() end")
    lua.globals().M=loader(SOURCE.read_text(encoding='utf-8-sig'),str(SOURCE))
    lua.globals().SETUP_SOURCE=SETUP_SOURCE
    lua.execute(SETUP)
    try:
        if name in INTEGRATION:
            connect_runtime(lua, loader)
        lua.execute(case)
        results.append({'name':name,'passed':True})
    except Exception as exc:
        results.append({'name':name,'passed':False,'error':str(exc)})
receipt={'source':str(SOURCE),'sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
         'passed':sum(r['passed'] for r in results),'total':len(results),'cases':results}
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if receipt['passed']==receipt['total'] else 1)
