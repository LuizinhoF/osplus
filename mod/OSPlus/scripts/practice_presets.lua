-- Private Practice layout formats v1–v3. UTF-8, one tab-separated record per
-- line. Layout and bot counts determine every subsequent record, so an
-- incomplete file can never apply part of a drill. No game object references,
-- commands or filesystem paths cross this boundary. Session code checks the
-- current map, catalog membership, authority, roster and legal spawn points.
local M = {}
local MAX_BYTES, MAX_BOTS, MAX_STEPS = 512 * 1024, 6, 1024
local files = {
    "Practice1.ospractice", "Practice2.ospractice", "Practice3.ospractice",
    "Import.ospractice", "Export.ospractice",
}

local function finite(n, lo, hi)
    return type(n) == "number" and n >= lo and n <= hi
end
local function integer(n, lo, hi)
    return finite(n, lo, hi) and n % 1 == 0
end
local function fields(row, schema)
    if type(row) ~= "table" or getmetatable(row) ~= nil then return false end
    for k in pairs(row) do if not schema[k] then return false end end
    return true
end
local function list(rows, limit)
    if type(rows) ~= "table" or getmetatable(rows) ~= nil then return false end
    local count = 0
    for k in pairs(rows) do
        if not integer(k, 1, limit) then return false end
        count = count + 1
    end
    if count == 0 then return false end
    for i=1,count do if rows[i] == nil then return false end end
    return true
end
local function identifier(id, prefix, limit)
    return type(id) == "string" and #id <= limit and id:match("^"..prefix.."[A-Za-z0-9_]+$") ~= nil
end
local function displayName(value, limit)
    if type(value) ~= "string" or #value > limit*4 or not value:find("%S")
        or value:find("[%z\1-\31\127/\\]") then return false end
    local length = utf8.len(value)
    if not length or length > limit then return false end
    for _,cp in utf8.codes(value) do
        if cp >= 128 and cp <= 159 or cp >= 0x2028 and cp <= 0x202F
            or cp >= 0x2066 and cp <= 0x2069 or cp == 0xFEFF then return false end
    end
    return true
end
local XYZ = {x=true,y=true,z=true}
local function point(p)
    return fields(p, XYZ) and finite(p.x,-20000,20000)
        and finite(p.y,-20000,20000) and finite(p.z,-20000,20000)
end

local STEP = {overlap=true,kind=true,seconds=true,point=true,action_slot=true,target_kind=true,target_token=true}
local RULE = {ai=true,aiReactionMs=true,actionSlot=true,target=true,trigger=true,triggerSlot=true,
    delay=true,reactionMs=true,exitLeadMs=true,steps=true}
local BOT = {awakenings=true,characterId=true,team=true,level=true,point=true,yaw=true,name=true,settings=true}
local LAYOUT = {name=true,map=true,bots=true,core=true,creator=true}
function M.creator(value)
    -- A server-supplied display name is never part of a path.
    return type(value)=="string" and #value<=256 and displayName(value:gsub("[/\\]","_"),64)
end
local CORE = {x=true,y=true,aimX=true,aimY=true,speed=true}
local function pair(x,y)
    return x==nil and y==nil or finite(x,-20000,20000) and finite(y,-20000,20000)
end
local function validCore(c)
    if not fields(c,CORE) or not integer(c.speed,0,3000) or not pair(c.x,c.y) or not pair(c.aimX,c.aimY) then return false end
    return c.x==nil or c.aimX==nil or (c.x-c.aimX)^2+(c.y-c.aimY)^2>1
end
local function validStep(s)
    if not fields(s, STEP) then return false end
    if s.overlap~=nil and (s.kind~="move" or type(s.overlap)~="boolean")then return false end
    if s.kind == "action" then
        if not integer(s.action_slot,1,4) or s.seconds ~= nil then return false end
        if s.target_kind == "participant" then return s.target_token == "self" and s.point == nil end
        if s.target_token ~= nil then return false end
        return s.target_kind == "core" and s.point == nil or s.target_kind == "point" and point(s.point)
    end
    if s.action_slot ~= nil or s.target_kind ~= nil or s.target_token ~= nil then return false end
    return s.kind == "wait" and finite(s.seconds,0,60) and s.point == nil
        or s.kind == "move" and point(s.point) and s.seconds == nil
