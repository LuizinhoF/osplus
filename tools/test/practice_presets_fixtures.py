"""Round-trip the shipping Practice layout codec with temporary files and Lua 5.4."""
from pathlib import Path
import hashlib
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE = ROOT / 'mod/OSPlus/scripts/practice_presets.lua'
SETUP = r'''
INDEX=TMP..'/PracticeLibrary.tsv'
function slot(n) return TMP..'/'..assert(M.filename(n)) end
function put(path,raw)
    local f=assert(io.open(path,'wb'));assert(f:write(raw));assert(f:close())
end
function get(path)
    local f=assert(io.open(path,'rb'));local raw=assert(f:read('a'));assert(f:close());return raw
end
function same(a,b)
    if type(a)=='number' and type(b)=='number' then assert(math.abs(a-b)<1e-14);return end
    if type(a)~='table' then assert(a==b,tostring(a)..' vs '..tostring(b));return end
    assert(type(b)=='table')
    for k,v in pairs(a) do same(v,b[k]) end
    for k in pairs(b) do assert(a[k]~=nil,'unexpected '..tostring(k))end
end
function point(x) return {x=x or -232.455849032105,y=2.5e-7,z=0} end
function demo()
    local rule={trigger=3,triggerSlot=1,actionSlot=2,target=1,
        reactionMs=250,delay=.25,exitLeadMs=150,
        steps={{kind='action',action_slot=1,target_kind='participant',target_token='self'},
            {kind='wait',seconds=.3},{kind='move',point=point(100.25)},
            {kind='action',action_slot=3,target_kind='core'},
            {kind='action',action_slot=4,target_kind='point',point=point(111.935)}}}
    local first={characterId='CD_NimbleBlaster',team=2,level=3,point=point(),yaw=-120.3,name='Drek’ar № 1',settings=rule}
    local second={characterId='CD_NimbleBlaster',team=1,level=0,point=point(122.99),yaw=0}
    return {name='Dois ângulos ⚽',map='GTD_AhtenCity',bots={first,second}}
end
layout=demo();bot=layout.bots[1];rule=bot.settings;steps=rule.steps
function roundtrip(index,data)
    assert(M.validate(data));assert(M.write(index,data,TMP))
    local copy,err,raw=M.read(index,TMP);assert(copy and not err and raw==get(slot(index)))
    same(data,copy);return raw
end
function rejected(expected,index)
    local data,err,bytes=M.read(index or 4,TMP);assert(not data and err==(expected or 'invalid') and not bytes,tostring(err))
end
function invalid()
    local ok,err=M.validate(layout);assert(not ok and err=='invalid')
    local saved,errorCode=M.write(1,layout,TMP);assert(not saved and errorCode=='invalid')
    assert(not io.open(slot(1),'rb'))
end
function faulty(code)
    assert(M.write(1,layout,TMP))
    local old=get(slot(1));layout.name='Replacement'
    local rename,open,remove=os.rename,io.open,os.remove
    code(rename,open,remove)
    local ok,err=M.write(1,layout,TMP)
    os.rename,io.open,os.remove=rename,open,remove
    assert(not ok and err=='io',tostring(err))
    local fallback,_,bytes=M.read(1,TMP)
    assert(fallback and bytes==old)
end
'''
CASES = {
    'legacy local names are unchanged and import is read only': '''
        for i,n in ipairs({'Practice1','Practice2','Practice3','Import','Export'}) do
            assert(M.filename(i)==n..'.ospractice');rejected('missing',i)
        end
        put(slot(4),'existing data')
        local ok,e=M.write(4,layout,TMP);assert(not ok and e=='invalid' and get(slot(4))=='existing data')
    ''',
    'invalid slot values and paths never resolve': r'''
        for _,i in ipairs({0,-1,2147483648,'1','../Export','X:\\file',1.5,math.huge,0/0,{},false}) do
            assert(not M.filename(i) and not M.read(i,TMP) and not M.write(i,layout,TMP))
        end
        assert(not M.filename(nil) and not M.read(nil,TMP) and not M.write(nil,layout,TMP))
        for _,folder in ipairs({'','bad\0name',true,{}}) do
            assert(not M.read(4,folder) and not M.write(1,layout,folder))
        end
    ''',
    'Windows, Proton and native profile paths use the matching OSPlus data root': r'''
        local vars={LOCALAPPDATA='C:\\Players\\Test\\AppData\\Local',XDG_DATA_HOME='/home/deck/data',HOME='/home/deck'}
        os.getenv=function(key)return vars[key]end
        assert(M.folder()==vars.LOCALAPPDATA..'/OSPlus/PartyPractice')
        vars.LOCALAPPDATA='C:\\users\\steamuser\\AppData\\Local'
        assert(M.folder()==vars.LOCALAPPDATA..'/OSPlus/PartyPractice')
        vars.LOCALAPPDATA=''
        assert(M.folder()=='/home/deck/data/OSPlus/PartyPractice')
        vars.LOCALAPPDATA=nil;vars.XDG_DATA_HOME='relative'
        assert(M.folder()=='/home/deck/.local/share/OSPlus/PartyPractice')
        vars.HOME=nil;assert(not M.folder() and not M.create(layout))
        for _,folder in ipairs({'','bad\0name',true,{}})do
            assert(not M.create(layout,folder) and select(2,M.list(folder))=='io')
        end
    ''',
    '120 setups browse without scanning their individual files':r'''
        local ids={}
        for n=1,120 do
            layout.name='Pivô de treino '..n
            ids[n]=assert(M.create(layout,TMP));assert(ids[n]==5+n)
            assert(M.filename(ids[n])=='Practice'..ids[n]..'.ospractice')
        end
        local open=io.open
        local reads=0
        io.open=function(file,mode)
            assert(mode=='rb')
            local fp,why,code=open(file,mode)
            if fp then assert(file==INDEX);reads=reads+1 end
            return fp,why,code
        end
        local rows,why=M.list(TMP)
        io.open=open
        assert(not why and #rows==120 and reads==1)
        for i,row in ipairs(rows)do
            assert(row.id==ids[121-i] and row.name=='Pivô de treino '..(121-i))
            assert(row.map==layout.map and row.steps==5 and #row.bots==2)
            assert(row.bots[1].characterId==bot.characterId and row.bots[1].team==2 and row.bots[1].level==3)
            assert(row.bots[1].steps==5 and not row.bots[1].settings and row.bots[2].steps==0)
        end
        local id=ids[44];local data,_,raw=M.read(id,TMP);data.name='Treino antigo'
        assert(M.write(id,data,TMP,raw));local latest=M.list(TMP)
        assert(#latest==120 and latest[1].id==id and latest[1].name==data.name)
        assert(latest[2].id==ids[120] and latest[1].modified>latest[2].modified)
        assert(not M.write(987,layout,TMP,false) and not M.write(id,layout,TMP))
    ''',
    'legacy discovery is read-only and never imports exchange files automatically': r'''
        local bytes=roundtrip(5,layout)
        put(slot(4),bytes);put(slot(1),bytes);put(slot(3)..'.bak',bytes)
        put(slot(2),'bad')
        local rename,remove,open=os.rename,os.remove,io.open
        os.rename=function()error('listed with rename')end
        os.remove=function()error('listed with remove')end
        io.open=function(path,mode)assert(mode=='rb');return open(path,mode)end
        local rows,err=M.list(TMP)
        os.rename,os.remove,io.open=rename,remove,open
        assert(not err and #rows==3 and rows[1].name==layout.name and rows[3].name==layout.name)
        assert(rows[2].error=='invalid' and not io.open(INDEX,'rb'))
        assert(M.create(layout,TMP)==6)
        assert(not M.delete(4,TMP,bytes) and not M.rename(5,'New title',TMP,bytes))
        assert(get(slot(4))==bytes and get(slot(5))==bytes and get(slot(1))==bytes and get(slot(2))=='bad')
    ''',
    'duplicate names, reactive metadata, rename and deletion preserve all other payloads':r'''
        rule.ai=2;rule.aiReactionMs=300;steps[3].overlap=true;bot.awakenings={'TD_Test'}
        layout.core={x=-5.25,y=50,speed=1200,aimX=100,aimY=90}
        local first=assert(M.create(layout,TMP));local second=assert(M.create(layout,TMP))
        local rows=M.list(TMP)
        assert(#rows==2 and rows[1].name==rows[2].name and rows[1].steps==0)
        assert(rows[1].bots[1].ai==2 and rows[1].bots[1].steps==0)
        local _,_,raw=M.read(first,TMP)
        assert(not M.rename(first,'bad/name',TMP,raw))
        assert(M.rename(first,'↗ defesa',TMP,raw))
        local data,_,fresh=M.read(first,TMP);layout.name='↗ defesa';same(layout,data)
        assert(M.list(TMP)[1].id==first)
        assert(not M.rename(first,'Outdated',TMP,raw)and not M.delete(first,TMP,raw))
        assert(not M.write(first,layout,TMP,raw))
        assert(M.delete(first,TMP,fresh))
        assert(get(slot(first)..'.deleted')==fresh and get(slot(first)..'.deleted.bak')==raw)
        rejected('missing',first);rows=M.list(TMP)
        assert(#rows==1 and rows[1].id==second and get(slot(second))==raw)
        assert(M.create(layout,TMP)==second+1)
    ''',
    'deleting a legacy primary or just its backup cannot resurrect it':r'''
        local old=roundtrip(1,layout);layout.name='new';local current=roundtrip(1,layout)
        put(slot(2)..'.bak',old)
        assert(M.delete(1,TMP,current)and M.delete(2,TMP,old))
        assert(#M.list(TMP)==0 and #M.list(TMP,true)==0)
        assert(get(slot(1)..'.deleted')==current and get(slot(2)..'.deleted')==old)
        assert(get(slot(1)..'.deleted.bak')==old)
    ''',
    'delete refuses race collisions and restores backup after interrupted final move':r'''
        local id=assert(M.create(layout,TMP));local old=get(slot(id))
        layout.name='New';assert(M.write(id,layout,TMP,old));local now=get(slot(id))
        local rename=os.rename
        os.rename=function(a,b)if a==slot(id)then return nil end return rename(a,b)end
        assert(not M.delete(id,TMP,now));os.rename=rename
        assert(get(slot(id))==now and get(slot(id)..'.bak')==old and #M.list(TMP)==1)
        put(slot(id)..'.deleted','prior recovery')
        assert(not M.delete(id,TMP,now) and get(slot(id)..'.deleted')=='prior recovery')
        assert(get(slot(id))==now and get(slot(id)..'.bak')==old)
    ''',
    'explicit refresh reads changed metadata and confirms never overwrite external edits':r'''
        local id=assert(M.create(layout,TMP));local before=get(slot(id))
        layout.name='Other process';local external=roundtrip(5,layout)
        put(slot(id),external)
        assert(M.list(TMP,true)[1].name==layout.name)
        assert(not M.rename(id,'Outdated',TMP,before))
        assert(not M.write(id,demo(),TMP,before))
        assert(not M.delete(id,TMP,before) and get(slot(id))==external)
        put(slot(id),'truncated')
        assert(M.list(TMP,true)[1].error=='invalid')
        assert(not M.write(id,layout,TMP,external)and get(slot(id))=='truncated')
    ''',
    'corrupt, large and missing catalog do not lose library entries or overwrite corrupt bytes':r'''
        local a=M.create(layout,TMP);local b=M.create(layout,TMP);local c=M.create(layout,TMP)
        assert(M.delete(b,TMP,get(slot(b))))
        local function check()
            local rows,why=M.list(TMP)
            assert(not why and #rows==2 and rows[1].id==c and rows[2].id==a)
        end
        assert(os.remove(INDEX)and os.remove(INDEX..'.bak'));check()
        local header='OSPlusLibrary\t1\t'..string.rep('9',4*1024*1024-40)
        put(INDEX,header)
        put(INDEX..'.bak','bad backup')
        put(INDEX..'.pending','bad stage')
        put(INDEX..'.invalid','another recovery')
        check();assert(get(INDEX)==header)
        assert(M.create(layout,TMP)==c+1 and #M.list(TMP)==3)
        assert(get(INDEX..'.invalid.1')==header and get(INDEX..'.invalid')=='another recovery')
        assert(get(INDEX..'.bak.invalid')=='bad backup'and get(INDEX..'.pending.invalid')=='bad stage')
    ''',
    'huge catalog id never causes a lookup for each nonexistent key':r'''
        put(INDEX,'OSPlusLibrary\t1\t2147483647\t2147483647\t0\nend\t5\t0\t0\n')
        local open,n=io.open,0
        io.open=function(...)n=n+1;assert(n<24);return open(...)end
        assert(#M.list(TMP,true)==0);io.open=open
        assert(M.create(layout,TMP)==6)
    ''',
    'interrupted catalog promotion retains saved bytes, recoverable list and stable IDs':r'''
        local id=assert(M.create(layout,TMP));local previous=get(slot(id))
        local rename=os.rename
        os.rename=function(a,b)if b==INDEX then return nil end return rename(a,b)end
        layout.name='Visible after interruption'
        assert(M.create(layout,TMP)==id+1)
        os.rename=rename
        local rows=M.list(TMP);assert(#rows==2 and rows[1].name==layout.name and rows[2].id==id)
        assert(get(slot(id))==previous and get(INDEX..'.pending'))
        assert(M.create(layout,TMP)==id+2 and not io.open(INDEX..'.pending','rb'))
        assert(#M.list(TMP)==3)
    ''',
    'interrupted creation stages reserve keys without resurrecting partial writes':r'''
        put(slot(6)..'.pending','partial')
        put(slot(7)..'.pending','other')
        local id=assert(M.create(layout,TMP));assert(id==8)
        assert(get(slot(6)..'.pending')=='partial' and get(slot(7)..'.pending')=='other')
        assert(#M.list(TMP)==1 and M.list(TMP,true)[1].id==8)
        assert(os.remove(INDEX))
        assert(M.list(TMP)[1].id==8)
        assert(M.create(layout,TMP)==9)
    ''',
    'refresh can recover a damaged index missing rows without reviving deleted payloads':r'''
        for i=6,9 do assert(M.create(layout,TMP)==i)end
        assert(M.delete(7,TMP,get(slot(7))))
        put(INDEX,'OSPlusLibrary\t1\t9\t5\t0\n')
        local rows,err=M.list(TMP,true)
        assert(not err and #rows==3 and rows[1].id==9 and rows[2].id==8 and rows[3].id==6)
        put(INDEX,'OSPlusLibrary\t1\t9\t5\t0\nend\t9\t5\t0\n')
        rows,err=M.list(TMP,true)
        assert(not err and #rows==3 and rows[1].id==6 and rows[2].id==8 and rows[3].id==9)
        assert(M.rename(8,'Recovered',TMP,get(slot(8))))
        assert(M.list(TMP)[1].name=='Recovered')
    ''',
    'read access failure blocks updating the catalog but keeps older data available': r'''
        assert(M.create(layout,TMP))
        local open=io.open
        io.open=function(path,mode)
            if path==INDEX then return nil,'denied',13 end
            return open(path,mode)
        end
        local rows,warning=M.list(TMP)
        assert(warning=='io' and #rows==1 and rows[1].name==layout.name)
        local id,err=M.create(layout,TMP)
        assert(not id and err=='io')
        io.open=open
        assert(#M.list(TMP)==1 and not open(slot(7),'rb'))
    ''',
    'optimistic catalog check does not destroy a newer committed index':r'''
        local first=assert(M.create(layout,TMP));local raw=get(INDEX)
        local second=assert(M.create(layout,TMP));local newer=get(INDEX)
        put(INDEX,raw)
        local open=io.open
        io.open=function(path,mode)
            if path==INDEX..'.pending'and mode=='wb'then put(INDEX,newer)end
            return open(path,mode)
        end
        local id,why=M.create(layout,TMP)
        io.open=open
        assert(not id and why=='changed'and get(INDEX)==newer)
        assert(#M.list(TMP)==2 and not io.open(slot(second+1),'rb'))
    ''',
    'catalog is portable for Windows and native floating integer representations':r'''
        layout.name=string.rep('練',48);layout.map='GTD_'..string.rep('Z',124)
        layout.bots={}
        for i=1,6 do
            local row=demo().bots[1]
            row.characterId='CD_'..string.rep('A',77)
            row.team=1.0;row.level=99.0;row.settings.ai=3.0
            layout.bots[i]=row
        end
        assert(M.create(layout,TMP)==6)
        local idx=get(INDEX);assert(not idx:find('99.0',1,true))
        local rows,err=M.list(TMP)
        assert(not err and #rows==1 and #rows[1].bots==6 and rows[1].name==layout.name)
        assert(M.rename(6.0,'This works',TMP,get(slot(6))))
        assert(M.list(TMP)[1].name=='This works'and not io.open(INDEX..'.invalid','rb'))
    ''',
    'Windows style refuse-overwrite rename succeeds with repeated metadata and file rotation':r'''
        local rename,open=os.rename,io.open
        os.rename=function(a,b)
            local f=open(b,'rb')
            if f then f:close();return nil end
            return rename(a,b)
        end
        local id=assert(M.create(layout,TMP))
        for i=1,4 do
            assert(M.rename(id,'Rotate '..i,TMP,get(slot(id))))
            assert(M.list(TMP)[1].name=='Rotate '..i and get(INDEX..'.bak'))
        end
        assert(M.delete(id,TMP,get(slot(id))) and #M.list(TMP)==0)
    ''',
    'all local slots and exported/imported copy preserve live settings': r'''
        local raw=roundtrip(1,layout)
        for _,i in ipairs({2,3,5}) do assert(roundtrip(i,layout)==raw)end
        put(slot(4),raw)
        local data,why,bytes=M.read(4,TMP);same(data,layout);assert(not why and bytes==raw)
        data.bots[1].settings.steps[1].action_slot=4
        same(layout,assert(M.read(4,TMP)))
        local windows=raw:gsub('\n','\r\n');put(slot(4),windows)
        local other,err,signature=M.read(4,TMP)
        assert(not err and signature==windows and signature~=raw);same(other,layout)
        put(slot(4),raw:sub(1,-2));same(layout,assert(M.read(4,TMP)))
    ''',
    'v3 retains optional origin, direction and speed with v2 actions and loadouts': r'''
        bot.awakenings={'TD_SizeIncrease'};rule.ai=1;steps[3].overlap=true
        for _,core in ipairs({{speed=0},{x=0,y=-3.125,speed=0},{aimX=2,aimY=3,speed=5},
            {x=-20000,y=20000,aimX=-100,aimY=-200,speed=3000}})do
            layout.core=core
            local raw=roundtrip(1,layout)
            assert(raw:find('OSPlusPractice\t3\n',1,true)==1)
            put(slot(4),raw);same(layout,assert(M.read(4,TMP)))
        end
        layout.core=nil;assert(roundtrip(1,layout):find('OSPlusPractice\t2\n',1,true)==1)
        assert(roundtrip(2,demo()):find('OSPlusPractice\t1\n',1,true)==1)
    ''',
    'v3 rejects malformed, nonfinite and out-of-bounds launch parameters': r'''
        for _,core in ipairs({false,{},'data',{speed=10,x=100},{speed=10,aimY=20},
            {speed=-1},{speed=3001},{speed=.25},{speed=0,x=0,y=0,aimX=1,aimY=0},
            {speed=0,x=0/0,y=0},{speed=0,x=20001,y=0},{speed=0,aimX=0,aimY=math.huge},
            {speed=0,asset='/Game/Test'},{speed=0,z=0}}) do layout.core=core;invalid() end
        layout.core={speed=1,x=0,y=0,aimX=3,aimY=3}
        local a=roundtrip(1,layout)
        for _,row in ipairs({'core\t0','core\t0\t-\t0\t5\t5','core\t0\t0\t0\t5\t-',
            'core\t0\t0\t0\t0\t0','core\t1\t0\t0\t100000\t3','core\t1\t0\t0\tNaN\t3',
            'core\t3001\t0\t0\t2\t2','core\t1\t0\t0\t2\t2\tunsafe','bot\t1\t0\t0\t2\t3'}) do
            put(slot(4),a:gsub('core\t[^\n]+',row));rejected()
        end
        put(slot(4),a:gsub('core\t[^\n]+\n',''));rejected()
        put(slot(4),a:gsub('OSPlusPractice\t3','OSPlusPractice\t2'));rejected()
    ''',
    'v2 preserves empty and missing loadouts, concurrent moves, and suspended scripts': r'''
        assert(roundtrip(1,layout):find('OSPlusPractice\t1\n',1,true))
        bot.awakenings={'TD_SizeIncrease','TD_PrimaryAbilityCooldownReduction'}
        steps[3].overlap=true;rule.ai=3;rule.aiReactionMs=175
        local raw=roundtrip(1,layout);assert(raw:find('OSPlusPractice\t2\n',1,true))
        put(slot(4),raw:gsub('TD_SizeIncrease','TD_PrimaryAbilityCooldownReduction'));rejected()
        put(slot(4),raw:gsub('behavior\t3','behavior\t4'));rejected()
        put(slot(4),raw:gsub('loadout\t2','loadout\t999'));rejected()
        layout.bots[2].awakenings={};rule.ai=0;steps[3].overlap=false;roundtrip(1,layout)
        rule.ai=2;rule.steps={};rule.aiReactionMs=0;roundtrip(1,layout)
    ''',
    'all triggers and editor timing boundaries round trip': '''
        for i=0,4 do
            rule.trigger=i
            rule.reactionMs=(i==0 or i==4)and 0 or 10000
            rule.delay=rule.reactionMs/1000
            rule.exitLeadMs=i==4 and 25 or 10000
            rule.triggerSlot=i%4
            steps[2].seconds=i==3 and 0 or 60
            layout.bots[1].point.x=i%2==0 and -20000 or 20000
            layout.bots[1].yaw=i%2==0 and -360 or 360
            layout.bots[2].level=100
            roundtrip(1,layout)
        end
    ''',
    'Unicode names and full allowed lengths remain intact': '''
        layout.name=string.rep('界',48);bot.name=string.rep('⭐',32)
        bot.characterId='CD_'..string.rep('A',77);layout.map='GTD_'..string.rep('0',124)
        roundtrip(3,layout)
    ''',
    'current copy and previous backup rotate without modifying neighbors': '''
        local a=roundtrip(1,layout);local second=roundtrip(2,layout);layout.name='next'
        local b=roundtrip(1,layout);assert(get(slot(1)..'.bak')==a)
        roundtrip(1,layout);assert(get(slot(1)..'.bak')==a)
        layout.name='third';roundtrip(1,layout);assert(get(slot(1)..'.bak')==b and get(slot(2))==second)
        assert(not io.open(slot(1)..'.pending','rb'))
    ''',
    'missing primary recovers backup except for explicit import': '''
        local a=roundtrip(1,layout);assert(os.rename(slot(1),slot(1)..'.bak'))
        local got,_,raw=M.read(1,TMP);same(got,layout);assert(raw==a)
        put(slot(4)..'.bak',raw);rejected('missing',4)
        layout.name='Saved again';roundtrip(1,layout);assert(get(slot(1)..'.bak')==a)
    ''',
    'confirmation checks absent and existing slots, including fallback': '''
        assert(M.write(1,layout,TMP,false))
        local first=get(slot(1))
        local ok,err=M.write(1,layout,TMP,false)
        assert(not ok and err=='changed')
        layout.name='Next'
        assert(M.write(1,layout,TMP,first))
        local next=get(slot(1))
        local ok,err=M.write(1,demo(),TMP,first)
        assert(not ok and err=='changed' and get(slot(1))==next and get(slot(1)..'.bak')==first)
        assert(os.remove(slot(1)))
        local ok,err=M.write(1,layout,TMP,false)
        assert(not ok and err=='changed' and not io.open(slot(1),'rb'))
        assert(M.write(1,layout,TMP,first) and get(slot(1))==next)
    ''',
    'external valid file arriving while staging cancels promotion': '''
        local external=roundtrip(3,layout)
        for i=1,2 do
            local expected=false
            if i==1 then layout.name='Original';expected=roundtrip(i,layout) end
            local open=io.open
            io.open=function(path,mode)
                if path==slot(i)..'.pending' and mode=='wb' then put(slot(i),external) end
                return open(path,mode)
            end
            layout.name='New'
            local ok,err=M.write(i,layout,TMP,expected)
            io.open=open
            assert(not ok and err=='changed' and get(slot(i))==external)
            assert(not io.open(slot(i)..'.pending','rb'))
        end
    ''',
    'corrupt or future format never overwrites original bytes': r'''
        for _,raw in ipairs({'','no','OSPlusPractice\t4\n','OSPlusPractice\t3\n','OSPlusPractice\t1\n'}) do
            put(slot(2),raw);local ok,err=M.write(2,layout,TMP)
            assert(not ok and err==(raw:find('\t4') and 'version' or 'invalid') and get(slot(2))==raw)
        end
    ''',
    'failure to preserve prior slot or stage never removes it': '''
        faulty(function() os.rename=function()return nil end end)
    ''',
    'failed promotion restores earlier primary': '''
        faulty(function(rename)
            os.rename=function(a,b) if a==slot(1)..'.pending' then return nil end return rename(a,b)end
        end)
        same(demo(),assert(M.read(1,TMP)));assert(get(slot(1)) and not io.open(slot(1)..'.pending','rb'))
    ''',
    'failed promotion and rollback still preserve previous readable backup': '''
        faulty(function(rename)
            os.rename=function(a,b) if b==slot(1) then return nil end return rename(a,b)end
        end)
        assert(not io.open(slot(1),'rb') and get(slot(1)..'.bak'))
    ''',
    'staging write unavailable does not touch current slot': '''
        faulty(function(_,open)
            io.open=function(path,mode)if mode=='wb' then return nil,'unavailable',13 end return open(path,mode) end
        end)
    ''',
    'stage byte mismatch never replaces primary': '''
        faulty(function(_,open)
            io.open=function(path,mode)
                local f=open(path,mode);if mode~='wb' then return f end
                return {write=function()return f:write('not the layout')end,close=function()return f:close()end}
            end
        end)
    ''',
    'post-rename readback mismatch restores primary': '''
        faulty(function(rename,open)
            local promoted=false
            os.rename=function(a,b)promoted=a==slot(1)..'.pending';return rename(a,b)end
            io.open=function(path,mode)
                if promoted and path==slot(1) then return nil,'denied',13 end
                return open(path,mode)
            end
        end)
    ''',
    'preexisting pending or malformed backup survives': '''
        for _,suffix in ipairs({'.pending','.bak'}) do
            faulty(function()put(slot(1)..suffix,'not our bytes')end)
            assert(get(slot(1)..suffix)=='not our bytes');os.remove(slot(1)..suffix)
            layout=demo()
        end
    ''',
    'denied read does not look missing': '''
        io.open=function()return nil,'denied',13 end;rejected('io',4)
    ''',
    'hostile oversized import ignored before parsing': '''
        put(slot(4),string.rep("x",512*1024+1));rejected()
    ''',
    'the same source repeated many times stays bounded': '''
        local rows={}
        for i=1,6 do
            rows[i]=demo().bots[1];local r=rows[i].settings
            for j=1,1024 do r.steps[j]={kind='wait',seconds=j/1000} end
        end
        layout.bots=rows;roundtrip(1,layout)
        local before=get(slot(1))
        for i=1,6 do
            for j=1,1024 do
                local n=-1.0000000000000012e-102
                rows[i].settings.steps[j]={kind='action',action_slot=3,target_kind='point',point={x=n,y=n,z=n}}
            end
        end
        assert(not M.write(1,layout,TMP) and before==get(slot(1)))
    ''',
    'strict arity, bounds and framing reject corrupt records': r'''
        local a=roundtrip(5,layout)
        local lines={}
        for line in a:gmatch('[^\n]+')do
            put(slot(4),table.concat(lines,'\n'));rejected()
            table.insert(lines,line)
        end
        for _,mutant in ipairs({a..'\n',a..'trailing',a:gsub('idle','idle\t0'),
            a:gsub('idle','idle\r\r'),a:gsub('OSPlusPractice','other'),a:gsub('\t1\n','\t1\t\n',1),
            a:gsub('bot\t','bot\t../',1),a:gsub('\tself','\tguest'),a:gsub('\tself','\tparticipant\tself'),
            a:gsub('\tcore','\tCore'),a:gsub('\tpoint','\tpoint\t0'),
            a:gsub('\t250\t','\t-1\t'),a:gsub('rule\t','rule\t2\t'),a:gsub('action\t1','action\t5'),
            a:gsub('\t5\n','\t1025\n'),a:gsub('idle','idle'..string.rep('a',600)),
            a:gsub('move\t','move\t0\t'),a:gsub('wait\t[^\n]+','wait\t1e999'),
            a:gsub('wait\t[^\n]+','wait\t0x1'),a:gsub('wait\t[^\n]+','wait\t-0.3'),
            a:gsub('wait\t[^\n]+','wait\t0\0'),a:gsub('wait\t[^\n]+','wait\t.5'),
            a:gsub('wait\t[^\n]+','wait\tNaN'),a:gsub('wait\t[^\n]+','wait\t0;os.exit()'),
            (a:gsub('\tGTD_AhtenCity','\tGTD_é'))}) do
            assert(mutant~=a);put(slot(4),mutant);rejected()
        end
    ''',
    'malformed version and future version are distinct': r'''
        put(slot(4),'OSPlusPractice\tX\n');rejected()
        put(slot(4),'OSPlusPractice\t4\n');rejected('version')
    ''',
    'structured data cannot trigger executable behavior': r'''
        SAFE=true
        put(slot(4),'SAFE=false;return {}');rejected();assert(SAFE)
        put(slot(4),roundtrip(5,layout):gsub('wait\t[^\n]+','wait\t(function() SAFE=false end)()'))
        rejected();assert(SAFE)
        bot.name='SAFE=false';roundtrip(5,layout);assert(SAFE)
    ''',
    **{f'reject {name}':code+';invalid()' for name,code in {
        'invalid wait overlap':'steps[2].overlap=true','string overlap':"steps[3].overlap='1'",
        'unknown behavior':'rule.ai=4','reaction out of bounds':'rule.aiReactionMs=1001',
        'non-id loadout':"bot.awakenings={'/Game/TD_Test'}",'duplicate loadout':"bot.awakenings={'TD_X','TD_X'}",
        'sparse loadout':"bot.awakenings={[2]='TD_X'}",
        'empty list':'layout.bots={}', 'unknown key':'layout.fileName="test"', 'sparse roster':'layout.bots[2]=nil;layout.bots[3]=bot',
        'too many bots':'for i=3,7 do layout.bots[i]=bot end', 'zero index':'layout.bots[0]=bot',
        'foreign table':'setmetatable(layout,{__index=function()error("no")end})',
        'garbage map':'layout.map="GTD_x/yy"', 'unlisted format':'layout.map="map:v1"',
        'path':'layout.name="../arena"', 'blank':'layout.name="   "', 'long name':'layout.name=string.rep("x",49)',
        'bad Unicode':'layout.name=string.char(255)', 'line break':'layout.name="\\r"',
        'bidi control':'layout.name=utf8.char(0x202E).."x"', 'escape':'layout.name=string.char(27)',
        'object reference':'bot.pawn={}', 'wrong character':'bot.characterId="../CD_X"', 'long bot name':'bot.name=string.rep("x",33)',
        'negative level':'bot.level=-1','high level':'bot.level=101','team':'bot.team=0','level fraction':'bot.level=2.5',
        'yaw':'bot.yaw=361','invalid point':'bot.point.y=false','point magnitude':'bot.point.z=20001','nan':'bot.point.x=0/0','infinity':'bot.point.x=math.huge',
        'metadata on point':'bot.point.world={}','excessive reaction':'rule.reactionMs=10001',
        'inconsistent reaction':'rule.delay=.3','exit lead too short':'rule.trigger=4;rule.delay=0;rule.reactionMs=0;rule.exitLeadMs=24',
        'exit additional delay':'rule.trigger=4','excessive lead':'rule.exitLeadMs=10001',
        'invalid trigger':'rule.trigger=5','invalid trigger slot':'rule.triggerSlot=4','invalid ability':'rule.actionSlot=4',
        'invalid legacy aim':'rule.target=3','no steps':'rule.steps={}','sparse steps':'rule.steps[2]=nil',
        'step cap':'for i=6,1025 do steps[i]=steps[1] end','step kind':'steps[2].kind="load"',
        'nonparticipant':'steps[1].target_token="guest"','missing self':'steps[1].target_token=nil',
        'wrong aim':'steps[1].target_kind="bot"', 'fifth slot':'steps[1].action_slot=5',
        'wrong step type':'steps[2].point=point()','step range':'steps[3].point.x=50000',
        'wait cap':'steps[2].seconds=61','command string':'steps[1].command="load"', 'non-scoped data':'steps[5].target_token="self"',
    }.items()},
}
results=[]
for name,case in CASES.items():
    lua=LuaRuntime(unpack_returned_tuples=True)
    with tempfile.TemporaryDirectory(prefix='osplus-preset-') as directory:
        lua.globals().TMP=directory
        lua.globals().M=lua.execute(SOURCE.read_text(encoding='utf-8-sig'))
        lua.execute(SETUP)
        try:
            lua.execute(case)
            results.append({'name':name,'passed':True})
        except Exception as exc:
            results.append({'name':name,'passed':False,'error':str(exc)})
receipt={'source':str(SOURCE),'sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'passed':sum(r['passed']for r in results),'total':len(results),'cases':results}
print(json.dumps(receipt,indent=2))
sys.exit(0 if receipt['passed']==receipt['total'] else 1)
