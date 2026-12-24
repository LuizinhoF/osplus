-- Only an explicit Share, Copy or complete code reaches the sidecar.
-- Keep all IPC out of the save catalog and off the idle maintenance path.
local store=require("practice_presets")
local M={}
local serial=0
local limit=512*1024
function M.code(value)
    if type(value)~="string" or #value>128 then return end
    local s=value:match("^%s*(.-)%s*$"):upper()
    local a,b=s:match("^OS%-(....)%-(....)$")
    if not a then a,b=s:match("^OS(....)(....)$")end
    if a and not (a..b):find("[^A-HJ-NP-Z2-9]")then return "OS-"..a.."-"..b end
end
local function read(path,size)
    local f=io.open(path,"rb")
    if not f then return end
    local data=f:read(size+1)
    f:close()
    if data and #data<=size then return data end
end
function M.begin(verb,value,folder)
    local data
    if verb=="share" then data=store.portable(value)
    elseif verb=="get" or verb=="copy" then data=M.code(value) end
    if not data then return nil,"invalid" end
    local dir=store.folder(folder)
    if not dir then return nil,"unavailable" end
    local base=dir.."/Share."
    local nonce=read(base.."ready",17)
    if not nonce or #nonce~=17 or not nonce:match("^[0-9a-f]+\n$")then return nil,"unavailable" end
    serial=serial+1
    local now=os.time()
    local id=nonce:sub(1,16).."-"..now.."-"..serial
    local stage,path=base.."request.pending",base.."request"
    local f=io.open(stage,"wb")
    if not f then return nil,"unavailable" end
    local ok=f:write(id,"\n",verb,"\n",data)
    if not f:close() or not ok then os.remove(stage);return nil,"unavailable" end
    -- Do not overwrite a confirmed upload that the helper hasn't claimed.
    local old=read(path,limit+80)
    if old and old:sub(1,17)~=id:sub(1,17) then os.remove(path);old=nil end
    if old or not os.rename(stage,path)then
        os.remove(stage);return nil,"busy"
    end
    return {id=id,verb=verb,code=verb~="share" and data or nil,path=base.."response",deadline=now+12}
end
function M.poll(op)
    local raw=read(op.path,limit+512)
    if not raw or raw:sub(1,#op.id+1)~=op.id.."\n"then
        if os.time()>=op.deadline then return {status="timeout"} end
        return
    end
    os.remove(op.path)
    local status,code,creator,start=raw:match("^%S+\n([a-z]+)\n([^\n]*)\n([^\n]*)\n()")
    if status~="ok"then return {status=status or "invalid"} end
    if M.code(code)~=code or op.code and op.code~=code
        or op.verb~="copy" and not store.creator(creator)
        or op.verb~="get" and start<=#raw then return {status="invalid"} end
    local reply={status="ok",code=code,creator=creator}
    if op.verb=="get"then
        local layout,why=store.fromPortable(raw:sub(start))
        if not layout then return {status=why or "invalid"} end
        layout.creator=creator
        reply.layout=layout
    end
    return reply
end
return M
