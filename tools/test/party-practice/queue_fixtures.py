"""Exercise the real Lua queue coordinator with isolated native service doubles.

No Steam, HTTP, game input, installation, native acceptance or travel is used.
Run with Python; the repository's existing .codex-work/re-python Lua 5.4 runtime
is used when available. An independently installed lupa.lua54 also works.
"""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / ".codex-work/re-python"))
from lupa.lua54 import LuaRuntime

SOURCE = ROOT / "mod/OmegaStrikersExplorer/scripts/party_practice_queue.lua"
SOURCE_TEXT = SOURCE.read_text(encoding="utf-8")
UNWRAP_SOURCE = SOURCE_TEXT[SOURCE_TEXT.index("local function unwrap(value)"):SOURCE_TEXT.index("local function field(value, key)")] + "\nreturn unwrap"
SETUP = r'''
NOW=100; CALLS={start=0,stop=0,accept=0,travel=0}; STATES={state=1,queue='',ui_state=1}
function obj(name)
 local value={name=name,alive=true}
 function value:GetAddress()return self.name end
 function value:GetFullName()return self.name end
 return value
end
WORLD=obj('world');PC=obj('pc')
function PC:IsLocalController()return self.local_player~=false end
function PC:HasAuthority()return self.authority~=false end
CTX={world=WORLD,pc=PC,revision=7,role='host',stage='active'}
GROUP={GroupId='group-1',GroupLeaderPlayerId='player-1',Players={{PlayerId='player-1'},{PlayerId='player-2'}}}
PLAYER='player-1'; GROUP_CACHED=true; STATUS_CACHED=true; NESTED=false
OWNER=obj('services-owner'); MODEL=obj('model'); GROUP_MODEL=obj('group-model')
MODEL.ServicesSubsystem=OWNER;GROUP_MODEL.ServicesSubsystem=OWNER
OWNER.MatchmakingModel=MODEL; OWNER.GroupModel=GROUP_MODEL
function MODEL:GetCachedMatchmakingStatusV2(a,b)
 a.WasCached=STATUS_CACHED
 local value={State=STATES.state,Idle={Timestamp=STAMP or 'idle'},Queued={Queue=STATES.queue,Timestamp=STAMP or 'queued'}}
 if NESTED then b.MatchmakingStatus=value else a.State=value.State;a.Queued=value.Queued;a.Idle=value.Idle end
end
function MODEL:GetMatchmakingStatusV2(a,b)
 CALLS.read=(CALLS.read or 0)+1
 if REFUSE then error('offline')end
 a.WasSent=true
end
function GROUP_MODEL:GetCachedGroupStatusV2(a,b)
 a.WasCached=GROUP_CACHED;a.IsInGroup=true;a.InGroup={Group=GROUP}
end
IDENTITY=obj('identity')
function IDENTITY:GetAuthenticatedPlayerId(a,b)a.Valid=true;a.OutPlayerId=PLAYER end
SERVICES=obj('service-accessor')
function SERVICES:GetMatchmakingModel(world)assert(world==WORLD);return MODEL end
function SERVICES:GetGroupModel(world)assert(world==WORLD);return GROUP_MODEL end
UI=obj('matchmaking-ui'); UI_MODEL=obj('ui-model'); UI_MODEL.MatchmakingData=UI
UI_SUBSYSTEM=obj('ui-subsystem'); UI_SUBSYSTEM.UIDataModel=UI_MODEL
UI_LIBRARY=obj('ui-accessor')
function UI_LIBRARY:GetUISubsystem(world)assert(world==WORLD);return UI_SUBSYSTEM end
function UI_LIBRARY:GetUIDataModel(world)assert(world==WORLD);return UI_MODEL end
function UI:GetMatchmakingState()return STATES.ui_state end
UI.IntendedRole=2
function UI:SetPreferredRole(role)
 CALLS.role=role
 if not DELAY_ROLE then self.IntendedRole=role end
end
function UI:QueueForGameMode(mode)CALLS.start=CALLS.start+1;CALLS.target=mode.row.id;if REQUEST_THROW then error('native refused')end end
function UI:Unqueue()CALLS.stop=CALLS.stop+1;if REQUEST_THROW then error('native refused')end end
function mode(id,title,order)
 local value=obj(id)
 value.row={id=id,name=title,subtitle='',sort_position=order,locked=false,lock_reason='',policy=0,spectating=false}
 return value
end
NORMAL=mode('queue:3v3','Normal',2);RANKED=mode('queue:ranked','Competitivo',1)
PRACTICE=mode('queue:practice','Practice',3);LOCKED=mode('queue:locked','Locked',4);LOCKED.row.locked=true;LOCKED.row.lock_reason='Level required'
CUSTOM=mode('queue:custom','Custom',5);CUSTOM.row.policy=2
MATCHID=mode('queue:match','Match',6);MATCHID.row.policy=1
SPECTATOR=mode('queue:spectate','Spectate',7);SPECTATOR.row.spectating=true
UI.GameModes={NORMAL,RANKED,PRACTICE,LOCKED,CUSTOM,MATCHID,SPECTATOR}
function StaticFindObject(path)
 if path:find('Default__PMServicesSubsystem',1,true) then return SERVICES end
 if path:find('Default__PMUISubsystemBase',1,true) then return UI_LIBRARY end
 if path:find('Default__SubsystemBlueprintLibrary',1,true) then return {GetGameInstanceSubsystem=function()return IDENTITY end} end
 if path:find('PMIdentitySubsystem',1,true) then return obj('identity-class') end
 error('Unapproved native lookup '..path)
end
function state(number,queue)STATES.state=number;STATES.ui_state=number;STATES.queue=queue or '' end
function sync(where)
 Q.sync(WORLD,PC,PLAYER,STATES.state,STATES.queue,STAMP or 'live',MODEL,where or 'practice')
end
function rejected(fn) local ok=pcall(fn);assert(not ok,'expected refusal');assert(CALLS.start==0 and CALLS.stop==0)end
CALLBACKS={context=function()return CTX end,valid=function(value)return value and value.alive~=false end,
 clock=function()return NOW end,readMode=function(ctx,value)if ON_READ then ON_READ(value)end;return value.row end,log=function()end}
'''
CASES = {
    "a synchronous role update allows immediate search without waiting a pump": """
        local s=Q.setRole('forward')
        assert(not s.busy and s.role=='forward' and UI.IntendedRole==0)
        Q.request('queue:ranked');assert(CALLS.start==1 and CALLS.role==0)
    """,
    "queued service with reset UI refreshes once and waits for agreement": """
        state(2,'queue:ranked');sync();WORLD.name='atlas';STATES.ui_state=1
        sync();sync();assert(CALLS.read==1 and not Q.tick().can_control)
        rejected(Q.cancel);STATES.ui_state=2;assert(Q.tick().can_control)
    """,
    "exit immediately after queue click uses a read, never a repeat start": """
        Q.request('queue:ranked');Q.stop('explicit Practice exit')
        STAMP='';sync('home');assert(CALLS.read==1 and CALLS.start==1 and CALLS.stop==0)
        STAMP='idle';sync('home');assert(Q.homeReady(WORLD,1))
    """,
    "a confirmed search survives exit before the next maintenance tick": """
        Q.request('queue:ranked');state(2,'queue:ranked');assert(not Q.tick().busy)
        Q.stop('explicit Practice exit');state(1);STAMP='';sync('home')
        assert(CALLS.read==1 and CALLS.start==1 and not Q.homeReady(WORLD,1))
    """,
    "a new party or official match retires the old search": """
        state(2,'queue:ranked');sync();Q.stop('handoff',true)
        state(1);STAMP='';sync('home');assert(not CALLS.read and Q.homeReady(WORLD,1))
    """,
    "stop with a stalled poll checks status before the operation times out": """
        state(2,'queue:ranked');sync();Q.cancel();sync();assert(not CALLS.read)
        NOW=103;sync();sync();assert(CALLS.read==1 and CALLS.stop==1)
        state(1);STAMP='cancelled';sync();assert(not Q.tick().busy)
        NOW=200;sync();assert(CALLS.read==1 and CALLS.start==0)
    """,
    "a stale role cannot reach a start or a replacement": """
        ON_READ=function()UI.IntendedRole=1 end;rejected(function()Q.request('queue:ranked')end)
        ON_READ=nil;state(2,'queue:3v3');Q.request('queue:ranked');state(1);UI.IntendedRole=2
        assert(Q.tick().error=='replacement_unavailable' and CALLS.start==0 and CALLS.stop==1)
    """,
    "fresh status cancels the previous outage backoff before new travel": """
        state(2,'queue:ranked');sync();state(1);STAMP=''
        for i=1,5 do NOW=NOW+31;sync()end
        STAMP='recovered';state(2,'queue:ranked');sync()
        state(1);STAMP='';sync();assert(CALLS.read==6)
    """,
    "native role is read and selected independently of a search": """
        assert(Q.tick().role=='flex' and Q.snapshot().can_role)
        for role,n in pairs({forward=0,goalie=1,flex=2})do
            Q.setRole(role);local s=Q.tick()
            assert(UI.IntendedRole==n and s.role==role and not s.busy)
        end
        rejected(function()Q.setRole('striker')end)
    """,
    "guest preference is personal and does not grant queue authority": """
        PLAYER='player-2';CTX.role='guest';PC.authority=false
        assert(Q.tick().can_role and not Q.snapshot().can_control)
        DELAY_ROLE=true;local s=Q.setRole('goalie')
        assert(s.pending=='role' and s.target=='goalie' and s.busy and CALLS.role==1)
        assert(Q.tick().busy);UI.IntendedRole=1;assert(not Q.tick().busy)
        rejected(function()Q.request('queue:3v3')end)
    """,
    "role unavailable on queued, changed world, invalid enum and handoff": """
        UI.IntendedRole=99;assert(not Q.tick().can_role);rejected(function()Q.setRole('flex')end)
        UI.IntendedRole=1;DELAY_ROLE=true;Q.setRole('forward');CTX.revision=8
        assert(Q.tick().error=='context_changed')
        state(2,'queue:ranked');assert(not Q.tick().can_role);rejected(function()Q.setRole('flex')end)
        state(3);assert(Q.tick().handoff);state(1);rejected(function()Q.setRole('forward')end)
    """,
    "travel reset waits for fresh status and native cancellation": """
        NESTED=true;state(2,'queue:ranked');sync();Q.tick();NOW=105
        STAMP='';state(1);sync('travel');assert(not CALLS.read)
        WORLD.name='atlas';sync();sync();local _,s=Q.catalog()
        assert(CALLS.read==1 and s.recovering and s.busy and not s.can_control)
        rejected(function()Q.request('queue:3v3')end);rejected(function()Q.setRole('forward')end)
        NOW=109;STAMP='fresh';state(2,'queue:ranked');sync();s=Q.tick()
        assert(s.elapsed==9 and not s.busy and s.can_control)
        Q.cancel();state(1);STAMP='cancelled';sync();assert(not Q.tick().busy)
        NOW=200;sync();assert(CALLS.read==1 and CALLS.stop==1 and CALLS.start==0)
    """,
    "placeholder Idle cannot complete replacement, even before next maintenance": """
        state(2,'queue:3v3');sync();Q.request('queue:ranked');STAMP='';state(1)
        Q.tick();assert(CALLS.start==0 and CALLS.stop==1)
        STAMP='response';sync();Q.tick();assert(CALLS.start==1)
    """,
    "read errors back off and recovery dies on assignment or identity change": """
        state(2,'queue:ranked');sync();state(1);STAMP='';REFUSE=true
        for i=1,20 do sync()end;assert(CALLS.read==1 and Q.tick().recovering)
        NOW=150;sync();assert(CALLS.read==2)
        PLAYER='player-2';NOW=200;sync();assert(CALLS.read==2 and not Q.tick().recovering)
        STAMP='queued';state(2,'queue:ranked');sync();state(3);Q.tick()
        state(1);STAMP='';NOW=300;sync();assert(CALLS.read==2)
    """,
    "Home service polling is untouched until practice travel": """
        state(2,'queue:3v3');sync('home');NOW=200;sync('home');assert(not CALLS.read)
        sync('travel');sync();assert(CALLS.read==1)
        NOW=201;sync();assert(CALLS.read==1)
        STAMP='new';NOW=210;sync();NOW=214;sync();assert(CALLS.read==1)
        NOW=240;sync();assert(CALLS.read==2)
    """,
    "mismatched UI status never advertises controls": "STATES.ui_state=3;assert(not Q.tick().can_control);local _,s=Q.catalog();assert(not s.can_control)",
    "retired active revision never advertises controls on Idle": "state(3);Q.tick();state(1);local s=Q.tick();assert(s.handoff and not s.can_control);local rows,r=Q.catalog();assert(#rows==0 and r.handoff and not r.can_control)",
    "menu read advances to assigned before group is invalidated": "ON_READ=function()state(3);GROUP_CACHED=false end;local rows,s=Q.catalog();assert(#rows==0 and s.handoff and not s.can_control and not s.busy and Q.handingOff(7) and not Q.handingOff(8))",
    "menu reflects queue that changed while reading": "ON_READ=function()state(2,'queue:ranked')end;local rows,s=Q.catalog();assert(s.queue=='queue:ranked' and rows[1].equipped and not rows[2].equipped)",
    "menu reflects loss of leader privileges while reading": "ON_READ=function()GROUP.GroupLeaderPlayerId='player-2'end;local rows,s=Q.catalog();assert(not s.can_control)",
    "menu cannot republish a retired widget": "ON_READ=function()Q.stop('travel')end;pcall(Q.catalog);assert(next(Q.snapshot())==nil)",
    "cancel response cannot revive a retired widget": "state(2,'queue:3v3');function UI:Unqueue()CALLS.stop=CALLS.stop+1;Q.stop('travel')end;Q.cancel();assert(CALLS.stop==1 and next(Q.snapshot())==nil)",
    "queued menu cannot revive permission during a map change": "CTX.stage='map_cover';assert(not Q.tick().can_control)",
    "cache loss cancels delayed switch and clears stale controls": "state(2,'queue:3v3');Q.request('queue:ranked');STATUS_CACHED=false;pcall(Q.tick);local s=Q.snapshot();assert(not s.busy and not s.can_control and s.state==0);STATUS_CACHED=true;state(1);Q.tick();assert(CALLS.start==0 and CALLS.stop==1)",
    "native assignment observed during replacement clears stale UI": "state(2,'queue:3v3');Q.request('queue:ranked');state(1);ON_READ=function()state(3);GROUP_CACHED=false end;local s=Q.tick();assert(s.handoff and not s.can_control and not s.busy and CALLS.start==0)",
    "stopped replacement remains retired after BP returns": "state(2,'queue:3v3');Q.request('queue:ranked');state(1);ON_READ=function()Q.stop('travel')end;Q.tick();assert(next(Q.snapshot())==nil and CALLS.start==0)",
    "native userdata unwrap preserves false and nil": "local f=assert(io.tmpfile());local prior=debug.getmetatable(f);debug.setmetatable(f,{__index={get=function()return false end}});assert(UNWRAP(f)==false);debug.setmetatable(f,{__index={get=function()return nil end}});assert(UNWRAP(f)==nil);debug.setmetatable(f,prior);f:close()",
    "native localized catalog order, locks and non-search exclusions": "local rows,s=Q.catalog();assert(#rows==3 and rows[1].name=='Competitivo' and rows[2].id=='queue:3v3' and rows[3].locked and rows[3].lock_reason=='Level required' and s.can_control)",
    "Idle starts the real native mode once": "Q.request('queue:3v3');Q.tick();Q.tick();assert(CALLS.start==1 and CALLS.stop==0 and CALLS.target=='queue:3v3');state(2,'queue:3v3');assert(not Q.tick().busy)",
    "nested cached status marshaling": "NESTED=true;state(2,'queue:3v3');local _,s=Q.catalog();assert(s.queue=='queue:3v3')",
    "replacement waits for authoritative Idle": "state(2,'queue:3v3');Q.request('queue:ranked');Q.tick();Q.tick();assert(CALLS.stop==1 and CALLS.start==0);state(1);Q.tick();Q.tick();assert(CALLS.start==1 and CALLS.target=='queue:ranked');state(2,'queue:ranked');assert(not Q.tick().busy)",
    "same current queue is a no-op": "state(2,'queue:3v3');Q.request('queue:3v3');assert(CALLS.stop==0 and CALLS.start==0)",
    "cancel waits for final Idle": "state(2,'queue:3v3');Q.cancel();assert(Q.tick().busy and CALLS.stop==1);state(1);assert(not Q.tick().busy and CALLS.start==0)",
    "cancel Idle is a no-op": "Q.cancel();assert(CALLS.stop==0 and CALLS.start==0)",
    "guest start is rejected": "CTX.role='guest';PC.authority=false;PLAYER='player-2';rejected(function()Q.request('queue:3v3')end)",
    "guest cancellation is rejected": "CTX.role='guest';PC.authority=false;PLAYER='player-2';state(2,'queue:3v3');rejected(Q.cancel)",
    "native leadership overrides host role": "GROUP.GroupLeaderPlayerId='player-2';rejected(function()Q.request('queue:3v3')end)",
    "authority is required independently of leader identity": "PC.authority=false;rejected(function()Q.request('queue:3v3')end)",
    "locked modes cannot start": "rejected(function()Q.request('queue:locked')end)",
    "custom and native Practice are excluded from requests": "for _,id in ipairs({'queue:custom','queue:practice','queue:match','queue:spectate','queue:unknown'})do rejected(function()Q.request(id)end)end",
    "failed or absent current cache is not Idle": "STATUS_CACHED=false;rejected(function()Q.request('queue:3v3')end)",
    "wrong service owner is refused": "OWNER.MatchmakingModel=obj('other');rejected(function()Q.request('queue:3v3')end)",
    "wrong UI owner is refused": "UI_SUBSYSTEM.UIDataModel=obj('other');rejected(function()Q.request('queue:3v3')end)",
    "wrong group model owner is refused": "OWNER.GroupModel=obj('other');rejected(function()Q.request('queue:3v3')end)",
    "UI lag cannot send an action": "STATES.ui_state=2;rejected(function()Q.request('queue:3v3')end)",
    "unknown status does not start": "state(0);rejected(function()Q.request('queue:3v3')end)",
    "FoundMatch wins over replacement": "state(2,'queue:3v3');Q.request('queue:ranked');state(3);assert(Q.tick().handoff);state(1);Q.tick();assert(CALLS.start==0 and CALLS.stop==1);assert(not pcall(Q.request,'queue:ranked'))",
    "StartingGame wins even when found event was missed": "state(2,'queue:3v3');Q.request('queue:ranked');state(4);Q.tick();state(1);Q.tick();assert(CALLS.start==0)",
    "InGame wins without requiring party cache": "state(2,'queue:3v3');Q.request('queue:ranked');GROUP_CACHED=false;state(5);assert(Q.tick().handoff and CALLS.start==0)",
    "explicit handoff latch wins while cache is still Idle": "state(2,'queue:3v3');Q.request('queue:ranked');state(1);CTX.handoff=true;Q.tick();CTX.handoff=false;Q.tick();assert(CALLS.start==0)",
    "cleanup does not cancel an official queue": "state(2,'queue:3v3');Q.stop('handoff');assert(CALLS.start==0 and CALLS.stop==0)",
    "cleanup invalidates delayed replacement": "state(2,'queue:3v3');Q.request('queue:ranked');Q.stop('world transition');state(1);Q.tick();assert(CALLS.start==0)",
    "leader change cancels delayed replacement": "state(2,'queue:3v3');Q.request('queue:ranked');GROUP.GroupLeaderPlayerId='player-2';state(1);assert(Q.tick().error=='context_changed' and CALLS.start==0)",
    "roster change cancels delayed replacement": "state(2,'queue:3v3');Q.request('queue:ranked');GROUP.Players[3]={PlayerId='player-3'};state(1);assert(Q.tick().error=='context_changed' and CALLS.start==0)",
    "new revision cancels delayed replacement": "state(2,'queue:3v3');Q.request('queue:ranked');CTX.revision=8;state(1);assert(Q.tick().error=='context_changed' and CALLS.start==0)",
    "map transition cancels delayed replacement": "state(2,'queue:3v3');Q.request('queue:ranked');CTX.stage='map_cover';state(1);assert(Q.tick().error=='context_changed' and CALLS.start==0)",
    "new target lock cancels replacement after stop": "state(2,'queue:3v3');Q.request('queue:ranked');RANKED.row.locked=true;state(1);assert(Q.tick().error=='replacement_unavailable' and CALLS.start==0)",
    "removed mode cancels replacement": "state(2,'queue:3v3');Q.request('queue:ranked');UI.GameModes={NORMAL};state(1);assert(Q.tick().error=='replacement_unavailable' and CALLS.start==0)",
    "external queue change is not stopped or replaced": "state(2,'queue:3v3');Q.request('queue:ranked');state(2,'queue:other');assert(Q.tick().error=='queue_changed' and CALLS.start==0 and CALLS.stop==1)",
    "timeout never sends again": "state(2,'queue:3v3');Q.request('queue:ranked');NOW=121;assert(Q.tick().error=='request_timeout');state(1);Q.tick();assert(CALLS.stop==1 and CALLS.start==0)",
    "matching native state wins on the deadline for start, cancellation and role": """
        Q.request('queue:ranked');NOW=120;state(2,'queue:ranked')
        local s=Q.tick();assert(not s.error and not s.busy and s.can_control)
        Q.cancel();NOW=140;state(1);s=Q.tick();assert(not s.error and not s.busy)
        DELAY_ROLE=true;Q.setRole('goalie');NOW=160;UI.IntendedRole=1;s=Q.tick()
        assert(not s.error and not s.busy and s.role=='goalie' and CALLS.start==1 and CALLS.stop==1)
    """,
    "late matching search clears the timeout on a fresh catalog read without a second start": """
        Q.request('queue:ranked');NOW=121;assert(Q.tick().error=='request_timeout')
        NOW=122;state(2,'queue:ranked');STATES.ui_state=1
        local s=Q.tick();assert(s.recovering and s.error=='request_timeout' and not s.can_control)
        STATES.ui_state=2;local _,fresh=Q.catalog()
        assert(not fresh.error and not fresh.busy and fresh.queue=='queue:ranked' and fresh.can_control)
        NOW=180;assert(not Q.tick().error and CALLS.start==1 and CALLS.stop==0)
    """,
    "late cancellation requires real Idle and late preference needs the requested role": """
        state(2,'queue:3v3');sync();Q.cancel();NOW=121;assert(Q.tick().error=='request_timeout')
        state(1);STAMP='';assert(Q.tick().error=='request_timeout')
        STAMP='idle';sync();assert(not Q.tick().error)
        DELAY_ROLE=true;Q.setRole('goalie');NOW=142;assert(Q.tick().error=='request_timeout')
        UI.IntendedRole=0;assert(Q.tick().error=='request_timeout')
        UI.IntendedRole=1;assert(not Q.tick().error and CALLS.start==0 and CALLS.stop==1)
    """,
    "timed out intent never completes or replays a different request": """
        Q.request('queue:ranked');NOW=121;assert(Q.tick().error=='request_timeout')
        Q.request('queue:3v3');state(2,'queue:ranked')
        assert(Q.tick().error=='queue_changed' and CALLS.start==2 and CALLS.stop==0)
    """,
    "timed out intents retire on changed world, roster or native handoff": """
        Q.request('queue:ranked');NOW=121;assert(Q.tick().error=='request_timeout')
        WORLD.name='new-world';assert(not Q.tick().error)
        Q.request('queue:ranked');NOW=142;assert(Q.tick().error=='request_timeout')
        GROUP.Players[2]=nil;assert(not Q.tick().error)
        Q.request('queue:ranked');NOW=163;assert(Q.tick().error=='request_timeout')
        state(3);local s=Q.tick();assert(s.handoff and not s.error)
        state(2,'queue:ranked');s=Q.tick()
        assert(s.handoff and not s.can_control and not s.error and CALLS.start==3 and CALLS.stop==0)
    """,
    "expired replacement never starts from late Idle even on the exact deadline": """
        state(2,'queue:3v3');Q.request('queue:ranked');NOW=120;state(1)
        local s=Q.tick();assert(s.error=='request_timeout' and s.replacement_stopped and not s.busy)
        NOW=180;assert(Q.tick().replacement_stopped and CALLS.start==0 and CALLS.stop==1)
    """,
    "replacement expires while native mode bindings are read": """
        state(2,'queue:3v3');Q.request('queue:ranked');NOW=119;state(1)
        ON_READ=function() NOW=120 end
        local s=Q.tick();assert(s.error=='request_timeout' and s.replacement_stopped)
        assert(not Q.tick().busy and CALLS.stop==1 and CALLS.start==0)
    """,
    "locked target after confirmed stop reports Idle only in the original session": """
        state(2,'queue:3v3');Q.request('queue:ranked');RANKED.row.locked=true;state(1)
        local s=Q.tick();assert(s.replacement_stopped and s.error=='replacement_unavailable' and s.can_control)
        CTX.revision=8;s=Q.tick();assert(not s.replacement_stopped and not s.error)
        assert(CALLS.start==0 and CALLS.stop==1)
    """,
    "replacement with a late start receipt clears stopped feedback without resending": """
        state(2,'queue:3v3');Q.request('queue:ranked');state(1);Q.tick()
        NOW=121;assert(Q.tick().replacement_stopped);state(2,'queue:ranked')
        local s=Q.tick();assert(not s.error and not s.replacement_stopped and CALLS.start==1 and CALLS.stop==1)
    """,
    "service and UI disagreement is visibly syncing for a leader until they agree": """
        STATES.ui_state=2;local s=Q.tick();assert(s.recovering and s.busy and not s.can_control and not s.can_role)
        rejected(function()Q.request('queue:3v3')end)
        state(2,'queue:ranked');STATES.ui_state=1;local _,other=Q.catalog()
        assert(other.recovering and other.busy and not other.can_control);rejected(Q.cancel)
        STATES.ui_state=2;s=Q.tick();assert(not s.recovering and not s.busy and s.can_control)
    """,
    "duplicate click cannot duplicate service calls": "Q.request('queue:3v3');assert(not pcall(Q.request,'queue:ranked'));assert(CALLS.start==1)",
    "BP snapshot delivery of found match blocks initial action": "ON_READ=function()state(3)end;rejected(function()Q.request('queue:3v3')end)",
    "BP snapshot cleanup blocks initial action": "ON_READ=function()Q.stop('handoff')end;rejected(function()Q.request('queue:3v3')end)",
    "BP snapshot cleanup blocks delayed action": "state(2,'queue:3v3');Q.request('queue:ranked');ON_READ=function()Q.stop('handoff')end;state(1);Q.tick();assert(CALLS.start==0)",
    "BP snapshot found match blocks delayed action": "state(2,'queue:3v3');Q.request('queue:ranked');ON_READ=function()state(3)end;state(1);Q.tick();assert(CALLS.start==0)",
    "native exception clears pending without retry": "REQUEST_THROW=true;assert(not pcall(Q.request,'queue:3v3'));REQUEST_THROW=false;Q.tick();assert(CALLS.start==1 and not Q.snapshot().busy)",
    "new Practice revision can act after old handoff": "state(3);Q.tick();Q.stop('official assignment');CTX.revision=8;state(1);Q.request('queue:3v3');assert(CALLS.start==1)",
}

