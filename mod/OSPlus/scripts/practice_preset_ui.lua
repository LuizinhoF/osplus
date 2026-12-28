-- The library keeps lightweight summaries for search and only one expanded
-- file. The host owns live changes, including Retry after a successful save.
local store=require("practice_presets")
local sharing=require("practice_setup_share")
local M={}
local OPEN,PREV,NEXT,NEW,COPY,SAVE,LOAD,SHARE,BACK,REFRESH=15,16,17,18,19,20,21,22,23,24
local CONFIRM,RENAME,DELETE,CANCEL,FIRST_ROW,PAGE_SIZE=31,32,33,34,35,6
local RECEIVED=4
local function label(ctx,id)
    if not ctx.presetLabel then return end
    local name,asset=ctx.presetLabel(id)
    if type(name)=="string" and name~="" then return name,asset end
end
local function text(value)
    return type(value)=="string" and value or value:ToString()
end
local function short(value,limit)
    local pos=utf8.offset(value,limit+1)
    return pos and pos<=#value and value:sub(1,utf8.offset(value,limit)-1).."…" or value
end
local function xy(point)
    return ("(%.0f, %.0f)"):format(point.x,point.y)
end
local function coreFrom(scenario)
    if scenario.coreSpeed==nil then return end
    local core={speed=scenario.coreSpeed}
    if scenario.corePositioned then core.x,core.y=scenario.coreX,scenario.coreY end
    if scenario.coreAimed then core.aimX,core.aimY=scenario.coreAimX,scenario.coreAimY end
    return core
end
-- The file format requires a complete lineup. Reuse the setup projection
-- for the footer; capture native poses only when the user actually saves.
function M.canSave(p,ctx,roster,scenario)
    if not (ctx.host and ctx.ready and ctx.setupHeld and ctx.canManageShared
        and roster and roster.canManageShared and not roster.pending and not roster.error
        and scenario and scenario.paused and scenario.canEdit and not scenario.busy
        and not scenario.cleanupPending and not scenario.retryPending) then return false end
    local count=0
    for _,row in ipairs(roster.roster)do
        if row.isBot then
            if not row.ready or not row.canEdit then return false end
            count=count+1
        end
    end
    return count>0 and count<=6 and p.layoutChanged(ctx.mapId,coreFrom(scenario),roster.roster)
end
local function previewMap(map,core,pt)
    if not map or not core then return map end
    local speed=core.speed==0 and (pt and "parado" or "stationary") or tostring(core.speed)
    return map..(pt and "   ·   Núcleo " or "   ·   Core ")..speed