end
local function validRule(r)
    if not fields(r, RULE) or not integer(r.actionSlot,0,3) or not integer(r.target,0,2)
        or not integer(r.trigger,0,4) or not integer(r.triggerSlot,0,3)
        or not integer(r.reactionMs,0,10000) or not integer(r.exitLeadMs,0,10000)
        or not finite(r.delay,0,10) or math.abs(r.delay - r.reactionMs/1000) > .000001
        or r.trigger == 4 and (r.reactionMs ~= 0 or r.exitLeadMs < 25)
        or r.ai~=nil and not integer(r.ai,0,3)
        or r.aiReactionMs~=nil and not integer(r.aiReactionMs,0,1000)
        or not (list(r.steps,MAX_STEPS) or (r.ai or 0)>0 and type(r.steps)=="table" and not getmetatable(r.steps) and next(r.steps)==nil)
        then return false end
    for _,step in ipairs(r.steps) do if not validStep(step) then return false end end
    return true
end

local function validLoadout(ids)
    if type(ids)~="table" or getmetatable(ids) or next(ids) and not list(ids,128) then return false end
    local seen={}
    for _,id in ipairs(ids)do
        if not identifier(id,"TD_",128) or seen[id] then return false end
        seen[id]=true
    end
    return true
end
function M.validateBot(row)
    if not fields(row, BOT) or not identifier(row.characterId, "CD_", 80)
        or not integer(row.team,1,2) or not integer(row.level,0,100)
        or not point(row.point) or not finite(row.yaw,-360,360)
        or row.name ~= nil and not displayName(row.name,32)
        or row.awakenings ~= nil and not validLoadout(row.awakenings)
        or row.settings ~= nil and not validRule(row.settings) then return nil,"invalid" end
    return true
end
function M.validate(layout)
    if not fields(layout, LAYOUT) or not displayName(layout.name,48)
        or layout.creator~=nil and not M.creator(layout.creator)
        or layout.core~=nil and not validCore(layout.core)
        or not identifier(layout.map,"GTD_",128) or not list(layout.bots, MAX_BOTS) then return nil,"invalid" end
    for _,row in ipairs(layout.bots) do if not M.validateBot(row) then return nil,"invalid" end end
    return true
end

-- Always use a dot in the file regardless of the game locale. Preserve
-- coordinates and waits with enough significant digits for a double.
local function decimal(n)
    return (string.format("%.17g", n):gsub(",", "."))
end
local function coordinates(p)
    return decimal(p.x),decimal(p.y),decimal(p.z)
