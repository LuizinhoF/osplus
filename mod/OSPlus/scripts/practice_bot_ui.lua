-- Bot-rule UI projection. Cooked BP owns selection, placement, focus and input.
-- The session provider validates every gameplay operation on the host.
local M = {}
local function integer(n) return type(n)=="number" and n==n and n%1==0 end
local function finite(n) return type(n)=="number" and n==n and n~=math.huge and n~=-math.huge end
local function text(v) return type(v)=="string" and v or v:ToString() end
local nativeSlots={[0]=1,[1]=3,[2]=2,[3]=4}
local displaySlots={[1]=0,[3]=1,[2]=2,[4]=3}
local function copy(value)
    if type(value)~="table" then return value end
    local result={};for k,v in pairs(value)do result[k]=copy(v)end;return result
end
local function stationary(snapshot)
    return (snapshot.ai or 0)==0 and snapshot.configured==false and snapshot.hasRecipe~=true
        and not (type(snapshot.steps)=="table" and #snapshot.steps>0)
end
local function stepsFor(snapshot)
    if type(snapshot.steps)=="table" and #snapshot.steps>0 then return copy(snapshot.steps) end
    -- A reactive bot can have no script at all. Only legacy single-action
    -- rules without a step list should materialize a synthetic Strike.
    if (snapshot.ai or 0)>0 or stationary(snapshot) then return {} end
    return {{kind="action",action_slot=nativeSlots[snapshot.actionSlot or 0],
        target_kind=snapshot.target==1 and "core" or snapshot.target==2 and "point" or "participant",
        target_token=snapshot.target~=1 and snapshot.target~=2 and "self" or nil,
        point=snapshot.target==2 and copy(snapshot.point) or nil}}
end
local function recipeKey(steps)
    local parts={}
    for i,step in ipairs(steps)do
        local point=step.point or {}
        parts[i]=table.concat({step.kind or "",tostring(step.action_slot),step.target_kind or "",step.target_token or "",
            tostring(step.seconds),tostring(point.x),tostring(point.y),tostring(point.z),tostring(step.overlap==true)},"/")
    end
    return table.concat(parts,"|")
end
local function needsRepair(snapshot)
    return snapshot.hasRecipe==true and snapshot.configured==false and (snapshot.ai or 0)==0
end
local function reactionFor(snapshot,reactions)
    -- A saved active policy without an explicit delay always uses the host's
    -- default. The editor's last choice only applies to an inactive policy.
    return snapshot.aiReactionMs or (snapshot.ai or 0)==0 and reactions[snapshot.token] or 180
end
local function configuration(snapshot,steps)
    return {actionSlot=snapshot.actionSlot or 0,target=snapshot.target or 0,trigger=snapshot.trigger or 0,
        triggerSlot=snapshot.triggerSlot or 0,delay=snapshot.delay or 0,reactionMs=snapshot.reactionMs,
        exitLeadMs=snapshot.exitLeadMs,steps=steps,ai=snapshot.ai,aiReactionMs=snapshot.aiReactionMs,
        editDraft=needsRepair(snapshot) or nil}
end
local function rememberEdit(self,token,previous,index)
    local history=self.histories[token] or {}
    -- Ordinary edits affect steps only. A starter drill can also save the
    -- original trigger draft so one Undo restores the whole edit.
    history[#history+1]={steps=previous,index=index}
    if #history>20 then table.remove(history,1) end
    self.histories[token]=history
    return history[#history]
end
-- Zero is the overview. Opening or closing a row never edits a rule.
local function toggledIndex(self,index)
    if index==self.selectedIndex and not self.sequenceError then return 0 end
    return index
end
local function reorder(steps,source,destination,selection)
    assert(integer(destination) and destination>=1 and destination<=#steps,"Choose a valid step position")
    local selected=steps[selection]
    table.insert(steps,destination,table.remove(steps,source))
    -- A drag can move a different row past the open one. Follow that step
    -- by identity, including when two waits have the exact same duration.
    if selected then
        for i,step in ipairs(steps)do if step==selected then return i end end
    end
    return 0
end
local function publishEditor(w,steps,index,allowed,canUndo,ai,reactionMs)
    local step=steps[index] or {kind="action",action_slot=1,target_kind="participant",target_token="self"}
    w:OSPlus_SetSequenceEditor(index,step.kind=="wait" and 2 or step.kind=="move" and 3 or 1,displaySlots[step.action_slot] or 0,
        step.target_kind=="core" and 1 or step.target_kind=="point" and 2 or 0,
        math.floor((step.seconds or .3)*1000+.5),allowed,canUndo)
    if w.OSPlus_SetBotBehavior then
        w:OSPlus_SetBotBehavior(ai,reactionMs,step.kind=="move" and step.overlap==true,allowed)
    end
end
local function abilityName(slot,pt)
    local names=pt and {[1]="Golpe",[3]="Primária",[2]="Secundária",[4]="Especial"}
        or {[1]="Strike",[3]="Primary",[2]="Secondary",[4]="Special"}
    return names[slot] or "?"
end
local function canOverlap(steps,index)
    -- The runtime always finishes the previous route before the next Move.
    -- Preserve a saved preference in case a Wait or action is inserted later.
    local step,following=steps[index],steps[index+1]
    return step~=nil and step.kind=="move" and (not following or following.kind~="move")
end
local function sequenceLabel(steps,index,pt,compact)
    local step=steps[index]
    if step.kind=="wait" then return pt and "Aguardar" or "Wait",tostring(math.floor((step.seconds or 0)*1000+.5)).." ms" end
    if step.kind=="move" then
        if compact then
            local overlap=step.overlap and canOverlap(steps,index)
            return pt and "Mover" or "Move",overlap and (pt and "Em movimento" or "While moving")
                or (pt and "Aguardar chegada" or "Wait for arrival")
        end
        local detail=step.overlap and (pt and "Continuar em movimento" or "Continue while walking")
            or (pt and "Até chegar ao destino" or "Continue on arrival")
        return pt and "Mover até o ponto" or "Move to point",detail
    end
    if compact then
        local aim=step.target_kind=="core" and (pt and "Núcleo" or "Core")
            or step.target_kind=="point" and (pt and "Ponto marcado" or "Marked point")
            or (pt and "Eu" or "Me")
        return abilityName(step.action_slot,pt),(pt and "Mira · " or "Aim · ")..aim
    end
    local aim=step.target_kind=="core" and (pt and "Na direção do Núcleo" or "Toward the Core")
        or step.target_kind=="point" and (pt and "Ponto fixo na arena" or "Fixed arena point")
        or (pt and "Na minha direção" or "Toward me")
    return abilityName(step.action_slot,pt),aim
end
local function triggerTiming(rule,pt)
    local ms=rule.reactionMs or math.floor((rule.delay or 0)*1000+.5)
    if rule.trigger==4 then
        return math.max(25,math.min(10000,rule.exitLeadMs or 150))..
            (pt and " ms antes da saída prevista do Núcleo" or " ms before predicted Core exit")
    elseif rule.trigger==3 then
        if ms==0 then return pt and "Quando o Núcleo entrar no alcance" or "When Core enters range" end
        return ms..(pt and " ms após o Núcleo entrar no alcance" or " ms after Core enters range")
    elseif rule.trigger==2 then
        local ability=abilityName(nativeSlots[rule.triggerSlot or 0],pt)
        if ms==0 then return (pt and "Quando eu usar " or "When I use ")..ability end
        return ms..(pt and " ms após eu usar " or " ms after I use ")..ability
    elseif rule.trigger==1 then
        return ms..(pt and " ms após o início" or " ms after Start")
    end
    return pt and "Ao iniciar" or "On Start"
end
local function stepTiming(steps,index,trigger,pt)
    if not steps[index] or steps[index].kind~="action" then return "" end
    local prior=steps[index-1]
    if not prior then return trigger end
    if prior.kind=="move" then
        if prior.overlap then return pt and "Durante o movimento" or "While moving" end
        return pt and "Ao chegar" or "On arrival"
    end
    if prior.kind=="wait" then
        local duration=math.floor(prior.seconds*1000+.5).." ms"
        local move=steps[index-2]
        if move and move.kind=="move" then
            if move.overlap then return duration..(pt and " após começar a andar" or " after movement starts") end
            return duration..(pt and " após a chegada" or " after arrival")
        end
        return (pt and "Após esperar " or "After waiting ")..duration
    end
    return (pt and "Após " or "After ")..abilityName(prior.action_slot,pt)
end
local function publishStepContext(w,steps,index,trigger,pt)
    if w.OSPlus_SetStudioStepContext then
        w:OSPlus_SetStudioStepContext(canOverlap(steps,index),stepTiming(steps,index,trigger,pt))
    end
end
local function holdStatus(value,pt)
    if type(value)~="string" then return nil end
    local reason="Hold/release bot actions are not supported yet"
    -- Recognize this exact native guard, optionally wrapped by Lua's file/line
    -- prefix. Keep other diagnostics intact rather than stripping errors broadly.
    if value~=reason and not value:match("^.-%.lua:%d+:%s*"..reason.."$") then return nil end
    return pt and "Esta habilidade exige segurar e soltar o botão. Escolha uma habilidade ativada ao pressionar uma vez."
        or "This ability requires holding and releasing its button. Choose an ability activated by a single press."
end
local ruleStatus={
    ["Sequence complete"]={"Finished","Concluída"},
    ["Practice Core is unavailable"]={"Spawn the Core or choose another aim target.","Crie o Núcleo ou escolha outro alvo para a mira."},
    ["Choose a marked aim point first"]={"Choose an aim point on the arena first.","Escolha primeiro um ponto de mira na arena."},
    ["Choose a movement destination first"]={"Choose a destination on the arena.","Escolha um destino na arena."},
    ["The sequence changed. Select the step again"]={"The sequence changed. Select the step again.","A sequência mudou. Selecione a etapa novamente."},
    ["Bot placement was blocked; previous position retained"]={"Position blocked. Choose a clear spot.","Posição bloqueada. Escolha uma área livre."},
    ["Bot changed while choosing a point"]={"Bot changed. Pick the point again.","O bot mudou. Marque o ponto novamente."},
    ["Selected bot is not ready"]={"Wait for this bot to be ready.","Aguarde o bot ficar pronto."},
    ["Player ability triggers are unavailable in this session"]={"Ability triggers are unavailable. Choose a different trigger.","Gatilhos por habilidade indisponíveis. Escolha outra condição."},
    ["Practice bot cannot be placed during a cast"]={"Wait for the bot to finish casting before moving it.","Aguarde o fim da habilidade para mover o bot."},
    ["Invalid bot placement"]={"Choose a point on the arena floor.","Selecione um ponto no chão da arena."},
    ["Practice supports up to six bots and twelve participants"]={"Lineup full. Remove a bot to make room.","Limite atingido. Remova um bot para abrir espaço."},
    ["Bot spawning unavailable"]={"Wait for the current change to finish before adding a bot.","Aguarde o fim da alteração antes de adicionar um bot."},
    ["Invalid floor point"]={"Choose a point on the arena floor.","Selecione um ponto no chão da arena."},
    ["Invalid aim point"]={"Choose a point on the arena floor.","Selecione um ponto no chão da arena."},
    ["Path blocked; move the destination or add a waypoint"]={"Path blocked. Move the destination or add a waypoint.","Caminho bloqueado. Ajuste o destino ou crie um ponto intermediário."},
    ["Movement timed out; shorten the route"]={"Move timed out. Shorten the route.","Tempo esgotado. Encurte o trajeto."},
    ["Walking bot is no longer ready"]={"Bot unavailable. Check the route and try again.","Bot indisponível. Confira o trajeto e tente de novo."},
    ["Movement destination is outside the arena"]={"Choose a destination inside the arena.","Marque um destino dentro da arena."},
    ["Native bot walking was rejected"]={"Bot could not move. Check the destination.","O bot não conseguiu andar. Confira o destino."},
    ["Bot timer was rejected"]={"Wait did not start. Try again.","A espera não iniciou. Tente novamente."},
    ["Action queue is full"]={"Too many actions at once. Try again.","Muitas ações ao mesmo tempo. Tente novamente."},
    ["Practice trigger Core changed"]={"Core changed. Restart the drill.","O Núcleo mudou. Reinicie o treino."},
    ["Practice ability range changed"]={"Range changed. Check this trigger.","O alcance mudou. Confira este gatilho."},
    ["Review the bot's range after changing awakenings"]={"Review this bot's range after changing awakenings.","Confira o alcance do bot após trocar os despertares."},
    ["Practice host movement changed"]={"Host movement changed. Restart the drill.","O movimento do líder mudou. Reinicie o treino."},
    ["Practice ability range changed; configure this rule again"]={"Range changed. Adjust the trigger to refresh its preview.","O alcance mudou. Ajuste o gatilho para atualizar a prévia."},
    ["Native Core range observation was rejected"]={"Could not track the Core. Check the trigger.","Não foi possível acompanhar o Núcleo. Confira o gatilho."},
    ["Manual action queued"]={"Ready to act","Ação preparada"},
    ["Stopped"]={"Stopped","Interrompida"},
    ["waiting for previous ability"]={"Finishing the previous ability","Terminando a habilidade anterior"},
    ["previous ability timed out"]={"Stopped. The previous ability is still active.","Parou. A habilidade anterior ainda está ativa."},
    ["Practice clock unavailable"]={"Practice timer unavailable. Try again.","Cronômetro indisponível. Tente de novo."},
    ["Practice sequence target changed"]={"Target changed. Check the aim and restart.","O alvo mudou. Confira a mira e reinicie."},
    ["Wait timer was rejected"]={"Wait did not start. Try again.","A espera não iniciou. Tente novamente."},
    ["Movement was rejected"]={"Could not move. Check the destination.","Movimento recusado. Confira o destino."},
    ["ability still recovering; increase the preceding wait"]={"Ability still active. Add more time before this step.","Habilidade ainda ativa. Aumente a espera antes desta etapa."},
    ["Action rejected: cooldown, targeting or current ability state"]={"Action failed. Check level, cooldown and aim.","A ação falhou. Confira nível, recarga e mira."},
    ["Practice bot ability is unavailable"]={"Ability unavailable. Choose another.","Habilidade indisponível. Escolha outra."},
    ["Practice ability activity is unavailable"]={"Could not check the bot’s abilities. Try again.","Falha ao verificar as habilidades do bot. Tente de novo."},
    ["action requested"]={"Action requested","Ação solicitada"},
    ["walking to destination"]={"Moving to the destination","A caminho do destino"},
    ["Bot moved"]={"Bot repositioned","Bot reposicionado"},
    ["Bot team changed"]={"Team changed","Time alterado"},
    ["Editing setup"]={"Ready to start","Pronta para iniciar"},
    ["Wait must be between 0 and 60000 ms"]={"Wait must be between 0 and 60000 ms.","A espera deve ficar entre 0 e 60000 ms."},
    ["Choose a valid step position"]={"Choose an existing step position.","Escolha uma posição existente na sequência."},
    ["There are no sequence edits to undo"]={"There are no sequence edits to undo.","Não há edições de sequência para desfazer."},
    ["Use a bot name with 1 to 32 characters"]={"Use a bot name with 1 to 32 characters.","Use um nome de bot com 1 a 32 caracteres."},
    ["Review the sequence before running it"]={"Review the sequence before running it.","Revise a sequência antes de executá-la."},
    ["Start the restored setup before changing it"]={"Start the restored setup before changing it.","Inicie o cenário restaurado antes de alterá-lo."},
    ["Practice reset cleanup is pending; select Start to resume Practice"]={"Reset is still paused. Select Start to resume Practice.","A restauração ainda está pausada. Selecione Iniciar para retomar o treino."},
    ["Choose an action and start when ready"]={"Choose an action and start when ready","Escolha uma ação e inicie quando estiver pronto."},
    ["Waiting for action"]={"Waiting for action","Aguardando a ação."},
    ["Watching for the Core"]={"Watching for the Core","Aguardando o Núcleo entrar no alcance."},
    ["Waiting for the next Core"]={"Waiting for the next Core","Aguardando o próximo Núcleo."},
    ["Core left before reaction"]={"Core left before reaction","O Núcleo saiu do alcance antes da reação."},
    ["Return accepted"]={"Return accepted","Rebatida aceita."},
    ["Return blocked"]={"Return blocked","Rebatida bloqueada."},
    ["walking during next steps"]={"Walking during next steps","Em movimento durante as próximas etapas"},
    ["waiting for arrival"]={"Waiting for arrival","Aguardando a chegada"},
    ["Pause practice to edit bot awakenings"]={"Pause practice to edit bot awakenings.","Pause o treino para editar os despertares do bot."},
    ["Invalid reactive Strike settings"]={"Enter a whole number from 0 to 1000 ms.","Insira um número inteiro de 0 a 1000 ms."},
    ["Bot loadout unavailable"]={"This bot’s awakenings are unavailable.","Os despertares deste bot estão indisponíveis."},
    ["Practice setup is busy"]={"Wait for the current change to finish.","Aguarde a alteração atual terminar."},
    ["Waiting for trigger"]={"Waiting for trigger","Aguardando a condição."},
    ["Waiting for a fresh Core entry"]={"Waiting for the Core to enter range again","Aguardando o núcleo entrar no alcance novamente."},
    ["Waiting for a Core exit forecast"]={"Watching for the Core to leave range","Aguardando o núcleo se aproximar da saída do alcance."},
    ["Forecast changed; waiting for the Core range condition"]={"Core movement changed; waiting for a new range condition","O movimento do núcleo mudou. Aguardando uma nova condição de alcance."},
    ["Action requested"]={"Action requested","Ação solicitada."},
    ["Action accepted"]={"Action accepted","Ação aceita."},
    ["Action rejected"]={"Action rejected","Ação recusada."},
    ["Range uses this action's aim footprint toward the Core"]={"Range follows this action's area toward the Core","O alcance segue a área desta ação na direção do núcleo."},
    ["Range is checked when this rule is configured"]={"Range is checked when this rule is configured","O alcance é verificado ao configurar esta ação."},
    ["Native Core footprint; forecasts use current movement"]={"Range follows this action's area; exit timing estimates current movement","O alcance segue a área desta ação. A saída é estimada pelo movimento atual."},
    ["This ability has no supported Core range footprint"]={"This action does not support Core range triggers yet","Esta ação ainda não aceita condições de alcance do núcleo."},
    ["Core range supports local Direction abilities only"]={"This trigger supports directional abilities centered on the bot","Esta condição aceita habilidades direcionais centradas no bot."},
    ["This ability's native range shape is not supported yet"]={"This trigger supports rectangular or circular ability areas","Esta condição aceita áreas de habilidade retangulares ou circulares."},
    ["Creation-driven ability ranges are not supported yet"]={"Creation-based abilities do not support this trigger yet","Habilidades baseadas em criações ainda não aceitam esta condição."},
    ["Shape-based forward ability offsets are not supported yet"]={"This action's range does not support this trigger yet","O alcance desta ação ainda não aceita esta condição."},
    ["Native ability range offset is unavailable"]={"This action's range cannot be measured. Choose another action","Não foi possível medir o alcance desta ação. Escolha outra."},
    ["Native ability range size is unavailable"]={"This action's range cannot be measured. Choose another action","Não foi possível medir o alcance desta ação. Escolha outra."},
    ["Native ability range width is unavailable"]={"This action's range cannot be measured. Choose another action","Não foi possível medir o alcance desta ação. Escolha outra."},
    ["Native ability range settings are unavailable"]={"This action's range cannot be measured. Choose another action","Não foi possível medir o alcance desta ação. Escolha outra."},
    ["Wait for the bot's current ability to finish"]={"Wait for the bot's current ability to finish","Aguarde a habilidade atual do bot terminar."},
    ["Practice bot is already casting"]={"Wait for the bot's current ability to finish","Aguarde a habilidade atual do bot terminar."},
    ["Advance must be between 25 and 10000 ms"]={"Advance must be between 25 and 10000 ms","A antecipação deve ficar entre 25 e 10000 ms."},
}
local plainStates={
    disarmed={"Ready to start","Pronta para iniciar"},
    armed={"Waiting for trigger","Aguardando a condição"},
    running={"Running","Em execução"},
    moving={"Moving","Em movimento"},
    waiting={"Waiting","Aguardando"},
    scheduled={"Waiting for action","Aguardando a ação"},
    complete={"Finished","Concluída"},
    stopped={"Stopped","Interrompida"},
    invalid={"Review the sequence","Revise a sequência"},
}
local function presentStatus(value,pt)
    if type(value)~="string" then return value,false end
    -- These are bare state fallbacks only. A richer progress or failure reason
    -- must keep its detail, even if it contains one of the same words.
    local stateLabel=plainStates[value]
    if stateLabel then return stateLabel[pt and 2 or 1],true end
    local rebound=value:match("^Sequence needs review after character change: (.+)$")
    if rebound then
        local detail,known=presentStatus(rebound,pt)
        local label=pt and "Revise a sequência após trocar o personagem." or "Review the sequence after changing character."
        return known and (label.." "..detail) or label,true
    end
    local step,detail=value:match("^Step (%d+): (.+)$")
    if not step then step,detail=value:match("^.-%.lua:%d+:%s*Step (%d+): (.+)$") end
    if step then
        local wait=detail:match("^waiting (%d+) ms$")
        local prefix=(pt and "Etapa " or "Step ")..step.." · "
        if wait then return prefix..(pt and "Aguarde " or "Wait ")..wait.." ms",true end
        local label,known=presentStatus(detail,pt)
        if known then return prefix..label,true end
        return value,false
    end
    local hold=holdStatus(value,pt)
    if hold then return hold,true end
    local known=ruleStatus[value]
    if known then return known[pt and 2 or 1],true end
    -- Only these specific native capability reasons may arrive wrapped in
    -- Lua's file/line prefix. Unknown diagnostics remain available verbatim.
    for reason,labels in pairs(ruleStatus)do
        if value:sub(-#reason)==reason and value:sub(1,-#reason-1):match("^.-%.lua:%d+:%s*$") then
            return labels[pt and 2 or 1],true
        end
    end
    return value,false
end
local function editStatus(reason,pt)
    local status,known=presentStatus(reason,pt)
    return known and status or (pt and "Não foi possível alterar esta etapa. Confira a sequência e tente novamente."
        or "Could not change this step. Check the sequence and try again.")
end
-- The gameplay HUD should never include a native file name or a Lua stack.
-- Keep unknown diagnostics intact in the log and on the existing debug path.
function M.status(value,pt)
    local message,known=presentStatus(value,pt)
    if known then return message end
    local step=type(value)=="string" and (value:match("^Step (%d+): ") or value:match("^.-%.lua:%d+:%s*Step (%d+): "))
    if step then return (pt and "Etapa " or "Step ")..step..(pt and " · Confira esta etapa." or " · Check this step.") end
    return nil
end
local function botStatus(snapshot,pt)
    if snapshot.state=="stopped" or snapshot.state=="invalid" then
        return M.status(snapshot.status,pt) or presentStatus(snapshot.state,pt)
    end
    -- A range trigger can be saved on an empty arena. Explain the missing
    -- Core while the setup is idle, without covering errors or polling actors.
    if snapshot.canManageShared and snapshot.configured and snapshot.state=="disarmed"
        and (snapshot.status=="disarmed" or snapshot.status=="Editing setup")
        and (snapshot.ai or 0)==0 and (snapshot.trigger==3 or snapshot.trigger==4) and not snapshot.core then
        return pt and "O Núcleo aparece ao iniciar." or "The Core spawns on Start."
    end
    -- Explain the cue only while this exact recipe is idle. Edits to the
    -- action, target, trigger or delay must never leave a stale drill hint.
    if snapshot.canManageShared and snapshot.configured and snapshot.state=="disarmed"
        and (snapshot.status=="disarmed" or snapshot.status=="Editing setup")
        and (snapshot.ai or 0)==0 and snapshot.trigger==2 and snapshot.triggerSlot==0
        and snapshot.steps and #snapshot.steps==1 then
        local step=snapshot.steps[1]
        if step.action_slot==3 and step.target_kind=="participant" and step.target_token=="self" then
            local ms=snapshot.reactionMs or math.floor((snapshot.delay or 0)*1000+.5)
            return pt and ("Após Iniciar, use Golpe. A Primária vem em "..ms.." ms.")
                or ("After Start, Strike to cue a Primary in "..ms.." ms.")
        end
    end
    -- The reactive controls already describe what the bot will do. Keep
    -- progress, missed returns and errors, without a second setup prompt.
    if (snapshot.ai or 0)>0 and (snapshot.status=="disarmed" or snapshot.status=="Editing setup"
        or snapshot.status=="Choose an action and start when ready") then return "" end
    return presentStatus(snapshot.status or "",pt)
end

local function sessionKey(ctx)
    return tostring(ctx.revision)..":"..ctx.world:GetAddress()..":"..ctx.pc:GetAddress()
end

-- Reusable passes run through the native Core observer. Switching the bot
-- to Sequence still reveals the one-shot entry or 150 ms exit exercise.
-- Only the active behavior reaches the executor. Primary waits for the
-- host's first committed Strike after Start, using the editable WHEN delay.
local drills={
    {trigger=3,slot=0,ai=1,returnMs=0},     -- Strike rally
    {trigger=4,slot=0,ai=2,returnMs=125},   -- Read the angle
    {trigger=2,slot=1,delayMs=500},         -- Dodge a Primary
}
local function templateRule(id)
    local drill=drills[id]
    local ms=drill.delayMs or 0
    return {actionSlot=drill.slot,target=drill.ai and 1 or 0,trigger=drill.trigger,triggerSlot=0,
        delay=ms/1000,reactionMs=ms,exitLeadMs=150,ai=drill.ai,aiReactionMs=drill.returnMs,
        steps={{kind="action",action_slot=nativeSlots[drill.slot],target_kind="participant",target_token="self"}}}
end

function M.new(p)
    local self={histories={},historyKeys={},selectionByBot={},triggerDrafts={},reactions={},returnStyle={},sequenceGeneration=0,selectedIndex=0}
    function self:applyTemplate(ctx,w,pt,token,template)
        if not integer(template) or not drills[template] then
            return false,pt and "Escolha um treino." or "Choose a drill."
        end
        if ctx.host~=true or ctx.canManageShared~=true or ctx.ready~=true then
            return false,pt and "Aguarde o líder preparar o treino." or "Wait for the host to set up the drill."
        end
        if not integer(ctx.revision) or w.SessionRevision~=ctx.revision or self.epoch and self.epoch~=sessionKey(ctx)
            or type(token)~="string" or token=="" or self.token~=token then
            return false,pt and "Selecione o bot novamente." or "Select the bot again."
        end
        if self.operation or self.spawn or w.BotPlacing==true or (w.SequencePendingAction or 0)~=0
            or (w.BotPendingAction or 0)~=0 then
            return false,pt and "Termine a edição atual." or "Finish the current edit first."
        end
        local draft=self.triggerDrafts[token]
        if draft and draft.trigger~=0 then
            return false,pt and "Já há uma condição. Volte para Iniciar ou adicione uma etapa."
                or "A trigger is set. Switch to Start or add a step."
        end
        local rule=templateRule(template)
        local ok,rejection=pcall(function()
            local scenario=p.scenarioSnapshot()
            if scenario.paused~=true or scenario.busy or scenario.cleanupPending or scenario.canEdit~=true then
                return pt and "Pause o treino para configurar o bot." or "Pause practice to set up the bot."
            end
            local setup=p.setupSnapshot()
            if setup.pending or setup.canManageShared~=true then
                return pt and "Aguarde o fim da alteração." or "Wait for the current change."
            end
            local ready=false
            for _,row in ipairs(setup.roster)do
                if row.token==token and row.isBot==true and row.canEdit==true and row.ready==true then ready=true;break end
            end
            if not ready then return presentStatus("Selected bot is not ready",pt) end
            local bot=p.botRuleSnapshot(token,setup)
            if bot.token~=token or bot.allowed~=true or bot.canManageShared~=true then
                return presentStatus("Selected bot is not ready",pt)
            end
            if not stationary(bot) then
                return pt and "Este bot já tem uma sequência. Escolha um bot sem etapas."
                    or "This bot has a sequence. Choose a bot with no steps."
            end
            if rule.ai and bot.coreEnterAvailable~=true then
                return M.status(bot.rangeStatus,pt) or (pt and "Alcance do golpe indisponível." or "Strike range unavailable.")
            end
            -- Same capability validation and command as a hand-built sequence.
            -- Do not arm, launch a cast, create a checkpoint or change the Core.
            local accepted,why=p.botRuleAction(1,token,rule,ctx.revision)
            assert(accepted~=false,why or "Bot configuration refused")
        end)
        if not ok then
            p.log("BOT template rejected: "..tostring(rejection))
            return false,M.status(tostring(rejection),pt) or (pt and "Não foi possível preparar este bot." or "Could not set up this bot.")
        end
        if rejection then return false,rejection end
        if self.historyKeys[token] and self.historyKeys[token]~="" then self.histories[token]=nil end
        local undo=rememberEdit(self,token,{},0)
        undo.template,undo.draft=template,draft
        self.expectedRecipe=recipeKey(rule.steps)
        self.triggerDrafts[token],self.sequenceError,self.selectedIndex=nil,nil,1
        self.sequenceSignature,self.sequenceProgress,self.generation,self.signature,self.advancedSignature=nil,nil,nil,nil,nil
        return true
    end
    -- Switching behavior changes which rule runs, not the authored sequence.
    -- Keep its selection, trigger and Undo history intact, even if it was
    -- empty when the player enabled reactive returns.
    function self:changeBehavior(action,snapshot,steps,revision,requestedMs)
        local token=snapshot.token
        local draft=stationary(snapshot) and self.triggerDrafts[token]
        local rule=configuration(draft or snapshot,steps)
        local ai,ms=self.ai,self.aiReactionMs
        if action==16 then
            ai=ai==0 and (self.returnStyle[token] or 1) or 0
        elseif ai==0 then
            return
        elseif action==17 or action==18 then
            ms=math.max(0,math.min(1000,ms+(action==17 and -25 or 25)))
        elseif action==23 then
            assert(integer(requestedMs) and requestedMs>=0 and requestedMs<=1000,"Invalid reactive Strike settings")
            ms=requestedMs
        else
            ai=action-19
        end
        if ai==self.ai and ms==self.aiReactionMs then
            if self.sequenceError then self.sequenceError,self.generation,self.sequenceSignature=nil,nil,nil end
            return
        end
        rule.ai,rule.aiReactionMs=ai,ms
        rule.editDraft=nil
        if ai==0 and #steps==0 then
            p.botRuleAction(12,token,{},revision)
            self.triggerDrafts[token]=rule.trigger~=0 and configuration(rule) or nil
        else
            -- A character change can make a suspended ability unavailable.
            -- Let the host restore that exact saved draft for correction and
            -- block Start until valid, instead of trapping it in reactive mode.
            if ai==0 then rule.resumeScript=true end
            p.botRuleAction(1,token,rule,revision)
            self.triggerDrafts[token]=nil
        end
        self.reactions[token]=ms
        self.sequenceError,self.generation,self.signature,self.advancedSignature=nil,nil,nil,nil
    end
    function self:sequenceTick(ctx,w,blocked,pt,page)
        local action=w.SequencePendingAction or 0
        if action==0 then return end
        local revision,token,index=w.SequencePendingRevision,text(w.SequencePendingToken),w.SequencePendingIndex
        local generation=w.SequencePendingGeneration
        local kind,slot,target,ms,destination=w.SequencePendingKind,w.SequencePendingActionSlot,
            w.SequencePendingTarget,w.SequencePendingDurationMs,w.SequencePendingDestinationIndex
        local name=w.SequencePendingName and text(w.SequencePendingName) or ""
        w:OSPlus_ClearSequenceIntent()
        if not page or blocked or self.operation or w.BotPlacing==true or not ctx.ready or revision~=ctx.revision or token~=self.token
            or not integer(action) or action<1 or action>26 or action>9 and action<15 or generation~=self.sequenceGeneration then return end
        if action~=1 and ctx.canManageShared~=true then return end
        if action>=15 and (ctx.host~=true or self.spawn or not self.visible or not self.editorAllowed) then return end
        local drag,nudge=action==24,action==25 or action==26
        if (drag or nudge) and (self.ai~=0 or not self.sequenceSignature or not self.editorSteps or w.SessionRevision~=revision
            or w.BotPendingAction~=0 or (w.SetupPendingAction or 0)~=0 or (w.OverlayPendingAction or 0)~=0
            or (w.ScenarioPendingAction or 0)~=0 or w.PendingBusy or w.PendingReady or w.StudioWaiting
            or w.OverlayBusy or w.OverlayPresetBusy or w.OpenRequestReady
            or not integer(index) or index<1 or index>#self.editorSteps) then return end
        if drag and (not integer(destination) or destination<1 or destination>#self.editorSteps or destination==index) then return end
        if nudge and (ctx.setupHeld~=true or self.editorSteps[index].kind~="wait") then return end
        -- A row click only changes focus. Reuse the displayed scalar recipe
        -- while the host generation and capability scope still match. The BP
        -- keeps its row widgets and route markers, moving just the inline editor.
        if action==1 and self.visible and self.sequenceSignature and self.editorSteps and not self.sequenceError
            and integer(index) and index>=1 and index<=#self.editorSteps and w.OSPlus_SelectSequenceStep
            and self.generation==p.botRuleGeneration() and self.scope==self:displayScope(ctx,pt) then
            index=toggledIndex(self,index)
            w:OSPlus_SelectSequenceStep(index,self.editorStatus)
            publishEditor(w,self.editorSteps,index,self.editorAllowed,#(self.histories[token] or {})>0,self.ai,self.aiReactionMs)
            publishStepContext(w,self.editorSteps,index,self.editorTiming,pt)
            self.selectedIndex=index
            return
        end
        local ok,why=pcall(function()
            local setup
            if drag or nudge then
                local scenario=p.scenarioSnapshot and p.scenarioSnapshot()
                if scenario and (scenario.busy or scenario.cleanupPending) then return end
                setup=p.setupSnapshot()
                if setup.pending or not setup.canManageShared then return end
                local editable=false
                for _,row in ipairs(setup.roster)do
                    if row.token==token and row.isBot and row.canEdit and row.ready then editable=true;break end
                end
                if not editable then return end
            end
            local snapshot=p.botRuleSnapshot(token,setup)
            local steps=stepsFor(snapshot)
            assert(snapshot.token==token and recipeKey(steps)==self.sequenceRecipe and (snapshot.ai or 0)==self.ai
                and reactionFor(snapshot,self.reactions)==self.aiReactionMs,
                "The sequence changed. Select the step again")
            if action>=15 and action<=23 then
                assert(snapshot.allowed==true and snapshot.canManageShared~=false,"Selected bot is not ready")
                if action==19 then
                    assert(ctx.setupHeld==true,"Pause practice to edit bot awakenings")
                    p.openBotAwakenings(token,revision,w,ctx,pt)
                    self.sequenceError=nil
                    return
                elseif action>=16 then
                    self:changeBehavior(action,snapshot,steps,revision,ms)
                    w:OSPlus_SetStatus("")
                    return
                end
            end
            if action==9 then
                assert(snapshot.allowed~=false,"Selected bot is not ready")
                name=name:match("^%s*(.-)%s*$")
                local length=utf8.len(name)
                assert(length and length>=1 and length<=32 and not name:find("%c"),"Use a bot name with 1 to 32 characters")
                p.botRuleAction(9,token,{name=name},revision)
                self.sequenceError=nil
                self.sequenceSignature,self.generation=nil,nil
                w:OSPlus_SetStatus("")
                return
            end
            if self.ai>0 or (drag or nudge) and (snapshot.canManageShared~=true or snapshot.allowed~=true) then return end
            if action~=3 and action~=4 and action~=8 then
                assert(integer(index) and index>=1 and index<=#steps,"Select an existing step")
            end
            if action==1 then
                self.selectedIndex=toggledIndex(self,index);self.sequenceError=nil;self.sequenceSignature,self.generation=nil,nil
                w:OSPlus_SetStatus("")
                return
            end
            assert(snapshot.allowed~=false,"Selected bot is not ready")
            local history=self.histories[token] or {};self.histories[token]=history
            local previous,priorIndex=copy(steps),self.selectedIndex
            local draft=stationary(snapshot) and self.triggerDrafts[token]
            if nudge then
                local wait=steps[index]
                local before=math.floor(wait.seconds*1000+.5)
                local after=math.max(0,math.min(60000,before+(action==25 and -50 or 50)))
                if after==before then return end
                wait.seconds,index=after/1000,priorIndex
            elseif action==15 then
                if w.OSPlus_SetStudioStepContext and not canOverlap(steps,index) then return end
                assert(index==self.selectedIndex and steps[index].kind=="move" and steps[index].point,
                    "Choose a movement destination first")
                steps[index].overlap=not steps[index].overlap or nil
            elseif action==2 then
                assert(kind==1 or kind==2 or kind==3,"Invalid sequence step")
                if kind==2 then
                    assert(integer(ms) and ms>=0 and ms<=60000,"Wait must be between 0 and 60000 ms")
                    steps[index]={kind="wait",seconds=ms/1000}
                elseif kind==3 then
                    assert(steps[index].kind=="move" and steps[index].point,"Choose a movement destination first")
                    steps[index]={kind="move",point=copy(steps[index].point),overlap=steps[index].overlap}
                else
                    assert(integer(slot) and nativeSlots[slot] and integer(target) and target>=0 and target<=2,"Invalid action selection")
                    local point=steps[index].point
                    assert(target~=2 or point,"Choose a marked aim point first")
                    steps[index]={kind="action",action_slot=nativeSlots[slot],target_kind=target==0 and "participant" or target==1 and "core" or "point",
                        target_token=target==0 and "self" or nil,point=target==2 and copy(point) or nil}
                end
            elseif action==3 then
                steps[#steps+1]={kind="action",action_slot=1,target_kind="participant",target_token="self"};index=#steps
            elseif action==4 then
                steps[#steps+1]={kind="wait",seconds=.3};index=#steps
            elseif action==5 then
                table.insert(steps,index+1,copy(steps[index]));index=index+1
            elseif action==6 then
                table.remove(steps,index);index=math.min(index,#steps)
            elseif action==7 or drag then
                index=reorder(steps,index,destination,drag and priorIndex or index)
            elseif action==8 then
                assert(#history>0,"There are no sequence edits to undo")
                local undo=history[#history]
                steps,index=copy(undo.steps),undo.index
            end
            local key=recipeKey(steps)
            if drag and key==self.sequenceRecipe then return end
            if action~=8 and snapshot.configured~=false and key==self.sequenceRecipe then
                -- Recommitting an unchanged field must not disarm a bot or
                -- make Undo appear to do nothing.
                if index~=priorIndex or self.sequenceError then
                    self.selectedIndex=index;self.sequenceError=nil;self.sequenceSignature,self.generation=nil,nil
                    w:OSPlus_SetStatus("")
                end
                return
            end
            if #steps==0 then
                -- Clear the runnable rule, but keep WHEN while the player
                -- rebuilds the steps or undoes this deletion.
                local retained=configuration(snapshot)
                -- A starter drill sets both WHEN and the first step. Undo
                -- the pair unless the player has since customized WHEN.
                local undo=action==8 and history[#history]
                if undo and undo.template then
                    local initial=templateRule(undo.template)
                    if snapshot.trigger==initial.trigger and snapshot.actionSlot==initial.actionSlot
                        and snapshot.triggerSlot==initial.triggerSlot and snapshot.reactionMs==initial.reactionMs and snapshot.exitLeadMs==initial.exitLeadMs then
                        retained=undo.draft
                    end
                end
                p.botRuleAction(12,token,{},revision)
                self.triggerDrafts[token]=retained
            else
                p.botRuleAction(1,token,configuration(draft or snapshot,steps),revision)
                self.triggerDrafts[token]=nil
            end
            -- Record only accepted edits. The checkpoint belongs to the arena;
            -- this small per-bot history is solely for recovering recipe edits.
            if action==8 then table.remove(history)
            elseif key~=self.sequenceRecipe then
                rememberEdit(self,token,previous,priorIndex)
            end
            self.expectedRecipe=key
            self.sequenceError=nil
            self.selectedIndex=index
            self.sequenceSignature,self.generation=nil,nil
            w:OSPlus_SetStatus(action==8 and (pt and "Edição desfeita" or "Edit undone") or "")
        end)
        if not ok then
            p.log("BOT sequence request rejected: "..tostring(why))
            if action==19 then
                w:OSPlus_SetStatus(M.status(tostring(why),pt) or M.status("Bot loadout unavailable",pt))
                return
            end
            self.sequenceError=tostring(why)
            w:OSPlus_SetStatus(editStatus(self.sequenceError,pt))
            self.generation,self.sequenceSignature=nil,nil
        end
    end
    function self:publishSequence(snapshot,w,allowed,pt)
        if not w.OSPlus_BeginSequence then return end
        local steps=stepsFor(snapshot)
        local key=recipeKey(steps)
        local ai=snapshot.ai or 0
        local ms=reactionFor(snapshot,self.reactions)
        if self.sequenceRecipe~=key or self.ai~=ai or self.aiReactionMs~=ms then
            if self.historyKeys[self.token] and self.historyKeys[self.token]~=key and self.expectedRecipe~=key then
                self.histories[self.token]=nil
                self.selectedIndex=0
            end
            self.sequenceRecipe=key;self.sequenceGeneration=self.sequenceGeneration+1
            self.ai,self.aiReactionMs=ai,ms
            self.reactions[self.token]=ms
            if ai>0 then self.returnStyle[self.token]=ai end
            self.expectedRecipe=nil
        end
        self.historyKeys[self.token]=key
        if not steps[self.selectedIndex] then self.selectedIndex=0 end
        -- Clear inactive rows and route markers while playing reactively.
        -- Keep the real script index for returning to the editor.
        local selected=ai==0 and self.selectedIndex or 0
        if ai>0 then steps={} end
        local history=self.histories[self.token] or {}
        -- A stopped or finished rule still carries its last step for diagnostics.
        -- Only a live step may light up the execution badge.
        local executing=snapshot.step_index or 0
        if ai>0 or snapshot.state and snapshot.state~="running" and snapshot.state~="moving" and snapshot.state~="waiting" then executing=0 end
        local signature=table.concat({key,snapshot.name or "Bot",tostring(allowed),tostring(pt),tostring(#history),ai,ms},"|")
        local status=self.sequenceError and editStatus(self.sequenceError,pt)
            or ai>0 and botStatus(snapshot,pt)
            or #steps==0 and allowed and self.triggerDrafts[snapshot.token] and
                (pt and "Adicione uma etapa para usar esta condição." or "Add a step to use this trigger.")
            or #steps==0 and allowed and (pt and "Alvo parado · Adicione etapas para fazê-lo reagir" or "Stationary target · Add steps to make it react")
            or #steps==0 and snapshot.canManageShared==false and (pt and "O líder configura as ações deste bot." or "The host sets this bot’s actions.")
            or #steps==0 and (pt and "Alvo parado" or "Stationary target")
            or botStatus(snapshot,pt)
        self.editorStatus=status
        if w.OSPlus_SetStudioPlacementContext and snapshot.pawn then
            -- Establish the selected actor before BP rebuilds its saved route.
            -- Projection and pointer previews remain entirely native.
            w:OSPlus_SetStudioPlacementContext(snapshot.pawn,snapshot.previewRadius or 0,snapshot.characterData)
        end
        local rebuild=self.sequenceSignature~=signature
        if rebuild then
            w:OSPlus_BeginSequence(snapshot.token,snapshot.name or "Bot",allowed,#steps,selected,status,self.sequenceGeneration)
        end
        if rebuild or self.routeDirty then
            if w.OSPlus_ClearStudioStepPoints then w:OSPlus_ClearStudioStepPoints()end
            for i,step in ipairs(steps)do
                if rebuild then
                    local label,detail=sequenceLabel(steps,i,pt,w.OSPlus_SetStudioStepContext)
                    w:OSPlus_AddSequenceStep(i,label,detail,i==self.selectedIndex,i==executing)
                    if allowed and step.kind=="wait" and w.OSPlus_SetStudioWait then
                        w:OSPlus_SetStudioWait(i,math.floor(step.seconds*1000+.5))
                    end
                end
                if step.point and w.OSPlus_SetStudioStepPoint then
                    w:OSPlus_SetStudioStepPoint(i,step.kind=="move" and 3 or 1,step.point.x,step.point.y,step.point.z)
                end
            end
            self.routeDirty=nil
        end
        if rebuild then
            publishEditor(w,steps,selected,allowed,ai==0 and #history>0,ai,ms)
            self.editorSteps,self.editorAllowed=steps,allowed
            self.sequenceSignature=signature
        end
        if w.OSPlus_SetStudioStepContext then
            local timing=triggerTiming(snapshot,pt)
            if rebuild or timing~=self.editorTiming then
                publishStepContext(w,steps,selected,timing,pt)
                self.editorTiming=timing
            end
        end
        if w.OSPlus_SetStudioRangePreview then
            local range=snapshot.rangePreview or {}
            w:OSPlus_SetStudioRangePreview(range.available==true,range.shape or 0,range.halfLength or 0,
                range.halfWidth or 0,range.radius or 0,range.forwardOffset or 0,snapshot.core)
        end
        local progress=tostring(executing)..":"..status
        if self.sequenceProgress~=progress then
            w:OSPlus_SetSequenceProgress(executing,status)
            self.sequenceProgress=progress
        end
    end
    function self:cancelSpawn()
        local draft=self.spawn
        self.spawn=nil
        if draft and p.cancelBotSpawn then
            local ok,why=pcall(p.cancelBotSpawn,draft.revision)
            if not ok then p.log("BOT UI preparation cancellation: "..tostring(why)) end
        end
        return draft
    end
    function self:stop()
        self:cancelSpawn()
        self.removal,self.undoRemoval,self.editorTiming=nil,nil,nil
        self.removedAt=nil
        self.operation,self.scenePlacing,self.routeDirty=nil,nil,nil
        self.editorSteps,self.editorAllowed,self.editorStatus=nil,nil,nil
        self.token,self.epoch,self.generation,self.visible,self.signature,self.advancedSignature=nil,nil,nil,false,nil,nil
        self.configured=nil
        self.sequenceError=nil
        self.histories,self.historyKeys,self.sequenceRecipe,self.sequenceSignature,self.sequenceProgress={},{},nil,nil,nil
        self.expectedRecipe,self.selectedIndex=nil,0
        self.selectionByBot,self.triggerDrafts,self.reactions,self.returnStyle={},{},{},{}
        self.ai,self.aiReactionMs=nil,nil
        self.sequenceGeneration=self.sequenceGeneration+1
    end
    function self:select(token)
        assert(type(token)=="string" and token~="","Bot selection unavailable")
        self.removal,self.editorTiming=nil,nil
        if self.token then self.selectionByBot[self.token]=self.selectedIndex end
        self:cancelSpawn()
        self.token,self.generation,self.signature,self.advancedSignature=token,nil,nil,nil
        self.ai,self.aiReactionMs=nil,nil
        self.configured=nil
        self.sequenceError=nil
        self.sequenceRecipe,self.sequenceSignature,self.sequenceProgress,self.expectedRecipe=nil,nil,nil,nil
        self.editorSteps,self.editorAllowed,self.editorStatus=nil,nil,nil
        self.selectedIndex=self.selectionByBot[token] or 0;self.sequenceGeneration=self.sequenceGeneration+1
    end
    function self:beginSpawn(ctx,w,id,name,team,pt,characterData)
        assert(ctx.ready==true and ctx.canManageShared==true,"Bot creation requires the host")
        assert(not self.operation,"Wait for the current bot change to finish")
        assert(type(id)=="string" and id~="" and (team==1 or team==2),"Bot creation selection is unavailable")
        local returnToken=self.spawn and self.spawn.returnToken or self.token
        if self.token then self.selectionByBot[self.token]=self.selectedIndex end
        self:cancelSpawn()
        if p.prepareBotSpawn then p.prepareBotSpawn(id,team,ctx.revision) end
        self.token,self.generation,self.signature=nil,nil,nil
        self.epoch=sessionKey(ctx)
        self.spawn={id=id,name=name or id,team=team,revision=ctx.revision,returnToken=returnToken}
        w:OSPlus_SetBotState("",self.spawn.name,true,true,0,1,0,0,0,"",pt==true)
        w:OSPlus_SetBotSpawn(id,self.spawn.name,team)
        w:OSPlus_Navigate(6)
        -- The new bot has no pawn yet. Clear the prior bot's actor/footprint and
        -- forward the selected catalog asset only for this native preview call.
        if w.OSPlus_SetStudioPlacementContext then w:OSPlus_SetStudioPlacementContext(nil,0,characterData) end
        w:OSPlus_BeginBotPlacement(6)
    end
    function self:displayScope(ctx,pt)
        return table.concat({tostring(ctx.ready),tostring(ctx.canManageShared),tostring(ctx.setupHeld),tostring(pt)},":")
    end
    local function canEditLineup(ctx,w,blocked,page)
        return page and not blocked and ctx.host and ctx.ready and ctx.canManageShared and ctx.setupHeld
            and not self.spawn and not self.operation and not w.StudioRetryConfirm
            and not w.BotPlacing and not w.StudioWaiting and not w.OverlayBusy and not w.OverlayPresetBusy
            and not w.OpenRequestReady and not w.PendingBusy and not w.PendingReady
            and (w.SequencePendingAction or 0)==0 and (w.SetupPendingAction or 0)==0
            and (w.OverlayPendingAction or 0)==0 and (w.ScenarioPendingAction or 0)==0
            and w.SessionRevision==ctx.revision
    end
    -- Undo belongs to the roster, even with a different bot selected or no
    -- remaining bots. A click must match both the published and current edit.
    local function publishUndo(w,edit,editable)
        local old=self.undoRemoval
        local token,name=edit and edit.token or "",edit and edit.name or ""
        local enabled=token~="" and editable==true and edit.enabled==true
        if not old or old.token~=token or old.name~=name or old.enabled~=enabled then
            w:OSPlus_SetStudioUndoRemoval(token,name,enabled)
            self.undoRemoval={token=token,name=name,enabled=enabled}
        end
        return enabled and old and old.enabled and old.token==token and token
    end
    local function clearRemoval(w)
        self.removal=nil
        if w.OSPlus_SetStudioRemoval then w:OSPlus_SetStudioRemoval(false,"") end
    end
    function self:tick(ctx,w,blocked,pt)
        local epoch=sessionKey(ctx)
        if self.epoch and self.epoch~=epoch then self:stop() end
        self.epoch=epoch
        local page=w.IsOpen==true and w.ActiveKind==6
        local undoWidget=(page or self.undoRemoval and self.undoRemoval.token~="") and w.OSPlus_SetStudioUndoRemoval
        local edit=undoWidget and page and ctx.host and p.removalUndo and p.removalUndo(ctx.revision)
        local editable=(edit or self.removal or w.BotPendingAction==8 or w.BotPendingAction==14)
            and canEditLineup(ctx,w,blocked,page)
        local undoToken
        if undoWidget then
            undoToken=publishUndo(w,edit,editable)
        elseif self.removal then
            -- Older widgets still send 14 to open a confirmation before 8.
            if not w.StudioRemoving or self.removal.token~=self.token or self.removal.generation~=self.generation
                or self.removal.pt~=pt or not editable or self.generation~=p.botRuleGeneration()
                or w.BotPendingAction~=0 and w.BotPendingAction~=8 then clearRemoval(w) end
        elseif page and w.StudioRemoving then clearRemoval(w) end
        if self.operation then
            if (w.SequencePendingAction or 0)~=0 then w:OSPlus_ClearSequenceIntent() end
            if w.BotPendingAction~=0 then w:OSPlus_ClearBotIntent() end
            return
        end
        -- Player/Core placement temporarily owns the shared ghost. Cancellation
        -- need not bump the domain generation, so restore the actor explicitly.
        if page and w.BotPlacing==true and (w.BotPlacementKind==12 or w.BotPlacementKind==13) then
            self.scenePlacing=true
        elseif self.scenePlacing then
            self.scenePlacing,self.generation,self.routeDirty=nil,nil,true
        end
        self:sequenceTick(ctx,w,blocked,pt,page)
        if page then page=w.IsOpen==true and w.ActiveKind==6 end
        local action=w.BotPendingAction
        -- Native Escape/cancel closes only the spatial draft. A confirmed floor
        -- click also folds it, but its queued spawn intent must execute first.
        if self.spawn and (not page or w.BotPlacing==false and action==0) then
            local draft=self:cancelSpawn()
            if w.OSPlus_ClearBotSpawn then w:OSPlus_ClearBotSpawn() end
            if draft.returnToken then self:select(draft.returnToken) end
        end
        if action~=0 then
            local revision,token=w.BotPendingRevision,text(w.BotPendingToken)
            local rule={actionSlot=w.BotPendingActionSlot,target=w.BotPendingTarget,
                trigger=w.BotPendingTrigger,triggerSlot=w.BotPendingTriggerSlot,delay=w.BotPendingDelay,
                x=w.BotPendingX,y=w.BotPendingY,z=w.BotPendingZ,team=w.BotPendingTeam,
                characterId=w.BotPendingCharacterId and text(w.BotPendingCharacterId) or nil,
                reactionMs=w.BotPendingReactionMs,exitLeadMs=w.BotPendingExitLeadMs}
            local capturedPawn=w.BotPendingPawn
            if action==5 or action==10 then
                rule.sequenceIndex=w.BotPendingSequenceIndex
                rule.sequenceGeneration=w.BotPendingSequenceGeneration
                rule.expectedRecipe=self.sequenceRecipe
            end
            w:OSPlus_ClearBotIntent()
            if action==15 then return end
            if not page or blocked or ctx.ready~=true or ctx.canManageShared~=true
                or revision~=ctx.revision or not integer(action) then return end
            if action==2 and ctx.setupHeld==true then
                w:OSPlus_SetStatus(pt and "Use Iniciar para executar o cenário." or "Use Start to run the setup.")
                return
            end
            local undoing=action==14 and undoWidget
            if undoing then
                if not undoToken or token~=undoToken then return end
            elseif action==6 then
                if not self.spawn or token~="" or rule.characterId~=self.spawn.id or rule.team~=self.spawn.team
                    or revision~=self.spawn.revision then return end
            elseif token~=self.token or not self.token then return end
            local legacyPrompt=not undoWidget and (action==8 or action==14) and w.OSPlus_SetStudioRemoval
            if action==14 and not undoing and not legacyPrompt then return end
            if legacyPrompt or action==8 and undoWidget then
                if not editable or not self.visible or self.generation~=p.botRuleGeneration() then return end
                -- A fast native removal can move the next X under a second click.
                if self.removedAt and os.clock()-self.removedAt<.25 then return end
                if legacyPrompt and action==8 then
                    if not self.removal then return end
                    clearRemoval(w)
                end
                local ok,current=pcall(p.botRuleSnapshot,token)
                if not ok or not current or current.token~=token or not current.allowed or not current.canRemove then
                    self.generation=nil
                    return
                end
                if action==14 then
                    self.removal={token=token,generation=self.generation,pt=pt}
                    w:OSPlus_SetStudioRemoval(true,(pt and "Remover " or "Remove ")..(current.name or "Bot").."?")
                    return
                end
            end
            local previousPlacement,priorIndex
            local ok,err=pcall(function()
                if undoing then
                    assert(p.undoRemoval(revision,token),"Bot restoration refused")
                    return
                end
                assert(action>=1 and action<=8 or action==10 or action==11,"Invalid bot action")
                if capturedPawn and (action==4 or action==5 or action==10 or action==11) then
                    local latest=p.botRuleSnapshot(token)
                    assert(capturedPawn:IsValid() and latest.pawn and latest.pawn:IsValid()
                        and capturedPawn:GetAddress()==latest.pawn:GetAddress(),"Bot changed while choosing a point")
                end
                if action==5 or action==10 then
                    assert(rule.sequenceGeneration==self.sequenceGeneration,"The sequence changed. Select the step again")
                    local latest=p.botRuleSnapshot(token)
                    assert((latest.ai or 0)==0 and (self.ai or 0)==0,"The sequence changed. Select the step again")
                    local steps=stepsFor(latest)
                    previousPlacement,priorIndex=copy(steps),self.selectedIndex
                    assert(recipeKey(steps)==self.sequenceRecipe,"The sequence changed. Select the step again")
                    assert(integer(rule.sequenceIndex) and rule.sequenceIndex>=0 and rule.sequenceIndex<=#steps
                        and (action==10 or rule.sequenceIndex>0),"Select an existing step")
                    if action==5 then assert(steps[rule.sequenceIndex].kind=="action","Only an action can aim at a position") end
                    -- Capture the exact trigger configuration rather than the
                    -- hidden editor's possibly older widget values.
                    local placementDraft=stationary(latest) and self.triggerDrafts[token]
                    for name,value in pairs(configuration(placementDraft or latest,steps))do rule[name]=value end
                    rule.resultIndex=rule.sequenceIndex==0 and #steps+1 or rule.sequenceIndex
                end
                if action==2 then
                    assert(self.configured~=false,"Review the sequence before running it")
                    if self.ai~=nil then
                        local latest=p.botRuleSnapshot(token)
                        assert((latest.ai or 0)==self.ai and reactionFor(latest,self.reactions)==self.aiReactionMs
                            and recipeKey(stepsFor(latest))==self.sequenceRecipe,
                            "The sequence changed. Select the step again")
                        if self.ai>0 then rule=configuration(latest,latest.steps or {})
                        else rule.ai,rule.aiReactionMs=latest.ai,latest.aiReactionMs end
                    end
                end
                if action<=5 then
                    for _,name in ipairs({"actionSlot","target","trigger","triggerSlot"})do
                        assert(integer(rule[name]),"Invalid bot rule selection")
                    end
                    assert(rule.actionSlot>=0 and rule.actionSlot<=3 and rule.target>=0 and rule.target<=2
                        and rule.trigger>=0 and rule.trigger<=4 and rule.triggerSlot>=0 and rule.triggerSlot<=3,
                        "Bot rule selection is outside its supported range")
                    assert(finite(rule.delay) and rule.delay>=0 and rule.delay<=10,"Invalid bot delay")
                    rule.reactionMs=rule.reactionMs or math.floor(rule.delay*1000+.5)
                    rule.exitLeadMs=rule.exitLeadMs or 150
                    assert(integer(rule.reactionMs) and rule.reactionMs>=0 and rule.reactionMs<=10000
                        and integer(rule.exitLeadMs) and rule.exitLeadMs>=0 and rule.exitLeadMs<=10000,"Invalid bot timing")
                    if rule.trigger==0 then
                        -- Start has no visible delay field. Do not inherit an
                        -- earlier reaction delay when switching back to it.
                        rule.reactionMs,rule.delay=0,0
                    elseif rule.trigger==4 then
                        assert(rule.exitLeadMs>=25,"Advance must be between 25 and 10000 ms")
                        -- Advance predicts an exit edge; it is not a delayed
                        -- reaction after that edge has already happened.
                        rule.reactionMs,rule.delay=0,0
                    else rule.delay=rule.reactionMs/1000 end
                end
                if action==1 then
                    local latest=p.botRuleSnapshot(token)
                    assert(latest.token==token and latest.allowed~=false,"Selected bot is not ready")
                    assert((latest.ai or 0)==0 and (self.ai or 0)==0,"The sequence changed. Select the step again")
                    rule.ai,rule.aiReactionMs=latest.ai,latest.aiReactionMs
                    rule.editDraft=needsRepair(latest) or nil
                    local current=latest.steps and #latest.steps>0 and latest.steps or stepsFor(latest)
                    assert(not self.sequenceRecipe or recipeKey(current)==self.sequenceRecipe,
                        "The sequence changed. Select the step again")
                    if stationary(latest) then
                        -- WHEN is above the sequence. A player may pick it first.
                        -- Only scalar choices are retained until the first explicit
                        -- step is accepted. Configuring an empty native rule would
                        -- create a legacy single Strike on an otherwise idle bot.
                        self.triggerDrafts[token]=configuration(rule)
                        return
                    end
                end
                if action==4 or action==5 or action==6 or action==10 or action==11 then
                    assert(finite(rule.x) and finite(rule.y) and finite(rule.z),"Invalid floor point")
                end
                if action==6 or action==7 then assert(rule.team==1 or rule.team==2,"Invalid bot team") end
                p.botRuleAction(action,token,rule,revision)
                if action==4 then self.routeDirty=true end
                if action==10 then self.selectedIndex=rule.resultIndex end
                if previousPlacement then
                    self.expectedRecipe=recipeKey(rule.steps)
                    if self.expectedRecipe~=self.sequenceRecipe then
                        rememberEdit(self,token,previousPlacement,priorIndex)
                    end
                    self.triggerDrafts[token]=nil
                end
            end)
            -- Native edits may reset capability fields while the next domain
            -- projection has the same values as before. Republish that state.
            self.generation,self.signature,self.advancedSignature=nil,nil,nil
            if not ok then
                p.log("BOT UI request rejected: "..tostring(err))
                if action==5 or action==10 then self.sequenceSignature=nil end
                if not undoing then self.sequenceError=tostring(err) end
                local feedback,recognized=presentStatus(tostring(err),pt)
                if not recognized then
                    if undoing then feedback=pt and "Não foi possível restaurar o bot." or "Could not restore the bot."
                    else feedback=pt and "Ação indisponível. Verifique o bot e tente novamente." or "Action unavailable. Check the bot and try again." end
                end
                -- Returning to the source page after a refused floor click
                -- must preserve the reason. A plain Esc has no feedback.
                if action==6 and self.spawn then self.spawn.feedback=feedback end
                w:OSPlus_SetStatus(feedback)
            elseif action==2 then
                self.sequenceError=nil
                -- The native UI close path releases held inputs before gameplay.
                w:OSPlus_Close(true)
            elseif action==6 or action==8 or action==11 or undoing then
                self.sequenceError=nil
                -- The native placement surface has already returned to the
                -- inspector. Retire the draft without returning to Arena or
                -- exposing controls for the bot selected before placement.
                local source=self.spawn and self.spawn.returnToken or self.token
                if self.token then self.selectionByBot[self.token]=self.selectedIndex end
                local message=action==6 and ((pt and "Adicionando " or "Adding ")..self.spawn.name.."…")
                    or action==11 and (pt and "Duplicando bot…" or "Duplicating bot…")
                    or undoing and (pt and "Restaurando bot…" or "Restoring bot…")
                    or (pt and "Removendo bot…" or "Removing bot…")
                self.operation={kind=action,token=source,message=message,
                    template=action==6 and self.spawn and self.spawn.template or nil,
                    characterId=rule.characterId,team=rule.team}
                self.spawn,self.token=nil,nil
                if action==8 then
                    self.removedAt=os.clock()
                    -- Removing the last bot leaves the inspector open with no
                    -- next selection to replace its markers. Retire the route
                    -- and actor references without querying the removed pawn.
                    if w.OSPlus_ClearStudioContext then w:OSPlus_ClearStudioContext()
                    elseif w.OSPlus_ClearStudioStepPoints then w:OSPlus_ClearStudioStepPoints() end
                end
                if action==6 and w.OSPlus_ClearBotSpawn then w:OSPlus_ClearBotSpawn() end
                if w.OSPlus_SetStudioPending then w:OSPlus_SetStudioPending(message);self.operation.visible=true end
                w:OSPlus_SetStatus("")
            else self.sequenceError=nil;w:OSPlus_SetStatus("") end
        end
        if self.spawn then return end
        if not page or blocked or not self.token then
            -- Native close clears world references and route markers. Keep the
            -- selected recipe, but rebuild its view when the inspector returns.
            if self.visible then self.sequenceSignature,self.sequenceProgress=nil,nil end
            self.visible=false
            return
        end
        -- The native spatial editor owns the ghost until confirm/cancel.
        -- Re-publishing the actor during a draft hides even a locked preview.
        -- Leave the generation untouched to catch up once placement finishes.
        if w.BotPlacing==true then return end
        local generation=p.botRuleGeneration()
        local scope=self:displayScope(ctx,pt)
        if self.visible and self.generation==generation and self.scope==scope then return end
        local snapshot=p.botRuleSnapshot(self.token)
        assert(type(snapshot)=="table" and snapshot.token==self.token,"Selected bot is no longer available")
        self.configured=snapshot.configured
        if not stationary(snapshot) then self.triggerDrafts[self.token]=nil end
        local status=botStatus(snapshot,pt)
        local allowed=ctx.ready==true and ctx.canManageShared==true and snapshot.allowed~=false
        if ctx.canManageShared~=true then status=pt and "O líder configura e inicia as ações dos bots." or "The host configures and runs bot actions." end
        local draft=ctx.canManageShared and self.triggerDrafts[self.token]
        local rule=draft or snapshot
        -- The native range overlay reads the displayed trigger. Project the
        -- active Strike, never the dormant sequence's WHEN or ability range.
        if (snapshot.ai or 0)>0 then
            local delay=reactionFor(snapshot,self.reactions)
            rule={actionSlot=0,target=1,trigger=3,triggerSlot=0,reactionMs=delay,delay=delay/1000}
        end
        local values={snapshot.token,snapshot.name or "Bot",allowed,ctx.canManageShared==true,
            rule.actionSlot or 0,rule.target or 0,rule.trigger or 0,rule.triggerSlot or 0,
            rule.delay or 0,status,pt==true}
        local signature={};for i,v in ipairs(values)do signature[i]=tostring(v)end;signature=table.concat(signature,"|")
        if self.signature~=signature then w:OSPlus_SetBotState(table.unpack(values));self.signature=signature end
        -- An ability can still support the trigger after size changes while
        -- its old footprint is no longer valid for drawing the preview.
        local rangeStatus=snapshot.rangeStatus or ""
        local preview=snapshot.rangePreview
        if draft then
            rangeStatus=pt and "Adicione uma etapa para conferir o alcance." or "Add a step to check the range."
        elseif (rule.trigger==3 or rule.trigger==4) and preview and preview.available==false
            and preview.reason and snapshot.coreEnterAvailable and snapshot.coreExitAvailable then
            local reason,known=presentStatus(preview.reason,pt)
            rangeStatus=known and reason or (pt and "Prévia indisponível. Confira o gatilho." or "Preview unavailable. Check the trigger.")
        else rangeStatus=presentStatus(rangeStatus,pt) end
        local advanced={snapshot.team or 2,rule.reactionMs or math.floor((rule.delay or 0)*1000+.5),
            math.max(25,math.min(10000,rule.exitLeadMs or 150)),snapshot.canRemove==true,snapshot.canChangeTeam~=false,
            snapshot.coreEnterAvailable==true,snapshot.coreExitAvailable==true,rangeStatus}
        local advancedSignature={};for i,v in ipairs(advanced)do advancedSignature[i]=tostring(v)end
        advancedSignature=table.concat(advancedSignature,"|")
        if self.advancedSignature~=advancedSignature then w:OSPlus_SetBotAdvancedState(table.unpack(advanced));self.advancedSignature=advancedSignature end
        self:publishSequence(snapshot,w,allowed,pt)
        self.generation,self.visible,self.scope=generation,true,scope
    end
    return self
end
return M
