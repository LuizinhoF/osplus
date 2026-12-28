"""Actual bot UI module: authority, scope, intent and unchanged-display tests."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE = ROOT / 'mod/OSPlus/scripts/practice_bot_ui.lua'
SETUP = r'''
world={GetAddress=function()return 'world'end};pc={GetAddress=function()return 'pc'end}
ctx={revision=4,world=world,pc=pc,ready=true,canManageShared=true}
snapshots=0;generation=1;publications=0;clears=0;closes=0;requests={};logs={};preparations={};cancellations={};advancedPublications=0
snapshot={token='bot1',name='Training bot',allowed=true,actionSlot=0,target=0,trigger=0,triggerSlot=0,delay=0,status='Ready'}
w={IsOpen=true,ActiveKind=6,BotPendingAction=0,BotPendingRevision=4,BotPendingToken='bot1',
 BotPendingActionSlot=0,BotPendingTarget=0,BotPendingTrigger=0,BotPendingTriggerSlot=0,BotPendingDelay=0,
 BotPendingX=0,BotPendingY=200,BotPendingZ=1,BotPendingTeam=2,BotPendingCharacterId=''}
function w:OSPlus_ClearBotIntent()clears=clears+1;self.BotPendingAction=0 end
function w:OSPlus_SetBotState(...)publications=publications+1;self.display={...}end
function w:OSPlus_SetStatus(msg)self.message=msg end
function w:OSPlus_SetStudioPending(msg)self.pending=msg end
function w:OSPlus_SetBotAdvancedState(...)advancedPublications=advancedPublications+1;self.advanced={...}end
function w:OSPlus_SetBotSpawn(id,name,team)self.BotSpawnCharacterId=id;self.BotName=name;self.BotTeam=team end
function w:OSPlus_ClearBotSpawn()self.BotSpawnCharacterId='';self.spawnClears=(self.spawnClears or 0)+1 end
function w:OSPlus_Navigate(kind)self.ActiveKind=kind end
function w:OSPlus_BeginBotPlacement(kind)self.BotPlacing=true;self.BotPlacementKind=kind end
function w:OSPlus_Close(restore)assert(restore);closes=closes+1;self.IsOpen=false end
p={botRuleSnapshot=function(token)assert(token==snapshot.token);snapshots=snapshots+1;if failSnapshot then error('unavailable')end;return snapshot end,
 botRuleGeneration=function()return generation end,
 botRuleAction=function(action,token,rule,revision)if failRequest then error(failReason or 'rejected')end;requests[#requests+1]={action=action,token=token,rule=rule,revision=revision};generation=generation+1 end,
 prepareBotSpawn=function(id,team,rev)preparations[#preparations+1]={id=id,team=team,rev=rev}end,
 cancelBotSpawn=function(rev)cancellations[#cancellations+1]=rev end,
 log=function(msg)logs[#logs+1]=msg end}
adapter=M.new(p);adapter:select('bot1');blocked=false;pt=false
function tick()adapter:tick(ctx,w,blocked,pt)end
function action(kind)w.BotPendingAction=kind;tick()end
function removableBot()
 ctx.host=true;ctx.setupHeld=true;w.SessionRevision=ctx.revision;snapshot.canRemove=true
 function w:OSPlus_SetStudioRemoval(open,prompt) self.StudioRemoving=open;self.prompt=prompt end
 tick()
end
function undoWidget()
 ctx.host=true;ctx.setupHeld=true;w.SessionRevision=ctx.revision;snapshot.canRemove=true
 undoPublications=0;undoRequests={}
 function w:OSPlus_SetStudioUndoRemoval(token,name,enabled)
  undoPublications=undoPublications+1
  self.undo={token=token,name=name,enabled=enabled}
 end
 p.removalUndo=function(revision) assert(revision==ctx.revision);return removed end
 p.undoRemoval=function(revision,token)
  assert(removed and removed.enabled and removed.token==token and revision==ctx.revision)
  if refuseUndo then return false end
  undoRequests[#undoRequests+1]=token
  return true
 end
 tick()
end
'''
CASES = {
    'X removes immediately once and Undo restores the only bot from an empty inspector': r'''
       undoWidget();assert(w.undo.token=='' and not w.undo.enabled)
       action(8);action(8);assert(#requests==1 and requests[1].action==8 and requests[1].token=='bot1')
       assert(adapter.operation.kind==8 and not adapter.token and w.pending=='Removing bot…')
       removed={token='bot1',name='Kai',enabled=true}
       adapter.operation=nil;failSnapshot=true;tick()
       assert(w.undo.enabled and w.undo.token=='bot1' and w.undo.name=='Kai')
       for i=1,50 do tick()end;assert(undoPublications==2)
       action(14);action(14);assert(#undoRequests==1 and undoRequests[1]=='bot1')
       assert(adapter.operation.kind==14 and w.pending=='Restoring bot…' and not w.undo.enabled and w.IsOpen)
       adapter.operation=nil;removed=nil;tick();assert(w.undo.token=='' and not w.undo.enabled)
    ''',
    'Undo targets the latest removed bot independently of the active selection': r'''
       removed={token='bot2',name='Kai',enabled=true};pt=true;undoWidget()
       action(14);assert(#requests==0 and #undoRequests==0 and adapter.token=='bot1')
       w.BotPendingToken='bot2';action(14)
       assert(#undoRequests==1 and undoRequests[1]=='bot2' and w.pending=='Restaurando bot…')
       assert(adapter.operation.token=='bot1' and not adapter.token)
    ''',
    'X checks current generation, token, readiness and host before applying a removal': r'''
       undoWidget();generation=2;action(8);tick()
       snapshot.canRemove=false;action(8);snapshot.canRemove=true;tick()
       w.BotPendingToken='bot2';action(8);w.BotPendingToken='bot1'
       ctx.host=false;action(8);ctx.host=true;ctx.setupHeld=false;action(8);ctx.setupHeld=true
       blocked=true;action(8);blocked=false;w.StudioRetryConfirm=true;action(8)
       assert(not adapter.operation and adapter.token=='bot1' and #requests==0)
    ''',
    'second click immediately after removal cannot delete the next bot under the pointer': r'''
       local now=1;os.clock=function()return now end
       undoWidget();action(8);adapter.operation=nil
       snapshot.token='bot2';w.BotPendingToken='bot2';adapter:select('bot2');tick()
       now=1.1;action(8);assert(#requests==1)
       now=1.35;action(8);assert(#requests==2 and requests[2].token=='bot2')
    ''',
    'Undo needs the same displayed edit, ready host, idle page and current revision': r'''
       undoWidget();removed={token='bot1',name='Kai',enabled=true}
       action(14);assert(#undoRequests==0)
       removed.token='later';action(14);w.BotPendingToken='later'
       w.BotPendingRevision=2;action(14);w.BotPendingRevision=4
       removed.enabled=false;action(14);assert(not w.undo.enabled)
       removed.enabled=true;tick();w.BotPlacing=true;action(14);w.BotPlacing=false
       for _,field in ipairs({'host','setupHeld','ready','canManageShared'})do
          tick();ctx[field]=false;action(14);ctx[field]=true
       end
       tick();w.SetupPendingAction=2;action(14);w.SetupPendingAction=0
       tick();blocked=true;action(14);blocked=false;tick()
       w.ActiveKind=3;action(14);assert(w.undo.token=='')
       w.ActiveKind=6;action(14);removed=nil;action(14)
       assert(#undoRequests==0 and #requests==0 and not adapter.operation)
    ''',
    'refused undo leaves the current bot and undo available without a sequence error': r'''
       removed={token='bot2',name='Kai',enabled=true};undoWidget()
       refuseUndo=true;w.BotPendingToken='bot2';action(14)
       assert(not adapter.operation and adapter.token=='bot1' and not adapter.sequenceError)
       assert(w.message=='Could not restore the bot.' and w.undo.enabled)
       refuseUndo=false;action(14);assert(#undoRequests==1 and adapter.operation.kind==14)
    ''',
    'older widget X confirms the named bot and consumes confirmation once': r'''
       removableBot();action(8);assert(#requests==0)
       action(14);assert(w.StudioRemoving and w.prompt=='Remove Training bot?' and #requests==0)
       action(15);action(8);assert(not w.StudioRemoving and #requests==0)
       action(14);tick();action(8);action(8)
       assert(not w.StudioRemoving and #requests==1 and requests[1].action==8 and requests[1].token=='bot1')
       assert(adapter.operation and not adapter.token and w.pending=='Removing bot…')
    ''',
    'older widget changes to editor, roster or capability retire confirmation': r'''
       pt=true;removableBot();action(14);assert(w.prompt=='Remover Training bot?')
       w.ActiveKind=3;tick();w.ActiveKind=6;tick();action(8);assert(not w.StudioRemoving and #requests==0)
       action(14);generation=generation+1;action(8);assert(not w.StudioRemoving and #requests==0)
       tick();action(14);assert(w.StudioRemoving);snapshot.canRemove=false;action(8)
       assert(not w.StudioRemoving and #requests==0);tick();action(14);assert(not w.StudioRemoving)
       snapshot.canRemove=true;tick();action(14);assert(w.StudioRemoving)
       snapshot.token='bot2';w.BotPendingToken='bot2';adapter:select('bot2');action(8)
       assert(not w.StudioRemoving and #requests==0)
    ''',
    'older widget removal requires a paused host and the current native prompt': r'''
       removableBot();ctx.setupHeld=false;tick();action(14);assert(not w.StudioRemoving)
       ctx.setupHeld=true;ctx.host=false;tick();action(14);assert(not w.StudioRemoving)
       ctx.host=true;tick();action(14);assert(w.StudioRemoving)
       w.StudioRemoving=false;action(8);assert(not adapter.removal and #requests==0)
       action(14);w.SetupPendingAction=2;action(8);assert(not w.StudioRemoving and #requests==0)
    ''',
    'reactive and overlapping movement status is localized for the HUD': r'''
       for _,key in ipairs({'Watching for the Core','Waiting for the next Core','Core left before reaction','Return accepted','Return blocked'})do
           assert(M.status(key,false)==key and M.status(key,true) and M.status(key,true)~=key)
       end
       assert(M.status('Step 2: walking during next steps',false)=='Step 2 · Walking during next steps')
       assert(M.status('Step 3: waiting for arrival',true)=='Etapa 3 · Aguardando a chegada')
    ''',
    'reactive core availability is independent of the saved script trigger': r'''
       snapshot.ai=3;snapshot.status='Editing setup';snapshot.state='disarmed';snapshot.configured=true
       snapshot.canManageShared=true;snapshot.trigger=0
       tick();assert(w.display[10]=='' and w.display[7]==3)
       snapshot.trigger=4;generation=generation+1;tick();assert(w.display[10]=='' and w.display[7]==3)
       snapshot.ai=0;generation=generation+1;tick()
       assert(w.display[10]=='The Core spawns on Start.' and w.display[7]==4)
       snapshot.core={};generation=generation+1;tick();assert(w.display[10]=='Ready to start')
    ''',
    'spawn preview replaces previous actor with exact chosen character asset': "local old={native='old bot'};local chosen={native='Kai'};function w:OSPlus_SetStudioPlacementContext(actor,radius,data)self.preview={actor=actor,radius=radius,data=data}end;w.preview={actor=old,data=old};adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false,chosen);assert(w.preview.actor==nil and w.preview.radius==0 and w.preview.data==chosen and adapter.spawn.characterData==nil and #requests==0)",
    'native spawn cancellation restores previous bot and selected sequence step': "adapter.selectedIndex=7;adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false);w.BotPlacing=false;tick();assert(adapter.spawn==nil and adapter.token=='bot1' and adapter.selectedIndex==7 and #cancellations==1 and w.spawnClears==1 and #requests==0);tick();assert(#cancellations==1)",
    'native cancellation of first bot leaves empty inspector without preparation': "adapter.token=nil;adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false);w.BotPlacing=false;tick();assert(adapter.spawn==nil and adapter.token==nil and #cancellations==1 and #requests==0 and w.ActiveKind==6)",
    'queued confirmed spawn is not mistaken for native cancellation': "adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false);w.BotPlacing=false;w.BotPendingToken='';w.BotPendingCharacterId='CD_Kai';action(6);assert(#requests==1 and #cancellations==0 and adapter.spawn==nil)",
    'closing spawn draft retains previous bot for later reopening': "adapter.selectedIndex=5;adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false);w.IsOpen=false;tick();assert(adapter.spawn==nil and adapter.token=='bot1' and adapter.selectedIndex==5 and #cancellations==1 and snapshots==0)",
    'paused setup keeps bot editing enabled without redundant publication': "tick();assert(w.display[3]);ctx.setupHeld=true;tick();assert(w.display[3] and w.display[4] and snapshots==2 and publications==1);for i=1,100 do tick()end;assert(snapshots==2 and publications==1);ctx.setupHeld=false;tick();assert(w.display[3] and snapshots==3 and publications==1)",
    'paused bot inspection retains selection and allows configuration': "ctx.setupHeld=true;tick();assert(adapter.token=='bot1' and w.display[3]);action(1);assert(#requests==1 and requests[1].action==1 and closes==0);action(2);assert(#requests==1 and w.message=='Use Start to run the setup.')",
    'held setup gives localized Start guidance and preserves the bot draft': "failRequest=true;failReason='party_practice.lua:12: Start the restored setup before changing it';action(2);assert(w.message=='Start the restored setup before changing it.' and closes==0 and #requests==0);pt=true;action(1);assert(w.message=='Inicie o cenário restaurado antes de alterá-lo.' and closes==0)",
    'zero exit advance is rejected before provider call': "w.BotPendingTrigger=4;w.BotPendingExitLeadMs=0;action(1);assert(#requests==0 and #logs==1 and logs[1]:find('25',1,true))",
    'minimum exit advance remains actionable': "w.BotPendingTrigger=4;w.BotPendingExitLeadMs=25;action(1);assert(#requests==1 and requests[1].rule.exitLeadMs==25)",
    'old zero exit advance is displayed as smallest supported warning': "snapshot.exitLeadMs=0;tick();assert(w.advanced[3]==25)",
    'new action restores an identical unsupported range projection after native reset': "snapshot.coreEnterAvailable=false;snapshot.coreExitAvailable=false;snapshot.rangeStatus='This ability has no supported Core range footprint';tick();assert(advancedPublications==1 and w.advanced[6]==false);w.advanced[6]=true;w.advanced[7]=true;w.advanced[8]='Range is checked when this rule is configured';snapshot.actionSlot=1;w.BotPendingActionSlot=1;action(1);assert(#requests==1 and requests[1].rule.actionSlot==1 and advancedPublications==2 and w.advanced[6]==false and w.advanced[7]==false and w.advanced[8]=='This action does not support Core range triggers yet')",
    'range status projection has exactly eight native arguments': "snapshot.rangeStatus='Native Core footprint; forecasts use current movement';tick();assert(#w.advanced==8 and w.advanced[8]:find('current movement',1,true))",
    'range normal status and exit wait localize on language change': "snapshot.rangeStatus='Native Core footprint; forecasts use current movement';snapshot.status='Waiting for a Core exit forecast';tick();pt=true;tick();assert(w.advanced[8]:find('movimento atual',1,true) and w.display[10]:find('saída do alcance',1,true) and advancedPublications==2)",
    'cached unsupported range reason omits Lua prefix in English': "snapshot.rangeStatus=[[runtime.lua:149: This ability's native range shape is not supported yet]];tick();assert(w.advanced[8]=='This trigger supports rectangular or circular ability areas')",
    'cached unsupported range reason omits Lua prefix in Portuguese': "snapshot.rangeStatus='caller.lua:2: runtime.lua:150: Creation-driven ability ranges are not supported yet';pt=true;tick();assert(w.advanced[8]=='Habilidades baseadas em criações ainda não aceitam esta condição.')",
    'cached unknown or modified range diagnostics remain intact': "snapshot.rangeStatus='runtime.lua:150: Native ability range width is unavailable; extra failure';pt=true;tick();assert(w.advanced[8]==snapshot.rangeStatus)",
    'known range rejection reports useful reason and retains raw log': "failRequest=true;failReason='runtime.lua:153: Shape-based forward ability offsets are not supported yet';action(2);assert(w.message==[[This action's range does not support this trigger yet]] and logs[1]:find(failReason,1,true) and closes==0)",
    'spawn character preparation creates no bot before floor confirmation': "adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false);assert(#preparations==1 and #requests==0 and adapter.spawn.id=='CD_Kai' and w.BotPlacementKind==6 and w.BotName=='Kai')",
    'confirmed floor requests the chosen bot once and keeps Bot Studio visible': r'''
       adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false)
       w.BotPlacing=false;w.BotPendingToken='';w.BotPendingCharacterId='CD_Kai';action(6);tick()
       assert(#requests==1 and requests[1].action==6 and requests[1].rule.team==2)
       assert(requests[1].rule.characterId=='CD_Kai' and requests[1].rule.y==200 and #cancellations==0)
       assert(adapter.spawn==nil and adapter.operation.kind==6 and adapter.operation.token=='bot1')
       assert(w.ActiveKind==6 and w.pending:find('Adding Kai',1,true) and w.spawnClears==1)
    ''',
    'duplicate keeps previous selection for recovery while preparation blocks repeated intents': r'''
       pt=true;adapter.selectedIndex=5;action(11)
       assert(adapter.operation.kind==11 and adapter.operation.token=='bot1' and adapter.token==nil)
       assert(w.ActiveKind==6 and w.pending:find('Duplicando bot',1,true) and adapter.selectionByBot.bot1==5)
       action(11);action(8);action(1)
       assert(#requests==1 and clears==4 and snapshots==0)
       assert(not pcall(function()adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,true)end) and #preparations==0)
       ctx.revision=5;tick();assert(not adapter.operation and not adapter.token and not adapter.selectionByBot.bot1)
    ''',
    'failed removal retains bot and editor without entering a pending state': r'''
       adapter.selectedIndex=4;failRequest=true;action(8)
       assert(not adapter.operation and not w.pending and adapter.token=='bot1' and w.ActiveKind==6)
       assert(adapter.selectedIndex==4 and #requests==0 and #logs==1)
    ''',
    'spawn draft cancellation releases preparation once without phantom bot': "adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false);w.IsOpen=false;tick();tick();assert(#requests==0 and #cancellations==1 and cancellations[1]==4 and adapter.spawn==nil)",
    'spawn scope change releases previous preparation': "adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false);ctx.revision=5;tick();assert(#requests==0 and #cancellations==1 and adapter.spawn==nil)",
    'guest cannot prepare spawn draft': "ctx.canManageShared=false;assert(not pcall(function()adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false)end));assert(#preparations==0 and #requests==0)",
    'absent optional preparation cancellation remains safe': "p.cancelBotSpawn=nil;adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false);w.IsOpen=false;tick();assert(adapter.spawn==nil and #logs==0)",
    'forged spawn character or team cannot consume different draft': "adapter:beginSpawn(ctx,w,'CD_Kai','Kai',2,false);w.BotPendingToken='';w.BotPendingCharacterId='CD_Nao';action(6);assert(#requests==0 and adapter.spawn.id=='CD_Kai');w.BotPendingCharacterId='CD_Kai';w.BotPendingTeam=1;action(6);assert(#requests==0)",
    'selected bot team command carries exact participant': "w.BotPendingTeam=1;action(7);assert(#requests==1 and requests[1].action==7 and requests[1].token=='bot1' and requests[1].rule.team==1)",
    'selected bot removal keeps studio without reading deleted bot': "action(8);assert(#requests==1 and requests[1].token=='bot1' and adapter.token==nil and w.ActiveKind==6 and snapshots==0)",
    'different bots retain independent scoped row selections': "action(1);snapshot.token='bot2';adapter:select('bot2');w.BotPendingToken='bot2';action(1);assert(#requests==2 and requests[1].token=='bot1' and requests[2].token=='bot2')",
    'core entry and exit triggers carry millisecond settings': "w.BotPendingTrigger=3;w.BotPendingReactionMs=125;w.BotPendingExitLeadMs=150;action(1);w.BotPendingTrigger=4;w.BotPendingExitLeadMs=230;action(1);assert(#requests==2 and requests[1].rule.reactionMs==125 and requests[1].rule.delay==.125 and requests[2].rule.trigger==4 and requests[2].rule.exitLeadMs==230 and requests[2].rule.delay==0 and requests[2].rule.reactionMs==0)",
    'fractional reaction and negative exit lead are refused': "w.BotPendingReactionMs=.5;action(1);w.BotPendingReactionMs=100;w.BotPendingExitLeadMs=-1;action(1);assert(#requests==0 and #logs==2)",
    'range capabilities and selected team are scalar projections': "snapshot.team=1;snapshot.canRemove=true;snapshot.coreEnterAvailable=true;snapshot.coreExitAvailable=false;snapshot.rangeStatus='Unavailable for this action';tick();assert(w.advanced[1]==1 and w.advanced[4] and w.advanced[6] and not w.advanced[7] and w.advanced[8]=='Unavailable for this action');for i=1,50 do tick()end;assert(advancedPublications==1)",
    'visible bot page projects selected bot once': "tick();assert(snapshots==1 and publications==1 and w.display[1]=='bot1' and w.display[3])",
    'unchanged visible page never rediscovers bot or republishes display': "tick();for i=1,100 do tick()end;assert(snapshots==1 and publications==1)",
    'closed page makes no bot snapshot': "w.IsOpen=false;tick();assert(snapshots==0)",
    'other page makes no bot snapshot': "w.ActiveKind=3;tick();assert(snapshots==0)",
    'reopening refreshes readiness even at same generation': "tick();w.IsOpen=false;tick();w.IsOpen=true;tick();assert(snapshots==2 and publications==1)",
    'domain status change publishes once': "tick();generation=2;snapshot.status='Armed';tick();assert(snapshots==2 and publications==2 and w.display[10]=='Armed')",
    'exact hold guard has clear English presentation': "snapshot.status='Hold/release bot actions are not supported yet';tick();assert(w.display[10]=='This ability requires holding and releasing its button. Choose an ability activated by a single press.')",
    'Lua file line hold guard omits implementation path': "snapshot.status='...Scripts/party_practice_bot_runtime.lua:133: Hold/release bot actions are not supported yet';tick();assert(w.display[10]:find('single press',1,true) and not w.display[10]:find('.lua',1,true))",
    'nested hold guard localizes when language changes': "snapshot.status='caller.lua:9: runtime.lua:133: Hold/release bot actions are not supported yet';tick();pt=true;tick();assert(w.display[10]=='Esta habilidade exige segurar e soltar o botão. Escolha uma habilidade ativada ao pressionar uma vez.' and publications==2)",
    'unrelated Lua diagnostics retain original status': "snapshot.status='runtime.lua:133: Different ability failure';tick();assert(w.display[10]==snapshot.status)",
    'similar reason with extra diagnostics is not hidden': "snapshot.status='runtime.lua:133: Hold/release bot actions are not supported yet; other failure';tick();assert(w.display[10]==snapshot.status)",
    'known hold request keeps raw diagnostic and clear English feedback': "failRequest=true;failReason='runtime.lua:133: Hold/release bot actions are not supported yet';action(2);assert(#requests==0 and closes==0 and #logs==1 and logs[1]:find(failReason,1,true) and w.message:find('single press',1,true) and not w.message:find('.lua',1,true))",
    'known hold request localizes Portuguese feedback': "pt=true;failRequest=true;failReason='runtime.lua:133: Hold/release bot actions are not supported yet';action(2);assert(#requests==0 and closes==0 and w.message=='Esta habilidade exige segurar e soltar o botão. Escolha uma habilidade ativada ao pressionar uma vez.')",
    'guest can inspect but controls are disabled with host explanation': "ctx.canManageShared=false;tick();assert(not w.display[3] and not w.display[4] and w.display[10]:find('host'))",
    'guest forged command is consumed without gameplay': "ctx.canManageShared=false;action(2);assert(clears==1 and #requests==0 and closes==0)",
    'scope revision change clears selected bot before an old command': "tick();ctx.revision=5;action(2);assert(adapter.token==nil and #requests==0 and clears==1)",
    'world change clears selected bot before an old command': "tick();ctx.world={GetAddress=function()return 'new'end};action(2);assert(adapter.token==nil and #requests==0)",
    'controller change clears selected bot': "tick();ctx.pc={GetAddress=function()return 'new'end};tick();assert(adapter.token==nil)",
    'unready and blocked commands fail closed': "ctx.ready=false;action(2);ctx.ready=true;blocked=true;action(2);assert(#requests==0 and closes==0)",
    'command from another bot token fails closed': "w.BotPendingToken='bot2';action(1);assert(#requests==0)",
    'command from another page fails closed': "w.ActiveKind=3;action(1);assert(#requests==0)",
    'run sends complete revisioned native request and releases menu input': "action(2);assert(#requests==1 and requests[1].revision==4 and requests[1].rule.actionSlot==0 and closes==1)",
    'save preserves open panel': "action(1);assert(#requests==1 and closes==0 and w.IsOpen)",
    'removing bot keeps inspector open for next bot or empty add state': "tick();action(8);assert(#requests==1 and requests[1].action==8 and adapter.token==nil and w.IsOpen and w.ActiveKind==6 and closes==0)",
    'one placement consumes point once and keeps panel open': "action(4);tick();assert(#requests==1 and requests[1].rule.y==200 and clears==1 and closes==0)",
    'aim point without captured recipe context is rejected': "action(5);assert(#requests==0 and logs[1]:find('The sequence changed. Select the step again',1,true))",
    'out of range action selection rejected with message': "w.BotPendingActionSlot=4;action(1);assert(#requests==0 and #logs==1 and w.message:find('unavailable'))",
    'fractional trigger rejected': "w.BotPendingTrigger=.5;action(1);assert(#requests==0 and #logs==1)",
    'nonfinite delay rejected': "w.BotPendingDelay=0/0;action(1);assert(#requests==0 and #logs==1)",
    'negative delay rejected': "w.BotPendingDelay=-.1;action(1);assert(#requests==0 and #logs==1)",
    'nonfinite placement rejected': "w.BotPendingX=math.huge;action(4);assert(#requests==0 and #logs==1)",
    'failed run never closes menu or records success': "failRequest=true;action(2);assert(#requests==0 and closes==0 and #logs==1)",
    'new language updates guest explanation without domain mutation': "ctx.canManageShared=false;tick();pt=true;tick();assert(w.display[10]:find('líder') and publications==2)",
    'stopped adapter carries no world or bot selection': "tick();adapter:stop();tick();assert(adapter.token==nil and snapshots==1)",
}
results=[]
for name, case in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    lua.globals().M=lua.execute(SOURCE.read_text(encoding='utf-8-sig'))
    lua.execute(SETUP)
    try:
        lua.execute(case)
        results.append({'name':name,'passed':True})
    except Exception as exc:
        results.append({'name':name,'passed':False,'error':str(exc)})
receipt={'source':str(SOURCE),'sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
         'passed':sum(r['passed'] for r in results),'total':len(results),'cases':results}
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if receipt['passed']==receipt['total'] else 1)