results = []
for name, code in CASES.items():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.execute(SETUP)
    runtime.globals().Q = runtime.execute(SOURCE_TEXT)
    runtime.globals().UNWRAP = runtime.execute(UNWRAP_SOURCE)
    runtime.execute("Q.init(CALLBACKS)")
    try:
        runtime.execute(code)
        runtime.execute("assert(CALLS.accept==0 and CALLS.travel==0)")
        results.append({"case": name, "passed": True})
    except Exception as error:
        results.append({"case": name, "passed": False, "error": str(error)})

# The same native doubles drive both ways through the actual session
# coordinator. Extract only the tested Lua closures; the real background
# helper, executable launcher, server travel and widget library stay inert.
SESSION = SOURCE.with_name("party_practice.lua").read_text(encoding="utf-8-sig")


def between(start, end):
    offset = SESSION.index(start)
    return SESSION[offset:SESSION.index(end, offset)]


HOME_SETUP = r'''
LIVE={};LOG={}; M={};savedSetup={};entry=nil;hotkeys=nil;assignedTravel=false
local init=Q.init
function Q.init(callbacks)
 homeStart=assert(callbacks.homeStart)
 return init(callbacks)
end
MATCH='queue:3v3';state(2,MATCH)
CALLS.created=0;CALLS.searches=0;CALLS.starts=0;CALLS.cover=0;CALLS.join=0
CALLS.closed=0;CALLS.mounted=0;CALLS.rows=0;CALLS.top=0
function WORLD:GetFName()return {ToString=function()return 'MainMenuMap'end}end
function PC:GetWorld()return WORLD end
function IDENTITY:GetSteamId()return '76561198000000000'end
INSTANCE=obj('GameInstance /TestGI')
function INSTANCE:GetWorld()return WORLD end
function INSTANCE:GetTextLanguage()return LOCALE or 'en'end
INSTANCE.ReferencedObjects={GetArrayNum=function(self)return #self end}
HINT='/Game/Mods/OSPlusPracticeUI/WBP_PracticeHomeHint.WBP_PracticeHomeHint_C'
CLS=obj('WidgetBlueprintGeneratedClass '..HINT)
function CLS:IsAnyClass()return true end
LIVE[HINT]=CLS
function roleButton()
 local b=obj('CheckBox /Role')
 b.wrapper=obj('SizeBox /Size')
 b.caption=obj('TextBlock /NativeCaption')
 function b:GetContent()return self.wrapper end
 function b.wrapper:GetContent()return b.caption end
 return b
end
HUB=obj('WBP_HomeHub_PC_C /Hub');LIVE['/Hub']=HUB
HUB.UIContainer=obj('Canvas');HUB.PlayPanel=obj('Play');HUB.DisplayState=2
function HUB:GetOwningPlayer()return self.owner or PC end
function HUB:GetWorld()return WORLD end
function HUB.PlayPanel:GetParent()return HUB.UIContainer end
TILE=obj('WBP_ModeSelectButton_C /Mode')
HUB.PlayPanel.ModeSelectButton=TILE
TILE.Background=obj('Image /QueueSelect');TILE.ModeText=obj('TextBlock /Mode')
TILE.InternalButton=obj('Button /Invisible');TILE.enabled=false
HUB.PlayPanel.MainVertical=obj('VerticalBox /Main')
NOTICES=obj('VerticalBox /Notifications')
HUB.PlayPanel.GroupNotificationContainer=NOTICES
function NOTICES:GetParent()return HUB.PlayPanel.MainVertical end
NOTICES.Slot=obj('VerticalBoxSlot /Slot')
NOTICES.Slot.Padding={Left=1,Top=3,Right=5,Bottom=7}
function NOTICES.Slot:SetPadding(v)
 assert(v.Left==self.Padding.Left and v.Right==self.Padding.Right and v.Top==self.Padding.Top)
 self.Padding=v
end
function HUB.UIContainer:AddChildToCanvas(widget)
 assert(widget.visibility==1 and not widget.parent)
 CALLS.mounted=CALLS.mounted+1;widget.parent=self;HOME=widget
 SLOT=obj('slot')
 function SLOT:SetAnchors(a)self.anchors=a end
 function SLOT:SetOffsets(o)self.offsets=o end
 function SLOT:SetAlignment(a)self.alignment=a end
 function SLOT:SetAutoSize(v)self.auto=v end
 function SLOT:SetZOrder(z)self.z=z end
 return SLOT
end
function FindFirstOf(name)
 assert(name=='WBP_HomeHub_PC_C');CALLS.searches=CALLS.searches+1
 if not MISSING then return HUB end
end
-- Real notifications run on the UI thread. Calling display() only changes
-- native state and delivers the post hook: the game-thread pump owns travel.
EVENT='/Script/OdyUI.OdyUIRouter:OnMenuDisplayStateChanged'
LANGUAGE='/Script/Prometheus.PMGameInstance:SetTextLanguage'
NOTIFY=HINT..':OSPlus_NotifyHomeIntent'
HOOKS={}
function RegisterHook(name,pre,post)
 assert(name==EVENT or name==NOTIFY or name==LANGUAGE,'unexpected hook '..name)
 assert(not HOOKS[name],'duplicate registration '..name)
 if name==NOTIFY and NO_NOTIFY then error('optional BP notification unavailable')end
 if name==EVENT then assert(type(post)=='function') end
 HOOKS[name]=post or pre
 return 10,11
end
ROUTER=obj('OdyUIRouter /Router');LIVE['/Router']=ROUTER
-- Home remains the active page. The native search timer lives on a
-- separate modal stack and can stay AnimatingIn for the whole search.
PAGE=HUB
TOP=nil
function ROUTER:GetOwningPlayer()return self.owner or PC end
function ROUTER:GetWorld()return WORLD end
function ROUTER:GetTopOfStack(modal)
 assert(type(modal)=='boolean')
 CALLS.top=CALLS.top+1
 if not modal then return PAGE end
 return TOP
end
local routerDefault=obj('OdyUIRouter /Script/OdyUI.Default__OdyUIRouter')
LIVE['/Script/OdyUI.Default__OdyUIRouter']=routerDefault
LIVE['/Script/OdyUI.OdyUIRouter:GetUIRouter']=setmetatable(obj('GetUIRouter'),{
 __call=function(_,cdo,world)
  assert(cdo==routerDefault and world==WORLD)
  return ROUTER
 end
})
function display(menu,value)
 local old=menu.DisplayState;menu.DisplayState=value
 if menu==HUB then PAGE=value==2 and HUB or nil
 elseif value==1 or value==2 then TOP=menu elseif TOP==menu then TOP=nil end
 assert(HOOKS[EVENT],'missing menu display hook')(ROUTER,menu,old,value)
end
function nativeMenu(class,path)
 local m=obj(class..' '..path);LIVE[path]=m
 m.DisplayState=0
 function m:GetOwningPlayer()return self.owner or PC end
 function m:GetWorld()return self.world or WORLD end
 function m:CloseSelf()
  CALLS.closed=CALLS.closed+1
  assert(self==TOP and self.DisplayState==2 and CALLS.starts==1,'unexpected menu close')
  display(self,0)
 end
 return m
end
function showBanner(value)
 local m=nativeMenu('WBP_MatchmakingStatusModal_C','/Status')
 display(m,value or 2)
 return m
end
function modeMenu(path)
 local m=nativeMenu('WBP_GameModeSelectModal_C',path)
 m.TutorialBtn_Queue=obj('tutorial');m.BtnRoleGoalie=roleButton()
 local row=obj('HorizontalBox '..path..'.Actions');m.row=row;LIVE[path..'.Actions']=row
 function m.TutorialBtn_Queue:GetParent()return row end
 local layout=obj('layout');m.QueueSelectionMain=obj('selection')
 function m.QueueSelectionMain:GetChildAt(index)assert(index==0);return layout end
 function layout:GetChildAt(index)assert(index==2);return m.actions or row end
 function row:AddChildToHorizontalBox(widget)
  assert(not widget.parent and not (self.action and self.action.parent==self))
  widget.parent=self;self.action=widget;CALLS.rows=CALLS.rows+1
  local slot=obj('row-slot');self.slot=slot
  function slot:SetPadding(pad)self.padding=pad end
  function slot:SetVerticalAlignment(a)self.alignment=a end
  return slot
 end
 return m
end
function showMode()
 MODE=modeMenu('/Select');display(MODE,2);P.tick()
 assert(MODE.row.action and MODE.row.action.parent==MODE.row,'missing mode entry: '..table.concat(LOG,' | '))
 return MODE.row.action
end
function request(button)
 local widget=button or WIDGET
 widget.HomePracticeRequested=true
 if HOOKS[NOTIFY] then HOOKS[NOTIFY](widget)end
end
LIB=obj('widget-library')
function LIB:Create(world,cls,owner)
 assert(world==WORLD and owner==PC and cls==CLS and INSTANCE.ReferencedObjects[1]==cls)
 CALLS.created=CALLS.created+1
 local key='/Shortcut'..CALLS.created;WIDGET=obj('WBP_PracticeHomeHint_C '..key)
 LIVE[key]=WIDGET
 function WIDGET:GetOwningPlayer()return self.owner or owner end
 function WIDGET:GetWorld()return WORLD end
 function WIDGET:GetClass()return CLS end
 function WIDGET:OSPlus_SetHomeTraining(pt)assert(self.HomePracticeRequested==false);self.pt=pt end
 function WIDGET:OSPlus_SetHomeFont(font)assert(font==FONT and FONT);self.font=font end
 function WIDGET:OSPlus_SetLobbyStyle(src,label)
  assert(src==TILE.Background and label==TILE.ModeText and not self.parent)
  self.appearance='lobby'
 end
 function WIDGET:OSPlus_SetModeStyle(src,label)
  assert(src.name=='CheckBox /Role' and label==src.caption and not self.parent)
  self.appearance='mode'
 end
 function WIDGET:SetVisibility(v)self.visibility=v end
 function WIDGET:GetParent()return self.parent end
 function WIDGET:RemoveFromParent()self.parent=nil end
 return WIDGET
end
LIVE['/Script/UMG.Default__WidgetBlueprintLibrary']=LIB
LIVE['/Script/Prometheus.PMMultiplayerSubsystem']=obj('multiplayer-class')
local base=StaticFindObject
function StaticFindObject(key)
 if key=='/Game/Prometheus/UI/Fonts/Exo_BoldItalic_Font.Exo_BoldItalic_Font' then return FONT end
 if key:match('^/Shortcut') and not LIVE[key] then return nil end
 if key=='/Script/Engine.Default__SubsystemBlueprintLibrary'then
    return {GetGameInstanceSubsystem=function(self,world,cls)
      if cls.name~='multiplayer-class' then return IDENTITY end
      if JOIN_RACE then state(3) end
      return {JoinServerByUrl=function(self,url)
        assert(expectedJoin and url=='127.0.0.1:12345');CALLS.join=CALLS.join+1
      end}
    end}
 end
 return LIVE[key] or base(key)
end
function loadAsset(path)
 if path=='bridge'then if BRIDGE_RACE then state(3)end;return end
 if path=='a' or path=='b' then
   if path=='b' and SEED_RACE then state(3) end
   if path=='b' and UI_RACE then STATES.ui_state=3 end
   if path=='b' and LEAD_RACE then GROUP.GroupLeaderPlayerId='player-2' end
   return obj(path)
 end
 assert(path==HINT);assert(not ASSET_FAILURE,'missing shortcut');return CLS
end
function path(o)return o and o.name end
selections={{'ChosenMapData','CurrentMapData','a'},{'ChosenTerrainData','CurrentTerrainData','b'}}
function context()return WORLD,PC end
function gi()return INSTANCE end
function valid(v)return v and v.alive~=false end
function writeContext()return true end
function log(s)LOG[#LOG+1]=s end
function launchHelper()assert(not HELPER_FAILURE);CALLS.starts=CALLS.starts+1 end
function progress()end
function beginLoadingCover()CALLS.cover=CALLS.cover+1 end
function loadingCoverShown()return COVER end
function readStatus()return {state=HELPER or 'host_ready',local_port='12345'}end
function disarm()Q.stop('end')end
H={GetGameplayStatics=function()return {OpenLevel=function(self,pc,map,discard,options)
 assert(pc==PC and map=='Practice' and discard and options=='listen')
 CALLS.travel=CALLS.travel+1 end}end,FindOrAddFName=function(v)return v end}
practiceUI={inputBlocked=function()return BLOCKED end,readQueueMode=CALLBACKS.readMode}
'''
HOME_CODE = (
    """local state={stage='home',revision=7};local queue=Q;local BRIDGE='bridge';local MAP='Practice'
local helperLaunched=true
M.findStatic=StaticFindObject
"""
    + between("local function unwrap(value)", "local function context()")
    + between("local function serviceState(", "local function loadAsset(assetPath)")
    + "local party=readParty(WORLD,SERVICES)\n"
    + between("local function seedHost(", "local function readyPawn(")
    + between("local function beginTravel(role", "local function progress(transport)")
    + between("function M.start()", "function M.exit()")
    + between("function M.requireSetupReleased()", "function M.openFriends(")
    + between("local function tick()\n    local world, pc = context()", "function M.init(ui)")
    + between("            queue.init(", "                end})") + "                end})\n"
    + """return {tick=tick, revision=function() state.revision=state.revision+1 end,
active=function(role)entry={role=role or 'host',stage='active'}end,
syncParty=function()party=readParty(WORLD,SERVICES)end,
press=function(button) request(button);tick() end,
guest=function()PLAYER='player-2';party=readParty(WORLD,SERVICES);HELPER='join_ready' end,
ready=function()return state.requested end}"""
)
HOME_CASES = {
    "Home UI router can lag a complete pump after exit": """
        sync();Q.stop('explicit Practice exit');ROUTER.owner=obj('retiring')
        function HUB:ShowMatchmakingStatusModal()CALLS.shown=(CALLS.shown or 0)+1 end
        P.tick();assert(not CALLS.shown)
        ROUTER.owner=nil;P.tick();P.tick();assert(CALLS.shown==1)
    """,
    "queued leader with immediate entry cover remembers the search": """
        P.tick();COVER=true;P.press();assert(CALLS.travel==1)
        state(1);STAMP='';sync('travel');sync()
        assert(CALLS.read==1 and not Q.homeReady(WORLD,1))
    """,
    "queued guest with immediate entry cover remembers the search": """
        P.guest();COVER=true;P.tick();assert(CALLS.join==1)
        state(1);STAMP='';sync('travel');sync()
        assert(CALLS.read==1 and not Q.homeReady(WORLD,1))
    """,
    "return respects an open social modal and existing native banner": """
        sync();Q.stop('explicit Practice exit')
        local social=nativeMenu('Friends_C','/Friends');display(social,2)
        function HUB:ShowMatchmakingStatusModal()CALLS.shown=true end
        P.tick();assert(TOP==social and not CALLS.shown)
        display(social,0);local banner=showBanner();P.tick()
        assert(TOP==banner and not CALLS.shown)
    """,
    "exit rechecks empty cache at Home and restores native controls only once": """
        state(2,MATCH);sync();Q.stop('explicit Practice exit')
        state(1);STAMP='';P.tick();P.tick()
        assert(CALLS.read==1 and not HOME)
        function HUB:ShowMatchmakingStatusModal()CALLS.shown=(CALLS.shown or 0)+1;self.ActiveMatchmakingStatusModal=showBanner()end
        STAMP='recovered';state(2,MATCH);P.tick();P.tick()
        assert(CALLS.shown==1 and TOP==HUB.ActiveMatchmakingStatusModal)
    """,
    "a closing native banner must finish before Home can restore the timer": """
        state(2,MATCH);sync();Q.stop('explicit Practice exit')
        local old=showBanner();HUB.ActiveMatchmakingStatusModal=old;display(old,3)
        function HUB:ShowMatchmakingStatusModal()CALLS.shown=(CALLS.shown or 0)+1;self.ActiveMatchmakingStatusModal=showBanner()end
        P.tick();assert(not CALLS.shown)
        display(old,0);P.tick();P.tick();assert(CALLS.shown==1)
    """,
    "queued Home mounts once and fits above Play": """
        P.tick();assert(HOME and HOME.parent==HUB.UIContainer and HOME.visibility==4 and HOME.pt==false)
        assert(SLOT.auto==false and SLOT.offsets.Left==-62 and SLOT.offsets.Top==-474
            and SLOT.offsets.Right==244 and SLOT.offsets.Bottom==95 and HOME.appearance=='lobby')
        assert(SLOT.z==2 and NOTICES.Slot.Padding.Bottom==120 and not TILE.enabled)
        assert(SLOT.anchors.Minimum.X==1 and SLOT.anchors.Minimum.Y==1 and SLOT.alignment.X==1 and SLOT.alignment.Y==1)
        local searches,tops=CALLS.searches,CALLS.top
        for i=1,40 do P.tick()end
        assert(CALLS.searches==searches and CALLS.top==tops)
        assert(CALLS.created==1 and CALLS.mounted==1 and not P.ready())
    """,
    "Portuguese hint starts a queued session once, retaining search": "LOCALE='pt_BR';NESTED=true;P.tick();assert(WIDGET.pt);P.press();assert(P.ready() and WIDGET.parent==nil and WIDGET.visibility==1 and CALLS.cover==1 and CALLS.travel==0);COVER=true;P.tick();P.tick();assert(CALLS.travel==1 and CALLS.starts==1 and STATES.queue==MATCH and INSTANCE.ChosenTerrainData.name=='b')",
    "solo leader can enter while queued": "GROUP.Players[2]=nil;P.syncParty();P.tick();COVER=true;P.press();assert(CALLS.travel==1 and STATES.queue==MATCH)",
    "missing button asset does not start Practice or disturb a search": "ASSET_FAILURE=true;P.tick();assert(not WIDGET and not P.ready() and CALLS.cover==0 and CALLS.starts==0 and STATES.queue==MATCH)",
    "duplicate service request after a click does not launch twice": "P.tick();HELPER='starting';P.press();M.start();HELPER='host_ready';COVER=true;P.tick();P.tick();assert(CALLS.travel==1 and CALLS.starts==1 and STATES.state==2)",
    "failed helper request cannot auto-launch on the next tick": "P.tick();HELPER_FAILURE=true;P.press();HELPER_FAILURE=false;COVER=true;P.tick();assert(not P.ready() and CALLS.travel==0);M.start();P.tick();assert(CALLS.travel==1)",
    "solo player starts from idle Home without changing matchmaking": """
        state(1);GROUP.Players[2]=nil;P.syncParty();P.tick()
        assert(HOME and HOME.parent==HUB.UIContainer and not P.ready())
        COVER=true;P.press(HOME);P.tick()
        assert(CALLS.travel==1 and CALLS.starts==1 and STATES.state==1 and not HOME.parent)
    """,
    "neither entry offered during a native Practice search": """
        state(2,'queue:practice');P.tick();display(modeMenu('/Select'),2);P.tick()
        assert(not WIDGET and not pcall(M.start) and CALLS.starts==0 and CALLS.closed==0)
    """,
    "Home start verifies the clicked search state and identity again": """
        assert(not homeStart(WORLD,PC,7,nil,1))
        assert(not homeStart(WORLD,PC,7,'queue:ranked',2))
        assert(not homeStart(WORLD,PC,6,MATCH,2))
        state(1);assert(not homeStart(WORLD,PC,7,MATCH,2))
        assert(CALLS.starts==0 and not P.ready())
        assert(homeStart(WORLD,PC,7,nil,1) and P.ready() and CALLS.starts==1)
    """,
    "guest joins the leader while queued without a host command": "P.guest();COVER=true;P.tick();P.tick();assert(not WIDGET and CALLS.join==1 and CALLS.travel==0 and STATES.queue==MATCH)",
    "guest loopback loses to a simultaneous official assignment": "P.guest();JOIN_RACE=true;COVER=true;P.tick();assert(CALLS.join==0 and CALLS.travel==0)",
    "host assignment during bridge load outranks local travel": "P.tick();BRIDGE_RACE=true;COVER=true;P.press();assert(CALLS.travel==0 and STATES.state==3)",
    "host assignment during seeding outranks local travel": "P.tick();SEED_RACE=true;COVER=true;P.press();assert(CALLS.travel==0 and STATES.state==3 and INSTANCE.ChosenMapData==nil)",
    "transient lobby UI disagreement defers without overwriting selectors": "P.tick();UI_RACE=true;COVER=true;P.press();assert(CALLS.travel==0 and INSTANCE.ChosenMapData==nil);UI_RACE=false;state(2,MATCH);P.tick();assert(CALLS.travel==1)",
    "lost leadership during loading blocks selector writes and local travel": "P.tick();LEAD_RACE=true;COVER=true;P.press();assert(CALLS.travel==0 and INSTANCE.ChosenMapData==nil)",
    "disagreed state blocks entry, then recovers": "STATES.ui_state=3;P.tick();assert(not WIDGET and not pcall(M.start));STATES.ui_state=2;P.tick();assert(WIDGET)",
    "click with stale UI state is consumed and discarded": "P.tick();STATES.ui_state=3;P.press();STATES.ui_state=2;P.tick();assert(not P.ready() and not WIDGET.HomePracticeRequested)",
    "modal, capture and navigation consume clicks without replay": "P.tick();BLOCKED=true;P.press();BLOCKED=false;HUB.DisplayState=1;P.press();HUB.DisplayState=2;hotkeys={status=function()return {capturing=true}end};P.press();hotkeys=nil;P.tick();assert(not P.ready() and CALLS.starts==0)",
    "request from detached widget is ignored": "P.tick();WIDGET.parent=nil;P.press();assert(not P.ready())",
    "queue change discards click and retains one class": "P.tick();local old=WIDGET;state(2,'queue:ranked');P.press();assert(not old.parent and WIDGET~=old and not P.ready() and #INSTANCE.ReferencedObjects==1)",
    "rearm discards an older click": "P.tick();local old=WIDGET;P.revision();P.press();assert(not old.parent and WIDGET~=old and not P.ready())",
    "cancelled search rejects the stale click and leaves idle entry usable": """
        P.tick();local old=HOME;request(old);state(1);P.tick();P.tick()
        assert(not P.ready() and CALLS.starts==0 and HOME.parent==HUB.UIContainer)
        P.press(HOME);assert(P.ready() and STATES.state==1)
    """,
    "new search rejects the stale idle click": """
        state(1);P.tick();local old=HOME;request(old);state(2,MATCH);P.tick();P.tick()
        assert(not P.ready() and CALLS.starts==0 and HOME.parent==HUB.UIContainer)
        P.press(HOME);assert(P.ready() and STATES.queue==MATCH)
    """,
    "handoff removes the button and ignores old click": "P.tick();state(3);P.press();assert(not WIDGET.parent and not P.ready())",
    "leader change during click discards old authority": "P.tick();GROUP.GroupLeaderPlayerId='player-2';P.press();assert(not WIDGET.parent and not P.ready())",
    "entry checks the latest party even between maintenance passes": "GROUP.Players[3]={PlayerId='player-3'};assert(not pcall(M.start) and not P.ready())",
    "late Home display wakes exhausted discovery without continuous scanning": """
        MISSING=true;for i=1,200 do P.tick()end
        assert(CALLS.searches<=6 and not WIDGET)
        local exhausted=CALLS.searches;for i=1,200 do P.tick()end;assert(CALLS.searches==exhausted)
        display(HUB,2);P.tick()
        assert(HOME and HOME.parent==HUB.UIContainer and not P.ready() and CALLS.searches==exhausted)
        P.press(HOME);assert(P.ready())
    """,
    "idle Home accepts an empty modal stack": "state(1);TOP=nil;P.tick();P.press(HOME);assert(P.ready())",
    "queued Home can start below the native search banner without dismissing it": """
        P.tick();local banner=showBanner();COVER=true;P.press(HOME);P.tick()
        assert(CALLS.starts==1 and CALLS.travel==1 and STATES.queue==MATCH)
        assert(CALLS.closed==0 and TOP==banner and banner.DisplayState==2)
    """,
    "Ranked from Home leaves the visible timer AnimatingIn through both clicks": """
        state(1);P.tick();local before=HOME
        state(2,'queue:ranked:3v3');local banner=showBanner(1)
        assert(Q.takeHomeIntent());P.tick();assert(HOME~=before and not HUB.ActiveMatchmakingStatusModal)
        NOW=105;P.tick();assert(TOP==banner and PAGE==HUB and banner.DisplayState==1)
        local tile=HOME;P.press(tile);assert(P.ready() and CALLS.starts==1)
        COVER=true;P.press(tile);P.tick()
        assert(CALLS.starts==1 and CALLS.travel==1 and CALLS.closed==0)
        assert(TOP==banner and STATES.queue=='queue:ranked:3v3')
    """,
    "timer in AnimatingIn state permits one launch after returning from Practice": """
        sync();Q.stop('explicit Practice exit')
        local banner=showBanner(1);function HUB:ShowMatchmakingStatusModal()CALLS.shown=true end
        P.tick();P.tick();COVER=true;P.press(HOME)
        assert(CALLS.travel==1 and CALLS.starts==1 and not CALLS.shown and TOP==banner)
    """,
    "finishing a passive timer animation between click and pump preserves the click": """
        local banner=showBanner(1);P.tick();request(HOME);display(banner,2);P.tick()
        assert(CALLS.starts==1 and CALLS.closed==0 and TOP==banner)
    """,
    "the native timer can be replaced between the click and the next pump": """
        P.tick();local old=showBanner(1);request(HOME);display(old,0)
        local current=showBanner(1);P.tick();assert(CALLS.starts==1 and TOP==current)
    """,
    "the practice badge only defers to a timer owned by the current field": """
        P.active();local timer=showBanner(1);assert(Q.tick().nativeBanner)
        timer.world=obj('old');assert(not Q.tick().nativeBanner)
        timer.world=nil;display(timer,2);assert(Q.tick().nativeBanner)
        display(timer,3);assert(not Q.tick().nativeBanner)
    """,
    "an empty modal stack does not grant access to a background Home page": """
        P.tick();PAGE=nil;P.press(HOME);PAGE=HUB;P.tick();assert(not P.ready())
        P.press(HOME);assert(CALLS.starts==1)
    """,
    "timer animation cannot revive a click interrupted by another menu": """
        local banner=showBanner(1);P.tick();request(HOME)
        local social=nativeMenu('WBP_SocialModal_C','/Social')
        display(social,2);display(social,0);display(banner,2);P.tick();P.tick()
        assert(not P.ready() and CALLS.starts==0)
    """,
    "timer cannot authorize a click through a different page": """
        P.tick();showBanner(2);PAGE=nativeMenu('WBP_OtherPage_C','/OtherPage')
        P.press(HOME);PAGE=HUB;P.tick();assert(CALLS.starts==0)
    """,
    "an entering timer belongs to the same player, world and active search": """
        P.tick();local b=showBanner(1);b.owner=obj('other');P.press(HOME)
        b.owner=nil;b.world=obj('other');P.press(HOME)
        b.world=nil;state(1);P.tick();P.press(HOME)
        assert(CALLS.starts==0 and not P.ready())
    """,
    "match found while the timer is entering supersedes the click": """
        P.tick();showBanner(1);request(HOME);state(3);P.tick()
        assert(not P.ready() and CALLS.starts==0 and CALLS.travel==0)
    """,
    "the search banner is never interpreted as the mode picker": """
        P.tick();local button=showMode();request(button);local banner=showBanner()
        P.tick();assert(not P.ready() and TOP==banner and CALLS.closed==0)
        display(banner,0);TOP=MODE;P.tick();assert(not P.ready() and CALLS.starts==0)
    """,
    "a hidden or foreign search banner cannot authorize Home input": """
        P.tick();local banner=showBanner();banner.owner=obj('other');P.press(HOME)
        banner.owner=nil;banner.world=obj('other');P.press(HOME)
        banner.world=nil;banner.DisplayState=3;P.press(HOME)
        banner.DisplayState=0;P.press(HOME)
        banner.DisplayState=2;P.tick();assert(CALLS.starts==0 and CALLS.closed==0 and not P.ready())
    """,
    "a real modal blocks queued Home even when the status banner would allow it": """
        P.tick();local menu=nativeMenu('WBP_FriendChatModal_C','/FriendChat');display(menu,2)
        P.press(HOME);display(menu,0);P.tick()
        assert(CALLS.starts==0 and CALLS.closed==0 and not P.ready())
    """,
    "foreign controller on Home prevents attachment": "HUB.owner=obj('foreign');P.tick();assert(not HOME and not P.ready())",
    "wrong widget owner consumes a Home click and cannot replay": """
        P.tick();local button=HOME;button.owner=obj('other');P.press(button)
        button.owner=nil;P.tick();assert(not P.ready() and CALLS.starts==0)
    """,
    "one additional command sits beside the native tutorial without replacing Home": """
        state(1);P.tick();local original=HOME;local button=showMode()
        assert(HOOKS[NOTIFY] and button~=original and button.visibility==4)
        assert(MODE.row.slot.padding and MODE.row.slot.alignment==2)
        assert(MODE.TutorialBtn_Queue:GetParent()==MODE.row and original.parent==HUB.UIContainer)
        display(MODE,2);P.tick();assert(MODE.row.action==button)
        local searches,tops=CALLS.searches,CALLS.top
        for i=1,25 do P.tick()end
        assert(HOME==original and CALLS.searches==searches and CALLS.top==tops and #INSTANCE.ReferencedObjects==1)
        assert(CALLS.created==2 and CALLS.rows==1 and not P.ready() and CALLS.closed==0)
    """,
    "solo and party share the same mode stack before and during a queue": """
        GROUP.Players[2]=nil;P.syncParty();state(1);P.tick()
        assert(HOME.appearance=='lobby' and SLOT.offsets.Top==-474 and SLOT.offsets.Left==-62)
        state(2,MATCH);P.tick()
        assert(HOME.appearance=='lobby' and SLOT.offsets.Top==-474 and SLOT.offsets.Right==244)
    """,
    "lobby reserves the notice gap through repeated search changes then restores the slot": """
        P.tick();assert(NOTICES.Slot.Padding.Bottom==120 and not TILE.enabled)
        state(1);P.tick();state(2,MATCH);P.tick()
        assert(NOTICES.Slot.Padding.Bottom==120)
        NOTICES.Slot.Padding.Right=8
        P.press(HOME);assert(P.ready() and NOTICES.Slot.Padding.Bottom==7 and NOTICES.Slot.Padding.Right==8)
    """,
    "closing a covered lobby releases its gap even when the button was already destroyed": """
        P.tick();local old=HOME;old.alive=false;display(HUB,0);P.tick()
        assert(NOTICES.Slot.Padding.Bottom==7 and not P.ready())
        display(HUB,2);P.tick();assert(HOME~=old and NOTICES.Slot.Padding.Bottom==120)
        P.press(HOME);assert(NOTICES.Slot.Padding.Bottom==7 and P.ready())
    """,
    "leave native notice spacing alone if it already has room": """
        NOTICES.Slot.Padding.Bottom=151;P.tick();assert(NOTICES.Slot.Padding.Bottom==151)
        P.press(HOME);assert(NOTICES.Slot.Padding.Bottom==151 and P.ready())
    """,
    "detach never restores over a newer layout or an unrelated slot": """
        P.tick();NOTICES.Slot.Padding.Bottom=130;display(HUB,0);P.tick()
        assert(NOTICES.Slot.Padding.Bottom==130)
        NOTICES.Slot.Padding.Bottom=0;display(HUB,2);P.tick()
        assert(NOTICES.Slot.Padding.Bottom==120)
        NOTICES.Slot.name='VerticalBoxSlot /Other'
        P.press(HOME);assert(P.ready() and NOTICES.Slot.Padding.Bottom==120)
    """,
    "missing notice container does not block Practice": """
        HUB.PlayPanel.GroupNotificationContainer=nil;P.tick()
        assert(HOME.appearance=='lobby');P.press(HOME);assert(P.ready())
    """,
    "both entries use the native template for their own menu in Portuguese": """
        LOCALE='pt-BR';P.tick();local button=showMode()
        assert(HOME.appearance=='lobby' and button.appearance=='mode' and HOME.pt and button.pt)
        assert(not HOME.font and not button.font)
        assert(TILE.ModeText.name=='TextBlock /Mode' and TILE.Background.name=='Image /QueueSelect' and not TILE.enabled)
        assert(MODE.BtnRoleGoalie:GetContent():GetContent()==MODE.BtnRoleGoalie.caption)
    """,
    "malformed native controls fall back to the loaded font without losing entry": """
        LOCALE='pt-BR';FONT=obj('Font /Game/Prometheus/UI/Fonts/Exo_BoldItalic_Font.Exo_BoldItalic_Font')
        TILE.ModeText=obj('Image /Changed');P.tick()
        MODE=modeMenu('/Select');MODE.BtnRoleGoalie=nil;display(MODE,2);P.tick()
        local button=MODE.row.action
        assert(HOME.font==FONT and button.font==FONT and HOME.pt and button.pt)
        P.press(button);assert(P.ready() and CALLS.starts==1)
    """,
    "language updates relabel both surfaces without reattaching them": """
        P.tick();local button=showMode();local original=HOME
        for _,language in ipairs({'pt','en'})do
            LOCALE=language;HOOKS[LANGUAGE](INSTANCE,language);assert(Q.takeHomeIntent());P.tick()
            assert(original.pt==(language=='pt') and button.pt==(language=='pt'))
        end
        assert(CALLS.created==2 and CALLS.rows==1 and CALLS.mounted==1 and not P.ready())
    """,
    "the display and click callbacks each wake the pump once and never start inline": """
        P.tick();assert(not Q.takeHomeIntent());MODE=modeMenu('/Select');display(MODE,2)
        assert(Q.takeHomeIntent() and not Q.takeHomeIntent() and not MODE.row.action)
        P.tick();request(MODE.row.action)
        assert(Q.takeHomeIntent() and not Q.takeHomeIntent() and not P.ready() and CALLS.closed==0)
        P.tick();assert(P.ready() and CALLS.starts==1 and CALLS.closed==1)
    """,
    "a missing BP notification keeps both surfaces usable on the existing pump": """
        NO_NOTIFY=true;P.tick();local button=showMode();assert(not HOOKS[NOTIFY])
        P.press(HOME);assert(not P.ready() and not HOME.HomePracticeRequested)
        P.press(button);assert(P.ready() and CALLS.starts==1 and CALLS.closed==1)
    """,
    "animated picker cannot accept a click until fully shown": """
        P.tick();MODE=modeMenu('/Select');display(MODE,1);TOP=MODE;P.tick()
        local button=assert(MODE.row.action);P.press(button);assert(not P.ready())
        display(MODE,2);P.tick();assert(CALLS.rows==1 and not P.ready())
        P.press(button);assert(P.ready() and CALLS.closed==1)
    """,
    "idle leader can enter from Select Mode and only that modal closes": """
        state(1);P.tick();local button=showMode();request(button);request(button)
        assert(not P.ready() and CALLS.starts==0 and CALLS.closed==0)
        COVER=true;P.tick();P.tick()
        assert(CALLS.travel==1 and CALLS.starts==1 and CALLS.closed==1)
        assert(not button.parent and not HOME.parent and STATES.state==1)
    """,
    "Select Mode remains independent when Home is absent": """
        MISSING=true;state(1);P.tick();local button=showMode()
        assert(not HOME and CALLS.rows==1 and not P.ready())
        P.press(button);assert(P.ready() and CALLS.closed==1)
    """,
    "mode click while queued leaves the active queue alone": """
        P.tick();local button=showMode();COVER=true;P.press(button);P.tick()
        assert(CALLS.travel==1 and CALLS.starts==1 and CALLS.closed==1)
        assert(STATES.state==2 and STATES.queue==MATCH)
    """,
    "modal covers Home without allowing click through or replay": """
        P.tick();showMode();P.press(HOME);assert(not P.ready() and CALLS.closed==0)
        display(MODE,0);P.tick();assert(not P.ready());P.press(HOME)
        assert(P.ready() and CALLS.closed==0)
    """,
    "an outstanding click on covered Home is discarded when the picker closes": """
        P.tick();showMode();request(HOME);display(MODE,0);P.tick();P.tick()
        assert(not P.ready() and CALLS.starts==0 and CALLS.closed==0)
        P.press(HOME);assert(P.ready())
    """,
    "an intervening picker invalidates an earlier Home click even within one tick": """
        P.tick();request(HOME);local menu=modeMenu('/Select')
        display(menu,2);display(menu,0);P.tick();P.tick()
        assert(not P.ready() and CALLS.starts==0 and CALLS.closed==0)
        P.press(HOME);assert(P.ready())
    """,
    "late BP notification still runs once on the existing maintenance pass": """
        P.tick();assert(HOOKS[NOTIFY]);HOME.HomePracticeRequested=true;P.tick();assert(P.ready())
        HOOKS[NOTIFY](HOME);P.tick()
        assert(P.ready() and CALLS.starts==1)
    """,
    "Select Mode covered at first paint remains usable after the native tutorial closes": """
        state(1);P.tick();MODE=modeMenu('/Select');display(MODE,2)
        local tutorial=nativeMenu('Tutorial_C','/Tutorial');display(tutorial,2);P.tick()
        assert(not P.ready() and CALLS.closed==0)
        display(tutorial,0);TOP=MODE;P.tick()
        assert(MODE.row.action and MODE.row.action.parent==MODE.row)
        P.press(MODE.row.action);assert(P.ready() and CALLS.closed==1)
    """,
    "a transient native tutorial discards a pending mode click": """
        P.tick();local button=showMode();request(button)
        local tutorial=nativeMenu('Tutorial_C','/Tutorial');display(tutorial,2);display(tutorial,0);TOP=MODE
        P.tick();P.tick();assert(not P.ready() and CALLS.closed==0)
        P.press(button);assert(P.ready() and CALLS.closed==1)
    """,
    "Home display uses the live hub even if the global search returns a retired hub": """
        P.tick();local old=HOME;display(HUB,0);MISSING=true;display(HUB,2);P.tick()
        assert(not old.parent and HOME~=old and HOME.parent==HUB.UIContainer)
        P.press(HOME);assert(P.ready())
    """,
    "hidden Home cannot remount until it opens again": """
        P.tick();local old=HOME;display(HUB,3);P.tick();display(HUB,0);P.tick()
        assert(not old.parent and CALLS.mounted==1)
        display(HUB,2);P.tick();assert(HOME~=old and HOME.parent and CALLS.mounted==2)
        P.press(HOME);assert(P.ready())
    """,
    "the picker cannot close another menu opened during a successful launch": """
        P.tick();local button=showMode();local launch=launchHelper
        local other=nativeMenu('WBP_FriendChatModal_C','/FriendChat')
        function launchHelper()launch();display(other,2)end
        P.press(button);assert(P.ready() and TOP==other and CALLS.closed==0)
    """,
    "native dismissal invalidates an outstanding Select Mode click": """
        P.tick();local button=showMode();request(button);display(MODE,0);P.tick();P.tick()
        assert(not P.ready() and not button.parent and HOME.parent==HUB.UIContainer and CALLS.closed==0)
    """,
    "a failed helper launch keeps the native modal open without replay": """
        P.tick();local button=showMode();HELPER_FAILURE=true;P.press(button)
        HELPER_FAILURE=false;P.tick();assert(not P.ready() and CALLS.closed==0 and TOP==MODE)
        assert(CALLS.travel==0 and CALLS.starts==0 and button.parent==MODE.row)
        P.press(button);assert(P.ready() and CALLS.closed==1 and CALLS.starts==1)
    """,
    "entry lost during a Home rebuild is replaced without replay": """
        P.tick();local old=HOME;old.alive=false;request(old);P.tick()
        assert(not P.ready() and HOME~=old and HOME.parent==HUB.UIContainer)
        P.press(HOME);assert(P.ready())
    """,
    "failed initial asset lookup is bounded and a later visit recovers": """
        ASSET_FAILURE=true;for i=1,20 do P.tick()end
        assert(CALLS.searches<=6 and not WIDGET and not P.ready())
        ASSET_FAILURE=false;display(HUB,2);P.tick();P.press(HOME)
        assert(P.ready() and CALLS.starts==1)
    """,
    "a retired picker cannot send intent into its replacement": """
        P.tick();local old=showMode();display(MODE,0)
        local nextMenu=modeMenu('/Replacement');display(nextMenu,2);P.tick()
        assert(not old.parent and nextMenu.row.action)
        P.press(old);assert(not P.ready() and CALLS.closed==0)
        P.press(nextMenu.row.action);assert(P.ready() and CALLS.closed==1)
    """,
    "hidden then reopened Select Mode discards the previous request": """
        P.tick();local button=showMode();request(button);display(MODE,0);display(MODE,2);P.tick();P.tick()
        assert(not P.ready() and CALLS.closed==0 and MODE.row.action.parent==MODE.row)
        P.press(MODE.row.action);assert(P.ready() and CALLS.closed==1)
    """,
    "another modal takes precedence over a Select Mode click": """
        P.tick();local button=showMode();request(button);TOP=obj('WBP_FriendChatModal_C /FriendChat')
        P.tick();TOP=MODE;P.tick();assert(not P.ready() and CALLS.closed==0)
    """,
    "missing active top suppresses a Select Mode click": """
        P.tick();local button=showMode();request(button);TOP=nil
        P.tick();TOP=MODE;P.tick();assert(not P.ready() and CALLS.closed==0)
    """,
    "blocked input consumes the modal click without closing or replaying it": """
        P.tick();local button=showMode();BLOCKED=true;P.press(button)
        BLOCKED=false;P.tick();assert(not P.ready() and CALLS.closed==0)
        P.press(button);assert(P.ready() and CALLS.closed==1)
    """,
    "native match assignment supersedes modal request without closing or traveling": """
        P.tick();local button=showMode();request(button);state(3);P.tick()
        assert(not P.ready() and CALLS.closed==0 and CALLS.travel==0 and not button.parent and not HOME.parent)
    """,
    "modal from another owner cannot host a command": """
        P.tick();local menu=modeMenu('/Other');menu.owner=obj('foreign');display(menu,2);P.tick()
        assert(not menu.row.action and CALLS.rows==0 and not P.ready())
    """,
    "wrong world mode picker cannot host a command": """
        P.tick();local menu=modeMenu('/Other');menu.world=obj('foreign');display(menu,2);P.tick()
        assert(not menu.row.action and CALLS.rows==0 and not P.ready())
    """,
    "unrecognized modal hierarchy leaves Home usable": """
        P.tick();local menu=modeMenu('/Other');menu.actions=obj('other row');display(menu,2);P.tick()
        assert(not menu.row.action and CALLS.rows==0 and not P.ready())
        display(menu,0);P.tick();P.press(HOME);assert(P.ready())
    """,
    "guest cannot use either launch surface": """
        P.guest();HELPER='waiting';P.tick();local menu=modeMenu('/Select');display(menu,2);P.tick()
        assert(not HOME and not menu.row.action and not P.ready() and CALLS.starts==0 and CALLS.closed==0)
    """,
    "queued at entry can change and stop search within paused setup": "P.active();savedSetup.runtime={snapshot=function()return {waiting=true}end};M.queueRequest('queue:ranked');assert(CALLS.stop==1);state(1);Q.tick();assert(CALLS.start==1 and CALLS.target=='queue:ranked');state(2,'queue:ranked');Q.tick();M.queueCancel();state(1);assert(not Q.tick().busy and CALLS.stop==2 and CALLS.start==1)",
    "start matchmaking from free play": "P.active();state(1);M.queueRequest(MATCH);state(2,MATCH);local s=Q.tick();assert(CALLS.start==1 and CALLS.stop==0 and not s.busy and s.queue==MATCH)",
    "in-game guest cannot control leader search": "P.active('guest');rejected(function()M.queueRequest('queue:ranked')end);rejected(M.queueCancel)",
    "setup cleanup blocks queue mutations": "P.active();savedSetup.runtime={snapshot=function()return {cleanupPending=true}end};rejected(function()M.queueRequest('queue:ranked')end);rejected(M.queueCancel)",
}
for name, code in HOME_CASES.items():
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.execute(SETUP)
    runtime.globals().Q = runtime.execute(SOURCE_TEXT)
    runtime.execute(HOME_SETUP)
    runtime.globals().P = runtime.execute(HOME_CODE)
    try:
        runtime.execute(code)
        runtime.execute("assert(CALLS.accept==0)")
        if not name.startswith(("queued at entry", "start matchmaking")):
            runtime.execute("assert(CALLS.start==0 and CALLS.stop==0)")
        results.append({"case": name, "passed": True})
    except Exception as error:
        results.append({"case": name, "passed": False, "error": str(error),
                        "log": runtime.eval("table.concat(LOG, ' | ')")})

failed = [result for result in results if not result["passed"]]
print(json.dumps({"passed": len(results)-len(failed), "total": len(results), "failures": failed}, indent=2))
if failed:
    raise SystemExit(1)
