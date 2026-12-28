-- Scalar projection for the cooked Setup page. BP owns all widget interaction.
-- No timers, global object searches, or gameplay changes live in this adapter.
local M = {}
local MAX_ROWS = 12
local MAX_STUDIO_BOTS = 6
local function validNumber(n) return type(n)=="number" and n==n and n%1==0 end
local function finiteNumber(n) return type(n)=="number" and n==n and n~=math.huge and n~=-math.huge end
local function text(v) return type(v)=="string" and v or v:ToString() end
local DEFAULT_LINEUP_HINT="Choose a character, team and floor position"
local setupStatusPt={
    ["Preparing and placing bot"]="Preparando e posicionando o bot…",
    ["Bot ready"]="Bot pronto.",
    ["Removing bot"]="Removendo bot…",
    ["Bot removed"]="Bot removido.",
    ["Bot removal failed. Leave Practice before trying again."]="Não foi possível remover o bot. Saia do treino antes de tentar de novo.",
    ["Six bots are already in Practice"]="O treino já tem seis bots.",
    ["The participant limit has been reached"]="O limite de participantes foi atingido.",
    ["Bot spawned, but placement was blocked. Use Place Bot to choose a clear position."]="O bot foi criado, mas a posição estava bloqueada. Use Posicionar Bot para escolher uma área livre.",
    ["Bot setup failed. Check the roster before adding another bot."]="Não foi possível configurar o bot. Confira a lista antes de adicionar outro.",
    ["Bot assets could not be prepared. Try again."]="Não foi possível preparar o personagem do bot. Tente novamente.",
}
local scenarioStatusPt={
    ["Bot position blocked on this map. Reposition in Bots."]="Posição bloqueada no mapa. Reposicione em Bots.",
    ["Review bot sequences after changing maps."]="Revise as sequências após a troca de mapa.",
    ["Setting up"]="Preparando cenário",
    ["Bot skills are still recovering. Retry shortly."]="Habilidades do bot em recarga. Repita em instantes.",
    ["Health is recovering. Retry shortly."]="Vida em recuperação. Repita em instantes.",
    ["Practice paused. Arrange the setup, then Start."]="Treino pausado. Prepare o cenário e selecione Iniciar.",
    ["Setup paused · Start when ready"]="Cenário pausado · Inicie quando estiver pronto",
    ["Preparing setup change"]="Preparando alteração no cenário",
    ["Setup saved"]="Cenário salvo",
    ["Starting state saved"]="Estado inicial salvo",
    ["Starting state saved · Ready to start"]="Estado inicial salvo · Pronto para iniciar",
    ["Drill running"]="Desafio em andamento",
    ["Only the host controls saved setups"]="O líder controla os cenários salvos.",
    ["Setup restored. Start when ready."]="Cenário restaurado. Inicie quando estiver pronto.",
    ["Setup restored. Bot rules are ready."]="Cenário restaurado. As regras dos bots estão prontas.",
    ["Scenario started"]="Cenário iniciado",
    ["Start a setup to retry it"]="Inicie um cenário antes de repetir.",
    ["Start a new setup after changing the participants or arena"]="Inicie de novo após mudar os participantes ou o mapa.",
    ["Select Start to resume Practice."]="Selecione Iniciar para retomar o treino.",
    ["Reset stopped. Start a new setup before retrying."]="A restauração parou. Inicie de novo antes de repetir.",
    ["Start a setup before retrying"]="Inicie um cenário antes de repetir.",
    ["Practice resumed. Open Setup to start again."]="Treino retomado. Abra Configurar para iniciar de novo.",
    ["Start could not capture this setup"]="Não foi possível registrar o cenário ao iniciar.",
    ["Start again to retry this setup"]="Inicie de novo para repetir este cenário.",
    ["Free play resumed. Start again when the field is clear."]="Treino livre retomado. Inicie de novo quando o campo estiver livre.",
    ["Reset stopped. Select Start to resume Practice."]="A restauração parou. Selecione Iniciar para retomar o treino.",
    ["Restoring setup"]="Restaurando cenário…",
    ["Ready"]="Pronto",
    ["Ready to start"]="Pronto para iniciar",
    ["Finish the current action before starting"]="Espere a ação atual terminar antes de iniciar.",
}
-- Domain errors may include Lua filenames and line numbers. Match only known
-- reasons and publish our own copy; detailed diagnostics stay in the log.
local scenarioReasons={
    {{"Start could not capture this setup"},"Start could not capture this setup",scenarioStatusPt["Start could not capture this setup"]},
    {{"Start again to retry this setup"},"Start again to retry this setup",scenarioStatusPt["Start again to retry this setup"]},
    {{"Free play resumed. Start again when the field is clear."},
        "Free play resumed. Start again when the field is clear.",scenarioStatusPt["Free play resumed. Start again when the field is clear."]},
    {{"Bot cooldown reset did not finish"},
        "Bot skills are still recovering. Retry shortly.","Habilidades do bot em recarga. Repita em instantes."},
    {{"Health restoration did not finish"},
        "Health is recovering. Retry shortly.","Vida em recuperação. Repita em instantes."},
    {{"Core launch","Core aim","Core speed","Core position","Core spawn","Core direction"},
        "Check the Core position, aim and speed.","Confira posição, mira e velocidade do Núcleo."},
    {{"Practice goal receiver","Practice goal owner","Invalid Practice goal receiver","Unexpected Practice goal receiver"},
        "Goal setup failed. Leave Practice and enter again.","Falha ao preparar os gols. Saia do treino e entre novamente."},
    {{"Practice Core is unavailable"},
        "Core missing. Try Respawn Core, then Start.","Núcleo ausente. Recrie o Núcleo e inicie."},
    {{"Review this bot's sequence before starting"},
        "Open the bot's editor and review its sequence before starting.","Abra o editor do bot e revise a sequência antes de iniciar."},
    {{"Start the restored setup before changing it","Start the restored setup before saving again"},
        "Start the restored setup before changing it.","Inicie o cenário restaurado antes de alterá-lo."},
    {{"cleanup is pending","cleanup is still pending","cleanup is finishing","pause cleanup pending","pause operation is finishing"},
        "Reset is still paused. Select Start to resume Practice.","A restauração ainda está pausada. Selecione Iniciar para retomar o treino."},
    {{"Saved hazard phases are not supported in this arena yet"},
        "Retry is unavailable on this map.","Não é possível repetir neste mapa."},
    {{"level changed after Retry","energy changed after Retry","A participant moved after Retry","state changed after Retry","Overtime changed after Retry"},
        "Setup changed after Retry. Start a new attempt.","O cenário mudou após a restauração. Inicie uma nova tentativa."},
    {{"Move outside the black hole's pull"},
        "Move everyone and the Core outside the black hole's pull.","Tire todos os personagens e o Núcleo da atração do buraco negro."},
    {{"Wait for the black hole explosion","Wait for the speed boost activation","Wait for Inky's pad activation",
        "Wait for Inky's team colours","Wait for Inky's water cannons","Wait for the arena transition","goal timer is between phases"},
        "Wait for the map effect to finish, then try again.","Espere o efeito do mapa terminar e tente novamente."},
    {{"Wait for the arena to finish loading","Arena hazards are not ready"},
        "Wait for the map to finish loading.","Espere o mapa terminar de carregar."},
    {{"recharge phase is inconsistent","cooldown phase is inconsistent","Drum phase restoration is unavailable",
        "Saved drum phase restoration is unavailable","Arena timer","Arena hazard","Goal setup","goal actor","goal timer","Saved arena setup"},
        "This map state cannot be restored yet. Start again once it settles.","Ainda não é possível restaurar este estado do mapa. Espere os efeitos terminarem e inicie novamente."},
    {{"Practice is already paused"},
        "Resume Practice before starting or retrying.","Retome o treino antes de iniciar ou repetir."},
    {{"Finish changing queues before saving or retrying","Finish changing queues before starting or retrying"},
        "Wait for the queue change to finish.","Espere a troca de fila terminar."},
    {{"Wait for the current ability to finish","Wait for delayed abilities to finish"},
        "Wait for abilities to finish, then try again.","Espere as habilidades terminarem e tente novamente."},
    {{"Wait for all participants to respawn"},
        "Wait for everyone to respawn.","Espere todos reaparecerem."},
    {{"Wait for projectiles and creations to clear"},
        "Wait for projectiles and creations to clear before starting.","Espere os projéteis e as criações desaparecerem antes de iniciar."},
    {{"Wait for Core Flip or temporary Core effects to end"},
        "Wait for Core Flip and temporary Core effects to end.","Espere o Core Flip e os efeitos temporários do Núcleo terminarem."},
    {{"An ability was used after Retry"},
        "An ability was used after Retry. Retry before starting.","Uma habilidade foi usada após a restauração. Repita antes de iniciar."},
    {{"Core moved after Retry","Restored Core changed before Start"},
        "The Core moved. Retry before starting.","O Núcleo se moveu. Repita antes de iniciar."},
    {{"Participants changed","Participants or their configuration changed","Saved participant left Practice",
        "Saved participant ownership changed","Saved bot ownership changed","Saved participant is no longer connected"},
        "Participants changed. Start a new attempt.","Os participantes mudaram. Inicie uma nova tentativa."},
    {{"Arena changed"},"Map changed. Start a new attempt.","O mapa mudou. Inicie uma nova tentativa."},
    {{"Awakenings changed"},"Awakenings changed. Start a new attempt.","Os despertares mudaram. Inicie uma nova tentativa."},
    {{"Level limits changed"},"Level limits changed. Start a new attempt.","Os limites de nível mudaram. Inicie uma nova tentativa."},
    {{"Practice options changed"},"Practice options changed. Start a new attempt.","As opções de treino mudaram. Inicie uma nova tentativa."},
    {{"position is blocked","position was adjusted by collision"},
        "A saved position is blocked. Move to a clear area and start again.","Uma posição salva está bloqueada. Vá para uma área livre e inicie novamente."},
    {{"previous reset was incomplete","reset stopped","Reset stopped","did not finish","did not accept its native reset",
        "new creation appeared while resetting"},
        "Reset stopped. Start again before retrying.","A restauração parou. Inicie de novo antes de repetir."},
    {{"Practice setup session ended","another Practice session","session changed during action",
        "Practice changed while saving setup","Saved setup is no longer valid"},
        "Practice changed. Start a new attempt.","O treino mudou. Inicie uma nova tentativa."},
    {{"setup action is already running","Practice setup is busy"},
        "Finish the current action, then try again.","Espere a ação atual terminar e tente novamente."},
    {{"Start a setup first","Start a setup before retrying"},"Start a setup before retrying",scenarioStatusPt["Start a setup before retrying"]},
    {{"Only the Practice host","Only the active Practice host","Only the current Practice host"},
        "The host starts and retries setups.","O líder inicia e repete os cenários."},
}
local function scenarioReason(reason,pt)
    local detail=tostring(reason or ""):sub(-2048)
    for _,entry in ipairs(scenarioReasons)do
        for _,fragment in ipairs(entry[1])do
            if detail:find(fragment,1,true)then return entry[pt and 3 or 2]end
        end
    end
    return pt and "Cenário indisponível. Tente novamente." or "Setup unavailable. Try again."
