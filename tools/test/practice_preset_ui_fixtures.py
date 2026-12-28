"""Exercise the shipping editor + codec with a temporary folder and game/UI doubles."""
from pathlib import Path
import hashlib
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SCRIPTS = ROOT / 'mod/OSPlus/scripts'
SOURCE = SCRIPTS / 'practice_preset_ui.lua'
CODEC = SCRIPTS / 'practice_presets.lua'
HARNESS = r'''
local read,write=codec.read,codec.write
local list,create,rename,delete=codec.list,codec.create,codec.rename,codec.delete
lists,listRefreshes,paintsBrowse,queryReads=0,0,0,0
codec.list=function(folder,refresh)
    assert(not folder)
    lists=lists+1
    if refresh then listRefreshes=listRefreshes+1 end
    return list(TMP,refresh)
end
codec.create=function(data,folder)
    assert(not folder)
    writes=writes+1
    if writeFailure then return nil,'io' end
    local id,err=create(data,TMP)
    if id then lastSlot=id;newId=id end
    return id,err
end
codec.rename=function(id,name,folder,expected)
    assert(not folder and type(expected)=='string')
    writes=writes+1
    if writeRace then writeRace(id)end
    return rename(id,name,TMP,expected)
end
codec.delete=function(id,folder,expected)
    assert(not folder and type(expected)=='string')
    writes=writes+1
    if writeRace then writeRace(id)end
    return delete(id,TMP,expected)
end
function addSave(data)return assert(create(data or layout,TMP))end
reads,writes,clock,attempts,edits,checks,loads,saves=0,0,100,0,0,0,0,0
os.time=function()return clock end
codec.read=function(n)reads=reads+1;return read(n,TMP)end
codec.write=function(n,data,folder,expected)
    assert(not folder and expected~=nil)
    writes=writes+1
    if writeRace then writeRace(n)end
    if writeFailure then return nil,'io' end
    local ok,why=write(n,data,TMP,expected)
    if ok and n~=5 then lastSlot=n end
    return ok,why
end
package.loaded.practice_presets=codec
codec.folder=function(dir)return dir or TMP end
local function ipc(key,value)
    local file=TMP..'/Share.'..key
    if value then
        local f=assert(io.open(file,'wb'));assert(f:write(value));assert(f:close());return
    end
    local f=io.open(file,'rb')
    if f then local v=f:read('a');f:close();return v end
end
mockCode='OS-7K4M-X2P9'
function readyBridge()ipc('ready','0123456789abcdef\n')end
function take(verb)
    local raw=assert(ipc('request'),logged or 'no request')
    local id,op,data=raw:match('^([^\n]+)\n([^\n]+)\n(.*)$')
    assert(id:sub(1,17)=='0123456789abcdef-' and op==verb)
    assert(os.remove(TMP..'/Share.request'))
    return data,id
end
function reply(id,data,code,creator,status)
    ipc('response',table.concat({id,status or 'ok',code or mockCode,creator or 'Déa/雪',data or ''},'\n'))
    tick()
end
function receive(data)
    readyBridge();searchFor('  os7k4mx2p9  ')
    local payload,id=take('get')
    assert(payload==mockCode)
    reply(id,data)
end
function publish()
    readyBridge();tick(22);assert(view.cancel and not ipc('request'),logged);tick(31)
    local data,id=take('share')
    reply(id);assert(view.code==mockCode and view.copy,logged)
    return assert(codec.fromPortable(data))
end
function noRequest()assert(not ipc('request'))end
function path(n) return TMP..'/'..codec.filename(n)end
function put(n,data)
    local fp=assert(io.open(path(n),'wb'));assert(fp:write(data));assert(fp:close())
end
function seed(n,data) assert(write(n,data or layout,TMP))end
function saved(n) return read(n,TMP)end
function bot(name,x,team,id)
    return {characterId=id or 'CD_FlexibleBrawler',team=team or 2,name=name,level=3,
        point={x=x or 0,y=25,z=0},yaw=45}
end
layout={name='Séries de treino',map='GTD_AhtenCity',bots={bot('Left',-150),bot('Right',100)}}
layout.bots[1].settings={trigger=3,triggerSlot=1,actionSlot=2,target=1,
    reactionMs=250,delay=.25,exitLeadMs=150,
    steps={{kind='action',action_slot=1,target_kind='participant',target_token='self'},
        {kind='wait',seconds=.3},{kind='move',point={x=100,y=200,z=0}}}}
local addr={GetAddress=function()return 121 end}
ctx={mapId=layout.map,host=true,ready=true,setupHeld=false,canManageShared=true,world=addr,pc=addr,revision=10,
    presetLabel=function(id)return ({GTD_AhtenCity='Ahten City',GTD_DemonDais='Demon Dais',
        CD_FlexibleBrawler='Juliette',CD_StalwartProtector='Dubu'})[id]end}
sc={canEdit=true,busy=false,saved=false,paused=false,canRetry=false,generation=1}
ss={canManageShared=true,canSpawnBots=true,roster={{token='self',isBot=false,characterId='CD_Player',team=1}}}
function add(token,row)
    table.insert(ss.roster,{token=token,isBot=true,customName=row.name,team=row.team,
        characterId=row.characterId,ready=true,canEdit=true})
end
generation=1;applied={};spawned={};removed={};finished=0
p={scenarioSnapshot=function()return sc end,setupSnapshot=function()return ss end,
    scenarioAction=function(action,rev,core)
        if action=='save' then
            saves=saves+1
            assert(rev==10 and sc.paused and ctx.setupHeld and not core)
            assert(lastSlot and saved(lastSlot),'Retry requested before file commit')
            lastSlot=nil
            if refuseSave then return false,refuseSave end
            if failSave then error(failSave) end
            sc.saved=true;sc.canRetry=true;sc.generation=sc.generation+1;generation=generation+1
            return true
        end
        if action=='coreValidate' then
            assert(sc.paused and rev==10 and core.speed~=nil)
            validatedCore=core
            if blockedCore then error('Core placement was blocked')end
            return true
        end
        if action=='coreLoad' then
            assert(sc.paused and rev==10 and finished>0 and core==validatedCore)
            if coreFail then return false end
            loadedCore=core;return true
        end
        assert(action=='edit' and rev==10);sc.paused=true;ctx.setupHeld=true;edits=edits+1;return true
    end,
    botRuleGeneration=function()return generation end,
    captureBotLayout=function(rev)
        assert(rev==10)
        local lineup,entries=capture or layout.bots,{}
        for _,r in ipairs(ss.roster)do
            if r.isBot then entries[#entries+1]={token=r.token,row=lineup[#entries+1]} end
        end
        return lineup,entries
    end,
    validateBotLayout=function(rows,rev,retire)
        checks=checks+1;assert(rev==10 and sc.paused and #rows>0)
        for _,token in ipairs(retire) do
            if casting==token then error('Wait for the bot current ability to finish')end
        end
        if blockedSpot then error('Bot placement was blocked')end
        return true
    end,
    removeLayoutBot=function(token,rev)
        assert(loads>0 and rev==10 and sc.paused and ctx.canManageShared and not ss.pending)
        for _,r in ipairs(ss.roster)do
            if r.token==token then
                assert(r.isBot and r.ready and r.canEdit)
                ss.pending=true;ctx.canManageShared=false;ctx.setupHeld=false
                removed[#removed+1]=token;ss.status='Removing bot'
                return {kind='remove',status='pending',token=badReceipt and 'bad' or token}
            end
        end
        error('Unknown token')
    end,
    beginBotLayout=function(rev)
        assert(rev==10 and sc.paused and checks>0);loads=loads+1
        sc.saved=false;sc.canRetry=false;return true
    end,
    applyLayoutBot=function(token,row,rev)
        assert(loads>0 and rev==10 and sc.paused and not ss.pending)
        if failToken==token then error('Selected bot changed')end
        for _,r in ipairs(ss.roster)do
            if r.token==token then
                assert(r.isBot and r.team==row.team and r.characterId==row.characterId)
                r.customName=row.name;applied[token]=row;return true
            end
        end
        error('Unknown token')
    end,
    spawnLayoutBot=function(row,rev)
        assert(loads>0 and rev==10 and sc.paused and not ss.pending)
        ss.pending=true;ctx.canManageShared=false;ctx.setupHeld=false
        spawned[#spawned+1]=row;return {timeoutSeconds=45}
    end,
    finishBotLayout=function(entries,rev)
        local count=0
        for _,r in ipairs(ss.roster)do if r.isBot then count=count+1 end end
        assert(rev==10 and sc.paused and not ss.pending and #entries==count)
        local indexed={}
        for _,row in ipairs(ss.roster)do indexed[row.token]=row end
        for _,entry in ipairs(entries)do
            local r=indexed[entry.token]
            assert(r and r.isBot and r.team==entry.row.team and r.customName==entry.row.name)
            indexed[entry.token]=nil
        end
        finished=finished+1
        return not drift
    end,log=function(text)logged=text end}
function complete(token)
    add(token,spawned[#spawned]);ss.pending=false;ctx.canManageShared=true;ctx.setupHeld=true
    ss.status='Bot ready';ss.newBotToken=token
end
function retire(token)
    token=token or removed[#removed]
    for i,r in ipairs(ss.roster)do
        if r.token==token then
            table.remove(ss.roster,i);ss.pending=false;ctx.canManageShared=true;ctx.setupHeld=true
            ss.status='Bot removed';ss.newBotToken=nil;return
        end
    end
    error('Unknown removal target')
end
w={IsOpen=true,ActiveKind=6,SessionRevision=10,OverlayPresetName={
    GetText=function()return {ToString=function()return input end} end}}
function w:OSPlus_SetStatus(text)status=text end
function w:OSPlus_Open(kind)self.IsOpen=true;self.ActiveKind=kind end
function w:OSPlus_Close(restore)assert(restore==false);self.IsOpen=false end
function w:OSPlus_SetPresetName(text)input=text end
w.OverlayLibraryQueryRevision=0
w.OverlayLibraryQuery={ToString=function()queryReads=queryReads+1;return search end}
function w:OSPlus_SetLibrarySearch(text)search=text end
function w:OSPlus_SetLibraryView(prev,next,counter,note,empty)
    assert(type(prev)=='boolean' and type(next)=='boolean' and type(counter)=='string' and type(note)=='string' and type(empty)=='string')
    library={prev=prev,next=next,counter=counter,note=note,empty=empty,rows={}}
    self.OverlayBrowsing=true;paintsBrowse=paintsBrowse+1
end
function w:OSPlus_SetLibraryRow(idx,name,map,stats,f1,f2,f3,f4,f5,f6,art)
    assert(idx==#library.rows and idx<6 and type(name)=='string' and type(map)=='string' and type(stats)=='string')
    library.rows[idx+1]={name=name,map=map,stats=stats,faces={f1,f2,f3,f4,f5,f6},art=art}
end
function w:OSPlus_SetLibraryActions(rename,delete,caption,cancel,hint,confirm)
    assert(type(rename)=='boolean' and type(delete)=='boolean' and type(cancel)=='boolean' and type(hint)=='string')
    assert(type(caption)=='string' and type(confirm)=='string' and ((confirm~='')==cancel))
    view.rename=rename;view.delete=delete;view.caption=caption;view.cancel=cancel;view.hint=hint;view.confirm=confirm
    assert(not cancel or not (rename or delete or view.save or view.load or view.export))
end
function searchFor(text,action)
    search=text;w.OverlayLibraryQueryRevision=w.OverlayLibraryQueryRevision+1
    tick(action)
end
function w:OSPlus_ClearOverlayIntent()self.OverlayPendingAction=0 end
function w:OSPlus_SetSetupSharing(author,code,copy)
    assert(type(author)=='string' and type(code)=='string' and type(copy)=='boolean')
    view.author,view.code,view.copy=author,code,copy
end
function w:OSPlus_SetPresetView(slot,title,detail,note,save,load,export,busy,a,b,c)
    assert(type(title)=='string' and type(detail)=='string' and type(note)=='string')
    assert(type(save)=='boolean' and type(load)=='boolean' and type(export)=='boolean' and type(busy)=='boolean')
    assert(type(a)=='string' and type(b)=='string' and type(c)=='string')
    self.OverlayBrowsing=false
    view={slot=slot,title=title,detail=detail,note=note,save=save,load=load,export=export,busy=busy,a=a,b=b,c=c}
end
function tick(action,blocked,revision)
    w.OverlayPendingRevision=revision or 10;w.OverlayPendingAction=action or 0
    local busy,replaced=ui:tick(w,p,10,ctx,w.OverlayPendingAction,blocked,pt)
    replacing=replaced
    if action and (action>=15 and action<=24 or action>=31 and action<=40)then assert(w.OverlayPendingAction==0)end
    return busy
end
function cards()
    local native=ctx.presetLabel
    ctx.presetLabel=function(id)
        local label=native(id)
        if label then return label,'asset:'..id end
    end
    paints=0
    function w:OSPlus_SetPresetPreview(data,map,total,n)
        paints=paints+1
        preview={data=data,map=map,total=total,n=n,rows={}}
    end
    function w:OSPlus_SetPresetBot(index,data,team,name,side,mode,summary,breakdown)
        assert(index==#preview.rows and index<preview.n and index<6)
        preview.rows[index+1]={data=data,team=team,name=name,side=side,mode=mode,summary=summary,breakdown=breakdown}
    end
end
function libraryOpen()
    tick(15);assert(w.ActiveKind==8 and sc.paused and w.OverlayBrowsing and ctx.setupHeld,status or logged)
end
function open()
    libraryOpen()
    tick(#library.rows==0 and 18 or 35)
    assert(not w.OverlayBrowsing and view,status or logged)
end
function goBack()
    assert(ui:back(w,p,10,ctx,pt))
end
function loading()
    seed(1);open();assert(tick(21) and #spawned==1 and view.busy,logged)
end
function differentMap(shared)
    ctx.canMap=true
    layout.map='GTD_DemonDais'
    switches=0
    p.chooseMap=function(id,rev,preview)
        assert(id==layout.map and rev==10 and sc.paused and ctx.setupHeld)
        switches=switches+1
        if travelRejected then error('travel rejected')end
        assert(preview.bytes and not preview.roster and not preview.world)
        preview.map=id;preview.revision=rev;nextPreview=preview
        return {}
    end
    if shared then libraryOpen();receive(assert(codec.portable(layout)))
    else seed(1);open()end
end
function arrive()
    ui:stop();setupPage()
    ctx.world={GetAddress=function()return 981 end}
    ctx.mapId=layout.map;ctx.libraryPreviewPending=true
    sc.saved=false;sc.canRetry=false;sc.generation=2
    w.IsOpen=false
    w.OSPlus_SetBackAvailable=function(self,v)self.OverlayCanBack=v end
    function p.takeLibraryPreview(context)
        assert(context==ctx)
        ctx.libraryPreviewPending=false
        local preview=nextPreview;nextPreview=nil
        return preview
    end
end
-- Use the shipping Setup mailbox for the end-to-end editor cases. All
-- domain, widget, focus and ownership methods beyond that boundary are doubles.
function setupPage()
    w.ActiveKind=3;w.ScenarioPendingAction=0;w.SetupPendingAction=0
    ss.status='Bot ready';ss.roster[1].isLocal=true
    p.setupGeneration=function()return generation end
    p.scenarioGeneration=function()return generation end
    p.botRuleGeneration=p.setupGeneration
    function w:OSPlus_SetSetupRow()end
    function w:OSPlus_SetSetupBotControls()end
    function w:OSPlus_SetSetupState()end
    function w:OSPlus_SetScenarioState()end
    function w:OSPlus_SetOverlayState(...)self.overlay={...}end
    controller=setup.new(p,nil)
    function dispatch(intent)
        for _,row in ipairs(ss.roster) do
            row.name=row.customName or 'Player';row.level=3;row.maxLevel=10
        end
        w.OverlayPendingRevision=10;w.OverlayPendingAction=intent or 0
        local disposition=controller:tick(ctx,w,false,pt)
        assert(w.OverlayPendingAction==0 and w.ScenarioPendingAction==0)
        return disposition
    end
end
function saveFooter(page)
    cards();setupPage();w.ActiveKind=page or 3
    ctx.setupHeld=true;sc.paused=true;sc.coreSpeed=0
    checksForSave,savePaints=0,0
    function w:OSPlus_SetSetupSaveEnabled(value)self.canSave=value;savePaints=savePaints+1 end
    function w:OSPlus_ClearSetupIntent()self.SetupPendingAction=0 end
    function w:OSPlus_SetBackAvailable(v)self.OverlayCanBack=v end
    function w:OSPlus_Navigate(kind)self:OSPlus_Open(kind)end
    function p.layoutChanged(map,core,roster)
        checksForSave=checksForSave+1
        local n=0
        for _,row in ipairs(roster)do if row.isBot then n=n+1 end end
        return not baseline or baseline.map~=map or baseline.speed~=core.speed or baseline.n~=n
    end
    function p.rememberLayout(id,map,core,entries)
        baseline={id=id,map=map,speed=core.speed,n=#entries,bots={}}
        for _,item in ipairs(entries)do baseline.bots[item.token]=item.row.name end
    end
    function p.forgetLayout(id)if not id or baseline and id==baseline.id then baseline=nil end end
    function clickSave(revision)
        w.SetupPendingAction=15;w.SetupPendingRevision=revision or 10;w.SetupPendingValue=0;w.SetupPendingToken=''
        dispatch();assert(w.SetupPendingAction==0)
    end
    function change()
        generation=generation+1;sc.generation=sc.generation+1;dispatch()
    end
end
'''
CASES = {
    'footer skips the library and returns to the originating editor on Back': r'''
        for _,page in ipairs({3,6}) do
            saveFooter(page);pt=page==6
            if page==3 then add('a',layout.bots[1]);add('b',layout.bots[2])end
            dispatch();assert(w.canSave)
            clickSave()
            assert(w.ActiveKind==8 and not w.OverlayBrowsing and view.slot==0 and view.save and input=='')
            assert(view.a==(pt and 'Salvar' or 'Save') and preview.n==2 and paintsBrowse==0)
            assert(not w.canSave and writes==0 and saves==0 and edits==0 and w.OverlayCanBack)
            input='Discard me';w.OverlayBackKind=8;dispatch(28)
            assert(w.ActiveKind==page and w.canSave and saves==0 and writes==0)
            clickSave();assert(input=='');dispatch(23);assert(w.ActiveKind==page and w.canSave)
        end
    ''',
    'footer creates a named file only on submit and reflects actual changes': r'''
        saveFooter();dispatch();assert(not w.canSave)
        clickSave();assert(w.ActiveKind==3 and writes==0)
        add('a',layout.bots[1]);add('b',layout.bots[2]);change();assert(w.canSave)
        local attempts,paints=checksForSave,savePaints
        for i=1,100 do dispatch()end
        assert(attempts==checksForSave and paints==savePaints and lists==0 and reads==0)
        clickSave();input='Pass drill';dispatch(20)
        assert(writes==1 and saves==1 and saved(newId).name=='Pass drill')
        assert(baseline.id==newId and baseline.bots.a=='Left' and baseline.bots.b=='Right')
        dispatch(23);assert(not w.canSave and w.ActiveKind==3)
        sc.retryHold=true;change();assert(not w.canSave)
        sc.coreSpeed=1000;change();assert(w.canSave)
        sc.coreSpeed=0;change();assert(not w.canSave)
        clickSave();assert(w.ActiveKind==3 and writes==1)
        dispatch(15);dispatch(35);dispatch(33);dispatch(31);dispatch(23)
        assert(w.ActiveKind==3 and w.canSave and not saved(newId))
    ''',
    'footer does not clear changes on failed writes and survives Retry refusal': r'''
        saveFooter();add('a',layout.bots[1]);add('b',layout.bots[2]);dispatch()
        clickSave();writeFailure=true;dispatch(20)
        assert(writes==1 and not baseline and saves==0)
        dispatch(23);assert(w.canSave)
        clickSave();writeFailure=false;refuseSave='Cast';dispatch(20)
        assert(saved(newId) and baseline and view.note:find('Start to update Retry'))
        dispatch(23);assert(not w.canSave and not sc.saved)
    ''',
    'save is unavailable for incomplete, stale, competing and guest edits': r'''
        saveFooter();add('a',layout.bots[1]);dispatch();assert(w.canSave)
        clickSave(9);assert(w.ActiveKind==3)
        w.BotPlacing=true;clickSave();assert(not w.canSave and w.ActiveKind==3)
        w.BotPlacing=false;ss.pending=true;change();assert(not w.canSave)
        ss.pending=false;ss.roster[2].ready=false;change();assert(not w.canSave)
        ss.roster[2].ready=true;change();assert(w.canSave)
        ctx.host=false;clickSave();assert(not w.canSave and w.ActiveKind==3)
        ctx.host=true;dispatch();assert(w.canSave)
        w.SessionRevision=11;clickSave();assert(w.ActiveKind==3 and not w.canSave)
        assert(not writes or writes==0);assert(lists==0)
    ''',
    'load marks the verified lineup clean and browse never adopts a preview': r'''
        saveFooter();seed(1);dispatch();dispatch(15);dispatch(35);assert(not baseline)
        dispatch(21);complete('a');dispatch();assert(not baseline)
        complete('b');dispatch();assert(baseline and baseline.id==1 and w.ActiveKind==6 and not w.canSave)
        sc.coreSpeed=500;change();assert(w.canSave)
        dispatch(15);dispatch(35);dispatch(23);dispatch(23)
        assert(w.canSave and w.ActiveKind==6 and baseline.id==1)
    ''',
    'seventy three named saves page newest first with no full file reads while browsing': r'''
        cards()
        local labels,assets=0,0
        local lookup=ctx.presetLabel
        ctx.presetSearchLabel=function(id)labels=labels+1;return lookup(id)end
        ctx.presetLabel=function(id)assets=assets+1;return lookup(id)end
        for i=1,73 do
            layout.name=('Rally %02d'):format(i)
            addSave()
        end
        libraryOpen()
        assert(#library.rows==6 and library.counter=='1–6 / 73' and not library.prev and library.next)
        local top=library.rows[1]
        assert(top.name=='Rally 73' and top.stats=='2 bots · 3 steps' and top.map=='Ahten City')
        assert(top.art=='asset:GTD_AhtenCity' and #top.faces==2 and top.faces[1]=='asset:CD_FlexibleBrawler')
        for i=1,300 do tick()end
        assert(labels==2 and assets==2 and paintsBrowse==1 and reads==0 and lists==1 and queryReads==0)
        for i=1,12 do tick(17)end
        assert(#library.rows==1 and library.counter=='73–73 / 73' and not library.next and library.prev)
        assert(library.rows[1].name=='Rally 01')
        tick(17);tick(40);assert(w.OverlayBrowsing and reads==0 and lists==1)
        tick(16);assert(#library.rows==6 and library.rows[6].name=='Rally 02')
        tick(40);assert(view.title=='Rally 02' and reads==1)
        goBack();assert(w.OverlayBrowsing and library.counter=='67–72 / 73')
        assert(lists==1 and reads==1 and writes==0)
    ''',
    'incremental search coalesces and preserves filter and position after Back': r'''
        for i=1,17 do layout.name='Defesa rápida '..i;addSave()end
        layout.name='Other';addSave()
        libraryOpen();searchFor('DefESA rAPIDA')
        assert(library.counter=='1–6 / 17' and queryReads==1)
        tick(17);tick(36);assert(view.title=='Defesa rápida 10')
        goBack();assert(library.counter=='7–12 / 17' and search=='DefESA rAPIDA')
        searchFor('Ra'..utf8.char(0x301)..'pida 12');assert(#library.rows==1 and library.rows[1].name=='Defesa rápida 12')
        searchFor('no results [%.+');assert(library.empty:find('No matching') and #library.rows==0)
        tick(35);assert(w.OverlayBrowsing and reads==1)
        searchFor('');assert(library.counter=='1–6 / 18' and not library.prev and lists==1)
        searchFor('Other',35);assert(w.OverlayBrowsing and library.counter=='1–1 / 1' and reads==1)
        tick(35);assert(view.title=='Other')
    ''',
    'CJK labels survive mixed scripts and the query accepts a direct string as well as FString': '''
        layout.name='守備 シュート 응답 Ação 7';addSave()
        layout.name='X';addSave();libraryOpen()
        w.OverlayLibraryQuery='응답 シュート A'..utf8.char(0x327)..'ca'..utf8.char(0x303)..'o'
        w.OverlayLibraryQueryRevision=1;tick()
        assert(#library.rows==1 and library.rows[1].name=='守備 シュート 응답 Ação 7')
        w.OverlayLibraryQuery='守備';w.OverlayLibraryQueryRevision=2;tick()
        tick(35);assert(view.title=='守備 シュート 응답 Ação 7')
    ''',
    'large query and name pastes are rejected without partial filtering or an accidental save': '''
        seed(1);libraryOpen()
        searchFor(string.rep('勲',128));assert(library.empty:find('No matching'))
        searchFor(string.rep('勲',129));assert(library.empty:find('128'))
        searchFor(string.rep('a ',100000),35);assert(#library.rows==0 and w.OverlayBrowsing and reads==0 and lists==1)
        searchFor('');tick(18);input=string.rep(' ',100000)..'x';tick(20)
        assert(view.note:find('48') and writes==0 and saves==0)
    ''',
    'name outranks map and striker matches across punctuation and language changes': r'''
        ctx.presetSearchLabel=function(id)
            if id=='GTD_DemonDais' then return pt and 'Praça dos Demônios' or 'Demon Dais' end
            return ({CD_Sniper='Drek\'ar',CD_Digital='Ai.Mi'})[id] or ctx.presetLabel(id)
        end
        layout.name='AiMi showcase';addSave()
        layout.name='Sparring';layout.map='GTD_DemonDais'
        layout.bots[1].characterId='CD_Sniper';layout.bots[2].characterId='CD_Digital';addSave()
        libraryOpen()
        searchFor('Ai.Mi');assert(#library.rows==2 and library.rows[1].name=='AiMi showcase')
        searchFor('Demon Drek’ar');assert(#library.rows==1 and library.rows[1].name=='Sparring')
        pt=true;tick();assert(#library.rows==1 and lists==1)
        searchFor('praca drekAr');assert(#library.rows==1 and reads==0 and lists==1)
        searchFor('dais');assert(#library.rows==0 and library.empty:find('Nenhum'))
        pt=false;tick();assert(#library.rows==1 and reads==0 and lists==1)
    ''',
    'Back inside the production editor cancels then browses then returns to original panel': '''
        seed(1);setupPage()
        function w:OSPlus_SetBackAvailable(v)self.OverlayCanBack=v end
        function w:OSPlus_Navigate(kind)self:OSPlus_Open(kind)end
        dispatch();dispatch(15);dispatch(35);dispatch(33)
        assert(view.cancel and w.ActiveKind==8)
        w.OverlayBackKind=8;dispatch(28);assert(not view.cancel and not w.OverlayBrowsing and w.ActiveKind==8)
        dispatch(28);assert(w.OverlayBrowsing and w.ActiveKind==8)
        dispatch(28);assert(w.ActiveKind==3 and not job and writes==0)
    ''',
    'new query resets to first page even if the old page would still fit': '''
        for i=1,16 do layout.name='Timing lab '..i;addSave()end
        libraryOpen();tick(17);assert(library.prev)
        searchFor('lab timing',17);assert(not library.prev and library.counter=='1–6 / 16')
        tick(17);tick(37);assert(view.title=='Timing lab 8')
        goBack();assert(library.counter=='7–12 / 16' and search=='lab timing')
        searchFor('');assert(not library.prev and #library.rows==6 and lists==1)
    ''',
    'session revision changes retire a pending delete even if the stale mailbox looks current': '''
        seed(1);open();tick(33);assert(view.cancel)
        w.SessionRevision=11;tick(31)
        assert(not w.IsOpen and writes==0 and saved(1))
    ''',
    'generated names disambiguate repeated saves and tolerate punctuation in native labels': '''
        local label=ctx.presetLabel
        ctx.presetLabel=function(id)if id=='GTD_AhtenCity' then return 'Ahten/City' end;return label(id)end
        libraryOpen();tick(18);tick(20);assert(view.title=='Juliette · Ahten City')
        goBack();tick(18);tick(20);assert(view.title=='Juliette · Ahten City 2' and saves==2)
    ''',
    'filter survives failed detail changes and language changes invalidate row intents': '''
        layout.name='Sáve';addSave();libraryOpen()
        pt=true;tick(35);assert(w.OverlayBrowsing and reads==0)
        searchFor('SAVE');tick(35,true);tick(35,false,9);assert(reads==0)
        tick(35);input='bad/filename';tick(32);assert(view.note:find('48') and writes==0)
        goBack();assert(search=='SAVE' and library.counter=='1–1 / 1')
    ''',
    'read only catalog can preview load and share but cannot mutate library files': '''
        seed(1)
        local list=codec.list
        local broken=true
        codec.list=function(...)local r=list(...);return r,broken and 'io' or nil end
        libraryOpen();assert(library.note:find('Read-only',1,true))
        tick(35);assert(view.load and view.export and not view.save and not view.rename and not view.delete)
        input='Renamed';tick(32);tick(20);tick(33);tick(31);assert(writes==0 and saved(1).name==layout.name)
        assert(publish().name==layout.name and writes==0)
        goBack();tick(18);tick(20);assert(not view.save and writes==0 and saves==0)
        goBack();broken=false;tick(24);tick(35);assert(view.save and view.rename and view.delete)
    ''',
    'externally removed record gives refresh hint without enabling mutations': '''
        local id=addSave()
        libraryOpen();assert(os.remove(path(id)))
        tick(35);assert(not view.load and not view.save and not view.delete and view.detail:find('Refresh'))
        goBack();tick(24);assert(#library.rows==0)
    ''',
    'two matching names retain independent identities through rename replace and delete': '''
        local first=addSave();local original=select(3,saved(first))
        layout.bots[2].characterId='CD_StalwartProtector';local second=addSave()
        libraryOpen();assert(#library.rows==2 and library.rows[1].name==library.rows[2].name)
        tick(35);assert(ui.slot==second and view.detail:find('Dubu'))
        input='New title';tick(32)
        assert(view.title=='New title' and writes==1 and loads==0 and saves==0)
        assert(saved(second).bots[2].characterId=='CD_StalwartProtector' and saved(second).name=='New title')
        goBack();searchFor('new title');tick(35);tick(33);tick(33);assert(view.cancel and writes==1)
        tick(31)
        assert(w.OverlayBrowsing and writes==2 and not saved(second) and #library.rows==0)
        searchFor('');assert(#library.rows==1 and select(3,saved(first))==original)
        tick(35);assert(ui.slot==first)
    ''',
    'Delete is a distinct action and cannot use previous edit consent': '''
        seed(1);open();tick(33);assert(view.cancel and view.confirm=='Delete')
        tick(33);tick(21);tick(20);tick(22);assert(writes==0 and loads==0)
        tick(34);tick(31);assert(writes==0 and saved(1))
        tick(33);clock=clock+13;tick(31);assert(writes==0 and not view.cancel)
        tick(33);tick(31,true);tick(31);assert(writes==0 and saved(1) and not view.cancel)
        tick(33);layout.name='Changed';seed(1);tick(31);assert(writes==0 and saved(1).name=='Changed')
        tick(33);tick(31);assert(writes==1 and not saved(1) and w.OverlayBrowsing and #library.rows==0)
    ''',
    'delete on last page clamps browse to the new last page': '''
        for i=1,7 do layout.name='Training '..i;addSave()end
        libraryOpen();tick(17);tick(35);tick(33);tick(31)
        assert(w.OverlayBrowsing and not library.prev and not library.next and #library.rows==6)
        assert(library.counter=='1–6 / 6' and library.note:find('deleted') and saves==0)
    ''',
    'rename preserves selected target and rejects concurrent file changes': '''
        seed(1);open();input='Renamed';writeRace=function(n)layout.name='Other';seed(n)end
        tick(32);assert(view.title=='Other' and view.note:find('changed') and saves==0 and saved(1).name=='Other')
    ''',
    'stale authority or field revision cannot delete replace or create': '''
        seed(1);open();tick(33);ctx.canManageShared=false;tick(31);assert(not view.cancel and writes==0)
        ctx.canManageShared=true;tick(31);assert(writes==0)
        tick(33);ctx.host=false;tick(31);assert(not w.IsOpen and saved(1) and writes==0)
    ''',
    'search on unknown files cannot trigger native object lookup until their page is visible': '''
        local seen={}
        local original=ctx.presetLabel
        ctx.presetSearchLabel=original
        ctx.presetLabel=function(id)seen[id]=true;return original(id)end
        layout.bots[1].characterId='CD_Unknown';layout.name=string.rep('Á',48);addSave()
        layout.bots[1].characterId='CD_FlexibleBrawler'
        for i=1,9 do layout.name='Set '..i;addSave()end
        libraryOpen();assert(not seen.CD_Unknown)
        searchFor('AAA');assert(seen.CD_Unknown and library.rows[1].name==string.rep('Á',48))
        tick(35);assert(not view.load and view.title==string.rep('Á',48))
    ''',
    'refresh updates modified metadata and new save clears stale search': '''
        seed(1);libraryOpen();searchFor('missing');assert(#library.rows==0)
        tick(18);input='Goal defense';tick(20);assert(search=='' and saves==1 and view.title=='Goal defense')
        goBack();assert(library.counter=='1–2 / 2')
        tick(24);assert(listRefreshes==1 and #library.rows==2)
    ''',
    'production Setup mailbox opens a local save then reuses two bots': '''
        add('a',layout.bots[1]);add('b',layout.bots[2])
        setupPage();dispatch(15);assert(w.ActiveKind==8 and sc.paused and edits==1)
        assert(w.OverlayBrowsing);dispatch(18);dispatch(20);assert(saved(newId).name=='Juliette · Ahten City')
        assert(w.overlay[5] and sc.saved and saves==1 and w.ActiveKind==8 and ctx.setupHeld,logged)
        dispatch(21);assert(loads==0 and view.confirm=='Replace lineup' and view.cancel)
        dispatch(31);assert(w.ActiveKind==6 and finished==1 and sc.paused and edits==1,logged)
        dispatch(15);dispatch(23);assert(w.ActiveKind==6 and edits==1)
    ''',
    'production Setup mailbox disables competing actions during multi-spawn': '''
        seed(1);setupPage();dispatch(15);dispatch(35);dispatch(21)
        assert(w.overlay[7] and view.busy and #spawned==1,logged)
        ctx.canManageShared=false;dispatch(4);assert(edits==1 and sc.paused)
        complete('a');dispatch();assert(w.overlay[7] and #spawned==2)
        complete('b');dispatch();assert(not w.overlay[7] and w.ActiveKind==6 and finished==1 and sc.paused,logged)
    ''',
    'closing the load page mid-spawn stops the job and leaves an interruption notice on the HUD': '''
        seed(1);setupPage();dispatch(15);dispatch(35);dispatch(21)
        assert(#spawned==1 and view.busy)
        w.IsOpen=false;w.ActiveKind=0;complete('a');dispatch();dispatch()
        assert(w.overlay[10]:find('Load interrupted',1,true) and not view.busy)
        assert(#spawned==1 and finished==0 and sc.paused)
    ''',
    'opening and returning from studio pauses once without starting': '''
        open();assert(edits==1 and view.save and not view.load and not view.export)
        tick(23);assert(w.OverlayBrowsing and edits==1)
        tick(23);assert(w.ActiveKind==6 and sc.paused)
        libraryOpen();assert(edits==1 and reads==0 and lists==2)
    ''',
    'art cards expose local map, portraits, actions, target and timing; no repaint on confirmation': '''
        cards();seed(1);open()
        assert(view.detail=='' and view.load and preview.data=='asset:GTD_AhtenCity')
        assert(preview.total=='2 bots' and #preview.rows==2 and preview.map=='Ahten City')
        local row=preview.rows[1]
        assert(row.data=='asset:CD_FlexibleBrawler' and row.name=='Left (Juliette)' and row.team==2)
        assert(row.side:find('Lv. 3',1,true) and row.mode=='3 steps')
        assert(row.summary=='Strike   ›   300 ms   ›   Move' and row.breakdown:find('Strike → Me',1,true))
        assert(row.breakdown:find('250 ms',1,true) and row.breakdown:find('(-150, 25)',1,true))
        assert(preview.rows[2].mode=='Idle')
        for i=1,100 do tick() end
        tick(20);assert(paints==1 and view.confirm=='Replace')
        clock=clock+15;tick();assert(paints==1 and view.a=='Update' and not view.cancel)
        goBack();tick(18);assert(paints==2 and preview.data==nil and preview.n==0 and #preview.rows==0)
        assert(view.detail~='' and not view.load)
    ''',
    'reactive cards relocalize, show stored steps, clear missing artwork on import and handle six bots': '''
        cards();local rule=layout.bots[1].settings
        rule.ai=2;rule.aiReactionMs=125;rule.steps[1].action_slot=3
        for i=3,6 do layout.bots[i]=bot('Bot '..i,100*i,1) end
        seed(1);open()
        assert(#preview.rows==6 and preview.rows[6].team==1)
        local row=preview.rows[1]
        assert(row.summary=='Mix angles  ·  125 ms' and row.breakdown:find('Stored sequence',1,true))
        assert(row.breakdown:find('Primary → Me',1,true))
        pt=true;tick();assert(paints==2 and preview.rows[1].mode=='Reativo')
        layout.bots={bot('New',20,2,'CD_Unknown')};layout.map='GTD_Unknown'
        goBack();receive(codec.portable(layout))
        assert(preview.n==1 and not preview.rows[1].data and not preview.data and not view.load)
        goBack();receive('bad data');assert(w.OverlayBrowsing and library.empty:find('inválido'))
    ''',
    'new save shows the current paused lineup without recapturing live poses or enabling Load': '''
        cards();add('current',layout.bots[1]);ss.roster[2].level=3;ss.roster[2].characterData={}
        ctx.mapData='terrain';p.captureBotLayout=function()error('browsing must not capture')end
        open();assert(preview.n==1 and preview.map=='Ahten City' and preview.data=='terrain')
        local row=preview.rows[1]
        assert(row.data=='asset:CD_FlexibleBrawler' and row.name=='Left' and row.side=='Team 2')
        assert(row.summary=='Juliette' and row.mode=='Lv. 3' and view.save and not view.load and not view.export)
        pt=true;tick();assert(preview.rows[1].side=='Time 2')
        goBack();tick(19);assert(w.OverlayBrowsing);noRequest()
        tick(18);assert(preview.n==1 and view.save and not view.load)
        ss.roster[2]=nil;tick(24);assert(preview.n==0 and view.detail~='')
    ''',
    'idle frames perform no storage or world actions': '''
        seed(1);open();for i=1,150 do assert(not tick()) end
        assert(reads==1 and lists==1 and edits==1 and checks==0 and writes==0)
        tick(12);assert(w.OverlayPendingAction==12)
    ''',
    'host restriction and stale or blocked intent': '''
        ctx.host=false;tick(15);ctx.host=true;tick(15,true);tick(15,false,9);w.BotPlacing=true;tick(15)
        assert(w.ActiveKind==6 and reads==0 and edits==0)
        w.BotPlacing=false;open();tick(20,true);tick(20,false,11);assert(writes==0)
    ''',
    'save and preview full sequence, UTF8 names and localization': '''
        pt=true;open();input='  Ótimo treino  ';tick(20)
        assert(input=='Ótimo treino' and view.title==input and saved(newId).name==input and view.note=='Treino salvo. Ponto de repetição atualizado.')
        assert(view.detail:find('3 etapas') and view.detail:find('Parado') and view.detail:find('Juliette'))
        assert(view.detail:find('Núcleo entra no alcance de Secundária  + 250 ms',1,true))
        assert(view.detail:find('Golpe → Eu') and view.detail:find('Esperar 300 ms') and view.detail:find('Mover (100, 200)',1,true))
        assert(saved(newId).bots[1].settings.steps[3].point.x==100)
        goBack();assert(library.rows[1].name=='Ótimo treino')
        tick(18);tick(20);assert(saved(newId).name=='Juliette · Ahten City')
        goBack();tick(18);tick(20);assert(saved(newId).name=='Juliette · Ahten City 2')
    ''',
    'reactive style and stored overlapping sequence have separate previews': '''
        local rule=layout.bots[1].settings
        rule.ai=3;rule.aiReactionMs=157;rule.steps[3].overlap=true
        layout.bots[1].awakenings={'TD_Big'}
        layout.bots[2].awakenings={}
        local label=ctx.presetLabel
        ctx.presetLabel=function(id) return id=='TD_Big' and 'Big Fish' or label(id) end
        seed(1);open()
        assert(view.load and view.detail:find('Read my movement  ·  157 ms',1,true))
        assert(view.detail:find('Stored sequence') and view.detail:find('Walk alongside steps (100, 200)',1,true))
        assert(view.detail:find('Awakenings · Big Fish') and view.detail:find('Awakenings · None'))
        pt=true;tick(24);assert(view.detail:find('Ler meu movimento') and view.detail:find('Despertares · Big Fish'))
        local shared=publish();assert(shared.bots[1].settings.steps[3].overlap and shared.bots[1].awakenings[1]=='TD_Big')
    ''',
    'unknown awakening blocks loading before spawning': '''
        layout.bots[1].awakenings={'TD_Unknown'}
        seed(1);open();tick(21)
        assert(not view.load and loads==0 and view.detail:find('TD_Unknown'))
    ''',
    'reactive only layout has neither idle label nor fake script': '''
        local rule=layout.bots[1].settings
        rule.ai=2;rule.aiReactionMs=0;rule.steps={}
        seed(1);open()
        assert(view.load and view.detail:find('Mix angles  ·  0 ms',1,true) and not view.detail:find('Stored sequence'))
    ''',
    'library lists named legacy files and retains malformed entries for inspection only': '''
        seed(2);put(3,'bad');libraryOpen()
        assert(#library.rows==2)
        local function find(q)
            for i,row in ipairs(library.rows)do if row.name:find(q,1,true)then return i,row end end
        end
        assert(find('Séries de treino'))
        local i,row=find('Practice3');assert(row.map:find('Invalid'))
        tick(34+i);assert(not view.save and not view.delete and not view.load);goBack()
        layout.name='Extra';seed(2);tick(24)
        assert(find('Extra') and lists==2 and listRefreshes==1)
        pt=true;tick();assert(select(2,find('Practice3')).map:find('inválido') and lists==2)
    ''',
    'preview uses native step order, editor trigger order and actual target': '''
        local rule=layout.bots[1].settings
        rule.trigger=2;rule.triggerSlot=1
        rule.steps={{kind='action',action_slot=2,target_kind='core'},
            {kind='action',action_slot=3,target_kind='point',point={x=-120,y=480,z=90}},
            {kind='action',action_slot=4,target_kind='participant',target_token='self'}}
        seed(1);open()
        assert(view.detail:find('When I use Primary  + 250 ms',1,true))
        assert(view.detail:find('Secondary → Core') and view.detail:find('Primary → (-120, 480)',1,true))
        assert(view.detail:find('Special → Me') and view.detail:find('(-150, 25)',1,true))
        rule.trigger=4;rule.reactionMs=0;rule.delay=0;layout.name='Alternative';seed(2);goBack();tick(24);searchFor('Alternative');tick(35)
        assert(view.detail:find('150 ms before Core leaves range of Secondary'))
        pt=true;tick(24);assert(view.detail:find('150 ms antes do Núcleo sair do alcance de Secundária'))
        assert(view.detail:find('Secundária → Núcleo') and view.detail:find('Especial → Eu'))
    ''',
    'long scripts have a bounded preview that never truncates the loaded steps': '''
        local rule=layout.bots[1].settings
        rule.trigger=1
        for i=4,1024 do rule.steps[i]={kind='wait',seconds=.1}end
        loading()
        assert(view.detail:find('Start  + 250 ms',1,true) and view.detail:find('+1018 more',1,true))
        assert(#view.detail<500 and #spawned[1].settings.steps==1024)
    ''',
    'empty rosters and invalid names never write': '''
        open();capture={};tick(20);assert(view.note:find('Add a bot'))
        capture=nil;input='test/file';tick(20);assert(writes==0 and view.note:find('48'))
    ''',
    'only a committed local save captures Retry and leaves the field paused': '''
        open();input='Keep';tick(20)
        assert(saves==1 and sc.saved and sc.canRetry and view.note=='Setup saved. Retry point updated.',logged)
        assert(sc.paused and ctx.setupHeld and loads==0 and w.ActiveKind==8)
        assert(publish().name=='Keep' and saves==1)
        input='Replace';tick(20);assert(saves==1 and view.confirm=='Replace')
        goBack();goBack();assert(saves==1 and saved(newId).name=='Keep')
        tick(35);input='Replace';tick(20);tick(31)
        assert(saves==2 and saved(newId).name=='Replace' and sc.canRetry and sc.paused)
        for i=1,100 do tick()end;assert(saves==2 and not logged)
    ''',
    'capture refusal preserves the committed slot, logs the reason and does not claim Retry succeeded': '''
        open();input='Safe';refuseSave='pending cast';tick(20)
        assert(saves==1 and writes==1 and saved(newId).name=='Safe' and not sc.canRetry and sc.paused)
        assert(view.note=='Lineup saved. Start to update Retry.' and logged:find('pending cast',1,true))
        assert(view.title=='Safe' and view.load and view.export and w.ActiveKind==8)
    ''',
    'capture exception is localized independently from file success and preserves old Retry': '''
        pt=true;sc.saved=true;sc.canRetry=true;open();input='Novo';failSave='private.lua:7: transient';tick(20)
        assert(saves==1 and saved(newId).name=='Novo' and sc.canRetry and sc.saved and sc.paused)
        assert(view.note=='Formação salva. Inicie para atualizar o ponto de repetição.' and logged:find(failSave,1,true))
        assert(not view.note:find('private') and view.load and view.export)
    ''',
    'failed slot write never touches a live Retry point': '''
        sc.saved=true;sc.canRetry=true;open();writeFailure=true;input='No file';tick(20)
        assert(writes==1 and saves==0 and not saved(1) and sc.saved and sc.canRetry and view.note:find('access'))
    ''',
    'overwrite confirmation depends on name generation and deadline': '''
        seed(1);open();input='B';tick(20);assert(view.confirm=='Replace' and writes==0)
        input='C';tick(31);assert(writes==0 and view.cancel);clock=115;tick();assert(not view.cancel)
        tick(20);tick(20);assert(writes==0);tick(34);tick(31);assert(writes==0)
        input='D';tick(20);generation=generation+1;tick(31);assert(writes==0)
        tick(31);assert(saved(1).name=='D')
    ''',
    'changed bytes between clicks cancel pending replacement': '''
        seed(1);open();input='C';tick(20);layout.name='External';seed(1);tick(31)
        assert(view.note:find('changed') and view.title=='External' and writes==0 and saved(1).name=='External')
    ''',
    'last moment write conflict refreshes preview': '''
        seed(1);open();input='A';writeRace=function(n)layout.name='B';seed(n)end;tick(20);tick(31)
        assert(saves==0 and view.note:find('changed') and view.title=='B' and saved(1).name=='B')
    ''',
    'share copy and preview without files, save independently, search creator after refresh': '''
        seed(1);open();local shared=publish()
        assert(shared.name==layout.name and not saved(5) and not saved(4) and writes==0)
        tick(19);local payload,id=take('copy');assert(payload==mockCode and not view.copy)
        reply(id,'',mockCode,'');assert(view.copy and view.note=='Code copied.')
        goBack();receive(codec.portable(shared))
        assert(view.load and view.save and not view.export and not view.rename and not view.delete)
        assert(view.author=='by Déa/雪' and writes==0 and saves==0)
        tick(22);tick(33);tick(24);assert(view.slot==4 and not view.cancel);noRequest()
        capture={bot('Different',25)};input='Community';tick(20)
        assert(writes==1 and saved(newId).name=='Community' and #saved(newId).bots==2)
        assert(saves==0 and view.delete and view.rename and view.load and saved(newId).creator=='Déa/雪')
        assert(not codec.portable(saved(newId)):find('Déa'))
        input='Renamed';tick(32);goBack();tick(24);searchFor('dea 雪')
        assert(#library.rows==1 and library.rows[1].name=='Renamed' and library.rows[1].stats:find('Déa'))
        tick(35);assert(view.author=='by Déa/雪' and not publish().creator)
    ''',
    'consent, expiry, external edit and cancellation never upload': '''
        readyBridge();seed(1);open();tick(22)
        assert(view.confirm=='Share' and view.note:find('bot names'));noRequest()
        tick(34);tick(31);noRequest()
        tick(22);clock=clock+13;tick(31);noRequest()
        tick(22);layout.name='Edit';seed(1);tick(31);noRequest()
        assert(view.title=='Edit' and not view.cancel)
    ''',
    'ordinary search, malformed codes and superseded responses stay local': '''
        readyBridge();seed(1);libraryOpen()
        for _,q in ipairs({'OS-','OS-1AAA-AAA0','OS-AAAA-AAAAx','my OS-AAAA-AAAA','player name'})do searchFor(q);noRequest()end
        searchFor(mockCode);local _,id=take('get');searchFor('series')
        reply(id,codec.portable(layout));assert(w.OverlayBrowsing and #library.rows==1)
        searchFor(mockCode);local _,current=take('get');assert(current~=id);tick();assert(w.OverlayBrowsing)
        reply(current,codec.portable(layout),'OS-AAAA-AAAA');assert(w.OverlayBrowsing and library.empty:find('invalid'))
        tick(24);local _,retry=take('get');reply(retry,codec.portable(layout))
        assert(view.slot==4 and not saved(4) and writes==0)
    ''',
    'timeouts and missing records do not block local access, copy failure leaves code selectable': '''
        seed(1);libraryOpen();searchFor(mockCode);assert(library.empty:find('unavailable'))
        readyBridge();tick(24);local _,id=take('get')
        reply(id,'','','','missing');assert(library.empty:find('not found'))
        tick(24);take('get');clock=clock+13;tick();assert(library.empty:find('timed out'))
        searchFor('');tick(35);publish();tick(19);local _,c=take('copy')
        reply(c,'','','','clipboard');assert(view.code==mockCode and view.copy and view.note:find('manually'))
    ''',
    'wrong creator and local-only headers cannot enter via remote preview': '''
        libraryOpen();readyBridge();searchFor(mockCode);local _,id=take('get')
        reply(id,codec.portable(layout),mockCode,'Bad'..string.char(9)..'name')
        assert(w.OverlayBrowsing and library.empty:find('invalid'))
        tick(24);local _,again=take('get')
        reply(again,'OSPlusOrigin'..string.char(9)..'Forged'..string.char(10)..codec.portable(layout))
        assert(w.OverlayBrowsing and writes==0 and not saved(4))
    ''',
    'new setup during lookup ignores late replies and returns to usable library': '''
        seed(1);readyBridge();libraryOpen();searchFor(mockCode)
        local _,id=take('get');tick(18);assert(view.slot==0)
        goBack();reply(id,codec.portable(layout))
        assert(w.OverlayBrowsing and #library.rows==1 and library.empty=='')
    ''',
    'pending upload never overrides a different selection': '''
        readyBridge();seed(1);open();tick(22);tick(31);local _,id=take('share')
        goBack();tick(18);reply(id);assert(view.slot==0 and view.code=='' and not view.copy)
    ''',
    'corrupt files are never loaded or replaced': '''
        put(1,'unsafe');open();assert(not view.save and not view.load and not view.export and not view.delete)
        tick(21);tick(20);tick(22);tick(33);tick(31);assert(writes==0 and loads==0)
        seed(2);put(5,'future');goBack();tick(24);searchFor('Séries');tick(35);tick(22);assert(writes==0)
    ''',
    'language handoff reuses saved preview and keeps draft name': '''
        seed(1);open();local before=reads;input='My changes'
        assert(view.a=='Update')
        pt=true;tick();assert(view.a=='Atualizar' and reads==before and input=='My changes')
        pt=false;tick();assert(view.a=='Update' and reads==before and input=='My changes')
    ''',
    'different map without travel access or unknown character blocks loading': '''
        layout.map='GTD_DemonDais';seed(1);open();tick(21)
        assert(not view.load and view.note:find('In Set up, change the map to Demon Dais',1,true) and loads==0)
        layout.map=ctx.mapId;layout.bots[2].characterId='CD_Unknown';seed(1);tick(24);tick(21)
        assert(not view.load and loads==0)
    ''',
    'new bots spawn serially and resume only the editor': '''
        loading();assert(replacing);tick(23);tick(22);assert(#spawned==1 and writes==0 and not replacing)
        ctx.canManageShared=true;ctx.setupHeld=true;assert(tick() and #spawned==1)
        complete('a');assert(tick() and #spawned==2 and not applied.a,logged)
        complete('b');assert(not tick() and w.ActiveKind==6 and sc.paused and not view.busy and not replacing and finished==1,logged)
        assert(spawned[1].settings.steps[2].seconds==.3 and spawned[2].point.x==100)
    ''',
    'final native verification failure remains visible': '''
        loading();complete('a');tick();complete('b');drift=true
        assert(not tick() and w.ActiveKind==8 and finished==1 and view.note~='' and not view.busy)
        assert(not sc.saved and not replacing)
    ''',
    'reuses exact names for identical bots in reverse order': '''
        seed(1);add('b',layout.bots[2]);add('a',layout.bots[1]);open();tick(21)
        assert(loads==0 and view.confirm=='Replace lineup' and not replacing);tick(31)
        assert(applied.a.point.x==-150 and applied.b.point.x==100 and #spawned==0 and sc.paused and replacing and finished==1,logged)
    ''',
    'existing and missing bots coordinated with no duplicate writes': '''
        add('b',bot('Other'));seed(1);open();tick(21);tick(31)
        assert(applied.b.name=='Left' and spawned[1].name=='Right',logged)
        complete('a');tick();assert(w.ActiveKind==6 and loads==1 and not applied.a,logged)
    ''',
    'production Setup swaps Octavia for X only after confirmation and native acknowledgment': '''
        ctx.presetLabel=function(id)return id end
        layout.bots={bot('X',25,2,'CD_X')}
        seed(1);add('oct',bot('Octavia',0,2,'CD_Octavia'))
        setupPage();dispatch(15);dispatch(35);dispatch(21)
        assert(view.confirm=='Replace lineup' and view.cancel and loads==0 and #removed==0)
        dispatch(31);assert(view.busy and removed[1]=='oct' and #spawned==0 and loads==1,logged)
        dispatch(21);assert(#removed==1 and #spawned==0)
        retire();dispatch();assert(#spawned==1 and spawned[1].characterId=='CD_X',logged)
        complete('new');dispatch()
        assert(w.ActiveKind==6 and finished==1 and #ss.roster==2 and sc.paused and not view.busy,logged)
    ''',
    'full lineup replacement never needs a seventh slot and ignores human team members': '''
        ss.canSpawnBots=false;table.insert(ss.roster,{token='friend',isBot=false,team=2,characterId='CD_FlexibleBrawler'})
        for i=1,6 do add('old'..i,bot(nil,i,1));layout.bots[i]=bot('New'..i,100*i,2) end
        seed(1);open();tick(21);assert(tick(31) and #removed==1)
        for i=1,6 do assert(removed[i]=='old'..i and #spawned==0);retire();ss.canSpawnBots=true;assert(tick(),logged) end
        for i=1,6 do assert(#spawned==i);complete('new'..i);tick() end
        assert(#removed==6 and ss.roster[2].token=='friend' and finished==1 and sc.paused,logged)
    ''',
    'reuse names, remove extras only and avoid respawning matches': '''
        add('a',layout.bots[1]);add('b',layout.bots[2]);add('c',bot('Other',0,2))
        seed(1);open();tick(21);assert(tick(31) and #removed==1 and removed[1]=='c')
        retire();tick();assert(finished==1 and applied.a and applied.b and #spawned==0,logged)
    ''',
    'cancel language change back and new selection disarm replacement': '''
        seed(1);add('x',bot('Other',0,1));open();tick(21);tick(34)
        assert(view.b=='Load' and view.c=='Share' and writes==0)
        tick(21);pt=true;tick(31);assert(view.b=='Carregar' and writes==0)
        tick(21);assert(view.cancel and view.confirm=='Substituir bots');goBack();goBack();assert(w.OverlayBrowsing)
        tick(35);tick(31);tick(21);clock=113;tick();assert(not view.cancel)
        assert(loads==0 and writes==0 and #removed==0 and #ss.roster==2)
    ''',
    'bot mid-cast blocks entire replacement before any removal or checkpoint reset': '''
        add('a',bot(nil,25,1));add('b',bot(nil,40,1));seed(1);sc.saved=true;open();tick(21)
        casting='b';tick(31)
        assert(loads==0 and sc.saved and #removed==0 and not view.busy and view.note:find('cast'),logged)
    ''',
    'file or roster changes cannot approve a previous destructive prompt': '''
        add('a',bot(nil,25,1));seed(1);open();tick(21)
        layout.name='Edited';seed(1);tick(31);assert(view.note:find('changed') and loads==0)
        tick(21);ss.roster[2]=nil;tick(31)
        assert(loads==0 and #removed==0 and #spawned==0 and view.confirm=='Replace lineup')
    ''',
    'wrong removal or failure never advances the next queued mutation': '''
        seed(1);add('a',bot(nil,0,1));add('b',bot(nil,100,1));open();tick(21);tick(31)
        retire('b');tick();assert(#removed==1 and #spawned==0 and not view.busy and w.ActiveKind==8 and view.note~='')
    ''',
    'failed second removal reports partial progress without retrying or starting': '''
        seed(1);add('a',bot(nil,0,1));add('b',bot(nil,100,1));open();tick(21);tick(31)
        retire();tick();clock=108;tick();retire();tick()
        assert(view.note:find('1 removed') and view.note:find('timed out') and #removed==2 and #spawned==0 and sc.paused)
    ''',
    'invalid removal receipt stops immediately': '''
        seed(1);add('a',bot(nil,0,1));badReceipt=true;open();tick(21);tick(31)
        assert(#removed==1 and #spawned==0 and not view.busy and finished==0 and w.ActiveKind==8,logged)
    ''',
    'v3 previews, saves, shares and loads aimed Core after the final acknowledged bot': '''
        cards();sc.coreSpeed=1500;sc.corePositioned=true;sc.coreX=555;sc.coreY=-501
        sc.coreAimed=true;sc.coreAimX=20;sc.coreAimY=30
        open();tick(20);assert(preview.map:find('Core 1500') and saved(newId).core.x==555,logged)
        local shared=publish();assert(shared.core.aimX==20)
        goBack();receive(codec.portable(shared));tick(21);assert(view.confirm=='Replace lineup' and validatedCore and not loadedCore)
        tick(31);complete('a');tick();assert(not loadedCore);complete('b');tick()
        assert(loadedCore.speed==1500 and loadedCore.aimY==30 and loadedCore.y==-501 and finished==1,logged)
    ''',
    'v3 stationary reset expressly confirmed and legacy v1 leaves Core alone': '''
        sc.coreSpeed=1300;layout.core={speed=0};layout.name='Aimed';seed(1);layout.name='Legacy'
        layout.core=nil;seed(2);libraryOpen();for i,r in ipairs(library.rows)do if r.name=='Aimed' then tick(34+i)end end;tick(21);assert(view.confirm=='Replace lineup' and loads==0)
        tick(31);complete('a');tick();complete('b');tick();assert(loadedCore.speed==0)
        loadedCore=nil;validatedCore=nil;libraryOpen();searchFor('Legacy');tick(35);tick(21);tick(31)
        assert(not loadedCore and not validatedCore and finished==2)
    ''',
    'Core placement preflight blocks destructive load and late failure never claims ready': '''
        layout.core={speed=3000};seed(1);add('a',layout.bots[1]);add('b',layout.bots[2])
        sc.saved=true;open();blockedCore=true;tick(21)
        assert(loads==0 and #removed==0 and sc.saved and view.note:find('Blocked'),logged)
        blockedCore=false;tick(21);coreFail=true;tick(31)
        assert(w.ActiveKind==8 and view.note:find('Core') and not loadedCore and finished==1,logged)
    ''',
    'a library map switch ends the current Setup tick before any old-world roster reads': '''
        setupPage();ctx.canMap=true;layout.map='GTD_DemonDais';seed(1)
        p.chooseMap=function(id,rev,preview)
            assert(id==layout.map and rev==10 and preview.slot==1)
            p.scenarioGeneration=function()error('old world was already sealed')end
            nextPreview=preview;preview.map=id;preview.revision=rev
            return {}
        end
        dispatch(15);dispatch(35)
        assert(dispatch(21)=='mapTravel' and nextPreview and loads==0)
        arrive();dispatch();assert(view.load and view.title==layout.name and not nextPreview and loads==0)
    ''',
    'host switches maps once and the destination preview waits for a fresh Load': '''
        differentMap();assert(view.load and view.b=='Switch map')
        tick(21);assert(switches==1 and nextPreview.slot==1 and loads==0 and #spawned==0)
        arrive();dispatch()
        assert(w.IsOpen and w.ActiveKind==8 and w.OverlayCanBack and view.load and view.b=='Load')
        assert(view.title==layout.name and not view.cancel and not nextPreview and sc.paused)
        dispatch(31);assert(loads==0 and #spawned==0)
        dispatch(21);assert(loads==1 and #spawned==1,logged)
    ''',
    'shared code travels without a second fetch, save, or silent lineup replacement': '''
        pt=true;differentMap(true);add('old',layout.bots[1])
        assert(view.load and view.b=='Trocar mapa')
        sc.saved=true;tick(21)
        assert(view.cancel and view.confirm=='Trocar mapa' and view.note:find('Repetir') and switches==0)
        tick(34);assert(not view.cancel and switches==0 and sc.saved)
        tick(21);tick(31);assert(switches==1 and nextPreview.slot==4)
        arrive();dispatch();dispatch()
        assert(view.load and view.slot==4 and view.b=='Carregar' and view.author=='por Déa/雪')
        assert(view.a=='Salvar cópia' and not view.cancel and writes==0 and loads==0)
        noRequest();dispatch(21);assert(view.confirm=='Substituir bots' and loads==0 and #removed==0)
    ''',
    'a stale confirmation or lost map permission cannot send travel': '''
        differentMap();sc.saved=true;tick(21)
        generation=2;tick(31);assert(switches==0 and view.cancel)
        ctx.canMap=false;tick(31);assert(not view.load and not view.cancel and switches==0)
        ctx.canMap=true;tick();assert(view.load)
        tick(31);tick(21,false,9);assert(switches==0)
        tick(21);clock=115;tick(31);assert(not view.cancel and switches==0)
    ''',
    'a failed map switch retains the preview and does not retry itself': '''
        differentMap();travelRejected=true;tick(21);tick();tick()
        assert(switches==1 and not nextPreview and view.load and view.note:find('Could not switch'))
        assert(w.IsOpen and w.ActiveKind==8 and loads==0 and writes==0)
    ''',
    'local setup changed in transit returns to the library with a warning': '''
        differentMap();tick(21);put(1,'changed file')
        arrive();dispatch();assert(w.OverlayBrowsing and library.note~='' and loads==0)
    ''',
    'Back from a returned preview reaches the library with no load': '''
        differentMap();tick(21);arrive();dispatch()
        w.OverlayBackKind=8;dispatch(28)
        assert(w.IsOpen and w.ActiveKind==8 and w.OverlayBrowsing and not nextPreview and loads==0)
    ''',
    **{'map preview does not steal focus or load after '+reason: '''
        differentMap(true);tick(21);arrive()
        '''+change+'''
        dispatch();dispatch()
        assert(not nextPreview and not w.IsOpen and loads==0 and #spawned==0)
    ''' for reason,change in {
        'a revision change':'nextPreview.revision=9',
        'the wrong destination':"ctx.mapId='GTD_AhtenCity'",
        'a lost pause':'ctx.setupHeld=false',
        'a lost host':'ctx.host=false',
        'a malformed setup':"nextPreview.bytes='invalid'",
        'a new input':'w.PendingBusy=true',
        'native UI':'controller:tick(ctx,w,true,false)',
    }.items()},
    'old Retry requires explicit confirmation even with zero active bots': '''
        seed(1);sc.saved=true;open();tick(21);assert(view.note:find('Retry') and sc.saved and loads==0)
        tick(31);assert(not sc.saved and loads==1)
    ''',
    'rule edits and participant changes cancel previous confirmation': '''
        seed(1);add('a',layout.bots[1]);open();tick(21);generation=3;tick(31)
        add('b',layout.bots[2]);tick(31);assert(loads==0);tick(31);assert(loads==1)
    ''',
    'blocked position preflight leaves manual Retry untouched': '''
        seed(1);sc.saved=true;blockedSpot=true;open();tick(21)
        assert(view.note:find('Blocked') and sc.saved and loads==0)
    ''',
    'partial error reports progress instead of claiming success': '''
        seed(1);add('a',layout.bots[1]);add('b',layout.bots[2]);failToken='b';open();tick(21);tick(31)
        assert(applied.a and not applied.b and view.note:find('1/2') and not view.busy and w.ActiveKind==8)
    ''',
    'delayed spawn times out without repeating or starting': '''
        loading();clock=155;assert(not tick());assert(not view.busy and view.note:find('timed out'))
        complete('a');tick();assert(#spawned==1 and w.ActiveKind==8 and sc.paused)
    ''',
    **{f'pending work stops on {event}': f'''
        loading();complete('a');{code};assert(not tick())
        assert(#spawned==1 and not view.busy and sc.paused)
    ''' for event,code in {
        'ownership loss':'ctx.host=false','world change':'ctx.world={GetAddress=function()return 900 end}',
        'map change':"ctx.mapId='GTD_DemonDais'",'closed page':'w.IsOpen=false','navigation':'w.ActiveKind=6',
        'wrong token':"ss.newBotToken='self'",'failed spawn':"ss.status='Not ready'",
        'old participant change':'ss.roster[1].team=2','manual addition':"add('c',bot('Extra'))",
    }.items()},
}
results = []
for name, case in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    with tempfile.TemporaryDirectory(prefix='osplus-preset-ui-') as directory:
        lua.globals().TMP = directory
        lua.globals().codec = lua.execute(CODEC.read_text(encoding='utf-8-sig'))
        lua.execute(HARNESS)
        lua.globals().package.loaded.practice_setup_share=lua.execute((SCRIPTS/'practice_setup_share.lua').read_text(encoding='utf8'))
        lua.globals().setup = lua.execute((SCRIPTS / 'practice_setup_ui.lua').read_text(encoding='utf-8-sig'))
        lua.globals().controllerModule = lua.execute(SOURCE.read_text(encoding='utf-8-sig'))
        lua.execute('package.loaded.practice_preset_ui=controllerModule; ui=controllerModule.new()')
        try:
            lua.execute(case)
            results.append({'name': name, 'passed': True})
        except Exception as exc:
            results.append({'name': name, 'passed': False, 'error': str(exc)})
receipt = {'source': str(SOURCE), 'sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
           'passed': sum(r['passed'] for r in results), 'total': len(results), 'cases': results}
print(json.dumps(receipt, indent=2))
sys.exit(0 if receipt['passed'] == receipt['total'] else 1)