end
local function instructions(result,rule,pt)
    if (rule.ai or 0)>0 then
        local policies=pt and {"Devolver para mim","Variar os ângulos","Ler meu movimento"}
            or {"Return to me","Mix angles","Read my movement"}
        result[#result+1]="   "..policies[rule.ai].."  ·  "..(rule.aiReactionMs or 180).." ms"
        if #rule.steps==0 then return end
        result[#result+1]=pt and "   Sequência em pausa" or "   Stored sequence"
    end
    local names=pt and {"Golpe","Primária","Secundária","Especial"}
        or {"Strike","Primary","Secondary","Special"}
    -- Editor fields use zero-based UI order. Steps use native ability slots.
    local slots={1,3,2,4}
    local when=pt and "Início" or "Start"
    if rule.trigger==2 then
        when=(pt and "Ao usar " or "When I use ")..names[rule.triggerSlot+1]
    elseif rule.trigger==3 then
        when=(pt and "Núcleo entra no alcance de " or "Core enters range of ")..names[rule.actionSlot+1]
    elseif rule.trigger==4 then
        when=rule.exitLeadMs..(pt and " ms antes do Núcleo sair do alcance de " or " ms before Core leaves range of ")
            ..names[rule.actionSlot+1]
    end
    if rule.reactionMs>0 then when=when.."  + "..rule.reactionMs.." ms" end
    result[#result+1]="   "..when
    local line=""
    local function append(text)
        if line~="" and utf8.len(line)+utf8.len(text)>54 then
            result[#result+1]="   "..line
            line=""
        end
        line=line=="" and text or line.."  ›  "..text
    end
    local count=#rule.steps
    for i=1,math.min(count,6)do
        local step=rule.steps[i]
        if step.kind=="wait" then
            append((pt and "Esperar " or "Wait ")..math.floor(step.seconds*1000+.5).." ms")
        elseif step.kind=="move" then
            append((step.overlap and (pt and "Mover em paralelo " or "Walk alongside steps ") or (pt and "Mover " or "Move "))..xy(step.point))
        else
            local target=step.target_kind=="core" and (pt and "Núcleo" or "Core")
                or step.target_kind=="point" and xy(step.point) or (pt and "Eu" or "Me")
            append(names[slots[step.action_slot]].." → "..target)
        end
    end
    if count>6 then append("+"..(count-6)..(pt and " restantes" or " more"))end
    result[#result+1]="   "..line
end
-- A compact overview for comparing files. Coordinates, trigger timing,
-- target and awakening names stay one click away in each bot's drawer.
local function summary(rule,pt)
    if not rule then return pt and "Sem ações" or "No actions" end
    if (rule.ai or 0)>0 then
        local policy={}
        instructions(policy,{ai=rule.ai,aiReactionMs=rule.aiReactionMs,steps={}},pt)
        return (policy[1]:gsub("^ +",""))
    end
    local actions=pt and {"Golpe","Secundária","Primária","Especial"}
        or {"Strike","Secondary","Primary","Special"}
    local row={}
    for i=1,math.min(4,#rule.steps) do
        local step=rule.steps[i]
        if step.kind=="wait" then row[i]=math.floor(step.seconds*1000+.5).." ms"
        elseif step.kind=="move" then row[i]=pt and "Mover" or "Move"
        else row[i]=actions[step.action_slot] end
    end
    if #rule.steps>4 then row[5]="+"..(#rule.steps-4) end
    return table.concat(row,"   ›   ")
end
local function lines(layout,ctx,pt)
    local map,terrain=label(ctx,layout.map)
    local cards={terrain=terrain}
    local known=map~=nil
    local result={map or (pt and "Mapa indisponível" or "Unavailable map")}
    for _,bot in ipairs(layout.bots)do
        local name,art=label(ctx,bot.characterId)
        known=known and name~=nil
        name=name or (pt and "Indisponível" or "Unavailable")
        if bot.name then name=short(bot.name,13).." ("..short(name,12)..")" end
        local count=bot.settings and #bot.settings.steps or 0
        local sequence=bot.settings and (bot.settings.ai or 0)>0 and (pt and "Reativo" or "Reactive") or count==0 and (pt and "Parado" or "Idle")
            or count==1 and (pt and "1 etapa" or "1 step")
            or count..(pt and " etapas" or " steps")
        result[#result+1]=("T%d · %s · %s %d · %s · %s"):format(bot.team,short(name,24),
            pt and "Nv." or "Lv.",bot.level,xy(bot.point),sequence)
        local first=#result+1
        if bot.awakenings then
            local power={}
            for _,id in ipairs(bot.awakenings)do
                local text=label(ctx,id)
                if not text then known=false end
                power[#power+1]=text or id
            end
            result[#result+1]=(pt and "   Despertares · " or "   Awakenings · ")..
                (#power>0 and table.concat(power,", ") or (pt and "Nenhum" or "None"))
        end
        if bot.settings then instructions(result,bot.settings,pt)end
        local extra={(pt and "Posição   " or "Position   ")..xy(bot.point)}
        for i=first,#result do extra[#extra+1]=result[i]:gsub("^ +","") end
        cards[#cards+1]={art=art,team=bot.team,name=name,mode=sequence,summary=summary(bot.settings,pt),
            side=(pt and "Time " or "Team ")..bot.team..(pt and "   ·   Nv. " or "   ·   Lv. ")..bot.level,
            breakdown=table.concat(extra,"\n")}
    end
    return table.concat(result,"\n"),known,map,cards
end
local function reason(code,pt)
    if code=="missing" then return pt and "Treino ausente. Atualize a biblioteca." or "Setup missing. Refresh the library." end
    if code=="version" then return pt and "Versão de arquivo incompatível." or "Unsupported file version." end
    if code=="invalid" then return pt and "Arquivo inválido ou incompleto." or "Invalid or incomplete file." end
    if code=="changed" then return pt and "O arquivo mudou. Revise a prévia." or "File changed. Review the preview." end
    return pt and "Não foi possível acessar o arquivo." or "Couldn’t access the file."
end
local shareErrors={
    busy={"Please try again in a moment.","Tente novamente em instantes."},
    missing={"Setup not found. Check the code.","Treino não encontrado. Confira o código."},
    timeout={"Sharing timed out. Try again.","Tempo esgotado. Tente novamente."},
    offline={"Offline. Saved setups still work.","Sem conexão. Os treinos salvos continuam disponíveis."},
    limit={"Sharing limit reached. Try again later.","Limite atingido. Tente novamente mais tarde."},
    identity={"Reconnect to OSPlus to share.","Reconecte ao OSPlus para compartilhar."},
    invalid={"This setup is invalid.","Este treino é inválido."},
    clipboard={"Select the code and copy it manually.","Selecione o código e copie manualmente."},
    unavailable={"Sharing unavailable. Try again later.","Compartilhamento indisponível. Tente mais tarde."}
}
local function shareError(code,pt)
    if code=="version"then return reason(code,pt)end
    return (shareErrors[code] or shareErrors.unavailable)[pt and 2 or 1]
end
local function readOnly(pt)
    return pt and "Biblioteca em modo de leitura. Verifique os arquivos e atualize."
        or "Read-only library. Check the files and refresh."
end
local function bots(snapshot)
    local indexed={}
    for _,row in ipairs(snapshot.roster)do
        assert(type(row.token)=="string" and row.token~="" and not indexed[row.token],"Practice lineup changed")
        -- Never keep the roster (it includes live characterData objects).
        indexed[row.token]={bot=row.isBot,team=row.team,id=row.characterId,name=row.customName}
    end
    return indexed
end
local function sameRoster(before,after,added,removed)
    for token,a in pairs(before)do
        local b=after[token]
        if token==removed then
            if b or not a.bot then return false end
        elseif not b or a.bot~=b.bot or a.id~=b.id or a.team~=b.team or a.name~=b.name then return false end
    end
    for token in pairs(after)do if not before[token] and token~=added then return false end end
    return true
end
local function plan(layout,snapshot,pt)
    local matched,used={},{}
    local count=0
    for _,r in ipairs(snapshot.roster)do
        if r.isBot then
            count=count+1
            if not r.ready or not r.canEdit then return nil,pt and "Espere os bots ficarem prontos." or "Wait for all bots to be ready." end
        end
    end
    -- Reserve exact aliases before matching anonymous duplicates, even
    -- when the roster and saved file have different orders.
    for pass=1,2 do
        for i,row in ipairs(layout.bots)do
            if not matched[i] then
                for _,r in ipairs(snapshot.roster)do
                    if r.isBot and not used[r.token] and r.characterId==row.characterId and r.team==row.team
                        and (pass==2 or row.name==r.customName)then
                        matched[i]=r.token;used[r.token]=true;break
                    end
                end
            end
        end
    end
    local removals={}
    for _,r in ipairs(snapshot.roster)do
        if r.isBot and not used[r.token] then removals[#removals+1]=r.token end
    end
    -- Compute capacity after replacement. A full six-bot field can still
    -- load a different six-bot setup without reserving a seventh slot.
    if #snapshot.roster-count+#layout.bots>12 or count<#layout.bots and not snapshot.canSpawnBots then
        return nil,pt and "Sem espaço para os bots deste treino." or "Not enough room for this lineup."
    end
    local steps={}
    for pass=1,2 do
        for i,row in ipairs(layout.bots)do
            if (pass==1)==(matched[i]~=nil) then steps[#steps+1]={row=row,token=matched[i]} end
        end
    end
    return {steps=steps,index=1,roster=bots(snapshot),existing=count,removals=removals,removed=0}
end

-- Lua's string.lower is ASCII-only. Treat composed and decomposed accents
-- alike, keep non-Latin UTF-8 intact and match Ai.Mi and Drek'ar as typed.
local accents={}
for plain,variants in pairs({a="ÀÁÂÃÄÅàáâãäå",c="Çç",e="ÈÉÊËèéêë",i="ÌÍÎÏìíîï",n="Ññ",
    o="ÒÓÔÕÖØòóôõöø",u="ÙÚÛÜùúûü",y="ÝŸýÿ"})do
    for ch in variants:gmatch(utf8.charpattern)do accents[ch]=plain end
end
local function fold(s)
    return (s:gsub("[A-Z]",string.lower):gsub(utf8.charpattern,accents):gsub("\204[\128-\191]",""):gsub("\205[\128-\175]","")
        :gsub("’",""):gsub("[%.'%-]",""):gsub("%s+"," "))
end
local function matches(text,terms)
    for _,term in ipairs(terms)do if not text:find(term,1,true)then return false end end
    return true
end
local function session(ctx,revision)
    return table.concat({revision,ctx.world:GetAddress(),ctx.pc:GetAddress(),tostring(ctx.mapId)},":")
end
local function stats(row,pt)
    if row.error then return "" end
    local n,steps,reactive=#row.bots,row.steps,false
    for _,bot in ipairs(row.bots)do
        if (bot.ai or 0)>0 then reactive=true;break end
    end
    local detail=steps>0 and steps..(steps==1 and (pt and " etapa" or " step") or (pt and " etapas" or " steps"))
        or reactive and (pt and "Reativo" or "Reactive") or (pt and "Parado" or "Idle")
    return n..(n==1 and " bot" or " bots").." · "..detail..
        (row.creator and (" · "..(pt and "por " or "by ")..row.creator) or "")
end
function M.new()
    -- nil = browse, 0 = current lineup, 4 = in-memory snapshot, other IDs
    -- are storage keys. Visible row indices never cross the file boundary.
    local self={}
    local file,err,raw,confirm,job,opened,scope,origin,shownPt,direct
    local rows,warning,filtered,page,query,queryRevision
    local pending,shared,lookupError,shownCanMap
    local replacing=false
    local painted,live,liveCore
    -- New preview uses a snapshot without capturing live poses, ability
    -- state or training effects. Browsing never needs the roster.
    local function previewRoster(roster,scenario)
        live={}
        liveCore=scenario and coreFrom(scenario)
        for _,row in ipairs(roster.roster)do
            if row.isBot and #live<6 and row.characterId and (row.team==1 or row.team==2) then
                live[#live+1]={id=row.characterId,name=row.customName,level=row.level,team=row.team}
            end
        end
    end
    local function reset()
        direct,shownCanMap=nil,nil
        painted,live,liveCore,pending,shared,lookupError=nil,nil,nil,nil,nil,nil
        file,err,raw,confirm,job,opened,scope,origin,shownPt=nil,nil,nil,nil,nil,nil,nil,nil,nil
        self.slot,rows,warning,filtered,page,query,queryRevision=nil,nil,nil,nil,nil,nil,nil
    end
    function self:stop()reset()end
    local function index(ctx)
        local labels={}
        local function caption(id)
            if not id then return "" end
            if not labels[id]then
                local lookup=ctx.presetSearchLabel or ctx.presetLabel
                labels[id]=lookup and lookup(id)or ""
            end
            return labels[id]
        end
        for _,row in ipairs(rows)do
            local names={row.name,caption(row.map),row.creator or ""}
            for _,bot in ipairs(row.bots)do names[#names+1]=caption(bot.characterId)end
            row.byName=fold(row.name)
            row.searchText=fold(table.concat(names," "))
        end
    end
    local function filter()
        filtered={}
        if query==false or sharing.code(query)then page=1;return end
        local terms,others={},{}
        for term in fold(query):gmatch("%S+")do terms[#terms+1]=term end
        for _,row in ipairs(rows)do
            if matches(row.byName,terms)then filtered[#filtered+1]=row
            elseif matches(row.searchText,terms)then others[#others+1]=row end
        end
        for _,row in ipairs(others)do filtered[#filtered+1]=row end
        page=math.max(1,math.min(page,math.ceil(#filtered/PAGE_SIZE)))
    end
    local function reload(ctx,refresh)
        rows,warning=store.list(nil,refresh)
        index(ctx);filter()
    end
    local function clearQuery(w)
        query,page="",1
        w:OSPlus_SetLibrarySearch("")
        queryRevision=w.OverlayLibraryQueryRevision
    end
    local function browse(w,ctx,pt,message)
        self.slot,file,err,raw,painted,confirm,shared=nil,nil,nil,nil,nil,nil,nil
        shownPt=pt
        local first=(page-1)*PAGE_SIZE+1
        local last=math.min(#filtered,page*PAGE_SIZE)
        local counter,empty="",""
        if #filtered==0 then
            if query==false then empty=pt and "Use até 128 caracteres na busca." or "Search with up to 128 characters."
            elseif sharing.code(query)then empty=lookupError and shareError(lookupError,pt)
                or (pt and "Buscando treino…" or "Finding setup…")
            elseif warning then empty=reason(warning,pt)
            elseif #rows==0 then empty=pt and "Salve a formação atual ou cole um código acima." or "Save your lineup or paste a code above."
            else empty=pt and "Nenhum treino encontrado." or "No matching setups." end
        else counter=("%d–%d / %d"):format(first,last,#filtered)end
        local notice=message or warning=="io" and readOnly(pt) or warning and reason(warning,pt) or ""
        w:OSPlus_SetLibraryView(page>1,last<#filtered,counter,notice,empty)
        -- Resolve only the art visible on this page. No native references
        -- survive this callback, even when a striker appears on every row.
        local art={}
        local function visible(id)
            if not id then return end
            if not art[id]then art[id]={label(ctx,id)}end
            return art[id][1],art[id][2]
        end
        for i=first,last do
            local row=filtered[i]
            local map,data=visible(row.map)
            local faces={}
            for j,bot in ipairs(row.bots)do local _,asset=visible(bot.characterId);faces[j]=asset end
            local description=row.error and reason(row.error,pt) or map or (pt and "Mapa indisponível" or "Unavailable map")
            w:OSPlus_SetLibraryRow(i-first,row.name,description,stats(row,pt),
                faces[1],faces[2],faces[3],faces[4],faces[5],faces[6],data)
        end
    end
    local function read(w,slot)
        self.slot,confirm,painted,shared,pending=slot,nil,nil,nil,nil
        file,err,raw=nil,nil,nil
        if slot~=0 then file,err,raw=store.read(slot)end
        w:OSPlus_SetPresetName(file and file.name or "")
    end
    local function show(w,ctx,pt,message)
        local title,detail,known,map,cards
        local visual=w.OSPlus_SetPresetPreview and w.OSPlus_SetPresetBot
        shownPt=pt
        shownCanMap=ctx.canMap==true
        local otherMap=file~=nil and ctx.mapId~=file.map
        local fresh,received=self.slot==0,self.slot==RECEIVED
        if file then
            title=file.name
            if painted and painted.pt==pt and painted.file==file then
                detail,known,map=painted.detail,painted.known,painted.map
            else
                detail,known,map,cards=lines(file,ctx,pt)
            end
            if not known then message=message or (pt and "Mapa, personagem ou despertar indisponível." or "Map, striker or awakening unavailable.")
            elseif otherMap and not shownCanMap then
                message=message or (pt and "Em Configurar treino, troque o mapa para " or "In Set up, change the map to ")..map.."."
            end
        elseif fresh and visual and live and #live>0 then
            title=pt and "Formação atual" or "Current lineup"
            detail=""
            map=label(ctx,ctx.mapId)
            if not painted or painted.pt~=pt then
                cards={terrain=ctx.mapData}
                for i,item in ipairs(live)do
                    local name,art=label(ctx,item.id)
                    local level=item.level and ((pt and "Nv. " or "Lv. ")..item.level) or ""
                    cards[i]={art=art,team=item.team,name=item.name or name or "Bot",
                        side=(pt and "Time " or "Team ")..item.team,mode=level,
                        summary=item.name and name or (pt and "Na arena" or "On the field"),
                        breakdown=pt and "Salvar inclui posição, despertares e ações." or "Saving includes position, awakenings and behavior."}
                end
            end
        elseif fresh then
            title=pt and "Formação atual" or "Current lineup"
            detail=pt and "Adicione um bot antes de salvar." or "Add a bot before saving."
        else
            title=store.filename(self.slot)
            detail=reason(err,pt)
        end
        local action=confirm and confirm.action
        local busy=job~=nil
        local canEdit=not busy and not confirm and not pending
        if pending then
            if pending.verb=="share"then message=pt and "Compartilhando…" or "Sharing…"
            elseif pending.verb=="copy"then message=pt and "Copiando…" or "Copying…" end
        end
        if visual and (cards or not painted or painted.pt~=pt or painted.file~=file) then
            local n=cards and #cards or 0
            w:OSPlus_SetPresetPreview(cards and cards.terrain or nil,
                previewMap(map,file and file.core or fresh and liveCore,pt)
                    or (file and (pt and "Mapa indisponível" or "Unavailable map") or ""),
                n>0 and (n..(n==1 and " bot" or " bots")) or "",n)
            for i=1,n do
                local row=cards[i]
                w:OSPlus_SetPresetBot(i-1,row.art,row.team,row.name,row.side,row.mode,row.summary,row.breakdown)
            end
            -- Retain scalars and parsed data only. Confirmations and progress
            -- messages must not close a drawer or request the brushes again.
            painted={file=file,pt=pt,known=known,map=map,detail=detail}
        end
        local update=pt and "Atualizar" or "Update"
        local saveCaption=fresh and (pt and "Salvar" or "Save") or received and (pt and "Salvar cópia" or "Save copy") or update
        local canWrite=canEdit and warning~="io"
        if warning=="io" then message=message or readOnly(pt)end
        local canManage=canWrite and file~=nil and not received
        local shareCaption=pt and "Compartilhar" or "Share"
        local changeMap=pt and "Trocar mapa" or "Switch map"
        w:OSPlus_SetPresetView(fresh and 0 or received and 4 or 1,title,visual and file and "" or detail,message or "",
            canWrite and (fresh or file~=nil),canEdit and known==true and (not otherMap or shownCanMap),
            canEdit and file~=nil and not received and not shared,busy,saveCaption,
            otherMap and changeMap or (pt and "Carregar" or "Load"),shareCaption)
        local deleteCaption=pt and "Excluir" or "Delete"
        local confirmCaption=action==SHARE and shareCaption or action==DELETE and deleteCaption
            or action==LOAD and (otherMap and changeMap or (pt and "Substituir bots" or "Replace lineup"))
            or action and (pt and "Substituir" or "Replace") or ""
        w:OSPlus_SetLibraryActions(canManage,canManage,deleteCaption,action~=nil,"",confirmCaption)
        local author=shared and shared.creator or file and file.creator
        w:OSPlus_SetSetupSharing(author and ((pt and "por " or "by ")..author) or "",
            shared and not action and shared.code or "",canEdit and shared~=nil)
    end
    local function sourceChanged(w,ctx,pt)
        reload(ctx,true)
        read(w,self.slot);show(w,ctx,pt,reason("changed",pt))
    end
    local function verifySource(w,ctx,pt)
        if self.slot==RECEIVED then return file~=nil end
        local _,errorCode,bytes=store.read(self.slot)
        if bytes==raw and err==errorCode then return true end
        sourceChanged(w,ctx,pt);return false
    end
    local function stable(p,ctx,waiting)
        local scenario=p.scenarioSnapshot()
        if waiting and scenario.busy then return end
        assert(ctx.canManageShared and ctx.ready and scenario.paused and not scenario.busy and scenario.canEdit,
            "Pause Setup before editing bots")
        local roster=p.setupSnapshot()
        if waiting and roster.pending then return end
        assert(not roster.error,roster.error)
        assert(roster.canManageShared and not roster.pending,"Practice setup is busy")
        return roster,scenario
    end
    -- Return to the preview, never to a destructive action. A new world has
    -- its own catalog, lineup, ownership and confirmation requirements.
    function self:resumePreview(w,ctx,pt,preview)
        if opened or ctx.mapId~=preview.map or ctx.revision~=preview.revision then return false end
        local received=preview.slot==RECEIVED
        if received then
            file=store.fromPortable(preview.bytes)
            if not file then return false end
            file.creator=preview.creator
            if file.map~=ctx.mapId or not store.validate(file) then reset();return false end
        end
        origin,scope=3,session(ctx,ctx.revision)
        query,page=preview.query or "",preview.page or 1
        reload(ctx,false)
        w:OSPlus_Open(8)
        if not w.IsOpen or w.ActiveKind~=8 then reset();return false end
        opened=true
        w:OSPlus_SetLibrarySearch(query)
        queryRevision=w.OverlayLibraryQueryRevision
        if received then
            self.slot=RECEIVED
            w:OSPlus_SetPresetName(file.name)
        else
            read(w,preview.slot)
            if raw~=preview.bytes then
                reload(ctx,true)
                browse(w,ctx,pt,reason("changed",pt))
                return true
            end
        end
        show(w,ctx,pt)
        return true
    end
    local function currentLineup(w,ctx,pt,roster,scenario)
        previewRoster(roster,scenario)
        if sharing.code(query)then clearQuery(w);filter()end
        read(w,0);show(w,ctx,pt)
    end
    function self:openSave(w,p,ctx,pt)
        if opened or not w.IsOpen or (w.ActiveKind~=3 and w.ActiveKind~=6)
            or w.SessionRevision~=ctx.revision or not ctx.host or not ctx.setupHeld then return end
        local roster,scenario=stable(p,ctx)
        if not M.canSave(p,ctx,roster,scenario)then return end
        origin=w.ActiveKind
        clearQuery(w)
        reload(ctx,false)
        w:OSPlus_Open(8)
        opened,scope,direct=true,session(ctx,ctx.revision),true
        currentLineup(w,ctx,pt,roster,scenario)
        return true
    end
    local function applyNext(w,p,revision,ctx,pt)
        local phase=job
        local pending=phase.waiting
        if pending then
            if os.time()>=phase.deadline then error("Bot update timed out") end
            -- Both native removal and spawn temporarily release the owned
            -- pause. Never dispatch a second mutation while either is pending.
            if not ctx.ready or not ctx.canManageShared or not ctx.setupHeld then return end
        end
        local snapshot=stable(p,ctx,pending)
        if not snapshot then return end
        local after=bots(snapshot)
        if pending and pending.remove then
            assert(snapshot.status=="Bot removed" and sameRoster(phase.roster,after,nil,pending.remove),
                "Bot removal could not be verified")
            phase.removed=phase.removed+1
            phase.roster=after;phase.waiting=nil
        elseif pending then
            local token=snapshot.newBotToken
            local row=token and after[token]
            assert(snapshot.status=="Bot ready" and row and row.bot and not phase.roster[token]
                and row.team==pending.team and row.id==pending.characterId and row.name==pending.name
                and sameRoster(phase.roster,after,token),
                "Bot did not finish loading")
            phase.steps[phase.index].token=token
            phase.roster=after;phase.waiting=nil;phase.index=phase.index+1
        else
            assert(sameRoster(phase.roster,after),"Practice lineup changed")
        end
        local token=phase.removals[phase.removed+1]
        if token then
            assert(after[token] and after[token].bot,"Practice lineup changed")
            local receipt=p.removeLayoutBot(token,revision)
            assert(receipt and receipt.kind=="remove" and receipt.token==token and receipt.status=="pending",
                "Bot removal could not be verified")
            phase.waiting={remove=token}
            phase.deadline=os.time()+7 -- native controller cleanup allows five seconds
            show(w,ctx,pt,(pt and "Substituindo bots " or "Replacing bots ")..(phase.removed+1).."/"..#phase.removals.."…")
            return
        end
        -- Reuse matching actors and only spawn what the confirmed file needs.
        for i=phase.index,#phase.steps do
            local step=phase.steps[i]
            if step.token then
                assert(p.applyLayoutBot(step.token,step.row,revision)==true,"Bot was not updated")
                phase.roster[step.token].name=step.row.name
                phase.index=i+1
            else
                phase.waiting=step.row
                local receipt=p.spawnLayoutBot(step.row,revision)
                assert(receipt and receipt.timeoutSeconds,"Bot did not finish loading")
                phase.deadline=os.time()+math.min(receipt.timeoutSeconds,45)+2
                show(w,ctx,pt,(pt and "Adicionando bot " or "Adding bot ")..i.."/"..#phase.steps.."…")
                return
            end
        end
        -- A native spawn briefly releases the pause. Recheck the full
        -- formation after the last one before reporting it ready.
        assert(p.finishBotLayout(phase.steps,revision)==true,"Bot setup could not be verified")
        if file.core then
            assert(p.scenarioAction("coreLoad",revision,file.core)==true,"Core setup could not be applied")
        end
        if p.rememberLayout then
            p.rememberLayout(self.slot,ctx.mapId,coreFrom(p.scenarioSnapshot()),phase.steps)
        end
        job=nil
        show(w,ctx,pt)
        w:OSPlus_Open(6)
        w:OSPlus_SetStatus(pt and "Treino carregado. Inicie quando quiser." or "Setup loaded. Start when ready.")
        reset()
    end
    local function editedName(w)
        local name=text(w.OverlayPresetName:GetText())
        -- The codec rejects oversized names. Avoid an expensive trim on a
        -- large paste, and never turn that input into an automatic name.
        return #name>512 and name or name:match("^%s*(.-)%s*$")
    end
    local function defaultName(ctx,first,pt)
        local striker=label(ctx,first.characterId) or "Bot"
        local map=label(ctx,ctx.mapId) or (pt and "Treino" or "Practice")
        local base=short((striker.." · "..map):gsub("[%z\1-\31\127/\\]"," "),40)
        local used={}
        for _,row in ipairs(rows)do used[row.name]=true end
        local name=base
        local i=2
        while used[name]do name=base.." "..i;i=i+1 end
        return name
    end
    local function saved(w,ctx,pt,id,code,message)
        if id then
            if self.slot==0 or self.slot==RECEIVED then clearQuery(w)end
            reload(ctx,false)
            read(w,id)
            show(w,ctx,pt,message)
        elseif code=="changed" and self.slot~=0 and self.slot~=RECEIVED then sourceChanged(w,ctx,pt)
        else show(w,ctx,pt,reason(code,pt))end
    end
    -- Called by the shared Back/Esc route. A false result delegates the
    -- outermost transition to the caller's normal Setup/Bots navigation.
    function self:back(w,p,revision,ctx,pt)
        if not opened or not w.IsOpen or w.ActiveKind~=8 then return false end
        if job or not ctx.host or revision~=ctx.revision or w.SessionRevision~=revision or scope~=session(ctx,revision)then return true end
        if confirm then confirm=nil;show(w,ctx,pt);return true end
        if direct then return false end
        if self.slot then pending=nil;browse(w,ctx,pt);return true end
        return false
    end
    local function lookup(w,ctx,pt)
        pending,lookupError=nil,nil
        local code=sharing.code(query)
        if code then pending,lookupError=sharing.begin("get",code)end
        filter();browse(w,ctx,pt)
    end
    local function complete(w,ctx,pt)
        local reply=sharing.poll(pending)
        if not reply then return end
        local verb=pending.verb
        pending=nil
        if verb=="get"then
            if not reply.layout then lookupError=reply.status;browse(w,ctx,pt);return end
            clearQuery(w);filter()
            self.slot,file,painted,confirm,shared=RECEIVED,reply.layout,nil,nil,nil
            w:OSPlus_SetPresetName(file.name)
            show(w,ctx,pt)
        elseif reply.status~="ok"then show(w,ctx,pt,shareError(reply.status,pt))
        elseif verb=="copy"then show(w,ctx,pt,pt and "Código copiado." or "Code copied.")
        else shared=reply;show(w,ctx,pt)end
    end
    local function request(w,p,revision,ctx,action,pt)
        if action==BACK then
            if not self:back(w,p,revision,ctx,pt)then w:OSPlus_Open(origin);reset()end
            return
        end
        if not self.slot then
            if action>=FIRST_ROW and action<FIRST_ROW+PAGE_SIZE then
                local row=filtered[(page-1)*PAGE_SIZE+action-FIRST_ROW+1]
                if not row then return end
                read(w,row.id)
                show(w,ctx,pt)
            elseif action==PREV and page>1 or action==NEXT and page*PAGE_SIZE<#filtered then
                page=page+(action==PREV and -1 or 1)
                browse(w,ctx,pt)
            elseif action==REFRESH and not pending then
                if sharing.code(query)then lookup(w,ctx,pt)else reload(ctx,true);browse(w,ctx,pt)end
            elseif action==NEW then
                currentLineup(w,ctx,pt,stable(p,ctx))
            end
            return
        end
        if pending then return end
        local prior=confirm
        if action==CANCEL then
            if prior then confirm=nil;show(w,ctx,pt)end
            return
        end
        if action==CONFIRM then
            if not prior then return end
            confirm=nil
            if prior.deadline<=os.time()then show(w,ctx,pt);return end
            action=prior.action
        elseif prior then return end
        if action==COPY and shared then
            local why
            pending,why=sharing.begin("copy",shared.code)
            show(w,ctx,pt,why and shareError("clipboard",pt));return
        end
        if action==REFRESH and self.slot~=RECEIVED then
            if self.slot==0 then previewRoster(stable(p,ctx))end
            read(w,self.slot);show(w,ctx,pt);return
        end
        if action~=SAVE and action~=RENAME and action~=DELETE and action~=SHARE and action~=LOAD then return end
        if warning=="io" and (action==SAVE or action==RENAME or action==DELETE)then return end
        if self.slot~=0 and (not file or not verifySource(w,ctx,pt))then return end
        local function prompt(key,message,roster)
            if prior and prior.action==action and prior.key==key and prior.deadline>os.time()
                and (not roster or prior.roster and sameRoster(prior.roster,roster))then return false end
            confirm={action=action,key=key,roster=roster,deadline=os.time()+12}
            show(w,ctx,pt,message);return true
        end
        if action==SHARE and file and not shared and self.slot~=RECEIVED then
            if prompt(raw,pt and "Quem tiver o código verá o treino, os nomes dos bots e seu nome de jogador."
                or "Anyone with the code can see this setup, bot names and your player name.")then return end
            local why
            pending,why=sharing.begin("share",file)
            show(w,ctx,pt,why and shareError(why,pt));return
        end
        if action==DELETE and file and self.slot~=RECEIVED then
            if prompt(raw,pt and "Excluir este treino da biblioteca?" or "Delete this setup from the library?")then return end
            local ok,code=store.delete(self.slot,nil,raw)
            if ok then
                if p.forgetLayout then p.forgetLayout(self.slot)end
                reload(ctx,false);browse(w,ctx,pt,pt and "Treino excluído." or "Setup deleted.")
            else saved(w,ctx,pt,nil,code)end
            return
        end
        local invalidName=pt and "Use até 48 caracteres, sem barras." or "Use up to 48 characters without slashes."
        if action==RENAME and file and self.slot~=RECEIVED then
            local name=editedName(w)
            if name=="" or not store.validate({name=name,map=file.map,bots=file.bots,core=file.core})then
                show(w,ctx,pt,invalidName);return
            end
            if name==file.name then show(w,ctx,pt,pt and "Digite o novo nome." or "Enter a new name.");return end
            local ok,code=store.rename(self.slot,name,nil,raw)
            saved(w,ctx,pt,ok and self.slot,code,pt and "Nome atualizado." or "Setup renamed.");return
        end
        if action==SAVE and self.slot==RECEIVED and file then
            -- A community copy uses the preview's contents, never the live
            -- roster or the host's Retry point.
            local name=editedName(w)
            local data={name=name~="" and name or file.name,map=file.map,bots=file.bots,core=file.core,creator=file.creator}
            if not store.validate(data)then show(w,ctx,pt,invalidName);return end
            local id,code=store.create(data)
            saved(w,ctx,pt,id,code,pt and "Treino adicionado à biblioteca." or "Setup added to library.");return
        end
        if action==SAVE and self.slot~=RECEIVED then
            local roster,scenario=stable(p,ctx)
            local name=editedName(w)
            local lineup,assignments=p.captureBotLayout(revision)
            if #lineup==0 then show(w,ctx,pt,pt and "Adicione um bot em Configurar treino." or "Add a bot in Setup first.");return end
            if name=="" then name=file and file.name or defaultName(ctx,lineup[1],pt) end
            local data={name=name,map=ctx.mapId,bots=lineup,core=coreFrom(scenario)}
            if not store.validate(data)then show(w,ctx,pt,invalidName);return end
            local id,code
            if file then
                local key=tostring(scenario.generation)..":"..tostring(p.botRuleGeneration())..":"..name
                if prompt(key,pt and "Substituir o treino salvo pela formação atual?" or "Replace this setup with the current lineup?",bots(roster))then return end
                local ok
                ok,code=store.write(self.slot,data,nil,raw)
                if ok then id=self.slot end
            else id,code=store.create(data)end
            if not id then saved(w,ctx,pt,nil,code);return end
            if p.rememberLayout then p.rememberLayout(id,ctx.mapId,data.core,assignments)end
            -- Portable data is durable before capturing live timers. A cast
            -- may temporarily prevent the session checkpoint from changing.
            local invoked,captured,why=pcall(p.scenarioAction,"save",revision)
            local message=pt and "Treino salvo. Ponto de repetição atualizado." or "Setup saved. Retry point updated."
            if not invoked or not captured then
                local detail=invoked and (why or "capture refused") or captured
                if p.log then pcall(p.log,"PRESET saved without updating Retry: "..tostring(detail))end
                message=pt and "Formação salva. Inicie para atualizar o ponto de repetição."
                    or "Lineup saved. Start to update Retry."
            end
            saved(w,ctx,pt,id,nil,message);return
        end
        if action==LOAD and file and ctx.mapId~=file.map then
            local _,known,map=lines(file,ctx,pt)
            if not known or not ctx.canMap or not p.chooseMap then show(w,ctx,pt);return end
            local roster,scenario=stable(p,ctx)
            local replace=scenario.saved or scenario.canRetry
            local launch=scenario.corePositioned or scenario.coreAimed or (scenario.coreSpeed or 0)>0
            if replace or launch or #roster.roster>1 or prior then
                local key=table.concat({file.map,scenario.generation,p.botRuleGeneration(),tostring(replace),tostring(launch)},":")
                local question=(pt and "Ir para " or "Switch to ")..map
                if replace then question=question..(pt and " e apagar o ponto de Repetir" or " and clear the Retry point")
                elseif launch then question=question..(pt and " e redefinir o lançamento" or " and reset the Core launch") end
                if prompt(key,question.."?",bots(roster)) then return end
            end
            local bytes=self.slot==RECEIVED and store.portable(file) or raw
            if not bytes then show(w,ctx,pt,reason("invalid",pt));return end
            local ok,result=pcall(p.chooseMap,file.map,revision,{slot=self.slot,bytes=bytes,
                creator=file.creator,query=query,page=page})
            if not ok or type(result)~="table" or result.unchanged then
                if p.log then p.log("PRESET map switch refused: "..tostring(result)) end
                show(w,ctx,pt,pt and "Não foi possível trocar o mapa. Tente de novo." or "Could not switch maps. Try again.")
                return
            end
            reset()
            return "mapTravel"
        end
        if action==LOAD and file and ctx.mapId==file.map and select(2,lines(file,ctx,pt))then
            local roster,scenario=stable(p,ctx)
            local proposed,why=plan(file,roster,pt)
            if not proposed then show(w,ctx,pt,why);return end
            assert(p.validateBotLayout(file.bots,revision,proposed.removals)==true,"Invalid Practice bot setup")
            if file.core then assert(p.scenarioAction("coreValidate",revision,file.core)==true,"Invalid Core setup") end
            local replace=scenario.saved or scenario.canRetry
            local key=tostring(scenario.generation)..":"..tostring(p.botRuleGeneration())..":"..tostring(replace)
            local changesCore=file.core and (scenario.corePositioned or scenario.coreAimed or (scenario.coreSpeed or 0)>0)
            if proposed.existing>0 or replace or changesCore or prior and prior.action==LOAD then
                local question=file.core and (pt and "Substituir os bots e o lançamento do Núcleo" or "Replace the bots and Core launch")
                    or (pt and "Substituir a formação atual" or "Replace the current lineup")
                if replace then question=question..(pt and " e apagar o ponto de Repetir" or " and clear the Retry point") end
                if prompt(key,question.."?",proposed.roster) then return end
            end
            assert(p.beginBotLayout(revision)==true,"Practice setup is busy")
            if p.forgetLayout then p.forgetLayout()end
            replacing=true
            job=proposed;applyNext(w,p,revision,ctx,pt);return
        end
        show(w,ctx,pt)
    end
    function self:tick(w,p,revision,ctx,action,blocked,pt)
        replacing=false
        local intent=type(action)=="number" and action%1==0 and
            (action>=OPEN and action<=REFRESH or action>=CONFIRM and action<FIRST_ROW+PAGE_SIZE)
        local inLibrary=w.IsOpen==true and w.ActiveKind==8
        if not intent and not inLibrary and not opened then return false end
        local accepted=intent and revision==w.OverlayPendingRevision and revision==ctx.revision
        if intent then w:OSPlus_ClearOverlayIntent() end
        local current=session(ctx,revision)
        if not inLibrary and not (accepted and action==OPEN and w.IsOpen and (w.ActiveKind==3 or w.ActiveKind==6 or w.ActiveKind==7))then
            local notice
            if job then
                if ctx.host and current==scope then
                    notice=pt and "Carga interrompida. Confira se os bots mudaram em Configurar treino."
                        or "Load interrupted. Check Set up for partial changes."
                end
                job=nil;show(w,ctx,pt)
            end
            reset();return false,false,notice
        end
        if not ctx.host or w.SessionRevision~=revision or opened and current~=scope then
            if job then job=nil;show(w,ctx,pt)end
            if inLibrary then w:OSPlus_Close(false)end
            reset();return false
        end
        local ok,why=pcall(function()
            if blocked or w.BotPlacing then
                if confirm then confirm=nil;show(w,ctx,pt)end
                if job and os.time()>=job.deadline then error("Bot update timed out")end
                return
            end
            if job then applyNext(w,p,revision,ctx,pt);return end
            if accepted and action==OPEN and not inLibrary then
                local scenario=p.scenarioSnapshot()
                assert(ctx.ready and ctx.canManageShared and scenario.canEdit and not scenario.busy,"Practice setup is busy")
                if not scenario.paused then assert(p.scenarioAction("edit",revision)~=false,"Pause Setup before editing bots")end
                origin=w.ActiveKind
                clearQuery(w)
                reload(ctx,false)
                w:OSPlus_Open(8);opened=true;scope=current
                browse(w,ctx,pt);return
            end
            if not opened then return end
            if shownPt~=pt or file and file.map~=ctx.mapId and shownCanMap~=(ctx.canMap==true) then
                -- Keep the query, draft name, selected file and file revision.
                -- No old action can cross a language or layout change.
                confirm=nil
                index(ctx);filter()
                if self.slot then show(w,ctx,pt)else browse(w,ctx,pt)end
                return
            end
            if not self.slot and w.OverlayLibraryQueryRevision~=queryRevision then
                queryRevision=w.OverlayLibraryQueryRevision
                local value=text(w.OverlayLibraryQuery)
                -- Bound the work before normalization or scanning the index.
                -- A rejected paste must not silently search a truncated name.
                if #value>512 or (utf8.len(value)or 129)>128 then value=false end
                if value~=query then
                    query,page=value,1
                    lookup(w,ctx,pt)
                    -- A concurrent click addresses the old list. Never open
                    -- the result that has just appeared beneath the cursor.
                    if accepted and (action>=FIRST_ROW or action==PREV or action==NEXT)then return end
                end
            end
            if accepted and action~=OPEN then
                if not ctx.ready or not ctx.canManageShared or not ctx.setupHeld then
                    if confirm then confirm=nil;show(w,ctx,pt)end
                    return
                end
                return request(w,p,revision,ctx,action,pt)
            elseif pending then complete(w,ctx,pt)
            elseif confirm and (confirm.deadline<=os.time() or not ctx.ready or not ctx.canManageShared or not ctx.setupHeld)then
                confirm=nil;show(w,ctx,pt)
            end
        end)
        if not ok then
            local text=tostring(why)
            if p.log then p.log("PRESET "..text)end
            local message=pt and "Confira os bots e tente novamente." or "Check the lineup and try again."
            if text:find("blocked",1,true)then message=pt and "Posição bloqueada. Libere o espaço." or "Blocked position. Clear the spot first."
            elseif text:find("queue",1,true)then message=pt and "Espere a troca de fila." or "Wait for the queue change."
            elseif text:find("level",1,true)then message=pt and "Nível incompatível." or "Level unavailable on this map."
            elseif text:find("current ability",1,true)then message=pt and "Retome o treino e deixe a habilidade do bot terminar." or "Resume play and let the bot finish its cast."
            elseif text:find("Core",1,true)then message=pt and "Confira a posição e a direção do Núcleo." or "Check the Core position and direction."
            elseif text:find("lineup changed",1,true)then message=pt and "A formação mudou. Confira os bots." or "Lineup changed. Check the bots."
            elseif text:find("timed out",1,true)then message=pt and "O bot demorou demais. Confira em Configurar treino." or "Bot timed out. Check Setup."
            elseif text:find("Pause Setup",1,true)then message=pt and "Volte a Configurar treino para pausar." or "Return to Setup to pause."
            end
            if job then
                local removed=job.removed>0 and (job.removed..(pt and " removidos. " or " removed. ")) or ""
                message=removed..(job.index-1).."/"..#job.steps..(pt and " concluídos. " or " complete. ")..message
                local ok,roster=pcall(p.setupSnapshot)
                if ok and roster and not roster.pending then previewRoster(roster)else live=nil end
            end
            job,confirm,pending=nil,nil,nil
            if opened and self.slot then show(w,ctx,pt,message)
            elseif opened then browse(w,ctx,pt,message)
            else w:OSPlus_SetStatus(message)end
        end
        return job~=nil,replacing,nil,ok and why=="mapTravel"
    end
    return self
end
return M