end
local CONFIRM_RETRY,CANCEL_RETRY=29,30
local trialCommands={[1]="edit",[2]="start",[3]="retry",[CONFIRM_RETRY]="confirmRetry",[CANCEL_RETRY]="cancelRetry"}
local function competingIntent(w)
    return w.BotPlacing==true or w.PendingReady==true or w.OpenRequestReady==true or w.OverlayPresetBusy==true
        or (w.SequencePendingAction or 0)~=0 or (w.BotPendingAction or 0)~=0
        or (w.SetupPendingAction or 0)~=0 or (w.QueuePendingAction or 0)~=0
end
-- Keep only a scalar receipt. The full snapshot can contain live character
-- assets, and the local token is not necessarily the literal string "self".
local function localRow(snapshot)
    if not snapshot then return end
    local found
    for _,row in ipairs(snapshot.roster)do
        if row.isLocal then
            if found or row.isBot or type(row.token)~="string" or row.token==""
                or not validNumber(row.level) or not validNumber(row.minLevel) or not validNumber(row.maxLevel)
                or row.minLevel<0 or row.maxLevel>100 or row.level<row.minLevel or row.level>row.maxLevel
                or (row.team~=1 and row.team~=2) then return end
            found={token=row.token,level=row.level,team=row.team,min=row.minLevel,max=row.maxLevel,
                editable=not snapshot.pending and not snapshot.error and row.canEdit==true and row.ready==true}
        end
    end
    return found
end
local function botCaption(target,pt)
    if target.spawn then
        return (pt and "Adicionar bot · Time " or "Add bot · Team ")..target.team
    end
    local name=target.name and target.name~="" and target.name or "Bot"
    if target.powers then
        local cut=utf8.offset(name,19)
        if cut and cut<=#name then name=name:sub(1,cut-1).."…" end
        return name..(pt and "  ·  Despertares" or "  ·  Awakenings")
    end
    local cut=utf8.offset(name,13)
    if cut and cut<=#name then name=name:sub(1,cut-1).."…" end
    return (pt and "Trocar · " or "Change striker · ")..name
end
local function studioLabels(bots)
    -- Reserve the player's own labels first. Two native Juliette entries
    -- should remain distinguishable even on the same team and level.
    local labels,used={},{}
    for _,custom in ipairs({true,false})do
        for i,row in ipairs(bots)do
            if (row.customName~=nil)==custom then
                local base=row.customName or row.characterName or row.name
                local label,n=base,2
                while used[label] do label=base.." "..n;n=n+1 end
                labels[i],used[label]=label,true
            end
        end
    end
    return labels
end
-- Only real child menus create a return path. Personal tabs, the HUD and
-- shortcuts are entry points. No screen, pawn or input wrapper is retained.
local STRIKERS,AWAKENINGS,SETUP,MAPS,BOTS,DRILLS,SAVED=1,2,3,4,6,7,8
local setupTabs={[41]=SETUP,[42]=BOTS,[43]=DRILLS,[44]=SAVED}
local function inSetupTabs(page)
    return page==SETUP or page==BOTS or page==DRILLS or page==SAVED
