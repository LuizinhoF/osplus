-- One explicit rule per Practice bot. The coordinator supplies exact roster
-- resolution and authoritative native commands. This module retains scalars
-- only; hooks/timers enqueue work for the existing game-thread pump.
local M = {}
local MAX_RULES, MAX_PENDING = 12, 64
local RECOVERY_LIMIT_SECONDS = 5
local CORE_REPLACED={}
local function rangeTrigger(kind)return kind=="core_enter"or kind=="core_exit_warning"end

local function number(value, minimum, maximum, label)
    assert(type(value)=="number" and value==value and value>=minimum and value<=maximum,
        "Invalid bot rule "..label)
    return value
end
local function slot(value)
    number(value,1,5,"ability slot")
    assert(value==math.floor(value),"Invalid bot rule ability slot")
    return value
end
local function scalar(value)
    local kind=type(value)
    return kind=="string" or kind=="boolean" or (kind=="number" and value==value and value>-math.huge and value<math.huge)
end
local function token(value)
    assert(type(value)=="string" and #value>0 and #value<=160,"Invalid bot rule participant")
    return value
end
local function point(value)
    assert(type(value)=="table","Bot rule position is required")
    return {x=number(value.x,-100000,100000,"position X"),
        y=number(value.y,-100000,100000,"position Y"),z=number(value.z,-100000,100000,"position Z")}
end
local function copy(value)
    if type(value)~="table" then return value end
    local result={}
    for key,item in pairs(value) do result[key]=copy(item) end
    return result
end
local function scopeOf(ctx)
    assert(type(ctx)=="table" and ctx.active==true,"Practice bot rules are unavailable")
    assert(ctx.role=="host","Only the Practice host controls bots")
    local result={}
    for _,key in ipairs({"session","world","party"}) do
        assert(scalar(ctx[key]),"Practice bot rule scope is unavailable")
        result[key]=ctx[key]
    end
    return result
end
local function sameScope(left,right)
    return left and right and left.session==right.session and left.world==right.world and left.party==right.party
end
local function identity(receipt)
    assert(type(receipt)=="table" and (type(receipt.identity)=="string" or type(receipt.identity)=="number")
        and scalar(receipt.identity),"Practice participant is unavailable")
    return receipt.identity
end

function M.new(deps)
    assert(type(deps)=="table" and type(deps.context)=="function" and type(deps.resolve)=="function"
        and type(deps.execute)=="function" and type(deps.schedule)=="function","Bot rule dependencies are required")
    local self={rules={},pending={},seen_events={},generation=0,dropped=0,busy=false}
    -- Preparing rules and observing triggers need a live pawn and owner.
    -- Only command admission and execution need the native ability walk.
    local resolveParticipant=deps.resolveParticipant or deps.resolve

    local function notify(rule,rejectedSlot)
        if not deps.changed then return end
        -- Describe the specific command, not just the first slot in the recipe.
        -- Keep the display string stable and pass only scalars to observers.
        local step=rule.spec.steps and rule.spec.steps[rule.step_index] or nil
        pcall(deps.changed,rule.bot_token,rule.state,rule.detail,rule.generation,
            rule.step_index,step and step.kind,step and step.action_slot,step and step.target_kind,rule.spec.ai,rejectedSlot)
    end
    local function cancelRange(rule)
        local observer=rule.range_observer
        rule.range_observer=nil
        if observer~=nil and deps.cancelRange then pcall(deps.cancelRange,observer)end
    end
    local function clearMovement(rule)
        rule.movement=nil;rule.sequence_movement=nil;rule.movement_index=nil
        rule.resume_index=nil;rule.movement_failed=nil
    end
    local function cancel(rule)
        local timer=rule.timer
        local movement=rule.movement
        rule.timer=nil rule.due_tag=nil rule.sequence_due=nil
        clearMovement(rule)
        rule.previous_cast=nil;rule.recovery=nil
        rule.range_queued=nil;rule.ai_episode=nil
        cancelRange(rule)
        if timer~=nil and deps.cancel then pcall(deps.cancel,timer) end
        if movement~=nil and deps.cancelMove then pcall(deps.cancelMove,movement)end
    end
    local function disarm(rule,state,detail,rejectedSlot)
        cancel(rule)
        self.generation=self.generation+1
        rule.generation=self.generation rule.state=state or "disarmed" rule.detail=detail
        local generation=rule.generation
        notify(rule,rejectedSlot)
        return generation
    end
    local function current(rule,resolveBot)
        local ctx=deps.context()
        local scope=scopeOf(ctx)
        assert(sameScope(scope,rule.scope),"Practice bot rule session changed")
        local bot=(resolveBot or deps.resolve)(rule.bot_token,ctx)
        assert(identity(bot)==rule.bot_identity,"Practice bot pawn changed")
        assert(bot.bot==true and bot.authority==true,"Practice bot ownership changed")
        assert(bot.ready==true,"Practice bot is not ready")
        return ctx,bot
    end
    local function participant(rule,ctx,which)
        local selected=resolveParticipant(rule[which.."_token"],ctx)
        assert(identity(selected)==rule[which.."_identity"],"Practice "..which.." pawn changed")
        assert(selected.ready==true,"Practice "..which.." is not ready")
        if which=="trigger" then assert(selected.bot==false,"Bot rule triggers require a player") end
        return selected
    end
    local function target(rule,ctx)
        if rule.target_kind=="participant" then return participant(rule,ctx,"target") end
        if rule.target_kind=="point" then return {position=copy(rule.point)} end
        assert(type(deps.resolveCore)=="function","Practice Core targeting is unavailable")
        local core=deps.resolveCore(ctx)
        identity(core)
        assert(core.ready==true,"Practice Core is unavailable")
        return core
    end
    local function validate(rule,resolveBot,step)
        local ctx,bot=current(rule,resolveBot)
        -- A busy follow-up can only arm a one-shot timer. Avoid walking every
        -- target's roster on each wake. Once ready, run all checks below
        -- before notifying observers and again before issuing the command.
        if step and step.kind~="wait"and rule.previous_cast and bot.active_cast==true then return ctx,bot end
        if rule.trigger_kind=="ability" then participant(rule,ctx,"trigger") end
        if rangeTrigger(rule.trigger_kind)and rule.range_core~=nil then
            local core=deps.resolveCore(ctx,rule.spec.ai~=nil)
            if rule.spec.ai and (not core or core.identity~=rule.range_core)then error(CORE_REPLACED)end
            assert(identity(core)==rule.range_core and core.ready==true,"Practice trigger Core changed")
            if rule.range_event and not rule.sequence_started and deps.validateRange then
                assert(deps.validateRange(rule.spec,bot,core,rule.range_event,ctx)==true,
                    "Practice ability range changed")
            end
            if rule.spec.ai then return ctx,bot,core end
        end
        local aim
        for key,expected in pairs(rule.sequence_targets or {})do
            local selected=resolveParticipant(key,ctx)
            assert(identity(selected)==expected and selected.ready==true,"Practice sequence target changed")
            if step and key==step.target_token then aim=selected end
        end
        -- A sequence's primary target fields are for legacy display. A Core
        -- aimed at by one step need not exist while editing or walking, nor
        -- after that step. Range observations still fence the exact Core.
        if rule.spec.steps or (rule.spec.ai and not rule.range_core)then return ctx,bot,aim end
        return ctx,bot,target(rule,ctx)
    end
    local function enqueue(item)
        if #self.pending>=MAX_PENDING then self.dropped=self.dropped+1 return false end
        self.pending[#self.pending+1]=item
        return true
    end
    -- The game can accept an action long before the bot can act again.
    -- Defer the next command during that window. Never resend a cast.
    local function sequenceStop(rule,state,detail,rejectedSlot)
        disarm(rule,state,"Step "..tostring(rule.step_index or 1)..": "..detail,rejectedSlot)
    end
    local function sequenceCurrent(rule,generation)
        return self.rules[rule.bot_token]==rule and rule.generation==generation
            and (rule.state=="running"or rule.state=="waiting"or rule.state=="scheduled"or rule.state=="moving")
    end
    local function sequenceTimer(rule,generation,seconds,advance)
        self.generation=self.generation+1
        local timerGeneration,index=self.generation,rule.step_index
        local detail="Step "..index..": "..(advance and "waiting "..math.floor(seconds*1000+.5).." ms"
            or "waiting for previous ability")
        rule.state="waiting";rule.sequence_due=timerGeneration
        if rule.detail~=detail then rule.detail=detail;notify(rule)end
        if not sequenceCurrent(rule,generation)or rule.sequence_due~=timerGeneration then return end
        local fired=false
        local scheduled,timer=pcall(deps.schedule,seconds,function()
            if fired or rule.sequence_due~=timerGeneration or not sequenceCurrent(rule,generation)then return end
            fired=true
            if not enqueue({kind="sequence_wait",bot_token=rule.bot_token,generation=generation,
                step_index=index,timer_generation=timerGeneration,advance=advance})then
                rule.sequence_overflow=generation;self.sequence_overflow=true
            end
        end,rule.bot_token,timerGeneration)
        if not sequenceCurrent(rule,generation)or rule.sequence_due~=timerGeneration then
            if scheduled and scalar(timer)and deps.cancel then pcall(deps.cancel,timer)end
        elseif not scheduled or not scalar(timer)or timer==false then
            sequenceStop(rule,"stopped",not scheduled and tostring(timer)or "Wait timer was rejected")
        else
            rule.timer=timer
        end
    end
    local function canIssue(rule,generation,bot)
        local recovery=rule.recovery
        if bot.active_cast==false and not recovery then return true end
        if type(bot.active_cast)~="boolean"then
            sequenceStop(rule,"invalid","Practice ability activity is unavailable")
            return false
        end
        if not rule.previous_cast then
            rule.accepted=false
            sequenceStop(rule,"stopped","Practice bot is already casting")
            return false
        end
        -- Use the same gameplay clock as the helper's one-shot timer. Only
        -- an accepted action in this run can put its follow-up on hold.
        local ok,now=pcall(deps.gameTime)
        if not ok or type(now)~="number"or not scalar(now)or (recovery and now<recovery.start)then
            sequenceStop(rule,"invalid","Practice clock unavailable")
            return false
        end
        recovery=recovery or {start=now,checks=0}
        local left=RECOVERY_LIMIT_SECONDS-(now-recovery.start)
        if bot.active_cast==false and left>=0 then return true end
        -- Bound callback count too, even if the clock ever stops advancing.
        if left<.001 or recovery.checks>=64 then
            sequenceStop(rule,"stopped","previous ability timed out")
            return false
        end
        recovery.checks=recovery.checks+1
        rule.recovery=recovery
        if not rule.movement then rule.sequence_movement=nil end
        sequenceTimer(rule,generation,math.min(left,.04*recovery.checks,.12),false)
        return false
    end
    local function sequenceTarget(rule,step,ctx,aim)
        if step.target_kind=="point"then return {position=copy(step.point)}end
        if step.target_kind=="participant"then
            -- validate already checked this participant. Recovery reads the
            -- game clock in canIssue, so resolve again across that callback.
            local selected=not rule.recovery and aim or resolveParticipant(step.target_token,ctx)
            assert(identity(selected)==rule.sequence_targets[step.target_token]and selected.ready==true,
                "Practice sequence target changed")
            return selected
        end
        local core=deps.resolveCore(ctx);identity(core)
        assert(core.ready==true,"Practice Core is unavailable")
        return core
    end
    local function sequenceStep(rule,generation)
        if not sequenceCurrent(rule,generation)then return end
        -- Bound real commands per dispatch. Zero waits have no elapsed time
        -- and keep their UI indices without consuming a maintenance cycle.
        for attempt=1,17 do
            -- The walk can fail synchronously inside a native command or
            -- just after a wait callback was queued. Let its receipt win.
            if rule.movement_failed then return end
            rule.step_index=rule.skip_wait[rule.step_index]or rule.step_index
            local step=rule.spec.steps[rule.step_index]
            -- A walking bot can keep casting or waiting, but has only one
            -- destination. Join its walk before starting a new one or ending.
            if rule.movement and (not step or step.kind=="move")then
                -- Highlight the actual walk, not the already spent Strike
                -- or a waypoint the bot has not started walking towards.
                rule.resume_index=rule.step_index
                rule.step_index=rule.movement_index
                rule.state="moving";rule.detail="Step "..rule.step_index..": waiting for arrival"
                notify(rule)
                return
            end
            if not step then
                rule.step_index=#rule.spec.steps
                disarm(rule,"complete","Sequence complete")
                return
            end
            if attempt>16 then break end
            local ok,ctx,bot,selected=pcall(validate,rule,deps.resolve,step)
            if not ok then sequenceStop(rule,"invalid",tostring(ctx));return end
            rule.sequence_started=true
            if step.kind=="wait"and step.seconds>0 then
                sequenceTimer(rule,generation,step.seconds,true)
                return
            elseif step.kind~="wait"and not canIssue(rule,generation,bot)then
                return
            elseif step.kind=="move"then
                self.generation=self.generation+1
                local movementGeneration,index=self.generation,rule.step_index
                rule.state="moving";rule.sequence_movement=movementGeneration
                rule.detail="Step "..index..(step.overlap and ": walking during next steps" or ": walking to destination");notify(rule)
                if not sequenceCurrent(rule,generation)or rule.sequence_movement~=movementGeneration then return end
                ok,ctx,bot=pcall(validate,rule,deps.resolve,step)
                if not ok then sequenceStop(rule,"invalid",tostring(ctx));return end
                if not canIssue(rule,generation,bot)then return end
                rule.previous_cast=nil;rule.recovery=nil
                local finished=false
                local started,movement=pcall(deps.startMove,{bot_token=rule.bot_token,point=copy(step.point)},bot,ctx,movementGeneration,function(arrived,detail)
                    if finished or rule.sequence_movement~=movementGeneration or not sequenceCurrent(rule,generation)then return end
                    finished=true
                    rule.movement_failed=arrived~=true
                    if not enqueue({kind="sequence_move",bot_token=rule.bot_token,generation=generation,
                        step_index=index,movement_generation=movementGeneration,arrived=arrived==true,detail=tostring(detail or "Movement stopped")})then
                        rule.sequence_overflow=generation;self.sequence_overflow=true
                    end
                end)
                if not sequenceCurrent(rule,generation)or rule.sequence_movement~=movementGeneration then
                    if started and deps.cancelMove then pcall(deps.cancelMove,movement)end;return
                end
                if not started or not ((type(movement)=="string"or type(movement)=="number")and scalar(movement))then
                    sequenceStop(rule,"stopped",not started and tostring(movement)or "Movement was rejected");return
                end
                rule.movement=movement;rule.movement_index=index
                if not step.overlap then rule.resume_index=index+1;return end
                rule.state="running"
            elseif step.kind=="action"then
                local aimOK,aim=pcall(sequenceTarget,rule,step,ctx,selected)
                if not aimOK then sequenceStop(rule,"invalid",tostring(aim));return end
                local command=copy(step);command.bot_token=rule.bot_token;command.input_event=1
                rule.state="running";rule.detail="Step "..rule.step_index..": action requested"
                notify(rule)
                if not sequenceCurrent(rule,generation)or rule.movement_failed then return end
                -- A display callback may replace a pawn or scope synchronously.
                ok,ctx,bot,selected=pcall(validate,rule,deps.resolve,step)
                if not ok then sequenceStop(rule,"invalid",tostring(ctx));return end
                if not canIssue(rule,generation,bot)then return end
                aimOK,aim=pcall(sequenceTarget,rule,step,ctx,selected)
                if not aimOK then sequenceStop(rule,"invalid",tostring(aim));return end
                local castOK,accepted,detail=pcall(deps.execute,command,bot,aim,ctx)
                if not sequenceCurrent(rule,generation)then return end
                rule.attempts=rule.attempts+1;rule.accepted=castOK and accepted==true
                if not rule.accepted then
                    sequenceStop(rule,"stopped",not castOK and tostring(accepted)or detail or "Action rejected",
                        castOK and accepted==false and command.action_slot or nil)
                    return
                end
                rule.previous_cast=true;rule.recovery=nil
            end
            rule.step_index=rule.step_index+1
        end
        if not enqueue({kind="sequence_next",bot_token=rule.bot_token,generation=generation})then
            sequenceStop(rule,"stopped","Action queue is full")
        end
    end
    -- Only a live reactive bot follows a new serve. Manual Stop, Retry,
    -- replacement and editing all retire the exact pending generation.
    local function awaitCore(rule)
        rule.range_core=nil;rule.range_event=nil
        local generation=disarm(rule,"armed","Waiting for the next Core")
        self.coreChanges=self.coreChanges or {}
        self.coreChanges[rule.bot_token]=generation
    end
    local function failedTrigger(rule,problem)
        if problem==CORE_REPLACED then awaitCore(rule)
        else disarm(rule,"invalid",tostring(problem))end
    end
    local function execute(rule,generation)
        if rule.generation~=generation or rule.state~="scheduled" then return end
        if rule.spec.steps then
            rule.step_index=1;rule.state="running"
            sequenceStep(rule,generation)
            return
        end
        local ok,ctx,bot,aim=pcall(validate,rule)
        if not ok then failedTrigger(rule,ctx) return end
        if rule.spec.ai then
            -- Keep the native observer across returns. A new episode can
            -- supersede a reaction, but a cooldown never retries a Strike.
            local command=copy(rule.spec)
            command.episode=rule.range_event.episode
            local commandOK,accepted,detail=true,false,"Return blocked"
            if bot.active_cast==false then
                commandOK,accepted,detail=pcall(deps.execute,command,bot,aim,ctx)
            end
            if self.rules[rule.bot_token]~=rule or rule.generation~=generation or rule.state~="scheduled"then return end
            if not commandOK then disarm(rule,"invalid",tostring(accepted));return end
            rule.attempts=rule.attempts+1;rule.accepted=accepted==true
            rule.state="armed";rule.range_event=nil
            rule.detail=detail or (rule.accepted and "Return accepted"or "Return blocked")
            notify(rule)
            return
        end
        -- Consume before invoking native code. A synchronous ability hook, a
        -- duplicate timer or a rejected activation cannot repeat this command.
        local command=copy(rule.spec)
        local consumed=disarm(rule,"disarmed","Action requested")
        if self.rules[rule.bot_token]~=rule or rule.generation~=consumed or rule.state~="disarmed" then return end
        -- Display notification is injected code too. Recheck after it in case
        -- a map/party change or a new configuration occurred synchronously.
        ok,ctx,bot,aim=pcall(validate,rule)
        if not ok then disarm(rule,"invalid",tostring(ctx)) return end
        if bot.active_cast~=false then rule.detail="Practice bot is already casting" notify(rule) return end
        local commandOK,accepted,detail=pcall(deps.execute,command,bot,aim,ctx)
        rule.accepted=commandOK and accepted==true
        rule.attempts=rule.attempts+1
        rule.detail=not commandOK and tostring(accepted) or detail or (rule.accepted and "Action accepted" or "Action rejected")
        if self.rules[rule.bot_token]==rule and rule.generation==consumed then
            notify(rule,commandOK and accepted==false and command.action_slot or nil)
        end
    end
    local function begin(rule)
        if rule.spec.ai and rule.delay==0 then
            rule.state="scheduled";rule.accepted=nil
            execute(rule,rule.generation)
            return
        end
        local ok,why=pcall(validate,rule,resolveParticipant)
        if not ok then failedTrigger(rule,why) return end
        rule.state="scheduled" rule.detail="Waiting for action" rule.accepted=nil
        -- Entry is a historical edge. Its delayed attempt can miss after the
        -- same Core leaves; only identity/lifecycle changes invalidate it.
        if rangeTrigger(rule.trigger_kind)and not rule.spec.ai then cancelRange(rule)end
        local generation=rule.generation
        if rule.delay==0 then execute(rule,generation) return end
        local tag=generation
        if rule.spec.ai then
            self.generation=self.generation+1
            tag=self.generation
        end
        rule.due_tag=tag
        local okSchedule,timer=pcall(deps.schedule,rule.delay,function()
            if rule.due_tag==tag and not enqueue({kind="execute",bot_token=rule.bot_token,generation=generation,timer_generation=tag})then
                rule.sequence_overflow=generation;self.sequence_overflow=true
            end
        end,rule.bot_token,tag)
        if self.rules[rule.bot_token]~=rule or rule.generation~=generation or rule.state~="scheduled" then
            if okSchedule and scalar(timer)and deps.cancel then pcall(deps.cancel,timer) end
            return
        end
        if not okSchedule or not scalar(timer)or timer==false then
            disarm(rule,"disarmed",not okSchedule and tostring(timer) or "Practice bot timer was rejected")
            return
        end
        -- Schedulers may invoke callbacks immediately, but callbacks only queue.
        -- OSPlus_Schedule atomically replaces this helper's previous timer.
        -- Forget superseded receipts without cancelling the new timer.
        if rule.timer and deps.forgetTimer then deps.forgetTimer(rule.timer)end
        rule.timer=timer
        notify(rule)
    end

    local function build(spec)
        assert(type(spec)=="table","Bot rule configuration is required")
        local ctx=deps.context()
        local scope=scopeOf(ctx)
        local key=token(spec.bot_token)
        local bot=resolveParticipant(key,ctx)
        local botIdentity=identity(bot)
        assert(bot.bot==true and bot.authority==true and bot.ready==true,"Practice bot is not ready or authoritative")
        local steps,targets,firstAction,skipWait
        if spec.steps~=nil then
            assert(type(spec.steps)=="table","Bot sequence steps are required")
            steps,targets,skipWait={},{},{}
            local zeroRun
            local count=0
            for index in pairs(spec.steps)do
                assert(type(index)=="number"and index>=1 and index==math.floor(index),"Bot sequence steps must be ordered")
                count=count+1
            end
            assert(count>0 and count==#spec.steps,"Bot sequence steps must be complete")
            for index=1,count do
                local input=spec.steps[index]
                assert(type(input)=="table","Invalid bot sequence step")
                assert(input.overlap==nil or (input.kind=="move"and type(input.overlap)=="boolean"),
                    "Only movement steps support parallel actions")
                local step={kind=input.kind}
                if input.kind=="wait"then step.seconds=number(input.seconds,0,60,"wait duration")
                elseif input.kind=="move"then
                    assert(type(deps.startMove)=="function"and type(deps.cancelMove)=="function","Practice bot walking is unavailable")
                    step.point=point(input.point)
                    if input.overlap then step.overlap=true end
                else
                    assert(input.kind=="action","Bot sequences support actions, movement and waits")
                    step.action_slot=slot(input.action_slot)
                    assert(step.action_slot<=4,"Bot sequences support Strike, Primary, Secondary and Special")
                    assert(input.input_event==nil or input.input_event==1,"Bot sequences support a single Press action")
                    step.target_kind=input.target_kind
                    assert(step.target_kind=="participant"or step.target_kind=="point"or step.target_kind=="core","Invalid sequence target")
                    if step.target_kind=="point"then step.point=point(input.point)
                    elseif step.target_kind=="participant"then
                        step.target_token=token(input.target_token)
                        if not targets[step.target_token]then
                            local selected=resolveParticipant(step.target_token,ctx)
                            targets[step.target_token]=identity(selected)
                            assert(selected.ready==true,"Practice sequence target is not ready")
                        end
                    else
                        assert(type(deps.resolveCore)=="function","Practice Core targeting is unavailable")
                    end
                    firstAction=firstAction or step
                end
                if step.kind=="wait"and step.seconds==0 then
                    zeroRun=zeroRun or index
                    skipWait[zeroRun]=index+1
                else zeroRun=nil end
                steps[index]=step
            end
            -- Preserve the original single-action fields for existing callers
            -- and range observation. Per-step aim remains independent of them.
            local original=spec;spec={}
            for k,v in pairs(original)do if k~="steps"then spec[k]=v end end
            spec.action_slot=spec.action_slot or (firstAction and firstAction.action_slot)or spec.range_slot or 1
            if rangeTrigger(spec.trigger_kind)then spec.target_kind="core"
            elseif firstAction then
                spec.target_kind=firstAction.target_kind;spec.target_token=firstAction.target_token;spec.point=firstAction.point
            else spec.target_kind="point";spec.point={x=0,y=0,z=0}end
        end
        local rule={bot_token=key,bot_identity=botIdentity,scope=scope,action_slot=slot(spec.action_slot),
            target_kind=spec.target_kind,trigger_kind=spec.trigger_kind,delay=number(spec.delay or 0,0,10,"delay"),
            input_event=spec.input_event or 1,recast=spec.recast==true,combo=spec.combo==true,
            state="disarmed",attempts=0,sequence_targets=targets,skip_wait=skipWait,step_index=steps and 0 or nil}
        -- The first release exposes a single native Press. Hold/release rules
        -- need their own interruption contract before they can be configured.
        assert(rule.input_event==1,"Bot rules currently support a single Press action")
        assert(rule.target_kind=="participant" or rule.target_kind=="point" or rule.target_kind=="core","Invalid bot rule target")
        if rule.target_kind=="point" then rule.point=point(spec.point) end
        if rule.target_kind=="participant" then
            rule.target_token=token(spec.target_token)
            rule.target_identity=targets and targets[rule.target_token]or identity(resolveParticipant(rule.target_token,ctx))
        end
        assert(rule.trigger_kind=="manual" or rule.trigger_kind=="ability"or rangeTrigger(rule.trigger_kind),"Invalid bot rule trigger")
        if rule.trigger_kind=="ability" then
            rule.trigger_token=token(spec.trigger_token)
            rule.trigger_slot=slot(spec.trigger_slot)
            local source=resolveParticipant(rule.trigger_token,ctx)
            rule.trigger_identity=identity(source)
            assert(source.bot==false and source.ready==true,"Bot rule trigger player is unavailable")
        elseif rangeTrigger(rule.trigger_kind)then
            assert(type(deps.resolveCore)=="function"and type(deps.armRange)=="function"
                and type(deps.cancelRange)=="function","Core range triggers are unavailable")
            rule.range_slot=slot(spec.range_slot or rule.action_slot)
            rule.exit_lead=number(spec.exit_lead or (rule.trigger_kind=="core_exit_warning"and .15 or 0),0,10,"exit advance")
            assert(rule.trigger_kind~="core_exit_warning"or rule.exit_lead>=.025,
                "Advance must be between 25 and 10000 ms")
            assert(rule.trigger_kind~="core_exit_warning"or rule.delay==0,
                "Before-exit rules use exit advance, not an additional delay")
        end
        if spec.ai~=nil then
            assert(number(spec.ai,1,3,"return style")==math.floor(spec.ai)and not steps
                and rule.trigger_kind=="core_enter"and rule.range_slot==1 and rule.action_slot==1
                and rule.target_kind=="core"and rule.delay<=1 and not rule.recast and not rule.combo,
                "Reactive bots require a Strike on Core entry and a reaction between 0 and 1000 ms")
        end
        rule.spec={bot_token=key,action_slot=rule.action_slot,target_kind=rule.target_kind,
            target_token=rule.target_token,point=copy(rule.point),trigger_kind=rule.trigger_kind,
            trigger_token=rule.trigger_token,trigger_slot=rule.trigger_slot,delay=rule.delay,
            input_event=rule.input_event,recast=rule.recast,combo=rule.combo,
            range_slot=rule.range_slot,exit_lead=rule.exit_lead,ai=spec.ai}
        if steps then rule.spec.steps=steps end
        validate(rule,resolveParticipant)
        return rule
    end
    function self:configure(spec,prepare)
        local rule=build(spec)
        local key=rule.bot_token
        local old=self.rules[key]
        if not old then
            local count=0 for _ in pairs(self.rules) do count=count+1 end
            assert(count<MAX_RULES,"Practice bot rule limit reached")
        end
        -- Reject unsupported native casts/geometry before publishing any
        -- rule to snapshots, including a newly added bot's first recipe.
        if prepare then
            local generation=self.generation
            prepare(rule.spec,rule.bot_identity)
            assert(self.generation==generation,"Practice bot rules changed during setup")
            validate(rule,resolveParticipant)
        end
        if old then cancel(old)end
        self.generation=self.generation+1 rule.generation=self.generation
        self.rules[key]=rule notify(rule)
        return copy(rule.spec)
    end
    function self:replace(specs,prepare)
        assert(#specs<=MAX_RULES,"Practice bot rule limit reached")
        -- Retire timers and observations first, retaining the previous
        -- recipes if any member of the new group cannot be prepared.
        self:invalidate("Restoring scenario")
        local generation=self.generation
        local staged={}
        for _,spec in ipairs(specs)do
            local rule=build(spec)
            assert(not staged[rule.bot_token],"Duplicate Practice bot rule")
            prepare(rule.spec,rule.bot_identity)
            staged[rule.bot_token]=rule
        end
        assert(self.generation==generation,"Practice bot rules changed during setup")
        for _,rule in pairs(staged)do validate(rule,resolveParticipant)end
        for _,rule in pairs(staged)do
            self.generation=self.generation+1;rule.generation=self.generation
        end
        self.rules=staged
        for _,rule in pairs(staged)do notify(rule)end
    end
    function self:arm(key)
        local rule=assert(self.rules[token(key)],"Configure this bot first")
        if rangeTrigger(rule.trigger_kind)then rule.range_core=nil;rule.range_event=nil;rule.range_revision=nil end
        local ok,ctx,bot=pcall(validate,rule,resolveParticipant)
        if not ok then disarm(rule,"invalid",tostring(ctx)) return false,rule.detail end
        local generation=disarm(rule,"armed","Waiting for trigger") rule.accepted=nil
        rule.sequence_started=nil;rule.step_index=rule.spec.steps and 0 or nil
        if rangeTrigger(rule.trigger_kind)then
            if self.rules[rule.bot_token]~=rule or rule.generation~=generation or rule.state~="armed"then return false,"Bot rule changed while arming"end
            local armed,observer=pcall(function()
                local core=deps.resolveCore(ctx,rule.spec.ai~=nil)
                if rule.spec.ai and not core then return CORE_REPLACED end
                rule.range_core=identity(core)
                assert(core.ready==true,"Practice Core is unavailable")
                return deps.armRange(copy(rule.spec),bot,core,ctx,generation)
            end)
            if armed and observer==CORE_REPLACED then
                rule.detail="Waiting for the next Core"
                notify(rule)
                return true
            end
            if not armed or not ((type(observer)=="string"or type(observer)=="number")and scalar(observer))then
                disarm(rule,"disarmed",not armed and tostring(observer)or "Core range observer was rejected")
                return false,rule.detail
            end
            if self.rules[rule.bot_token]~=rule or rule.generation~=generation or rule.state~="armed"then
                pcall(deps.cancelRange,observer)
                return true
            end
            rule.range_observer=observer
            rule.detail=rule.spec.ai and "Watching for the Core"
                or rule.trigger_kind=="core_enter"and "Waiting for a fresh Core entry"or "Waiting for a Core exit forecast"
            notify(rule)
        end
        return true
    end
    function self:run(key)
        local rule=assert(self.rules[token(key)],"Configure this bot first")
        if rangeTrigger(rule.trigger_kind)then return false,"Arm this rule to wait for the Core range condition"end
        local ok,why=pcall(validate,rule)
        if not ok then disarm(rule,"invalid",tostring(why)) return false,rule.detail end
        disarm(rule,"armed","Manual action queued") rule.accepted=nil
        rule.sequence_started=nil;rule.step_index=rule.spec.steps and 0 or nil
        if not enqueue({kind="manual",bot_token=key,generation=rule.generation}) then
            disarm(rule,"disarmed","Practice action queue is full") return false,rule.detail
        end
        return true
    end
    function self:stop(key,reason)
        scopeOf(deps.context())
        if key then
            local rule=self.rules[token(key)]
            if rule then disarm(rule,"disarmed",reason or "Stopped") end
            return rule~=nil
        end
        for _,rule in pairs(self.rules)do
            -- Opening the editor should expose the failed step, even though
            -- live rules need to be disarmed before the player can edit.
            local failed=rule.spec.steps and (rule.state=="stopped"or rule.state=="invalid")
                and rule.detail and rule.detail:match("^Step %d+: ")
            if not failed or reason~="Editing setup"then disarm(rule,"disarmed",reason or "Stopped")end
        end
    end
    function self:remove(key,reason)
        scopeOf(deps.context())
        key=token(key)
        local rule=self.rules[key]
        if rule then disarm(rule,"invalid",reason or "Bot removed");self.rules[key]=nil end
        local remaining={}
        for _,item in ipairs(self.pending)do if item.bot_token~=key then remaining[#remaining+1]=item end end
        self.pending=remaining
        return rule~=nil
    end
    function self:invalidateParticipant(key,pawnIdentity,generations,reason)
        if type(key)~="string"or not scalar(pawnIdentity)or type(generations)~="table"then return false end
        local changed=false
        for botKey,rule in pairs(self.rules)do
            local uses=(rule.bot_token==key and rule.bot_identity==pawnIdentity)
                or (rule.trigger_kind=="ability"and rule.trigger_token==key and rule.trigger_identity==pawnIdentity)
                or (rule.target_kind=="participant"and rule.target_token==key and rule.target_identity==pawnIdentity)
                or (rule.sequence_targets and rule.sequence_targets[key]==pawnIdentity)
            if uses and generations[botKey]==rule.generation then
                disarm(rule,"invalid",reason or "Practice participant changed");changed=true
            end
        end
        return changed
    end
    function self:place(key,position,yaw)
        local ctx=deps.context() scopeOf(ctx)
        local bot=deps.resolve(token(key),ctx)
        identity(bot)
        assert(bot.bot==true and bot.authority==true and bot.ready==true and bot.active_cast==false,"Practice bot cannot be placed during a cast")
        assert(type(deps.place)=="function","Practice bot placement is unavailable")
        local destination=point(position)
        yaw=number(yaw or 0,-360,360,"facing")
        local rule=self.rules[key]
        if rule then disarm(rule,"disarmed","Bot moved") end
        return deps.place(bot,destination,yaw,ctx)
    end
    function self:hasAbilityTrigger()
        for _,rule in pairs(self.rules)do
            if rule.state=="armed"and rule.trigger_kind=="ability"then return true end
        end
        return false
    end
    function self:capture(event)
        if type(event)~="table" or event.kind~="ability" then return false end
        if type(event.token)~="string" or not scalar(event.identity) or not scalar(event.event_id)
            or type(event.slot)~="number" or event.slot<1 or event.slot>5 or event.slot~=math.floor(event.slot) then return false end
        -- The hook supplies its current scope and participant identity. Late
        -- events from previous worlds cannot be attributed to a newly armed rule.
        for _,name in ipairs({"session","world","party"}) do if not scalar(event[name]) then return false end end
        for _,seen in ipairs(self.seen_events) do
            if seen.identity==event.identity and seen.event_id==event.event_id and sameScope(seen,event) then return false end
        end
        local accepted=false
        for _,rule in pairs(self.rules) do
            if rule.state=="armed" and rule.trigger_kind=="ability" and rule.trigger_token==event.token
                and rule.trigger_identity==event.identity and rule.trigger_slot==event.slot
                and sameScope(rule.scope,event) then
                accepted=enqueue({kind="trigger",bot_token=rule.bot_token,generation=rule.generation,
                    identity=event.identity,event_id=event.event_id,session=event.session,world=event.world,party=event.party}) or accepted
            end
        end
        if accepted then
            if #self.seen_events>=MAX_PENDING then table.remove(self.seen_events,1) end
            self.seen_events[#self.seen_events+1]={identity=event.identity,event_id=event.event_id,
                session=event.session,world=event.world,party=event.party}
        end
        return accepted
    end
    function self:captureRange(event)
        if type(event)~="table"or event.kind~="core_range"or type(event.bot_token)~="string"then return false end
        local rule=self.rules[event.bot_token]
        if not rule or not rangeTrigger(rule.trigger_kind)or rule.range_core==nil
            or (rule.state~="armed"and not (rule.spec.ai and rule.state=="scheduled"))then return false end
        if event.generation~=rule.generation or event.core_identity~=rule.range_core or event.slot~=rule.range_slot
            or not sameScope(rule.scope,event)then return false end
        if type(event.episode)~="number"or event.episode<1 or event.episode>2147483647 or event.episode~=math.floor(event.episode)
            or type(event.revision)~="number"or event.revision<1 or event.revision>2147483647 or event.revision~=math.floor(event.revision)then return false end
        if rule.range_revision and event.revision<rule.range_revision then return false end
        if event.edge=="invalidated"and rule.trigger_kind=="core_exit_warning"then
            if rule.range_revision and event.revision==rule.range_revision then return false end
            rule.range_revision=event.revision;rule.range_queued=nil;rule.range_event=nil
            rule.detail="Forecast changed; waiting for the Core range condition"
            notify(rule)
            return true
        end
        if rule.spec.ai then
            if rule.ai_episode and event.episode<=rule.ai_episode then return false end
        elseif rule.range_queued then return false end
        local edge=rule.trigger_kind=="core_enter"and "enter"or "exit_warning"
        if event.edge~=edge then return false end
        local receipt={core_identity=event.core_identity,slot=event.slot,episode=event.episode,
            revision=event.revision,edge=event.edge,generation=event.generation,
            session=event.session,world=event.world,party=event.party}
        if not enqueue({kind="range",bot_token=rule.bot_token,generation=rule.generation,receipt=receipt})then return false end
        if rule.spec.ai then rule.ai_episode=event.episode end
        rule.range_queued=true;rule.range_revision=event.revision
        return true
    end
    function self:retireRange(key,generation,reason,coreChanged)
        local rule=self.rules[key]
        if not rule or not rangeTrigger(rule.trigger_kind)or rule.generation~=generation
            or (rule.state~="armed"and rule.state~="scheduled")then return false end
        if rule.spec.ai and coreChanged then awaitCore(rule)
        else disarm(rule,"invalid",reason or "Core range observation became unavailable")end
        return true
    end
    function self:coreChanged()
        for key,rule in pairs(self.rules)do
            if rule.spec.ai and (rule.state=="armed"or rule.state=="scheduled")then
                self.coreChanges=self.coreChanges or {}
                self.coreChanges[key]=rule.generation
            end
        end
    end
    local function resumeReturns()
        local changes=self.coreChanges
        self.coreChanges=nil
        for key,generation in pairs(changes)do
            local rule=self.rules[key]
            if rule and rule.generation==generation then
                local ok,core=pcall(function()
                    local ctx=current(rule)
                    return deps.resolveCore(ctx,true)
                end)
                if not ok then disarm(rule,"invalid",tostring(core))
                elseif core and core.ready and core.identity~=rule.range_core then self:arm(key)
                elseif not core and rule.range_core then awaitCore(rule)end
            end
        end
    end
    function self:pump(eventsOnly)
        if self.busy then return end
        if self.coreChanges and not eventsOnly then
            self.busy=true;resumeReturns();self.busy=false
        end
        if self.sequence_overflow then
            self.sequence_overflow=nil
            for _,rule in pairs(self.rules)do
                if rule.sequence_overflow==rule.generation then
                    if rule.state=="scheduled"then disarm(rule,"stopped","Action queue is full")
                    else sequenceStop(rule,"stopped","Action queue is full")end
                end
                rule.sequence_overflow=nil
            end
        end
        if #self.pending==0 then return end
        self.busy=true
        local pending=self.pending self.pending={}
        if eventsOnly then
            -- Nested native callbacks may deliver fresh events, but must
            -- not bypass the per-dispatch sequence budget or replay Start.
            local events={}
            for _,item in ipairs(pending)do
                local defer=item.kind=="sequence_next"or item.kind=="manual"
                local queue=defer and self.pending or events
                queue[#queue+1]=item
            end
            pending=events
        end
        for _,item in ipairs(pending) do
            local rule=self.rules[item.bot_token]
            if rule and rule.generation==item.generation then
                if item.kind=="sequence_move"then
                    if sequenceCurrent(rule,item.generation)and rule.movement_index==item.step_index
                        and rule.sequence_movement==item.movement_generation then
                        if not item.arrived then
                            rule.step_index=item.step_index
                            sequenceStop(rule,"stopped",item.detail)
                        else
                            local resume=rule.resume_index
                            clearMovement(rule)
                            -- No gate means a wait, cast recovery or queued
                            -- continuation still owns the sequence cursor.
                            if resume then
                                rule.step_index=resume
                                rule.state="running";sequenceStep(rule,item.generation)
                            end
                        end
                    end
                elseif item.kind=="sequence_wait"then
                    if rule.state=="waiting"and rule.step_index==item.step_index and rule.sequence_due==item.timer_generation then
                        rule.timer=nil;rule.sequence_due=nil;rule.state="running"
                        if item.advance then rule.step_index=rule.step_index+1 end
                        sequenceStep(rule,item.generation)
                    end
                elseif item.kind=="sequence_next"then
                    if rule.state=="running"then sequenceStep(rule,item.generation)end
                elseif item.kind=="execute" then
                    if rule.due_tag==item.timer_generation and not (rule.spec.ai and rule.range_queued)then
                        rule.timer=nil rule.due_tag=nil execute(rule,item.generation)
                    end
                elseif rule.state=="armed"or (item.kind=="range"and rule.spec.ai and rule.state=="scheduled")then
                    local ok,ctx=pcall(current,rule,resolveParticipant)
                    if not ok then disarm(rule,"invalid",tostring(ctx))
                    elseif item.kind=="range"then
                        if rule.range_queued and item.receipt.revision==rule.range_revision
                            and (not rule.spec.ai or item.receipt.episode==rule.ai_episode)then
                            if rule.spec.ai then rule.range_queued=nil end
                            rule.range_event=item.receipt
                            begin(rule)
                        end
                    elseif item.kind=="manual" or (rule.trigger_identity==item.identity and sameScope(rule.scope,item)) then begin(rule) end
                end
            end
        end
        self.busy=false
    end
    function self:invalidate(reason)
        self.pending={} self.seen_events={} self.coreChanges=nil
        for _,rule in pairs(self.rules) do disarm(rule,"invalid",reason or "Practice session changed") end
    end
    function self:snapshot()
        local rows={}
        for key,rule in pairs(self.rules) do rows[#rows+1]={bot_token=key,spec=copy(rule.spec),
            state=rule.state,detail=rule.detail,accepted=rule.accepted,attempts=rule.attempts,generation=rule.generation,
            step_index=rule.step_index,step_count=rule.spec.steps and #rule.spec.steps or nil} end
        table.sort(rows,function(a,b)return a.bot_token<b.bot_token end)
        return {rules=rows,pending=#self.pending,dropped=self.dropped}
    end
    return self
end
return M