end
local function encode(layout)
    -- Keep writing v1 whenever every field can be represented by r43.
    -- v2 distinguishes "leave loadout alone" from "explicitly unequip all".
    local core=layout.core
    local extended=core~=nil
    for _,row in ipairs(layout.bots)do
        local r=row.settings
        if row.awakenings or r and (r.ai~=nil or r.aiReactionMs~=nil) then extended=true end
        for _,step in ipairs(r and r.steps or {})do if step.overlap~=nil then extended=true end end
    end
    local lines = {core and "OSPlusPractice\t3" or extended and "OSPlusPractice\t2" or "OSPlusPractice\t1"}
    local function add(...) lines[#lines+1] = table.concat({...},"\t") end
    add("layout",layout.name,layout.map,#layout.bots)
    -- An omitted Core (v1/v2) preserves the host's launch settings. A
    -- stationary Core in v3 is explicit and may clear a prior direction.
    if core then
        local function axis(v) return v~=nil and decimal(v) or "-" end
        add("core",math.tointeger(core.speed),axis(core.x),axis(core.y),axis(core.aimX),axis(core.aimY))
    end
    for _,row in ipairs(layout.bots) do
        add("bot",row.characterId,math.tointeger(row.team),math.tointeger(row.level),
            row.name or "",decimal(row.yaw),coordinates(row.point))
        local r = row.settings
        if extended then
            add("loadout",row.awakenings and #row.awakenings or "-")
            for _,id in ipairs(row.awakenings or {})do add("training",id) end
            add("behavior",r and r.ai and math.tointeger(r.ai) or "-",r and r.aiReactionMs and math.tointeger(r.aiReactionMs) or "-")
        end
        if not r then
            add("idle")
        else
            add("rule",math.tointeger(r.actionSlot),math.tointeger(r.target),math.tointeger(r.trigger),
                math.tointeger(r.triggerSlot),math.tointeger(r.reactionMs),math.tointeger(r.exitLeadMs),#r.steps)
            for _,s in ipairs(r.steps) do
                if s.kind == "wait" then add("wait",decimal(s.seconds))
                elseif s.kind == "move" then add(s.overlap==nil and "move" or s.overlap and "walk" or "arrive",coordinates(s.point))
                elseif s.target_kind == "point" then add("action",math.tointeger(s.action_slot),"point",coordinates(s.point))
                else add("action",math.tointeger(s.action_slot),s.target_token or "core") end
            end
        end
    end
    return table.concat(lines,"\n").."\n"
end
local function int(token)
    assert(token and #token <= 5 and token:match("^%d+$"))
    return assert(tonumber(token))
end
local function number(token)
    assert(token and #token <= 26 and token:match("^%-?%d+%.?%d*[eE]?[+-]?%d*$"))
    return assert(tonumber(token))
end
local function position(row, i)
    return {x=number(row[i]),y=number(row[i+1]),z=number(row[i+2])}
end
local function readStep(row,extended)
    if extended and (row[1]=="walk" or row[1]=="arrive") and #row==4 then
        return {kind="move",point=position(row,2),overlap=row[1]=="walk"}
    end
    if row[1] == "wait" and #row == 2 then return {kind="wait",seconds=number(row[2])} end
    if row[1] == "move" and #row == 4 then return {kind="move",point=position(row,2)} end
    assert(row[1] == "action")
    local step = {kind="action",action_slot=int(row[2]),target_kind=row[3]}
    if row[3] == "point" then
        assert(#row == 6)
        step.point = position(row,4)
    else
        assert(#row == 3 and (row[3]=="self" or row[3]=="core"))
        if row[3]=="self" then step.target_kind,step.target_token="participant","self" end
    end
    return step
end
local function decode(raw)
    local offset = 1
    local function line()
        local at = raw:find("\n",offset,true) or #raw+1
        assert(at > offset and at-offset <= 512)
        local text = raw:sub(offset,at-1)
        if at <= #raw and text:sub(-1) == "\r" then text = text:sub(1,-2) end
        offset = at+1
        assert(not text:find("[%z\1-\8\10-\31\127]"))
        local row = {}
        for value in (text.."\t"):gmatch("([^\t]*)\t") do
            assert(#row < 9)
            row[#row+1]=value
        end
        return row
    end
    local header = line()
    assert(#header == 2 and header[1]=="OSPlusPractice" and header[2]:match("^%d+$"))
    local launch=header[2]=="3"
    local extended=launch or header[2]=="2"
    if header[2] ~= "1" and not extended then return nil,"version" end
    local first = line()
    assert(#first == 4 and first[1] == "layout")
    local layout = {name=first[2],map=first[3],bots={}}
    local count = int(first[4])
    assert(count > 0 and count <= MAX_BOTS)
    if launch then
        local row=line()
        assert(#row==6 and row[1]=="core")
        local function axis(v) if v~="-" then return number(v) end end
        layout.core={speed=int(row[2]),x=axis(row[3]),y=axis(row[4]),aimX=axis(row[5]),aimY=axis(row[6])}
        assert(validCore(layout.core))
    end
    for i=1,count do
        local data = line()
        assert(#data == 9 and data[1]=="bot")
        local row = {characterId=data[2],team=int(data[3]),level=int(data[4]),name=data[5]~="" and data[5] or nil,
            yaw=number(data[6]),point=position(data,7)}
        local ai,ms
        if extended then
            local countRow=line()
            assert(#countRow==2 and countRow[1]=="loadout")
            if countRow[2]~="-"then
                local n=int(countRow[2]);assert(n<=128)
                row.awakenings={}
                for j=1,n do
                    local tr=line()
                    assert(#tr==2 and tr[1]=="training")
                    row.awakenings[j]=tr[2]
                end
            end
            local behavior=line()
            assert(#behavior==3 and behavior[1]=="behavior")
            if behavior[2]~="-"then ai=int(behavior[2]);assert(ai<=3) end
            if behavior[3]~="-"then ms=int(behavior[3]);assert(ms<=1000) end
        end
        local rule = line()
        if rule[1] == "idle" then assert(#rule == 1 and not ai and not ms)
        else
            assert(#rule == 8 and rule[1]=="rule")
            local steps, reaction = int(rule[8]), int(rule[6])
            assert((steps >= 1 or (ai or 0)>0) and steps <= MAX_STEPS)
            row.settings = {ai=ai,aiReactionMs=ms,actionSlot=int(rule[2]),target=int(rule[3]),trigger=int(rule[4]),triggerSlot=int(rule[5]),
                reactionMs=reaction,delay=reaction/1000,exitLeadMs=int(rule[7]),steps={}}
            for j=1,steps do row.settings.steps[j]=readStep(line(),extended) end
        end
        layout.bots[i]=row
    end
    assert(offset > #raw and M.validate(layout))
    return layout
end

-- Attribution is local metadata. Only the authenticated service may
-- identify the publisher of a shared snapshot.
function M.portable(layout)
    if not M.validate(layout) then return nil,"invalid" end
    local raw=encode(layout)
    if #raw>MAX_BYTES then return nil,"invalid" end
    return raw
end
function M.fromPortable(raw)
    if type(raw)~="string" or #raw>MAX_BYTES then return nil,"invalid" end
    local ok,layout,code=pcall(decode,raw)
    if not ok then return nil,"invalid" end
    return layout,code
end

function M.filename(slot)
    if integer(slot,1,5) then return files[slot] end
    if integer(slot,6,2147483647) then return "Practice"..math.tointeger(slot)..".ospractice" end
    return nil,"invalid"
end
function M.folder(folder)
    if folder == nil then
        -- Proton runs the same Windows binary inside a prefix. Prefer its
        -- profile so the game, transport and library see the same directory.
        local appdata = os.getenv("LOCALAPPDATA")
        if not appdata or appdata=="" then
            appdata=os.getenv("XDG_DATA_HOME")
            if not appdata or appdata:sub(1,1)~="/" then
                local home=os.getenv("HOME")
                appdata=home and home:sub(1,1)=="/" and home.."/.local/share"
            end
        end
        if not appdata or appdata=="" then return nil,"io" end
        folder=appdata.."/OSPlus/PartyPractice"
    end
    if type(folder) ~= "string" or #folder == 0 or folder:find("%z") then return nil,"io" end
    return folder
end
local function path(slot,folder)
    local name = M.filename(slot)
    if not name then return nil,"invalid" end
    folder=M.folder(folder)
    if not folder then return nil,"io" end
    return folder.."/"..name
end
local function bytes(file,limit)
    limit=limit or MAX_BYTES+272
    local f,_,code = io.open(file,"rb")
    if not f then return nil,code==2 and "missing" or "io" end
    local data,why = f:read(limit+1)
    local closed = f:close()
    if not closed or why then return nil,"io" end
    if not data or #data>limit then return nil,"invalid" end
    return data
end
local function readFile(file)
    local raw,why = bytes(file)
    if not raw then return nil,why end
    local creator,offset=raw:match("^OSPlusOrigin\t([^\n]+)\n()")
    if creator and not M.creator(creator)then return nil,"invalid" end
    local layout,code=M.fromPortable(offset and raw:sub(offset) or raw)
    if not layout then return nil,code end
    layout.creator=creator
    return layout,nil,raw
end
local function readLayout(slot,folder)
    local file,why = path(slot,folder)
    if not file then return nil,why end
    local layout,err,raw = readFile(file)
    -- A crash between renames can leave just the previous slot. Never
    -- substitute another file for an explicit import.
    if err=="missing" and slot~=4 then return readFile(file..".bak") end
    return layout,err,raw
end
M.read=readLayout
local function stage(file,raw,limit)
    if select(2,bytes(file)) ~= "missing" then return false end
    local handle = io.open(file,"wb")
    if not handle then return false end
    local wrote = handle:write(raw)
    local closed = handle:close()
    if wrote and closed and bytes(file,limit)==raw then return true end
    os.remove(file)
    return false
end
-- Optional optimistic check from the menu's confirmation step. Pass false
-- for a new slot or the exact bytes from read() for an existing slot.
local function writeLayout(slot,layout,folder,expectedRaw)
    if slot==4 or not M.validate(layout) then return nil,"invalid" end
    local file,why = path(slot,folder)
    if not file then return nil,why end
    local raw = encode(layout)
    if #raw > MAX_BYTES then return nil,"invalid" end
    if slot~=5 and layout.creator then raw="OSPlusOrigin\t"..layout.creator.."\n"..raw end
    local current,err,previous = readFile(file)
    if not current and err~="missing" then return nil,err end
    local pending,backup = file..".pending",file..".bak"
    if expectedRaw ~= nil then
        local seen = previous
        if not current then
            local _,reason,old = readFile(backup)
            if reason and reason~="missing" then return nil,reason end
            seen = old
        end
        if (seen or false) ~= expectedRaw then return nil,"changed" end
    end
    if previous == raw then return true end
    if not stage(pending,raw) then return nil,"io" end
    local function fail(reason)
        os.remove(pending)
        return nil,reason or "io"
    end
    if current then
        local old,reason = readFile(backup)
        if not old and reason~="missing" then return fail() end
        if bytes(file)~=previous then return fail("changed") end
        if old and not os.remove(backup) then return fail() end
        if not os.rename(file,backup) then return fail() end
    else
        if select(2,bytes(file))~="missing" then return fail("changed") end
        if expectedRaw~=nil and (bytes(backup) or false)~=expectedRaw then return fail("changed") end
    end
    if not os.rename(pending,file) then
        if current then os.rename(backup,file) end
        return fail()
    end
    local check,_,verified = readFile(file)
    if check and verified==raw then return true end
    if os.rename(file,pending) then
        if current then os.rename(backup,file) end
        os.remove(pending)
    end
    return nil,"io"
end

-- The catalog caches just enough to browse and search. Portable layouts are
-- authoritative, including legacy Practice1..3. Import and Export are never
-- library keys. Generated IDs start at 6 and are never recycled. Deleted
-- layouts leave a .deleted recovery copy, so an interrupted or missing cache
-- can be rebuilt by following consecutive IDs without a directory listing.
local INDEX,INDEX_BYTES="PracticeLibrary.tsv",4*1024*1024
local function summary(id,data,modified,err)
    local row={id=id,modified=modified,bots={},steps=0,name=M.filename(id),error=err}
    if data then
        row.name,row.map,row.creator=data.name,data.map,data.creator
        for _,bot in ipairs(data.bots)do
            local rule=bot.settings
            local ai=rule and rule.ai or 0
            local steps=rule and ai==0 and #rule.steps or 0
            row.bots[#row.bots+1]={characterId=bot.characterId,team=bot.team,level=bot.level,steps=steps,ai=ai}
            row.steps=row.steps+steps
        end
    end
    return row
end
local function encodeCatalog(state)
    local lines={}
    for id,row in pairs(state.rows)do
        if not row.error then
            local fields={id,row.modified,row.name,row.map}
            for _,bot in ipairs(row.bots)do
                fields[#fields+1]=table.concat({bot.characterId,math.tointeger(bot.team),math.tointeger(bot.level),
                    bot.steps,math.tointeger(bot.ai)},":")
            end
            if row.creator then fields[#fields+1]="@"..row.creator end
            lines[#lines+1]=table.concat(fields,"\t")
        end
    end
    -- Repeat the allocation cursor and row count at the end. A torn write
    -- or a damaged header must never hide newer files behind a bogus ID.
    local counters=table.concat({state.last,state.revision,#lines},"\t")
    table.insert(lines,1,"OSPlusLibrary\t1\t"..counters)
    lines[#lines+1]="end\t"..counters
    return table.concat(lines,"\n").."\n"
end
local function parseCatalog(raw)
    local last,revision,count=raw:sub(1,96):match("^OSPlusLibrary\t1\t(%d+)\t(%d+)\t(%d+)\n")
    assert(last)
    local trailer=table.concat({"end",last,revision,count},"\t").."\n"
    assert(raw:sub(-#trailer)==trailer)
    raw=raw:sub(1,-#trailer-1)
    assert(raw:sub(-1)=="\n")
    last,revision,count=tonumber(last),tonumber(revision),tonumber(count)
    assert(integer(last,5,2147483647)and integer(revision,last-5,9007199254740990)and count<=last-2)
    local state={last=last,revision=revision,rows={}}
    local header=true
    for line in raw:gmatch("([^\n]*)\n")do
        if header then header=false
        else
            assert(#line<=1536 and count>0)
            local id,modified,name,map,bots=line:match("^(%d+)\t(%d+)\t([^\t]+)\t([^\t]+)\t(.+)$")
            id,modified=tonumber(id),tonumber(modified)
            assert(integer(id,1,last)and id~=4 and id~=5 and not state.rows[id])
            assert(integer(modified,0,revision)and displayName(name,48)and identifier(map,"GTD_",128))
            local row={id=id,modified=modified,name=name,map=map,bots={},steps=0}
            local body,creator=bots:match("^(.-)\t@(.+)$")
            if creator then
                assert(M.creator(creator))
                row.creator,bots=creator,body
            end
            for b in (bots.."\t"):gmatch("([^\t]*)\t")do
                local characterId,team,level,steps,ai=b:match("^([^:]+):([12]):(%d+):(%d+):([0123])$")
                team,level,steps,ai=tonumber(team),tonumber(level),tonumber(steps),tonumber(ai)
                assert(#row.bots<MAX_BOTS and identifier(characterId,"CD_",80)
                    and integer(level,0,100)and integer(steps,0,MAX_STEPS))
                row.bots[#row.bots+1]={characterId=characterId,team=team,level=level,steps=steps,ai=ai}
                row.steps=row.steps+steps
            end
            state.rows[id]=row
            count=count-1
        end
    end
    assert(count==0)
    return state
end
local function catalogFile(file)
    local raw,why=bytes(file,INDEX_BYTES)
    if not raw then return nil,why end
    local ok,state=pcall(parseCatalog,raw)
    if not ok then return nil,"invalid" end
    return state,nil,raw
end
local function exists(file)
    local handle,_,code=io.open(file,"rb")
    if handle then handle:close();return true end
    if code==2 then return false end
    return nil,"io"
end
local function catalog(folder,refresh)
    local base=folder.."/"..INDEX
    local damaged,warning={}
    local function open(file)
        local state,why,raw=catalogFile(file)
        if why=="invalid"then damaged[file]=true
        elseif why=="io"then warning="io"end
        return state,raw
    end
    local info,raw=open(base)
    local pending,pendingRaw=open(base..".pending")
    local review=refresh or not info or pending or warning or next(damaged)
    if not info then
        info=open(base..".bak")or {last=5,revision=0,rows={}}
    end
    -- Validate only discovered paths. Even a damaged catalog with a huge
    -- ID cannot manufacture an unbounded loop over nonexistent files.
    local function inspect(id)
        local data,why=readLayout(id,folder)
        local old=info.rows[id]
        if why=="missing"then info.rows[id]=nil;return false end
        if why=="io"then warning="io" end
        info.rows[id]=summary(id,data,old and old.modified or 0,why)
        return true
    end
    for id=1,3 do if review or not info.rows[id]then inspect(id)end end
    local cursor=info.last
    if review then
        for id in pairs(info.rows)do if id>5 then inspect(id)end end
        cursor=5
    end
    while cursor<2147483647 do
        local id=cursor+1
        local found=info.rows[id]or inspect(id)
        if not found then
            local file=path(id,folder)
            local deleted,why=exists(file..".deleted")
            -- An interrupted *new* payload may exist only as a stage.
            -- Reserve its key without overwriting or listing partial bytes.
            if deleted==false then deleted,why=exists(file..".pending")end
            if why then warning=warning or why;break end
            if not deleted then break end
        elseif info.rows[id].error=="io"then
            warning="io";break
        end
        if id>info.last then
            info.revision=info.revision+1
            if found then info.rows[id].modified=info.revision end
            info.last=id
        end
        cursor=id
    end
    info.base,info.raw,info.pending,info.damaged=base,raw,pendingRaw,damaged
    return info,warning
end
function M.list(folder,refresh)
    folder=M.folder(folder)
    if not folder then return {},"io" end
    local info,warning=catalog(folder,refresh)
    local rows={}
    for _,row in pairs(info.rows)do rows[#rows+1]=row end
    table.sort(rows,function(a,b)
        if a.modified==b.modified then return a.id<b.id end
        return a.modified>b.modified
    end)
    return rows,warning
end
local function removeLayout(id,folder,expected)
    local file=path(id,folder)
    local current,err,raw=readFile(file)
    local old,why,prior=readFile(file..".bak")
    if not old and why~="missing"then return nil,why end
    if not current and err~="missing"then return nil,err end
    if (raw or prior)~=expected then return nil,"changed"end
    local target=file..".deleted"
    for _,name in ipairs({target,target..".bak",file..".pending"})do
        local occupied,errorCode=exists(name)
        if occupied or errorCode then return nil,"io"end
    end
    if old and current and not os.rename(file..".bak",target..".bak")then return nil,"io"end
    local source=current and file or file..".bak"
    local changed=bytes(source)~=expected
    if changed or not os.rename(source,target)then
        if old and current then os.rename(target..".bak",file..".bak")end
        return nil,changed and "changed" or "io"
    end
    return true
end
local function preserveInvalid(file)
    -- Move the corrupt cache aside only on an actual write. Read-only
    -- browsing can rebuild from the last good index and portable layouts.
    if select(2,catalogFile(file))~="invalid"then return nil,"changed"end
    for i=0,63 do
        local recovery=file..".invalid"..(i==0 and "" or "."..i)
        if exists(recovery)==false then
            if os.rename(file,recovery)then return true end
            return nil,"io"
        end
    end
    return nil,"io"
end
-- Stage metadata before changing any layout. A pending marker causes the
-- next open to reread authoritative files. Only mutations clean up our
-- verified marker. Neither browsing nor Refresh writes to the profile.
local function commit(info,id,data,folder,expected)
    id=math.tointeger(id)
    local file=info.base
    local pending,backup=file..".pending",file..".bak"
    info.revision=info.revision+1
    info.last=math.max(id,info.last)
    info.rows[id]=data and summary(id,data,info.revision)or nil
    local nextRaw=encodeCatalog(info)
    if #nextRaw>INDEX_BYTES then return nil,"io"end
    local _,why,previous=catalogFile(backup)
    if why=="io"then return nil,"io"end
    if why=="invalid"then info.damaged[backup]=true end
    for name in pairs(info.damaged)do
        local ok,err=preserveInvalid(name)
        if not ok then return nil,err end
    end
    if info.pending and (bytes(pending,INDEX_BYTES)~=info.pending or not os.remove(pending))then return nil,"changed"end
    if not stage(pending,nextRaw,INDEX_BYTES)then return nil,"io"end
    local function abort(reason)
        if bytes(pending,INDEX_BYTES)==nextRaw then os.remove(pending)end
        return nil,reason
    end
    local current,err=bytes(file,INDEX_BYTES)
    if current~=info.raw or err and err~="missing"then return abort("changed")end
    local ok,code
    if data then ok,code=writeLayout(id,data,folder,expected)
    else ok,code=removeLayout(id,folder,expected)end
    if not ok then return abort(code)end
    -- The payload is durable. Leave a recovery marker on any cache error
    -- instead of failing a successful save and inviting duplicate attempts.
    if bytes(pending,INDEX_BYTES)~=nextRaw then return true end
    if current then
        if bytes(file,INDEX_BYTES)~=current then return true end
        if previous and (bytes(backup,INDEX_BYTES)~=previous or not os.remove(backup))then return true end
        if not os.rename(file,backup)then return true end
    end
    if not os.rename(pending,file)and current then os.rename(backup,file)end
    return true
end

function M.create(data,folder)
    if not M.validate(data)then return nil,"invalid"end
    folder=M.folder(folder)
    if not folder then return nil,"io"end
    local info,why=catalog(folder)
    if why then return nil,why end
    local id=info.last+1
    if not M.filename(id)then return nil,"io"end
    local ok,err=commit(info,id,data,folder,false)
    if ok then return id end
    return nil,err
end
local function update(id,data,folder,expected)
    if not M.filename(id)or id==4 or id==5 then return nil,"invalid"end
    if (id>5 or not data)and type(expected)~="string"then return nil,"invalid"end
    folder=M.folder(folder)
    if not folder then return nil,"io"end
    local info,why=catalog(folder)
    if why then return nil,why end
    if id>5 and not info.rows[id]then
        -- Refresh can discover a valid restored file omitted from a stale
        -- cache. Trust the user's read receipt, never just an unlisted ID.
        local _,_,raw=readLayout(id,folder)
        if raw~=expected then return nil,"changed"end
    end
    return commit(info,id,data,folder,expected)
end
function M.write(id,data,folder,expected)
    if id==5 then return writeLayout(id,data,folder,expected)end
    if not M.validate(data)then return nil,"invalid"end
    return update(id,data,folder,expected)
end
function M.rename(id,name,folder,expected)
    if not displayName(name,48)or type(expected)~="string"then return nil,"invalid"end
    local data,err,raw=readLayout(id,folder)
    if not data then return nil,err end
    if raw~=expected then return nil,"changed"end
    data.name=name
    return update(id,data,folder,expected)
end
function M.delete(id,folder,expected)
    return update(id,nil,folder,expected)
end
return M
