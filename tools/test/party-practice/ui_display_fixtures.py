"""Exercise actual UI publication closures with scalar Blueprint display doubles.

No game, input, native ownership resolver, matchmaking or installation is used.
"""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'mod/OSPlus/scripts/practice_ui.lua'
SOURCE = SOURCE_PATH.read_text(encoding='utf-8')
SETUP = r'''
NOW=100; os.time=function()return NOW end
package.loaded.UEHelpers={};package.loaded.practice_catalog={}
function RegisterHook()end
M=assert(load(SOURCE,'practice_ui.lua','t'))()
function up(fn,wanted)
 for i=1,100 do local name,value=debug.getupvalue(fn,i)
  if name==wanted then return value,i end
  if not name then break end
 end
 error('Missing actual closure '..wanted)
end
TICK=up(M.tick,'tick');QUEUE=up(TICK,'refreshQueue');AVAILABILITY=up(TICK,'refreshAvailability')
COUNTS={queue=0,row=0,availability=0,map=0,catalog=0,request=0,cancel=0,close=0}
CTX={revision=7,ready=true,canQueue=true,canMap=true,canCharacter=true,canAwakening=true}
STATUS={state=1,queue='',can_control=true,busy=false,pending=''}
ROWS={{id='queue:normal',name='Normal',subtitle='Play',locked=false,equipped=false},
 {id='queue:ranked',name='Ranked',subtitle='Ranked play',locked=false,equipped=false}}
PROVIDER={context=function()return CTX end,chooseCharacter=function()end,
 chooseAwakening=function()end,chooseMap=function()end,log=function()end,queue={}}
function PROVIDER.queue.snapshot()local result={} for k,v in pairs(STATUS)do result[k]=v end return result end
function PROVIDER.queue.catalog()COUNTS.catalog=COUNTS.catalog+1;return ROWS,PROVIDER.queue.snapshot()end
function PROVIDER.queue.request(id)
 COUNTS.request=COUNTS.request+1;assert(id=='queue:normal')
 if FAIL_REQUEST then error('native refusal')end
 STATUS.busy=true;STATUS.pending='starting'
end
function PROVIDER.queue.cancel()COUNTS.cancel=COUNTS.cancel+1;STATUS.busy=true;STATUS.pending='cancelling'end
M.init(PROVIDER)
function resetState()
 STATE={mapsAvailable=true,language='en'}
 local _,index=up(TICK,'state');debug.setupvalue(TICK,index,STATE)
end
resetState()
function widget()
 local w={ActiveKind=0,IsOpen=false,PendingBusy=false,QueuePendingAction=0,QueuePendingId='',
  QueuePendingRevision=7,CanOpen=true,CanChooseCharacter=true,CanChooseAwakening=true,CanChooseMap=true,
  CanManageQueue=false,QueueBusy=false,QueueCanCancel=false,QueuePortuguese=false,rows={}}
 function w:OSPlus_SetQueueState(can,busy,queued,pt,message)
  if FAIL_PUBLISH then error('display unavailable')end
  COUNTS.queue=COUNTS.queue+1
  self.CanManageQueue,self.QueueBusy,self.QueueCanCancel,self.QueuePortuguese=can,busy,queued,pt
  self.message=message;self.queueEnabled=can and self.CanOpen and not busy
 end
 function w:OSPlus_SetQueueRow(index,id,title,detail,allowed,selected)
  COUNTS.row=COUNTS.row+1;self.rows[index+1]={id,title,detail,allowed,selected}
 end
 function w:OSPlus_SetMapAvailability(can)COUNTS.map=COUNTS.map+1;self.CanChooseMap=can end
 function w:OSPlus_SetAvailability(can,character,awakening)
  COUNTS.availability=COUNTS.availability+1
  self.CanOpen,self.CanChooseCharacter,self.CanChooseAwakening=can,character,awakening
  self.catalogEnabled=not self.PendingBusy and
   ((self.ActiveKind==1 and character)or(self.ActiveKind==2 and awakening)or(self.ActiveKind==4 and self.CanChooseMap))
  if not can then self.IsOpen=false end
 end
 function w:OSPlus_Close(restore)COUNTS.close=COUNTS.close+1;self.IsOpen=false end
 return w
end
W=widget()
function refresh(blocked)QUEUE(CTX,W,blocked==true);AVAILABILITY(CTX,W,blocked==true)end
function action(id,revision)
 W.QueuePendingAction=1;W.QueuePendingId=id or 'queue:normal';W.QueuePendingRevision=revision or CTX.revision
 W.QueueBusy=true
end
'''