end
local BACK=28
local SAVE_SETUP=15 -- SetupPendingAction, independent of the overlay's library actions.
function M.new(p,botUI)
    local self={rows={},generation=nil,target=nil}
    function self:stop()
        if self.presets then self.presets:stop();self.presets=nil end
        self.rows,self.target,self.epoch,self.generation,self.visible={},nil,nil,nil,false
        self.personal,self.personalTarget,self.personalWaiting=nil,nil,nil
        self.allowed,self.shared,self.pt,self.overtime,self.spawnTeam,self.botControls=nil,nil,nil,nil,nil,nil
        self.studioSignature,self.studioToken,self.studioCreatedToken=nil,nil,nil
        self.checkpoint,self.trialPresence,self.trialFailure=nil,nil,nil
        self.retryPrompt,self.retryLocale,self.restoreGeneration=nil,nil,nil
        self.launchSignature,self.trialKeyVersion=nil,nil
        self.saveEnabled,self.saveGeneration,self.saveRoster=nil,nil,nil
        if botUI then botUI.operation=nil end
        self.scenePlacement,self.route,self.drillFeedback=nil,nil,nil
        self.scenarioGeneration,self.scenarioSignature,self.scenarioScope,self.scenarioVisible=nil,nil,nil,false
        self.overlayGeneration,self.overlayScope,self.overlaySignature,self.overlaySnapshot,self.editVisit,self.overlayError=nil,nil,nil,nil,false,nil
    end
    function self:syncNavigation(w,root)
        local page=w.IsOpen==true and w.ActiveKind or nil
        local path=self.route
        if not page then self.route=nil;return end -- Close resets the BP flag.
        local previous=path and path[#path]
        if previous==STRIKERS and page==BOTS and self.target and self.target.spawn and botUI and botUI.spawn then
            botUI.spawn.origin=self.target.parent
        end
        if page==previous and not root then
            -- A library preview shares its page with the list.
            if page~=SAVED then return end
        elseif root or not path or page==SETUP then
            path={page}
        elseif page==path[#path-1] then
            path[#path]=nil
        elseif (page==STRIKERS or page==AWAKENINGS) and self.target and self.target.parent==previous
            or previous==SETUP and (page==MAPS or page==BOTS or page==DRILLS or page==SAVED)
            or previous==BOTS and page==SAVED then
            path[#path+1]=page
        elseif page==BOTS and (previous==STRIKERS or previous==SAVED) and #path>1 then
            -- Finishing a new bot or loading a lineup enters its editor.
            -- Never reopen the committed picker on Back.
            path[#path]=BOTS
        else
            path={page}
        end
        self.route=path
        local available=#path>1 or page==SAVED and w.OverlayBrowsing==false
        if w.OverlayCanBack~=available and w.OSPlus_SetBackAvailable then w:OSPlus_SetBackAvailable(available) end
    end
    -- Tabs are peers. Keep a drill picker or saved preview as a child of
    -- its tab, without making Back replay every tab the player visited.
    local function switchTab(ctx,w,blocked,tab)
        local source=w.ActiveKind
        local allowed=not blocked and ctx.ready and ctx.host and ctx.canManageShared
            and w.OverlayPendingRevision==ctx.revision and w.SessionRevision==ctx.revision
            and w.IsOpen and w.OverlayBackKind==source and inSetupTabs(source) and tab~=source
            and (source~=SAVED or w.OverlayBrowsing==true)
            and not self.retryPrompt and not w.StudioRetryConfirm and not competingIntent(w)
            and not w.StudioWaiting and not w.PendingBusy and not w.OverlayBusy
            and not self.scenePlacement and not (botUI and (botUI.spawn or botUI.operation))
            and (w.ScenarioPendingAction or 0)==0
        if allowed and tab==SAVED and p.captureBotLayout then
            -- The library owns the navigation and clears the original click.
            return 15
        end
        w:OSPlus_ClearOverlayIntent()
        if not allowed or tab==SAVED then return 0 end
        if self.presets then self.presets:stop();self.presets=nil end
        self.overlayError=nil
        w:OSPlus_SetStatus("")
        w:OSPlus_Navigate(tab)
        self:syncNavigation(w,true)
        self.generation,self.studioSignature,self.overlayGeneration=nil,nil,nil
        return 0
    end
    local function back(w,ctx,blocked,pt)
        local revision,source=w.OverlayPendingRevision,w.OverlayBackKind
        w:OSPlus_ClearOverlayIntent()
        local route=self.route
        local parent=route and route[#route-1]
        if not route or (not parent and source~=SAVED) or blocked or revision~=ctx.revision or revision~=w.SessionRevision
            or not w.IsOpen or not w.OverlayCanBack or source~=w.ActiveKind or source~=route[#route]
            or w.BotPlacing or w.StudioWaiting or w.OpenRequestReady or w.OverlayPresetBusy or w.OverlayBusy
            or (w.SetupPendingAction or 0)~=0 or (w.SequencePendingAction or 0)~=0
            or (w.ScenarioPendingAction or 0)~=0 or (w.BotPendingAction or 0)~=0
            or (botUI and (botUI.spawn or botUI.operation)) then return end
        -- A tile click queued after Back is still a draft. A click already
        -- accepted by the host must finish and retain its original target.
        if w.PendingReady then w:OSPlus_CancelPending()
        elseif w.PendingBusy then return end
        -- A drill and its confirmation live inside the library. Back peels
        -- off one layer before leaving for the original Setup or bot panel.
        if source==SAVED and self.presets then
            if not ctx.host or not ctx.ready or not ctx.canManageShared then return end
            if self.presets:back(w,p,revision,ctx,pt) then return end
        end
        if not parent then return end
        w:OSPlus_Navigate(parent)
        if w.ActiveKind~=parent then return end
        self:syncNavigation(w)
        self:clearCharacterTarget(w)
        self.overlayError=nil
        w:OSPlus_SetStatus("")
    end
    function self:characterTarget()
        if self.target and not self.target.powers then return self.target.token end
    end
    function self:powerTarget()
        if self.target and self.target.powers then return self.target end
    end
    function self:openBotAwakenings(token,revision,w,ctx,pt)
        assert(ctx.host==true and ctx.ready and ctx.canManageShared and ctx.setupHeld and ctx.canAwakening
            and revision==ctx.revision and w.SessionRevision==revision and w.ActiveKind==6 and w.IsOpen
            and not w.PendingReady and not w.PendingBusy and not w.BotPlacing,"Bot loadout unavailable")
        local snapshot=p.setupSnapshot()
        assert(snapshot.canManageShared and not snapshot.pending,"Practice setup is busy")
        local bots,index={}
        for _,row in ipairs(snapshot.roster)do
            if row.isBot then
                bots[#bots+1]=row
                if row.token==token and row.canEdit and row.ready~=false then index=#bots end
            end
        end
        assert(index,"Selected bot is not ready")
        local name=studioLabels(bots)[index]
        local equipped=assert(p.botAwakenings(token,revision))
        self:syncNavigation(w)
        self.target={token=token,name=name,powers=true,parent=w.ActiveKind,revision=revision,equipped=equipped,
            generation=p.setupGeneration(),personalFilter=w.OverlayActiveOnly==true}
        self.personal,self.personalWaiting=nil,nil
        self.personalTarget=botCaption(self.target,pt)
        w:OSPlus_SetPersonal(0,0,false,false,false,self.personalTarget)
        w:OSPlus_Navigate(2)
        self:syncNavigation(w)
        assert(w.ActiveKind==2,"Bot loadout unavailable")
        -- The catalog is shared. A bot with no awakenings would look empty
        -- if it inherited the player's Equipped filter.
        if self.target.personalFilter then w:OSPlus_SetFilter(false) end
        w:OSPlus_SetStatus("")
        return true
    end
    function self:clearCharacterTarget(w)
        local target=self.target
        self.target=nil
        if target and target.powers and w and target.revision==w.SessionRevision
            and target.personalFilter~=(w.OverlayActiveOnly==true) then
            w:OSPlus_SetFilter(target.personalFilter)
        end
        return target~=nil
    end
    function self:pickForBot(w,target,pt)
        self:syncNavigation(w)
        target.parent=w.ActiveKind
        self.target=target
        self.personal,self.personalWaiting=nil,nil
        if w.OSPlus_SetPersonal then
            self.personalTarget=botCaption(target,pt)
            w:OSPlus_SetPersonal(0,0,false,false,false,self.personalTarget)
        end
        w:OSPlus_Navigate(1)
        self:syncNavigation(w)
    end
    function self:personalTick(ctx,w,blocked,pt,action)
        local revision=action and w.OverlayPendingRevision
        if action then w:OSPlus_ClearOverlayIntent() end
        if self.personalDispatch or not w.OSPlus_SetPersonal then return end
        local kind=w.ActiveKind
        if w.IsOpen~=true or (kind~=1 and kind~=2) or w.SessionRevision~=ctx.revision then
            if self.personalTarget and w.SessionRevision==ctx.revision then
                w:OSPlus_SetPersonal(0,0,false,false,false,"")
            end
            self.personal,self.personalTarget,self.personalWaiting=nil,nil,nil
            return
        end
        if self.target then
            local target=self.target
            if target.powers and target.generation~=p.setupGeneration() and not blocked then
                local ok,equipped=pcall(p.botAwakenings,target.token,target.revision)
                if ok then target.equipped=equipped end
                target.unavailable=not ok
                target.generation=p.setupGeneration()
                if not ok then w:OSPlus_SetStatus(pt and "Bot indisponível." or "Bot unavailable.") end
            end
            local caption=botCaption(self.target,pt)
            self.personal,self.personalWaiting=nil,nil
            if caption~=self.personalTarget then
                w:OSPlus_SetPersonal(0,0,false,false,false,caption)
                self.personalTarget=caption
            end
            return
        end
        self.personalTarget=nil
        local enabled=not blocked and ctx.ready==true and ctx.canPersonal==true and not self.scenePlacement
            and not (botUI and (botUI.spawn or botUI.operation)) and w.BotPlacing~=true
            and w.PendingBusy~=true and w.PendingReady~=true and w.OpenRequestReady~=true
            and w.OverlayPresetBusy~=true and w.OverlayBusy~=true and (w.SetupPendingAction or 0)==0
        local prior=self.personal
        local generation=p.setupGeneration()
        -- Native level and team OnRep hooks and possession events bump this
        -- generation. No roster reads or widget rebuilds on unchanged frames.
        if not action and prior and prior.generation==generation and prior.enabled==enabled and prior.pt==pt
            and prior.pawn==ctx.pawnPath and prior.kind==kind
            and not (self.personalWaiting and (ctx.requestRejected or os.time()>=self.personalWaiting.deadline)) then return end
        local function read()
            local ok,value=pcall(function()return localRow(p.setupSnapshot())end)
            if ok then return value end
            p.log("SETUP player unavailable: "..tostring(value))
        end
        local row=read()
        if self.personalWaiting then
            local waiting=self.personalWaiting
            if ctx.requestRejected or not row or row.token~=waiting.token or row[waiting.field]~=waiting.previous
                or os.time()>=waiting.deadline then
                self.personalWaiting=nil
                if ctx.requestRejected then w:OSPlus_SetStatus(pt and "O líder recusou a alteração." or "Host declined the change.") end
            end
        end
        if action and enabled and not self.personalWaiting and revision==ctx.revision and row and row.editable
            and prior and prior.kind==kind and prior.pawn==ctx.pawnPath and prior[action]
            and prior.token==row.token and prior.level==row.level and prior.team==row.team
            and (action==27 or action==25 and row.level>row.min or action==26 and row.level<row.max) then
            local epoch=self.epoch
            self.personal,self.personalDispatch=nil,true
            local ok,result
            if action==27 then ok,result=pcall(p.swapTeam,revision,row.team)
            else ok,result=pcall(p.setupAction,1,row.token,row.level+(action==25 and -1 or 1),revision) end
            self.personalDispatch=false
            if self.epoch~=epoch or self.target or w.IsOpen~=true or w.ActiveKind~=kind or w.SessionRevision~=revision then return end
            if not ok or result==false then
                p.log("SETUP player edit rejected: "..tostring(result))
                w:OSPlus_SetStatus(pt and "Não foi possível alterar agora." or "Can't make that change right now.")
            else
                w:OSPlus_SetStatus("")
                if ctx.host==false then
                    local field=action==27 and "team" or "level"
                    self.personalWaiting={token=row.token,field=field,previous=row[field],deadline=os.time()+10}
                end
            end
            generation=p.setupGeneration()
            row=read()
        end
        local editable=enabled and not self.personalWaiting and row and row.editable or false
        local receipt={kind=kind,pawn=ctx.pawnPath,generation=generation,enabled=enabled,pt=pt,
            token=row and row.token,level=row and row.level or 0,team=row and row.team or 0,
            [25]=editable and row.level>row.min,[26]=editable and row.level<row.max,[27]=editable}
        w:OSPlus_SetPersonal(receipt.level,receipt.team,receipt[25],receipt[26],receipt[27],"")
        self.personal=receipt
    end
    function self:spawnSelection() return self.target and self.target.spawn==true and self.target.team or nil end
    function self:spawnTemplate() return self.target and self.target.template end
    function self:selectedCharacter() return self.target and self.target.characterId end
    function self:botReady(id,token)
        token=token or self.target and self.target.token
        if not token then return false end
        local snapshot=p.setupSnapshot()
        if snapshot.pending==true or snapshot.canManageShared~=true then return false end
        for _,row in ipairs(snapshot.roster)do
            if row.token==token and row.characterId==id and row.isBot==true and row.canEdit==true and row.ready~=false then
                if self.target and self.target.token==token then self.target.characterId=id end
                return true
            end
        end
        return false
    end
    function self:focusScenarioFailure(ctx,w,pt)
        if not p.scenarioFailure or not botUI or ctx.canManageShared~=true or botUI.spawn or w.BotPlacing==true then return nil end
        local ok,failure=pcall(p.scenarioFailure,ctx.revision)
        if not ok or type(failure)~="table" or failure.revision~=ctx.revision
            or type(failure.botToken)~="string" or failure.reason~="sequence_after_character_change" then return nil end
        local inspected,snapshot=pcall(p.setupSnapshot)
        if not inspected or type(snapshot)~="table" or snapshot.pending==true or snapshot.canManageShared~=true then return nil end
        local target
        for _,row in ipairs(snapshot.roster or {})do
            if row.token==failure.botToken and row.isBot==true and row.canEdit==true and row.ready~=false then target=row;break end
        end
        if not target then return nil end
        botUI:select(target.token)
        self:clearCharacterTarget(w)
        self.studioCreatedToken=snapshot.newBotToken -- An older spawn notification must not steal this selection.
        self.generation,self.studioSignature,self.scenarioGeneration,self.overlayGeneration=nil,nil,nil,nil
        -- Opening the repair editor is not a new Edit command. A refused Retry
        -- from free play must not silently pause, restore, or replace the scene.
        self.editVisit=true
        if w.IsOpen then w:OSPlus_Navigate(6)else w:OSPlus_Open(6)end
        return (target.name or "Bot")..(pt and ": Revise a sequência antes de iniciar."
            or ": Review this sequence before starting.")
    end
    local function botStatusText(snapshot,pt)
        local status=snapshot.status or ""
        if status==DEFAULT_LINEUP_HINT then return "" end
        if status~="" and not setupStatusPt[status] then
            p.log("SETUP bot status unavailable: "..tostring(status))
            status="Bot setup failed. Check the roster before adding another bot."
        end
        return pt and setupStatusPt[status] or status
    end
    -- A confirmed placement belongs to the session even if the inspector
    -- closes before the host finishes the spawn. Only rendering needs a page.
    local function resolveStudio(snapshot,w,botStatus,ctx,pt)
        local bots,selected,created,previous={},nil,nil,nil
        local operation=botUI and botUI.operation
        local token=botUI and botUI.token or ""
        for _,row in ipairs(snapshot.roster)do
            if row.isBot then
                bots[#bots+1]=row
                if row.token==token then selected=row end
                if row.token==snapshot.newBotToken then created=row end
                if operation and row.token==operation.token then previous=row end
            end
        end
        assert(#bots<=MAX_STUDIO_BOTS,"Practice bots exceed studio capacity")
        if operation then
            if snapshot.pending then
                if not operation.visible and w.OSPlus_SetStudioPending then
                    w:OSPlus_SetStudioPending(operation.message)
                    operation.visible=true
                end
            else
                botUI.operation=nil
                if w.OSPlus_SetStudioPending then w:OSPlus_SetStudioPending("") end
                if operation.kind==8 and not previous and snapshot.status=="Bot removed" then
                    botUI.histories[operation.token],botUI.historyKeys[operation.token],botUI.selectionByBot[operation.token]=nil,nil,nil
                    if botUI.triggerDrafts then botUI.triggerDrafts[operation.token]=nil end
                    if botUI.reactions then botUI.reactions[operation.token]=nil end
                    if botUI.returnStyle then botUI.returnStyle[operation.token]=nil end
                elseif not created and previous then
                    botUI:select(previous.token)
                    token,selected=previous.token,previous
                end
                if not operation.template and snapshot.status~="Bot ready" and snapshot.status~="Bot removed" then w:OSPlus_SetStatus(botStatus) end
            end
        end
        local fresh=botUI and not botUI.spawn and not snapshot.pending and created and created.ready~=false
            and self.studioCreatedToken~=created.token
        if fresh then
            botUI:select(created.token)
            token,selected=created.token,created
            self.studioCreatedToken=created.token
        elseif botUI and not selected and not botUI.spawn and snapshot.pending~=true and bots[1] then
            botUI:select(bots[1].token)
            token,selected=bots[1].token,bots[1]
        end
        if operation and operation.kind==6 and operation.template and not snapshot.pending then
            -- The coordinator assigns its token before it finishes placement.
            -- Consume exactly one successful acknowledgement, never the last
            -- bot from a previous operation or an unrelated roster refresh.
            local problem
            if snapshot.status~="Bot ready" and botStatus~="" then problem=botStatus
            elseif snapshot.status=="Bot ready" and fresh and created.ready==true and created.canEdit==true
                and operation.token~=created.token and operation.characterId and operation.characterId==created.characterId
                and operation.team==created.team then
                local ok,reason=botUI:applyTemplate(ctx,w,pt,created.token,operation.template)
                if not ok then problem=(pt and "Bot adicionado. " or "Bot added. ")..reason end
            else
                problem=pt and "Confira a lista de bots antes de iniciar." or "Check the roster before starting."
            end
            if problem then
                self.overlayError=problem
                self.drillFeedback={message=problem,page=w.IsOpen and w.ActiveKind or 0}
                self.overlayGeneration=nil
                w:OSPlus_SetStatus(problem)
            end
        end
        return bots,selected,token
    end
    function self:publishStudio(snapshot,w,allowed,botStatus,ctx,pt)
        if not w.OSPlus_BeginStudioRoster then return end
        local bots,selected,token=resolveStudio(snapshot,w,botStatus,ctx,pt)
        -- Keep only scalar publication signatures across frames. Native data is
        -- verified by the provider and forwarded in this same game-thread call;
        -- BP resolves its own portrait and keeps its expanded details/step state.
        local parts={token,tostring(allowed),tostring(snapshot.canManageShared),tostring(snapshot.pending),tostring(self.pt)}
        for _,row in ipairs(bots)do
            parts[#parts+1]=table.concat({row.token,row.name,row.customName or "",row.characterName or row.characterId or "",
                row.characterPath or "",tostring(row.team),tostring(row.level),tostring(row.minLevel or 1),
                tostring(row.maxLevel),tostring(row.canEdit),tostring(row.ready),tostring(row.characterData~=nil)},"|")
        end
        local signature=table.concat(parts,"\n")
        if self.studioSignature~=signature then
            local labels=studioLabels(bots)
            w:OSPlus_BeginStudioRoster()
            for i,row in ipairs(bots)do
                w:OSPlus_AddStudioBot(i-1,row.token,row.name,row.characterData,row==selected)
                if w.OSPlus_DescribeStudioBot then
                    w:OSPlus_DescribeStudioBot(i-1,row.team or 0,row.level,labels[i])
                end
            end
            if selected then
                local editable=allowed and snapshot.canManageShared==true and snapshot.pending~=true
                    and selected.canEdit==true and selected.ready~=false
                w:OSPlus_SetStudioBotDetails(selected.token,selected.characterName or selected.characterId or "",
                    selected.team or 0,selected.level,selected.minLevel or 1,selected.maxLevel,selected.characterData,editable)
            else
                w:OSPlus_SetStudioBotDetails("","",0,0,0,0,nil,false)
            end
            self.studioSignature=signature
        end
        self.studioToken=botUI and botUI.token or ""
    end
    function self:beginScenePlacement(ctx,w,action,token)
        self.scenePlacement=nil
        assert(ctx.canManageShared==true and p.scenePlacementContext and p.placeScene,
            "Scene placement requires the Practice host")
        if action==11 then
            assert(token=="" or token=="core" or token=="coreAim","Invalid Core placement target")
            if token=="" then token="core" end
        else assert(token~="" and token~="core","Invalid participant placement target") end
        local context=p.scenePlacementContext(token,ctx.revision)
        local kind=action==11 and 13 or 12
        assert(type(context)=="table" and context.kind==kind and context.token==token
            and (type(context.receipt)=="string" and context.receipt~="" or finiteNumber(context.receipt)),
            "Scene placement context changed")
        assert(finiteNumber(context.radius) and context.radius>=0,"Scene placement radius is unavailable")
        -- Forward the scoped native Actor immediately; retain only the domain's
        -- scalar receipt. Cancel and pointer movement perform no gameplay work.
        w:OSPlus_SetStudioPlacementContext(context.pawn,context.radius,context.characterData)
        w:OSPlus_BeginStudioScenePlacement(kind,token)
        assert(w.BotPlacing==true,"Scene placement is unavailable")
        if action==11 and w.OSPlus_SetLaunchOrigin and finiteNumber(context.originX)
            and finiteNumber(context.originY) and finiteNumber(context.originZ) then
            w:OSPlus_SetLaunchOrigin(context.originX,context.originY,context.originZ)
        end
        self.scenePlacement={kind=kind,token=token,revision=ctx.revision,epoch=self.epoch,receipt=context.receipt}
    end
    function self:scenePlacementTick(ctx,w,blocked,pt,page)
        local action=w.BotPendingAction or 0
        if action~=12 and action~=13 then
            if not page or blocked or w.BotPlacing~=true or ctx.ready~=true or ctx.canManageShared~=true then self.scenePlacement=nil end
            return
        end
        local revision,token=w.BotPendingRevision,text(w.BotPendingToken)
        local point={x=w.BotPendingX,y=w.BotPendingY,z=w.BotPendingZ}
        w:OSPlus_ClearBotIntent()
        local draft=self.scenePlacement
        self.scenePlacement=nil -- every confirmation is consumed once, even if stale
        if not page or blocked or ctx.ready~=true or ctx.canManageShared~=true or revision~=ctx.revision then return end
        local ok,why=pcall(function()
            assert(draft and draft.kind==action and draft.token==token and draft.revision==revision
                and draft.epoch==self.epoch,"Scene placement expired")
            if token=="coreAim" then
                local now=p.scenarioSnapshot()
                if w.ActiveKind~=SETUP or not now.paused or now.busy or now.cleanupPending then return end
            end
            assert(finiteNumber(point.x) and finiteNumber(point.y) and finiteNumber(point.z),"Invalid scene point")
            point.receipt=draft.receipt
            local placed,reason=p.placeScene(action,token,point,revision)
            assert(placed~=false,reason or "Invalid scene point")
        end)
        self.generation,self.scenarioGeneration,self.overlayGeneration=nil,nil,nil
        self.launchSignature=nil
        if ok then
            self.overlayError=nil
            w:OSPlus_SetStatus("")
        else
            p.log("SCENE placement rejected: "..tostring(why))
            local collision=tostring(why):find("blocked",1,true) or tostring(why):find("collision",1,true)
            self.overlayError=token=="coreAim" and (pt and "Escolha uma direção longe da origem do Núcleo." or "Aim away from the Core's start point.")
                or collision and (pt and "Posição bloqueada. Escolha uma área livre." or "Position blocked. Choose a clear area.")
                or (pt and "Posicionamento indisponível. Escolha o jogador ou Núcleo novamente." or "Placement unavailable. Select the player or Core again.")
            w:OSPlus_SetStatus(self.overlayError)
        end
    end
    local function launchStatus(snapshot,pt)
        local start=snapshot.corePositioned and (pt and "Posição marcada" or "Custom start")
            or (pt and "Automático" or "Auto start")
        local path=(snapshot.coreSpeed or 0)==0 and (pt and "Parado" or "Stationary")
            or snapshot.coreAimed and (pt and "Mira marcada" or "Marked target")
            or (pt and "Gol adversário" or "Opposing goal")
        return start.."  ·  "..path
    end
    function self:launchState(w,ctx,snapshot,page,pt,blocked)
        if not page or ctx.canManageShared~=true then
            self.trialKeyVersion=nil
            return
        end
        if w.OSPlus_SetLaunch then
            local detail=launchStatus(snapshot,pt)
            local speed,hold=snapshot.coreSpeed or 0,snapshot.retryHold==true
            local signature=table.concat({tostring(speed),tostring(hold),detail},"|")
            if self.launchSignature~=signature then
                w:OSPlus_SetLaunch(speed,hold,detail)
                self.launchSignature=signature
            end
        end
        if blocked then self.trialKeyVersion=nil
        elseif p.trialKeys and w.OSPlus_SetTrialKeys then
            local version,start,retry=p.trialKeys(self.trialKeyVersion)
            if version then
                w:OSPlus_SetTrialKeys(start,retry)
                self.trialKeyVersion=version
            end
        end
    end
    local function requestTrial(command,revision)
        local accepted,why=p.scenarioAction(command,revision)
        if accepted==false and (why=="confirmRetry" or why=="retryCancelled") then return false end
        assert(accepted~=false,why or "Practice setup is busy")
        return true
    end
    local function promptPage(w)
        -- Setup and Bots render a footer. Other pages use the field HUD.
        return w.IsOpen and w.ActiveKind or 0
    end
    local function retrySummary(changes,pt)
        if not changes or not changes[1] then return "" end
        local labels=pt and {wait="Espera",reaction="Reação",rules="Instruções",level="Nível",
            position="Posição",launch="Lançamento",overtime="Prorrogação"}
            or {wait="Wait",reaction="Reaction",rules="Instructions",level="Level",
                position="Position",launch="Core launch",overtime="Overtime"}
        local roster=p.setupSnapshot().roster
        local names,bots={},{}
        for _,row in ipairs(roster)do
            if row.isBot then bots[#bots+1]=row
            else names[row.token]=row.isLocal and (pt and "Você" or "You") or row.name end
        end
        for i,label in ipairs(studioLabels(bots))do names[bots[i].token]=label end
        local lines={pt and "Descartar alterações?" or "Discard changes?"}
        if changes.count>#changes then lines[1]=lines[1].."  (+"..(changes.count-#changes)..")" end
        for _,item in ipairs(changes)do
            local returning=item.kind=="restoreBot"
            local name=returning and item.restored or names[item.token]
            local label=returning and (pt and "Restaurar bot" or "Restore bot") or labels[item.kind]
            if name then
                local cut=utf8.offset(name,11)
                if cut and cut<=#name then name=name:sub(1,cut-1).."…" end
                label=name.." · "..label
            end
            if type(item.now)=="number" and type(item.restored)=="number" then
                label=label..(pt and " %g para %g" or " %g to %g"):format(item.now,item.restored)
                    ..(item.kind=="level" and "" or " ms")
            end
            lines[#lines+1]=label
        end
        return table.concat(lines,"\n")
    end
    function self:showRetry(w,pt,page,snapshot)
        if not w.OSPlus_SetRetryPending then return end
        pt=pt==true
        local generation=page and snapshot and snapshot.generation
        if self.retryPrompt~=page or self.retryLocale~=pt or self.retryGeneration~=generation then
            if page and w.OSPlus_SetRetrySummary then
                local ok,preview=pcall(retrySummary,snapshot and snapshot.retryChanges,pt)
                w:OSPlus_SetRetrySummary(ok and preview or "")
            end
            w:OSPlus_SetRetryPending(page~=nil,pt)
            self.retryPrompt,self.retryLocale,self.retryGeneration=page,pt,generation
        end
    end
    function self:cancelRetry(ctx,w,pt)
        self:showRetry(w,pt,nil)
        self.overlayGeneration,self.scenarioGeneration=nil,nil
        -- The host can revoke consent even during a transient loss of
        -- editing readiness. Cancellation never mutates the arena.
        if ctx.host or ctx.canManageShared then
            local ok,why=pcall(p.scenarioAction,"cancelRetry",ctx.revision)
            if not ok then p.log("PRACTICE retry cancellation failed: "..tostring(why)) end
        end
    end
    function self:overlayTick(ctx,w,blocked,pt)
        if not p.scenarioSnapshot or not w.OSPlus_SetOverlayState then return end
        local action=w.OverlayPendingAction or 0
        local page=w.IsOpen==true and (w.ActiveKind==3 or w.ActiveKind==6)
        local operation=botUI and botUI.operation
        -- Drop a trial intent from the previous frame without delaying the
        -- host acknowledgement or starting a bot whose drill was refused.
        if operation and operation.template and trialCommands[action] then
            w:OSPlus_ClearOverlayIntent()
            action=0
        end
        if not page then self.editVisit=false end
        if action~=0 then
            local revision=w.OverlayPendingRevision
            w:OSPlus_ClearOverlayIntent()
            if blocked or ctx.ready~=true or revision~=ctx.revision or not validNumber(action) then return end
            local command=trialCommands[action]
            if not command and (action<5 or action==9 or action>14) then return end
            if not command and action>10 and (w.IsOpen~=true or w.ActiveKind~=7) then return end
            if action==CONFIRM_RETRY or action==CANCEL_RETRY then
                -- Require a receipt from this widget, page and session. Never
                -- promote a repeated Retry click or shortcut to a discard.
                if not self.retryPrompt or self.retryPrompt~=promptPage(w) or w.StudioRetryConfirm~=true then return end
            elseif self.retryPrompt and command then return end
            if command and (competingIntent(w) or (w.ScenarioPendingAction or 0)~=0) then return end
            -- A completed operation may still await publication when the
            -- inspector is closed. Reopening must be able to consume it.
            if (action<=4 or action>=9) and (w.BotPlacing==true or botUI and (botUI.spawn or page and botUI.operation)) then return end
            local shared=action<=4 or action>=8
            if shared and ctx.canManageShared~=true then return end
            local trial=action==2 or action==3 or action==CONFIRM_RETRY
            local feedback,pickerHint
            local ok,why=pcall(function()
                if action==10 then
                    if w.IsOpen and w.ActiveKind==7 then w:OSPlus_Close(true)
                    else w:OSPlus_Open(7) end
                elseif command then
                    if not requestTrial(command,revision) then return end
                    if action==1 then
                        self.editVisit=true
                        w:OSPlus_Open(6)
                    elseif trial then w:OSPlus_Close(true) end
                elseif action>=11 then
                    local scenario=p.scenarioSnapshot()
                    assert(scenario.canEdit==true and not scenario.busy,"Practice setup is busy")
                    if action==14 then
                        if not scenario.paused then p.scenarioAction("edit",revision) end
                        self.editVisit=true
                        w:OSPlus_Navigate(3)
                    else
                        if not botUI or botUI.operation then
                            feedback=pt and "Conclua a alteração do bot em Configurar treino."
                                or "Finish editing the bot in Setup."
                            return
                        end
                        assert(ctx.canCharacter==true,"Bot creation is unavailable")
                        local roster=p.setupSnapshot()
                        if not roster.canManageShared or not roster.canSpawnBots or roster.pending or #roster.roster>=MAX_ROWS then
                            feedback=pt and "Sem vaga para outro bot. Confira a arena." or "No free bot slot. Check the arena."
                            return
                        end
                        local team=roster.defaultBotTeam==1 and 1 or 2
                        for _,row in ipairs(roster.roster)do
                            if row.isLocal and (row.team==1 or row.team==2) then team=3-row.team;break end
                        end
                        if not scenario.paused then
                            local paused,reason=p.scenarioAction("edit",revision)
                            assert(paused~=false,reason or "Practice setup is busy")
                        end
                        self:pickForBot(w,{spawn=true,team=team,template=action-10},pt)
                        if action==13 then
                            pickerHint=pt and "Escolha uma Primária de toque único. Posicione o bot ao alcance."
                                or "Choose a single-tap Primary. Place the bot within range."
                        else
                            pickerHint=pt and "Posicione o bot com espaço para receber seus passes."
                                or "Leave the bot a clear lane to receive your passes."
                        end
                    end
                elseif action==5 then
                    assert(p.openFriends,"Friends are unavailable")
                    w:OSPlus_Close(true)
                    p.openFriends(revision)
                elseif action>=6 then
                    p.setupAction(action-4,"self",0,revision)
                end
            end)
            self.overlayGeneration,self.scenarioGeneration=nil,nil
            if not ok then
                p.log("PRACTICE overlay request rejected: "..tostring(why))
                self.overlayError=action==5 and (pt and "A lista de amigos não está disponível agora." or "Friends are unavailable right now.")
                    or (trial and self:focusScenarioFailure(ctx,w,pt)) or scenarioReason(why,pt)
                self.trialFailure=trial and {message=self.overlayError} or nil
                w:OSPlus_SetStatus(self.overlayError)
            else
                self.trialFailure=nil
                self.overlayError=feedback
                w:OSPlus_SetStatus(pickerHint or feedback or "")
            end
        end
        page=w.IsOpen==true and (w.ActiveKind==3 or w.ActiveKind==6)
        if not page then self.editVisit=false end
        -- Native navigation can enter Setup directly. Request the same owned
        -- pause once on entry; closing a panel never silently resumes a drill.
        if page and not self.editVisit and ctx.canManageShared==true and ctx.ready==true and not blocked then
            self.editVisit=true
            if ctx.setupHeld~=true then
                local ok,why=pcall(p.scenarioAction,"edit",ctx.revision)
                if not ok then
                    p.log("PRACTICE setup pause unavailable: "..tostring(why))
                    -- Queue changes reject the pause before any scene mutation.
                    -- Keep the player in Queue and let a fresh click enter the
                    -- editor instead of leaving an active arena under Setup.
                    if tostring(why):find("Finish changing queues before ",1,true) then
                        self.editVisit=false
                        w:OSPlus_Navigate(5)
                    end
                    w:OSPlus_SetStatus(scenarioReason(why,pt))
                else
                    w:OSPlus_SetStatus("")
                end
                self.overlayGeneration,self.scenarioGeneration=nil,nil
            end
        end
        -- The native transition makes shared controls available again on
        -- completion. Until then keep StudioWaiting set for field shortcuts.
        if not page and operation and operation.template and not blocked and ctx.ready and ctx.host
            and ctx.canManageShared and w.SessionRevision==ctx.revision then
            local setup=p.setupSnapshot()
            if not setup.pending then resolveStudio(setup,w,botStatusText(setup,pt),ctx,pt) end
        end
        local generation=p.scenarioGeneration()
        -- Asset/character readiness can change without a roster or checkpoint
        -- edit. Use the already-pushed capability state to retire a cached busy
        -- snapshot once preparation finishes, including a guest's first entry.
        local scope=table.concat({tostring(ctx.ready),tostring(ctx.canManageShared),tostring(ctx.canCharacter),
            tostring(ctx.canAwakening),tostring(ctx.setupHeld)},":")
        if self.overlayGeneration~=generation or self.overlayScope~=scope or not self.overlaySnapshot then
            self.overlaySnapshot=p.scenarioSnapshot();self.overlayGeneration,self.overlayScope=generation,scope
        end
        local snapshot=self.overlaySnapshot
        local shared=ctx.canManageShared==true
        -- Both shortcuts and buttons can restore a recipe without changing
        -- the selected bot. Refresh the inspector once on success. Never
        -- clear a placement draft, undo history or selection on Cancel.
        if (snapshot.restoreGeneration or 0)>0 and snapshot.restoreGeneration~=self.restoreGeneration then
            self.generation,self.studioSignature,self.launchSignature,self.scenarioGeneration=nil,nil,nil,nil
            if botUI and botUI.token and not botUI.spawn and not botUI.operation then botUI:select(botUI.token) end
        end
        if snapshot.restoreGeneration~=nil then self.restoreGeneration=snapshot.restoreGeneration end
        self:launchState(w,ctx,snapshot,page,pt,blocked)
        local allowed=ctx.ready==true and not blocked and snapshot.busy~=true
        -- The intent can change pause ownership after ctx was sampled.
        local paused=snapshot.paused==true or snapshot.readyToStart==true
            or snapshot.paused==nil and ctx.setupHeld==true
        local queueLabel=pt and "Buscar partida" or "Find match"
        if p.queue then
            local queue=p.queue.snapshot()
            if queue.handoff or (queue.state or 0)>=3 then queueLabel=pt and "Partida encontrada" or "Match found"
            elseif queue.recovering then queueLabel=pt and "Verificando fila…" or "Checking queue…"
            elseif queue.pending=="role" and queue.busy then queueLabel=pt and "Alterando função…" or "Updating role…"
            elseif queue.busy then queueLabel=pt and "Atualizando busca…" or "Updating search…"
            elseif queue.state==2 then
                local name=self.queueModeId==queue.queue and self.queueModeName
                if not queue.nativeBanner and finiteNumber(queue.elapsed) and queue.elapsed>=0 then
                    -- Reuse the clickable queue badge when travel removes the
                    -- native timer. The existing page owns Stop search.
                    local seconds=math.floor(queue.elapsed)
                    queueLabel=string.format("%02d:%02d · %s",seconds//60,seconds%60,
                        name or (pt and "Na fila" or "Queued"))
                else
                    queueLabel=name and ((pt and "Na fila · " or "Queued · ")..name)
                        or (pt and "Buscando partida…" or "Finding match…")
                end
            end
        end
        -- A shortcut can succeed without sending another overlay intent.
        -- Retire only the old trial error, never unrelated queue/placement feedback.
        if self.trialFailure then
            if action~=0 then self.trialFailure.generation=snapshot.generation
            elseif (snapshot.canRetry or snapshot.startCaptureFailed) and not snapshot.busy and self.trialFailure.generation~=snapshot.generation
                and (snapshot.heldRetry or snapshot.status=="Drill running" or snapshot.startCaptureFailed) then
                if self.overlayError==self.trialFailure.message then
                    self.overlayError=nil
                    if not page then w:OSPlus_SetStatus("") end
                end
                self.trialFailure=nil
            end
        end
        local status=self.overlayError or snapshot.status or ""
        if self.target and self.target.template and not self.overlayError then
            local names=pt and {"Troca de golpes","Leia o ângulo","Esquiva"} or {"Strike rally","Read the angle","Dodge a Primary"}
            status=names[self.target.template]..(pt and " · Escolha o bot do time " or " · Pick a Team ")..self.target.team..(pt and "" or " bot")
        end
        local running=not paused and snapshot.status=="Drill running"
        if not paused and not self.overlayError and (status=="Start a setup to retry it" or status=="Start a setup before retrying" or running) then status="" end
        if not shared and not self.overlayError and status=="Only the host controls saved setups" then status="" end
        if shared and not self.overlayError and not self.target then
            if snapshot.startCaptureFailed and not paused then status="Free play resumed. Start again when the field is clear."
            elseif snapshot.cleanupPending then status=scenarioReason("Practice reset cleanup is pending",pt)
            elseif snapshot.mapNotice then status=snapshot.mapNotice
            elseif snapshot.retryUnavailableReason and not snapshot.canRetry and not snapshot.startCaptureFailed then
                status=(pt and "Repetição indisponível. " or "Retry unavailable. ")..scenarioReason(snapshot.retryUnavailableReason,pt)
            elseif running and snapshot.castFailure then
                local failed=snapshot.castFailure
                local slots=pt and {"Golpe","Secundária","Primária","Especial"} or {"Strike","Secondary","Primary","Special"}
                local ability=slots[failed.slot] or (pt and "Habilidade" or "Ability")
                status=(failed.name or "Bot")..(pt and " · Etapa " or " · Step ")..failed.step
                    .." · "..ability..(pt and " indisponível" or " unavailable")
            elseif snapshot.status=="Health is recovering. Retry shortly."
                or snapshot.status=="Bot skills are still recovering. Retry shortly." then
                status=snapshot.status
            elseif snapshot.retryKeepsGoals and snapshot.canRetry then
                if snapshot.retryKeepsHazards then
                    status=pt and "Repetir mantém gols e obstáculos no estado atual." or "Retry keeps goals and hazards live."
                else
                    status=pt and "Repetir mantém as barreiras no estado atual." or "Retry keeps goal barriers live."
                end
            elseif snapshot.retryKeepsHazards and (paused or snapshot.canRetry) then
                status=pt and "Os obstáculos do mapa não serão restaurados." or "Retry keeps map hazards live."
            elseif paused and w.OSPlus_SetRetrySummary then
                status=""
            elseif snapshot.retryFromRun and snapshot.canRetry and paused then
                status=pt and "Iniciar salva alterações · Repetir volta ao último início"
                    or "Start saves edits · Retry restores the last start"
            elseif paused and snapshot.canRetry and snapshot.saved then
                status=pt and "Iniciar salva alterações · Repetir volta ao cenário salvo"
                    or "Start saves edits · Retry restores the saved setup"
            elseif paused and snapshot.canStart and not snapshot.saved then
                status=pt and "Iniciar salva este cenário para repetir" or "Start saves this setup for Retry"
            end
        end
        if paused and shared and not self.overlayError and snapshot.heldRetry then
            status=pt and "Cenário restaurado · Iniciar para jogar" or "Restored · Press Start to play"
        end
        if pt then status=scenarioStatusPt[status] or status end
        local host=ctx.host==true or shared
        local title=paused and not host and (pt and "O líder está preparando a arena" or "Host is setting up")
            or (paused or snapshot.setupPending) and (pt and "Preparando cenário" or "Setting up")
            or running and snapshot.hasSequence and (pt and "Desafio" or "Trial")
            or (pt and "Treino livre" or "Free practice")
        local values={host,paused,allowed and shared and snapshot.canEdit~=false,
            allowed and shared and (snapshot.canStart==true or snapshot.readyToStart==true),
            allowed and shared and snapshot.canRetry==true,false,
            snapshot.busy==true or blocked,title,
            queueLabel,status,pt==true}
        local parts={};for i,v in ipairs(values)do parts[i]=tostring(v)end
        local signature=table.concat(parts,"|")
        if self.overlaySignature~=signature then w:OSPlus_SetOverlayState(table.unpack(values));self.overlaySignature=signature end
        -- A cast may prevent checkpoint capture. Keep the same trial controls
        -- on the field and let the status explain a temporarily disabled Retry.
        local present=shared and (snapshot.saved==true or snapshot.canRetry==true or snapshot.retryPending==true
            or snapshot.hasSequence==true or snapshot.retryUnavailableReason~=nil)
        if w.OSPlus_SetTrialPresence and present~=self.trialPresence then
            w:OSPlus_SetTrialPresence(present)
            self.trialPresence=present
        end
        local checkpoint=snapshot.saved==true
        if w.OSPlus_SetStudioCheckpoint and self.checkpoint~=checkpoint then
            w:OSPlus_SetStudioCheckpoint(checkpoint)
            self.checkpoint=checkpoint
        end
        local prompt=snapshot.retryPending and shared and allowed and promptPage(w) or nil
        if snapshot.retryPending and (not prompt or competingIntent(w)) then
            self:cancelRetry(ctx,w,pt)
        else
            self:showRetry(w,pt,prompt,snapshot)
        end
    end
    function self:scenarioTick(ctx,w,blocked,pt)
        if not p.scenarioSnapshot then return end
        local page=w.IsOpen==true and (w.ActiveKind==3 or w.ActiveKind==6)
        local action=w.ScenarioPendingAction
        local requestFailure,actionSnapshot
        if action~=0 then
            local revision=w.ScenarioPendingRevision
            w:OSPlus_ClearScenarioIntent()
            if not page or blocked or w.BotPlacing==true or botUI and (botUI.operation or botUI.spawn)
                or ctx.ready~=true or ctx.canManageShared~=true
                or revision~=ctx.revision or (action~=2 and action~=3) or self.retryPrompt or competingIntent(w) then return end
            local ok,err=pcall(requestTrial,action==2 and "retry" or "start",revision)
            self.scenarioGeneration,self.scenarioSignature,self.overlayGeneration=nil,nil,nil
            if not ok then
                p.log("SCENARIO request rejected: "..tostring(err))
                requestFailure=self:focusScenarioFailure(ctx,w,pt) or scenarioReason(err,pt)
                w:OSPlus_SetStatus(requestFailure)
            elseif err then
                if action==2 then
                    actionSnapshot=p.scenarioSnapshot()
                    assert(type(actionSnapshot)=="table","Practice scenario state is unavailable")
                end
                -- A held restore leaves the controls available for Start.
                if action==3 or actionSnapshot.readyToStart~=true and actionSnapshot.busy~=true then
                    w:OSPlus_Close(true)
                    self.scenarioVisible=false
                    return
                end
                w:OSPlus_SetStatus("")
            else w:OSPlus_SetStatus("") end
        end
        local scope=table.concat({tostring(ctx.ready),tostring(ctx.canManageShared),tostring(blocked),tostring(pt)},":")
        if not page then self.scenarioVisible=false;return end
        local generation=p.scenarioGeneration()
        if self.scenarioVisible and self.scenarioGeneration==generation and self.scenarioScope==scope then return end
        local snapshot=actionSnapshot or p.scenarioSnapshot()
        assert(type(snapshot)=="table","Practice scenario state is unavailable")
        local allowed=ctx.ready==true and ctx.canManageShared==true and not blocked and snapshot.busy~=true
        local status=snapshot.status or ""
        if ctx.canManageShared~=true and ctx.host~=true then status=pt and "O líder inicia e repete os cenários." or "The host starts and retries setups."
        elseif requestFailure then status=requestFailure
        elseif snapshot.cleanupPending==true then status=scenarioReason("Practice reset cleanup is pending",pt)
        elseif snapshot.unavailableReason or snapshot.startUnavailableReason or snapshot.error then
            status=scenarioReason(snapshot.unavailableReason or snapshot.startUnavailableReason or snapshot.error,pt)
        elseif snapshot.readyToStart==true then
            status=pt and scenarioStatusPt["Setup paused · Start when ready"] or "Setup paused · Start when ready"
        elseif status~="" then
            status=scenarioStatusPt[status] and (pt and scenarioStatusPt[status] or status) or scenarioReason(status,pt)
        end
        local values={false,allowed and (snapshot.canRetry==true or snapshot.readyToStart==true),
            snapshot.busy==true,snapshot.readyToStart==true,status,pt==true}
        local parts={};for i,v in ipairs(values)do parts[i]=tostring(v)end
        local signature=table.concat(parts,"|")
        if self.scenarioSignature~=signature then w:OSPlus_SetScenarioState(table.unpack(values));self.scenarioSignature=signature end
        self.scenarioGeneration,self.scenarioScope,self.scenarioVisible=generation,scope,true
    end
    local function canOpenSave(ctx,w,blocked)
        return not blocked and ctx.ready and ctx.host and ctx.canManageShared and ctx.setupHeld
            and ctx.revision==w.SessionRevision and w.IsOpen and (w.ActiveKind==SETUP or w.ActiveKind==BOTS)
            and not self.retryPrompt and not self.scenePlacement and not w.StudioRetryConfirm
            and not w.OverlayBusy and not w.PendingBusy and not w.StudioWaiting
            and not (botUI and (botUI.operation or botUI.spawn))
            and (w.OverlayPendingAction or 0)==0 and (w.ScenarioPendingAction or 0)==0
            and not competingIntent(w)
    end
    local function refreshSave(ctx,w,blocked,roster,generation)
        if not p.layoutChanged or (blocked and self.saveEnabled~=true) or not w.OSPlus_SetSetupSaveEnabled then return end
        if roster then
            -- Keep only portable fields. The full snapshot owns native art.
            local bots={}
            for _,r in ipairs(roster.roster)do
                if r.isBot then
                    bots[#bots+1]={isBot=true,token=r.token,characterId=r.characterId,team=r.team,
                        customName=r.customName,ready=r.ready,canEdit=r.canEdit}
                end
            end
            self.saveRoster={roster=bots,canManageShared=roster.canManageShared,pending=roster.pending,error=roster.error}
            self.saveGeneration=nil
        end
        local enabled=false
        -- Slate owns transient button state. Reusing the two generations
        -- already sampled by this tick avoids additional native admission.
        if self.saveRoster and not blocked and ctx.host and ctx.ready and ctx.canManageShared and ctx.setupHeld
            and w.SessionRevision==ctx.revision and not w.BotPlacing
            and not self.retryPrompt and not self.scenePlacement and not (botUI and (botUI.spawn or botUI.operation)) then
            local key=tostring(p.botRuleGeneration(generation))..":"..tostring(self.overlayGeneration)
            if self.saveGeneration==key then return end
            enabled=require("practice_preset_ui").canSave(p,ctx,self.saveRoster,self.overlaySnapshot)
            self.saveGeneration=key
        else self.saveGeneration=nil end
        if self.saveEnabled~=enabled then
            w:OSPlus_SetSetupSaveEnabled(enabled)
            self.saveEnabled=enabled
        end
    end
    function self:tick(ctx,w,blocked,pt)
        local epoch=tostring(ctx.revision)..":"..ctx.world:GetAddress()..":"..ctx.pc:GetAddress()
        if self.epoch~=epoch then
            if self.epoch and botUI and botUI.operation and w.OSPlus_SetStudioPending then w:OSPlus_SetStudioPending("") end
            -- Setup publishes the first selection before botUI ticks. Retire
            -- the previous inspector now, so its old epoch cannot clear it.
            if botUI and botUI.epoch and botUI.epoch~=epoch then botUI:stop() end
            self:stop();self.epoch=epoch
        end
        -- Consume the click before other mailboxes. A simultaneous action
        -- must not become a valid Save after navigation or a prompt closes.
        if w.SetupPendingAction==SAVE_SETUP then
            local accepted=w.SetupPendingRevision==ctx.revision and text(w.SetupPendingToken)==""
                and w.SetupPendingValue==0 and self.saveEnabled
            w:OSPlus_ClearSetupIntent()
            if accepted and canOpenSave(ctx,w,blocked) then
                self.presets=self.presets or require("practice_preset_ui").new()
                local ok,opened=pcall(self.presets.openSave,self.presets,w,p,ctx,pt)
                if not ok then
                    p.log("PRESET save preview unavailable: "..tostring(opened))
                    w:OSPlus_SetStatus(pt and "Confira os bots e tente novamente." or "Check the lineup and try again.")
                elseif opened then
                    self.overlayError=nil
                    self:syncNavigation(w)
                    self.visible,self.editVisit=false,false
                    refreshSave(ctx,w,true)
                    return
                end
            end
        end
        -- Escape on a live floor draft restores the source menu before
        -- projecting Back. botUI retires the draft later in this same tick.
        -- A confirmed floor click folds the preview too, but queues action 6.
        local draft=botUI and botUI.spawn
        if draft and (draft.origin==SETUP or draft.origin==DRILLS) and not blocked
            and draft.revision==ctx.revision and draft.revision==w.SessionRevision
            and w.IsOpen and w.ActiveKind==BOTS and w.BotPlacing==false and w.BotPendingAction==0 then
            w:OSPlus_Navigate(draft.origin)
            if w.ActiveKind==draft.origin then w:OSPlus_SetStatus(draft.feedback or "") end
        end
        -- A destructive confirmation only lives on the surface that
        -- requested it. Back, Escape, edits and external UI take priority.
        if self.retryPrompt then
            local action=w.OverlayPendingAction or 0
            if blocked or not ctx.ready or not ctx.canManageShared or competingIntent(w)
                or self.retryPrompt~=promptPage(w)
                or action~=0 and action~=2 and action~=3 and action~=CONFIRM_RETRY and action~=CANCEL_RETRY then
                self:cancelRetry(ctx,w,pt)
            end
        end
        self:syncNavigation(w)
        if w.OverlayPendingAction==BACK then back(w,ctx,blocked,pt) end
        -- A refused drill leaves an editable bot. Retire just that warning
        -- when leaving the editor or beginning a correction, so it cannot
        -- cover the next recipe, placement error or Retry status.
        if self.drillFeedback and (self.drillFeedback.page~=promptPage(w)
            or (w.SequencePendingAction or 0)~=0 or (w.BotPendingAction or 0)~=0
            or (w.SetupPendingAction or 0)~=0 or (w.ScenarioPendingAction or 0)~=0
            or (w.OverlayPendingAction or 0)~=0) then
            if self.overlayError==self.drillFeedback.message then
                self.overlayError=nil
                w:OSPlus_SetStatus("")
            end
            self.drillFeedback=nil
        end
        -- Category buttons can navigate directly inside BP. Retire the bot
        -- prompt together with its target before publishing any new feedback.
        if self.target and (w.IsOpen~=true or w.ActiveKind~=(self.target.powers and 2 or 1)) then
            self:clearCharacterTarget(w)
            w:OSPlus_SetStatus("")
        end
        local intent=w.OverlayPendingAction or 0
        local tab=setupTabs[intent]
        if tab then intent=switchTab(ctx,w,blocked,tab) end
        if intent==25 or intent==26 or intent==27 then
            self:personalTick(ctx,w,blocked,pt,intent)
            intent=0
        else self:personalTick(ctx,w,blocked,pt) end
        -- Map travel may return a preview once. Give any newer input or
        -- native focus owner priority, even if it only lasts one tick.
        if ctx.libraryPreviewPending and p.takeLibraryPreview then
            local preview=p.takeLibraryPreview(ctx)
            if preview and not self.presets and not blocked and not w.IsOpen and not w.PendingBusy
                and not competingIntent(w) and intent==0 and (w.ScenarioPendingAction or 0)==0
                and ctx.host and ctx.ready and ctx.canManageShared and ctx.setupHeld
                and w.SessionRevision==ctx.revision then
                local browser=require("practice_preset_ui").new()
                if browser:resumePreview(w,ctx,pt,preview) then
                    self.presets=browser
                    self.route={SETUP}
                    self:syncNavigation(w)
                end
            end
        end
        -- A delayed row/confirmation intent cannot open a new browser.
        if not self.presets and ((intent>=15 and intent<=24) or (intent>=31 and intent<=40)) then
            if intent==15 and p.captureBotLayout and w.IsOpen and (w.ActiveKind==SETUP or w.ActiveKind==BOTS or tab==SAVED and w.ActiveKind==DRILLS)
                and ctx.host and ctx.ready and not blocked and w.OverlayPendingRevision==ctx.revision
                and w.SessionRevision==ctx.revision then
                self.presets=require("practice_preset_ui").new()
            else
                w:OSPlus_ClearOverlayIntent()
                intent=0
            end
        end
        if self.presets then
            local busy,replacing,interrupted,travelling=self.presets:tick(w,p,ctx.revision,ctx,intent,
                blocked or (botUI and (botUI.spawn~=nil or botUI.operation~=nil)) or self.scenePlacement~=nil,pt)
            if travelling then return "mapTravel" end
            if tab==SAVED and intent==15 and w.ActiveKind==SAVED then self:syncNavigation(w,true) end
            if replacing then
                if botUI then botUI:stop() end
                self.studioCreatedToken,self.studioSignature,self.studioToken=nil,nil,nil
                self.generation,self.scenarioGeneration,self.overlayGeneration=nil,nil,nil
            end
            if busy then blocked=true end
            if intent==15 then self.overlayError=nil end
            if interrupted then
                self.overlayError=interrupted
                self.overlayGeneration,self.scenarioGeneration=nil,nil
            end
        end
        self:overlayTick(ctx,w,blocked,pt)
        self:scenarioTick(ctx,w,blocked,pt)
        self:syncNavigation(w)
        local open=w.IsOpen==true
        local page=open and (w.ActiveKind==3 or w.ActiveKind==6)
        self:scenePlacementTick(ctx,w,blocked,pt,page)
        -- The team selector is a native UI draft, not a shared gameplay change.
        -- Preserve it if a roster/status event refreshes the Setup projection.
        if page and self.spawnTeam and (w.SetupSpawnTeam==1 or w.SetupSpawnTeam==2) then
            self.spawnTeam=w.SetupSpawnTeam
        end
        if self.target and (not open or w.ActiveKind~=(self.target.powers and 2 or 1)) then self:clearCharacterTarget(w) end
        local action=w.SetupPendingAction
        if action~=0 then
            local revision,token,value=w.SetupPendingRevision,text(w.SetupPendingToken),w.SetupPendingValue
            w:OSPlus_ClearSetupIntent() -- one consumption even if the world/owner changed
            if not page or blocked or not ctx.ready or revision~=ctx.revision or not validNumber(action) then return end
            local ok,result=pcall(function()
                if botUI and botUI.operation then return end
                if action>=12 and action<=14 or action==11 and token=="coreAim" then
                    if not ctx.canManageShared or w.BotPlacing or action~=14 and w.ActiveKind~=SETUP then return end
                    local snapshot=p.scenarioSnapshot()
                    if not snapshot or not snapshot.paused or snapshot.busy or snapshot.cleanupPending then return end
                    if action>=12 then
                        if token~="" then return end
                        local kind,setting
                        if action==12 then
                            if not validNumber(value) or value<0 or value>3000 then return end
                            kind,setting="coreSpeed",value
                        elseif action==13 then kind="coreReset"
                        else kind,setting="retryMode",snapshot.retryHold~=true end
                        self.launchSignature,self.overlayGeneration,self.scenarioGeneration=nil,nil,nil
                        local accepted,why=p.scenarioAction(kind,revision,setting)
                        assert(accepted~=false,why or "Practice setup is busy")
                        self.overlayError=nil
                        return
                    end
                end
                if action==10 or action==11 then
                    self:beginScenePlacement(ctx,w,action,token)
                    return
                end
                if action==7 then
                    assert(botUI,"Bot rules are unavailable")
                    local snapshot=p.setupSnapshot()
                    assert(not snapshot.pending,"Practice setup is busy")
                    for _,row in ipairs(snapshot.roster)do
                        if row.token==token and row.isBot then
                            botUI:select(token)
                            w:OSPlus_Navigate(6)
                            self:syncNavigation(w)
                            return
                        end
                    end
                    error("Bot is no longer available")
                end
                if action==8 then
                    local snapshot=p.setupSnapshot()
                    assert(ctx.canManageShared==true and snapshot.canManageShared==true and snapshot.canSpawnBots==true
                        and snapshot.pending~=true and #snapshot.roster<MAX_ROWS,"Bot creation is unavailable")
                    assert(token=="" and validNumber(value) and (value==1 or value==2),"Invalid bot team")
                    self.spawnTeam=value
                    self:pickForBot(w,{spawn=true,team=value},pt)
                    w:OSPlus_SetStatus(pt and ("Escolha um personagem para o novo bot · Time "..value)
                        or ("Choose a character for the new bot · Team "..value))
                    return
                end
                if action==6 then
                    local snapshot=p.setupSnapshot()
                    assert(ctx.canManageShared==true and not snapshot.pending,"Bot selection is unavailable")
                    local bots,selected={},nil
                    for _,row in ipairs(snapshot.roster)do
                        if row.isBot then
                            bots[#bots+1]=row
                            if row.token==token and row.canEdit and snapshot.canManageShared then selected=#bots end
                        end
                    end
                    assert(selected,"Bot is no longer available")
                    local name=studioLabels(bots)[selected]
                    self:pickForBot(w,{token=token,name=name,characterId=bots[selected].characterId},pt)
                    w:OSPlus_SetStatus((pt and "Escolha o personagem de " or "Choose a character for ")..name)
                    return
                end
                assert(validNumber(value),"Invalid setup value")
                p.setupAction(action,token,value,revision)
            end)
            self.generation=nil
            if not ok then
                p.log("SETUP request rejected: "..tostring(result))
                if action>=11 and action<=14 then
                    self.overlayError=scenarioReason(result,pt)
                    w:OSPlus_SetStatus(self.overlayError)
                    return
                end
                local held=tostring(result):find("Start the restored setup before changing it",1,true)
                    or tostring(result):find("cleanup is pending",1,true)
                w:OSPlus_SetStatus(held and scenarioReason(result,pt)
                    or (pt and "Ação indisponível. Aguarde o personagem ficar pronto." or "Action unavailable. Wait until the character is ready."))
            elseif action~=6 and action~=8 then w:OSPlus_SetStatus("") end
        end
        local allowed=ctx.ready==true and not blocked
        local shared=ctx.canManageShared==true
        if self.pt~=pt then self.generation=nil end
        if self.allowed~=allowed or self.shared~=shared or self.pt~=pt then
            -- A hold changes capabilities without changing the roster. Refresh
            -- Add Bot as well as the native level and reset controls once.
            self.generation=nil
            self.allowed,self.shared,self.pt=allowed,shared,pt
            w:OSPlus_SetSetupState(allowed,shared,self.overtime==true)
        end
        if not page or blocked then
            refreshSave(ctx,w,true)
            if botUI and botUI.operation and not botUI.operation.template and botUI.operation.visible and w.OSPlus_SetStudioPending then
                w:OSPlus_SetStudioPending("")
                botUI.operation.visible=false
            end
            self.visible=false;return
        end
        local generation=p.setupGeneration()
        local selectionChanged=w.OSPlus_BeginStudioRoster and self.studioToken~=(botUI and botUI.token or "")
        if self.visible and self.generation==generation and not selectionChanged then
            refreshSave(ctx,w,false,nil,generation)
            return
        end
        local snapshot=p.setupSnapshot()
        assert(type(snapshot)=="table" and type(snapshot.roster)=="table" and #snapshot.roster<=MAX_ROWS,"Practice roster exceeds setup capacity")
        self.overtime=snapshot.overtime==true
        if not self.spawnTeam then self.spawnTeam=(snapshot.defaultBotTeam==1 or snapshot.defaultBotTeam==2) and snapshot.defaultBotTeam or 2 end
        local canSpawn=allowed and snapshot.canManageShared==true and snapshot.canSpawnBots==true
            and snapshot.pending~=true and #snapshot.roster<MAX_ROWS
        local botStatus=botStatusText(snapshot,pt)
        local botControls=table.concat({tostring(canSpawn),tostring(self.spawnTeam),botStatus},"|")
        if self.botControls~=botControls then
            w:OSPlus_SetSetupBotControls(canSpawn,self.spawnTeam,botStatus)
            self.botControls=botControls
        end
        w:OSPlus_SetSetupState(allowed,snapshot.canManageShared==true,self.overtime)
        for i=1,MAX_ROWS do
            local row=snapshot.roster[i]
            local signature
            if row then
                assert(type(row.token)=="string" and type(row.name)=="string" and validNumber(row.level)
                    and validNumber(row.maxLevel) and row.maxLevel>=1 and row.maxLevel<=100,"Invalid native level snapshot")
                local minimum=row.minLevel or 1
                assert(validNumber(minimum) and minimum>=0 and row.level>=minimum and row.level<=row.maxLevel,"Invalid native level range")
                local options={};for n=minimum,row.maxLevel do options[#options+1]=tostring(n)end
                local character=row.characterName or row.characterId or ""
                local detail=row.isLocal and (pt and "Você" or "You") or row.isBot and "Bot" or (pt and "Jogador" or "Player")
                if row.name~=character and character~="" then detail=detail.." · "..character end
                if row.isBot and (row.team==1 or row.team==2) then detail=detail..(pt and " · Time " or " · Team ")..row.team end
                signature=table.concat({row.token,row.name,detail,tostring(row.level),tostring(minimum),tostring(row.maxLevel),tostring(row.canEdit),tostring(row.isBot)},"|")
                if self.rows[i]~=signature then
                    if w.OSPlus_SetRosterArt then w:OSPlus_SetRosterArt(i-1,row.characterData) end
                    w:OSPlus_SetSetupRow(i-1,row.token,row.name,detail,row.level,table.concat(options,"|"),row.canEdit==true,row.isBot==true)
                end
            elseif self.rows[i]~=false then w:OSPlus_SetSetupRow(i-1,"","","",0,"",false,false) end
            if not row then signature=false end -- clear pooled rows once on a new epoch
            self.rows[i]=signature
        end
        self:publishStudio(snapshot,w,allowed,botStatus,ctx,pt)
        refreshSave(ctx,w,false,snapshot,generation)
        self.generation,self.visible=generation,true
    end
    return self
end
return M