CASES = {
    'confirmed native search and cancellation both return to the pitch': r'''
      W.IsOpen=true;W.ActiveKind=5;action();refresh()
      assert(STATUS.busy and W.IsOpen and COUNTS.close==0)
      STATUS.state=2;STATUS.queue=ROWS[1].id;STATUS.busy=false;refresh()
      assert(not W.IsOpen and COUNTS.close==1 and W.QueueCanCancel)
      W.IsOpen=true;W.QueuePendingAction=2;refresh();assert(W.IsOpen and COUNTS.cancel==1)
      STATUS.state=1;STATUS.busy=false;refresh();assert(not W.IsOpen and COUNTS.close==2)
    ''',
    'intermediate queue switch cannot close setup or a later queue visit': r'''
      W.IsOpen=true;W.ActiveKind=5;STATUS.state=2;STATUS.queue=ROWS[2].id;action();refresh()
      STATUS.state=1;STATUS.busy=true;refresh();assert(W.IsOpen)
      W.ActiveKind=6;refresh();W.ActiveKind=5;STATUS.state=2;STATUS.queue=ROWS[1].id
      STATUS.busy=false;refresh();assert(W.IsOpen and COUNTS.close==0)
    ''',
    'failed or superseded searches never dismiss the panel': r'''
      W.IsOpen=true;W.ActiveKind=5;action();refresh();STATUS.state=2;STATUS.queue=ROWS[2].id
      STATUS.busy=false;refresh();assert(W.IsOpen)
      action();refresh();STATUS.busy=false;STATUS.error='request_timeout';refresh()
      assert(W.IsOpen and COUNTS.close==0 and W.message:find('did not complete'))
    ''',
    'on entering from Home read queue name once and never publish hidden rows': r'''
      STATUS.state=2;STATUS.queue=ROWS[1].id;ROWS[1].equipped=true
      for i=1,80 do NOW=NOW+1;refresh()end
      assert(COUNTS.catalog==1 and COUNTS.row==0 and W.message=='Searching: Normal')
      STATUS.queue=ROWS[2].id;refresh();assert(COUNTS.catalog==2 and W.message=='Searching: Ranked')
      STATUS.busy=true;STATUS.queue='switch';refresh();assert(COUNTS.catalog==2)
      STATUS.handoff=true;refresh();assert(COUNTS.catalog==2 and W.message=='Match found')
    ''',
    'queue roster unavailable clears cached targets without reading stale native data': r'''
      W.ActiveKind=5;W.IsOpen=true;refresh();assert(W.rows[1][1]~='')
      STATUS.state=0;refresh();assert(W.rows[1][1]=='' and COUNTS.catalog==1 and not W.queueEnabled)
      STATUS.state=1;refresh();assert(COUNTS.catalog==2 and W.rows[1][1]~='' and W.queueEnabled)
    ''',
    'unavailable or assigned matchmaking cannot show idle host instructions': r'''
      STATUS.state=0;refresh()
      assert(not W.queueEnabled and W.QueueBusy and W.message=='Checking matchmaking…')
      STATUS.state=1;refresh();assert(W.queueEnabled and not W.QueueBusy)
      STATUS.state=3;STATUS.can_control=false;refresh()
      assert(not W.queueEnabled and W.QueueBusy and W.message=='Match found')
      STATE.language='pt-BR';STATUS.state=1;STATUS.handoff=true;refresh()
      assert(not W.queueEnabled and W.message=='Partida encontrada')
    ''',
    'an explicit match handoff wins over stale queue rows with no further native discovery': r'''
      STATUS.handoff=true;STATUS.state=2;STATUS.queue=ROWS[1].id;W.ActiveKind=5;W.IsOpen=true
      refresh();assert(W.message=='Match found' and not W.QueueCanCancel and COUNTS.catalog==0)
      STATUS.state=3;NOW=NOW+2;refresh();assert(COUNTS.catalog==0 and not W.queueEnabled)
    ''',
    'a fresh queue catalog immediately supersedes stale status and authority': r'''
      W.IsOpen=true;W.ActiveKind=5
      function PROVIDER.queue.catalog()
        COUNTS.catalog=COUNTS.catalog+1;STATUS.state=2;STATUS.queue=ROWS[1].id
        STATUS.can_control=false;ROWS[1].equipped=true
        return ROWS,PROVIDER.queue.snapshot()
      end
      refresh()
      assert(not W.CanManageQueue and W.QueueCanCancel and not W.queueEnabled)
      assert(W.message=='Searching: Normal · The party leader controls matchmaking.')
    ''',
    'opening queue as a search ends cannot keep the stale cancel control': r'''
      W.IsOpen=true;W.ActiveKind=5;STATUS.state=2;STATUS.queue=ROWS[1].id
      function PROVIDER.queue.catalog()
        STATUS.state=1;STATUS.queue='';return ROWS,PROVIDER.queue.snapshot()
      end
      refresh();assert(not W.QueueCanCancel and W.message=='Ready to find a match')
    ''',
    'queue handoff immediately reprojects selected row and switch hints in the same second': r'''
      W.IsOpen=true;W.ActiveKind=5;refresh()
      STATUS.state=2;STATUS.queue=ROWS[1].id;ROWS[1].equipped=true;refresh()
      assert(W.rows[1][5] and W.rows[2][3]=='Switch to this queue' and W.QueueCanCancel)
      STATUS.queue=ROWS[2].id;ROWS[1].equipped=false;ROWS[2].equipped=true;refresh()
      assert(W.rows[2][5] and not W.rows[1][5] and W.message=='Searching: Ranked')
      STATUS.state=1;STATUS.queue='';ROWS[2].equipped=false;refresh()
      assert(not W.rows[2][5] and not W.QueueCanCancel)
      for i=1,12 do refresh()end;assert(COUNTS.catalog==4)
    ''',
    'guest inspecting another mode sees its subtitle rather than an unavailable switch action': r'''
      W.IsOpen=true;W.ActiveKind=5;STATUS.state=2;STATUS.queue=ROWS[1].id;ROWS[1].equipped=true
      refresh();assert(W.rows[2][3]=='Switch to this queue')
      STATUS.can_control=false;refresh();assert(W.rows[2][3]==ROWS[2].subtitle and not W.queueEnabled)
      STATUS.can_control=true;CTX.canQueue=false;refresh();assert(W.rows[2][3]==ROWS[2].subtitle)
      CTX.canQueue=true;refresh();assert(W.rows[2][3]=='Switch to this queue' and W.queueEnabled)
    ''',
    'standing idle does not republish or collect hidden queue rows': r'''
      for i=1,120 do NOW=NOW+1;refresh()end
      assert(COUNTS.queue==1 and COUNTS.availability==1 and COUNTS.map==1)
      assert(COUNTS.row==0 and COUNTS.catalog==0 and COUNTS.request==0)
    ''',
    'availability follows active page and pending request state': r'''
      refresh();W.IsOpen=true;W.ActiveKind=1;refresh();assert(W.catalogEnabled)
      W.PendingBusy=true;refresh();assert(not W.catalogEnabled)
      W.PendingBusy=false;refresh();assert(W.catalogEnabled)
      W.ActiveKind=4;CTX.canMap=false;refresh();assert(not W.catalogEnabled and not W.CanChooseMap)
      CTX.canMap=true;refresh();assert(W.catalogEnabled and W.CanChooseMap)
      assert(COUNTS.availability==6 and COUNTS.map==6)
    ''',
    'BP-side permission changes are repaired even when provider values match': r'''
      refresh();W.CanOpen=false;W.CanChooseCharacter=false;W.CanChooseMap=false;refresh()
      assert(W.CanOpen and W.CanChooseCharacter and W.CanChooseMap)
      assert(COUNTS.availability==2 and COUNTS.map==2)
    ''',
    'visible queue polls eligibility but does not rewrite unchanged rows': r'''
      W.IsOpen=true;W.ActiveKind=5;refresh()
      assert(COUNTS.catalog==1 and COUNTS.row==6 and COUNTS.queue==1)
      for i=1,10 do NOW=NOW+1;refresh()end
      assert(COUNTS.catalog==11 and COUNTS.row==6 and COUNTS.queue==1)
    ''',
    'one changed queue row republishes its eligibility and page state': r'''
      W.IsOpen=true;W.ActiveKind=5;refresh();ROWS[2].locked=true;ROWS[2].lock_reason='Party size';NOW=NOW+1;refresh()
      assert(COUNTS.row==7 and COUNTS.queue==2)
      assert(W.rows[2][3]=='Party size' and not W.rows[2][4])
    ''',
    'removed queue row is cleared': r'''
      W.IsOpen=true;W.ActiveKind=5;refresh();ROWS[2]=nil;NOW=NOW+1;refresh()
      assert(COUNTS.row==7 and W.rows[2][1]=='' and W.rows[2][4]==false)
    ''',
    'same-second page switch and reopen refresh native queue eligibility': r'''
      W.IsOpen=true;W.ActiveKind=5;refresh();W.ActiveKind=1;refresh();W.ActiveKind=5;refresh()
      assert(COUNTS.catalog==2 and COUNTS.row==12)
      W.IsOpen=false;refresh();W.IsOpen=true;refresh()
      assert(COUNTS.catalog==3 and COUNTS.row==18)
    ''',
    'locale change refreshes queue rows and text without waiting one second': r'''
      W.IsOpen=true;W.ActiveKind=5;refresh();STATE.language='pt-BR';refresh()
      assert(COUNTS.catalog==2 and COUNTS.row==12 and W.QueuePortuguese)
      assert(W.message=='Pronto para buscar uma partida')
    ''',
    'queued status and pending completion republish while menu is closed': r'''
      refresh();STATUS.busy=true;STATUS.pending='starting';refresh();assert(W.QueueBusy)
      STATUS.busy=false;STATUS.pending='';STATUS.state=2;STATUS.queue='queue:normal';refresh()
      assert(COUNTS.queue==3 and W.QueueCanCancel and not W.QueueBusy)
    ''',
    'fresh action is consumed once and keeps native authorization path': r'''
      refresh();action();refresh();refresh()
      assert(COUNTS.request==1 and W.QueuePendingAction==0 and W.QueueBusy)
    ''',
    'failed action releases BP busy even after an identical cached publication': r'''
      refresh();FAIL_REQUEST=true;action();refresh()
      assert(COUNTS.request==1 and not W.QueueBusy)
      local previous=COUNTS.queue;action();refresh()
      assert(COUNTS.request==2 and not W.QueueBusy and COUNTS.queue==previous+1)
    ''',
    'stale revision and blocked actions never reach the queue coordinator': r'''
      refresh();action(nil,6);refresh();assert(COUNTS.request==0 and not W.QueueBusy)
      action();refresh(true);assert(COUNTS.request==0 and W.QueuePendingAction==0)
    ''',
    'current BP queue flags override cached scalar publication': r'''
      refresh();W.QueueBusy=true;W.QueueCanCancel=true;W.QueuePortuguese=true;refresh()
      assert(COUNTS.queue==2 and not W.QueueBusy and not W.QueueCanCancel and not W.QueuePortuguese)
    ''',
    'input handoff is reflected in derived queue availability': r'''
      refresh();W.CanOpen=false;QUEUE(CTX,W,false);assert(not W.queueEnabled)
      AVAILABILITY(CTX,W,false);QUEUE(CTX,W,false);assert(W.queueEnabled)
    ''',
    'new mount and revision cannot reuse old widget publications': r'''
      refresh();W=widget();CTX.revision=8;resetState();refresh()
      assert(COUNTS.queue==2 and COUNTS.availability==2 and COUNTS.map==2)
    ''',
    'failed publication does not record a successful receipt': r'''
      FAIL_PUBLISH=true;local ok=pcall(refresh);assert(not ok and STATE.queueDisplay==nil)
      FAIL_PUBLISH=false;refresh();assert(COUNTS.queue==1)
    ''',
    'loss of queue control preserves read-only queue page without sending a request': r'''
      W.IsOpen=true;W.ActiveKind=5;refresh();STATUS.can_control=false;refresh()
      assert(W.IsOpen and not W.CanManageQueue and not W.queueEnabled and COUNTS.close==0 and COUNTS.request==0)
      assert(W.message:find('party leader',1,true))
    ''',
    'guest sees active queue and catalog without acquiring mutation controls': r'''
      CTX.canQueue=false;STATUS.can_control=false;STATUS.state=2;STATUS.queue='queue:normal'
      W.IsOpen=true;W.ActiveKind=5;refresh()
      assert(W.IsOpen and COUNTS.catalog==1 and W.rows[1][3]=='Currently searching')
      assert(not W.CanManageQueue and not W.queueEnabled and W.message:find('Searching: Normal',1,true))
      assert(W.message:find('party leader',1,true) and COUNTS.request==0 and COUNTS.cancel==0)
    ''',
    'guest forged search and cancel are consumed before coordinator mutation': r'''
      CTX.canQueue=false;STATUS.can_control=false;W.IsOpen=true;W.ActiveKind=5
      action();refresh();W.QueuePendingAction=2;refresh()
      assert(COUNTS.request==0 and COUNTS.cancel==0 and W.QueuePendingAction==0 and W.IsOpen)
    ''',
    'lost native leadership rejects queued action despite stale context permission': r'''
      refresh();action();STATUS.can_control=false;refresh()
      assert(COUNTS.request==0 and not W.CanManageQueue and W.QueuePendingAction==0)
    ''',
    'guest queue guidance localizes and global blocking still closes the page': r'''
      CTX.canQueue=false;STATUS.can_control=false;STATE.language='pt-BR';W.IsOpen=true;W.ActiveKind=5;refresh()
      assert(W.IsOpen and W.message:find('O líder do grupo controla',1,true))
      refresh(true);assert(not W.IsOpen and COUNTS.request==0 and COUNTS.cancel==0)
    ''',
}

results = []
for name, case in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().SOURCE = SOURCE
    lua.execute(SETUP)
    try:
        lua.execute(case)
    except Exception as error:
        results.append({'name': name, 'passed': False, 'error': str(error)})
    else:
        results.append({'name': name, 'passed': True})

print(json.dumps({'source_sha256': hashlib.sha256(SOURCE.encode()).hexdigest(),
                  'passed': sum(row['passed'] for row in results), 'total': len(results),
                  'cases': results}, indent=2))
raise SystemExit(0 if all(row['passed'] for row in results) else 1)
