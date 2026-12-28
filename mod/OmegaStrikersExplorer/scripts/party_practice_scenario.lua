-- A saved Practice setup, not a world/save-game replay. Native operations are
-- supplied by the admitted host adapter. Only detached scalar data is retained;
-- there is no poller, timer, automatic replay, or delayed native wrapper here.
local M={}
local function scalarCopy(value,depth,seen,budget)
    depth,seen,budget=depth or 0,seen or {},budget or {n=0}
    budget.n=budget.n+1
    assert(depth<=12 and budget.n<=10000,"Practice setup is too large")
    local kind=type(value)
    if kind=="nil" or kind=="boolean"then return value end
    if kind=="number"then assert(value==value and math.abs(value)<math.huge,"Invalid saved Practice number");return value end
    if kind=="string"then assert(#value<=8192,"Invalid saved Practice text");return value end
    assert(kind=="table" and not getmetatable(value) and not seen[value],"Practice setup must contain detached values")
    seen[value]=true
    local result={}
    for k,v in pairs(value)do
        assert(type(k)=="string"or(type(k)=="number"and k%1==0),"Invalid saved Practice key")
        result[k]=scalarCopy(v,depth+1,seen,budget)
    end
    seen[value]=nil
    return result
end
local function scope(ctx)
    assert(type(ctx)=="table"and ctx.active==true and ctx.role=="host","Only the Practice host manages saved setups")
    local s={}
    for _,k in ipairs({"session","world","party"})do
        assert(type(ctx[k])=="string"or(type(ctx[k])=="number"and ctx[k]==ctx[k]),"Practice setup scope is unavailable")
        s[k]=ctx[k]
    end
    return s
end
local function same(a,b)return a and b and a.session==b.session and a.world==b.world and a.party==b.party end
local function hasMotion(saved)
    if not saved.core or not saved.core.present then return false end
    local v=saved.core.velocity
    assert(type(v)=="table"and type(v.x)=="number"and type(v.y)=="number"and type(v.z)=="number","Saved Core motion is unavailable")
    return v.x*v.x+v.y*v.y+v.z*v.z>0.01
end
function M.new(d)
    for _,name in ipairs({"context","capture","captureRun","resume","validate","restore","startCore","captureRules","stopRules","restoreRules"})do
        assert(type(d[name])=="function","Practice setup dependency missing: "..name)
    end
    local self={generation=0,busy=false,retryCount=0,retryHold=false}
    local waiting,stopped,invalid,fault,status=false,false,nil,nil,"Start a setup to retry it"
    -- The field and its accepted instructions always advance together. Each
    -- bot has its own scalar budget, separate from the participants and Core.
    local checkpoint,checkpointRules,fromStart,pendingRetry,pendingChanges
    -- A removed participant stays in the checkpoint. Only a native spawn
    -- receipt for that particular removal can supply its new identity.
    local missing,reconstruction={},nil
    -- A discard prompt has not changed the field. A running reset owns the
    -- pause and keeps only detached checkpoint data between game frames.
    local reset,advancing
    local retryUnavailable,keepsHazards,heldRetry,startCaptureFailed
    local restoreGeneration=0
    local cleanupPending,releasing
    local cancellationEpoch,operationEpoch=0,nil
    local admittedScope
    local function notify()
        self.generation=self.generation+1
        if d.changed then pcall(d.changed,self:snapshot())end
    end
    local function current()
        assert(operationEpoch==nil or operationEpoch==cancellationEpoch,"Practice setup action was cancelled")
        assert(not stopped,"Practice setup session ended")
        local now=scope(d.context())
        if admittedScope then assert(same(now,admittedScope),"Practice setup session changed")
        else admittedScope=now end
        if checkpoint then assert(same(now,checkpoint.scope),"Saved setup belongs to another Practice session")end
        return now
    end
    local function available(forRetry)
        assert(not self.busy,"A Practice setup action is already running")
        assert(not cleanupPending,"Practice reset cleanup is pending; select Start to resume Practice")
        assert(not forRetry or not invalid,"Saved setup is no longer valid: "..tostring(invalid))
        assert(not forRetry or not fault,"The previous reset was incomplete; start a new setup before retrying")
        current()
    end
    local function release(reason)
        if not d.release then cleanupPending=nil;return true end
        if releasing then return false,"Practice reset cleanup is finishing"end
        releasing=true
        local ok,result,why=pcall(d.release,reason)
        releasing=false
        if ok and result==true then cleanupPending=nil;return true end
        cleanupPending=tostring(ok and (why or "Practice reset cleanup is pending")or result)
        return false,cleanupPending
    end
    local function failed(reason,recoveryStatus)
        pendingRetry=nil;waiting=false;heldRetry=false;fault=tostring(reason)
        local stoppedRules=pcall(d.stopRules,"Setup reset stopped: "..fault)
        release("Setup reset failed")
        status=cleanupPending and "Reset stopped. Select Start to resume Practice."or "Reset stopped. Start a new setup before retrying."
        -- Only explicit health / bot cooldown readback failures are retryable,
        -- after all rules are disarmed and owned pauses are released.
        if recoveryStatus and stoppedRules and not cleanupPending and not invalid and checkpoint and pcall(current)then
            fault=nil
            status=recoveryStatus
        end
        notify()
    end
    local function capturedRules(starting)
        local source,needsCore=d.captureRules(starting)
        assert(type(source)=="table" and not getmetatable(source) and #source<=12,
            "Saved Practice bot rules are unavailable")
        -- Each legal bot recipe can contain 1024 targeted actions. Keep the
        -- scalar bound per bot instead of penalizing multi-bot formations.
        local recipes,count={},0
        for i,rule in pairs(source)do
            assert(type(i)=="number" and i%1==0 and i>=1 and i<=#source and type(rule)=="table",
                "Saved Practice bot rules are unavailable")
            recipes[i]=scalarCopy(rule)
            count=count+1
        end
        assert(count==#source,"Saved Practice bot rules are unavailable")
        return recipes,needsCore==true
    end
    local function checkedCheckpoint(before,scene,recipes,needsCore)
        local data=scalarCopy(scene)
        assert(type(data)=="table"and type(data.participants)=="table"and #data.participants>=1
            and #data.participants<=12,"Saved Practice roster is unavailable")
        assert(not needsCore or data.core and data.core.present,"Practice Core is unavailable")
        data.ruleCount=#recipes
        data.scope=before
        hasMotion(data)
        current()
        assert(d.validate(scalarCopy(data),"save")==true,"Practice changed while saving setup")
        current()
        return data
    end
    local function commitCheckpoint(scene,recipes,started)
        missing,reconstruction={},nil
        checkpoint,checkpointRules,fromStart=scene,recipes,started
        pendingRetry,retryUnavailable,invalid,fault=nil,nil,nil,nil
        self.retryCount=0
        startCaptureFailed=false
        keepsHazards=scene.hazards and scene.hazards.keepsLive==true
        if d.resetSceneEdits then d.resetSceneEdits(checkpoint)end
        if d.layoutCheckpoint then d.layoutCheckpoint(false) end
    end
    local function copyRecipes(source)
        local copy={}
        for i,spec in ipairs(source)do copy[i]=scalarCopy(spec)end
        return copy
    end
    -- Only compare detached instructions and explicit edits on the command
    -- path. Live positions, bot execution cursors and game timers advance
    -- normally during a drill and must never turn a retry into a prompt.
    local function equal(a,b)
        if a==b then return true end
        if type(a)~="table" or type(b)~="table" then return false end
        for k,v in pairs(a)do if not equal(v,b[k])then return false end end
        for k in pairs(b)do if a[k]==nil then return false end end
        return true
    end
    -- A short preview of the affected bots and arena settings. Keep the
    -- full consent comparison separate, including edits beyond the preview.
    local function describeChanges(request)
        local changes={count=0}
        local function add(kind,token,now,restored)
            changes.count=changes.count+1
            if changes.count<=2 then
                changes[#changes+1]={kind=kind,token=token,now=now,restored=restored}
            end
        end
        local before={}
        for _,row in ipairs(checkpoint.participants)do
            if missing[row.token] then add("restoreBot",row.token,nil,missing[row.token]) end
        end
        for _,spec in ipairs(checkpointRules)do
            if not missing[spec.bot_token]then before[spec.bot_token]=spec end
        end
        for _,spec in ipairs(request.recipes)do
            local token=spec.bot_token
            local old=before[token]
            before[token]=nil
            if not equal(spec,old)then
                local a,b=spec.ui or {},old and old.ui or {}
                local count=changes.count
                for _,key in ipairs({"aiReactionMs","reactionMs"})do
                    if a[key] and b[key] and a[key]~=b[key] then
                        add("reaction",token,a[key],b[key])
                        break
                    end
                end
                local steps,prior=spec.steps or {},old and old.steps or {}
                if #steps==#prior and changes.count==count then
                    for i,step in ipairs(steps)do
                        local other=prior[i]
                        if step.kind=="wait" and other.kind=="wait" and step.seconds~=other.seconds then
                            add("wait",token,math.floor(step.seconds*1000+.5),math.floor(other.seconds*1000+.5))
                            break
                        end
                    end
                end
                if changes.count==count then add("rules",token)end
            end
        end
        for _,spec in ipairs(checkpointRules)do if before[spec.bot_token]then add("rules",spec.bot_token)end end
        local edits=request.edits
        for _,row in ipairs(checkpoint.participants)do
            local token=row.token
            if edits.levels and edits.levels[token]then add("level",token,edits.levels[token],row.progression)end
            if edits.positions and edits.positions[token]then add("position",token)end
        end
        if edits.launch then add("launch")end
        if edits.overtime~=nil then add("overtime")end
        return changes
    end
    local function refusePreflight(reason,refresh)
        -- Read-only refusals leave the editor and its checkpoint intact. Only
        -- lost session/authority or cancellation can require cleanup here;
        -- failures after the first native write still use failed() directly.
        local sameScope=pcall(current)
        self.busy=false;operationEpoch=nil
        if waiting and not sameScope then failed(reason)
        elseif refresh or cleanupPending then notify()end
        error(reason,0)
    end
    local function admit(forRetry)
        local ok,why=pcall(available,forRetry)
        if ok then return end
        -- A nested request must not clear the outer operation's busy/epoch.
        if waiting and not self.busy and not pcall(current)then failed(why)end
        error(why,0)
    end
    function self:save(forStart)
        assert(not self.busy and not stopped,"A Practice setup action is already running")
        -- A failed replacement never destroys the last saved setup. A native
        -- adapter can mark held-state normalization before its first write.
        local refresh=cleanupPending~=nil or pendingRetry~=nil
        local captureMutated=false
        local recipes,needsCore
        pendingRetry=nil
        self.busy=true
        operationEpoch=cancellationEpoch
        local ok,result=pcall(function()
            if cleanupPending then
                local clean,why=release("Finishing the previous setup reset")
                assert(clean,why)
                status="Practice resumed. Open Setup to start again."
            end
            assert(not stopped,"Practice setup session ended")
            local before=current()
            -- A rejected bot draft must be discovered before the native
            -- adapter prepares held arena state for a replacement capture.
            recipes,needsCore=capturedRules(forStart==true)
            current()
            if forStart==true and d.prepareLaunch then
                needsCore=d.prepareLaunch(needsCore,#recipes>0)
                current()
            end
            return checkedCheckpoint(before,d.capture(function()captureMutated=true end),recipes,needsCore)
        end)
        if not ok then
            if not captureMutated then refusePreflight(result,refresh)end
            self.busy=false;operationEpoch=nil
            failed(result);error(result,0)
        end
        self.busy=false;operationEpoch=nil
        commitCheckpoint(result,recipes,false)
        status=waiting and "Starting state saved · Ready to start" or "Starting state saved";notify();return self:snapshot()
    end
    function self:edit()
        available(false)
        if pendingRetry then pendingRetry=nil;notify()end
        if waiting then return self:snapshot() end
        assert(type(d.beginEdit)=="function","Paused setup is unavailable")
        self.busy=true
        operationEpoch=cancellationEpoch
        local ok,why=pcall(function()
            d.stopRules("Editing setup")
            current()
            local owned,liveHazards=d.beginEdit()
            assert(owned==true,"Practice could not pause for setup")
            if liveHazards~=nil then keepsHazards=liveHazards==true end
            current()
        end)
        self.busy=false;operationEpoch=nil
        if not ok then failed(why);error(why,0)end
        waiting=true;heldRetry=false;status="Setup paused · Start when ready";notify();return self:snapshot()
    end
    local function forgetCheckpoint()
        missing,reconstruction={},nil
        checkpoint,checkpointRules,retryUnavailable,heldRetry=nil,nil,nil,false
        pendingRetry,pendingChanges,fromStart,startCaptureFailed=nil,nil,false,false
        if d.resetSceneEdits then d.resetSceneEdits(nil)end
        self.retryCount=0
    end
    function self:participantRemoved(token,name)
        if not checkpoint or self.busy or stopped then return end
        for _,row in ipairs(checkpoint.participants)do
            if row.token==token and row.bot then
                missing[token]=name or "Bot"
                pendingRetry,pendingChanges,reconstruction,heldRetry=nil,nil,nil,false
                notify()
                return
            end
        end
    end
    function self:participantRecreated(oldToken,newToken,plan)
        if not missing[oldToken]then return false end
        available(true)
        -- Undo may follow a failed asset load. It must keep the bot's edits
        -- and invalidate any remaining approval for that abandoned Retry.
        if plan then
            assert(reconstruction and reconstruction.plan==plan,"Practice bot restoration expired")
        else reconstruction=nil end
        local saved=checkpoint
        local replacement=d.rebindBot(scalarCopy(saved),oldToken,newToken)
        current()
        assert(saved==checkpoint and missing[oldToken] and replacement.bot and replacement.token==newToken,
            "Practice lineup changed while restoring a bot")
        for i,old in ipairs(saved.participants)do
            if old.token==oldToken then
                saved.participants[i]=replacement
                for _,spec in ipairs(checkpointRules)do
                    if spec.bot_token==oldToken then spec.bot_token=newToken end
                    if spec.target_token==oldToken then spec.target_token=newToken end
                    local function retarget(steps)
                        for _,step in ipairs(steps or {})do
                            if step.target_token==oldToken then step.target_token=newToken end
                        end
                    end
                    retarget(spec.steps)
                    retarget(spec.ui and spec.ui.steps)
                end
                -- captureRules returns token order. A fresh token can sort
                -- after a survivor even though neither recipe was edited.
                table.sort(checkpointRules,function(a,b)return a.bot_token<b.bot_token end)
                missing[oldToken],pendingRetry,pendingChanges=nil,nil,nil
                if d.botRebound then d.botRebound(old,replacement,plan~=nil)end
                notify()
                return true
            end
        end
        error("Removed bot is no longer in this setup")
    end
    local function existingParticipants()
        local scene=scalarCopy(checkpoint)
        for i=#scene.participants,1,-1 do
            if missing[scene.participants[i].token]then table.remove(scene.participants,i) end
        end
        return scene
    end
    function self:beginBotLayout()
        -- A confirmed import replaces the lineup even if every incoming
        -- striker and team matches. Never rewind to the prior formation.
        available(false)
        assert(waiting and d.validateEdit and d.validateEdit()==true,"Pause Setup before editing bots")
        current()
        forgetCheckpoint()
        fault,invalid=nil,nil
        status="Setup paused · Start when ready";notify()
        return true
    end
    function self:cancelRetry()
        if self.busy then return false end
        if pendingRetry then pendingRetry=nil;notify()end
        return true
    end
    local function advanceReset(job)
        advancing=true
        local ok,done=pcall(function()
            current()
            local restored=d.restore(job.scene,true,function(message)job.recovery=message end,job.progress)
            current()
            if job.progress and restored==false then return false end
            assert(restored==true,"Saved setup restoration was rejected")
            -- Build the helpers and recipes while still paused. Only keep
            -- the generation here. The next pass rechecks the field and
            -- the prepared group before any observer can see a trigger.
            if job.play and job.progress and #job.recipes>0 and d.armRetryRules and not job.prepared then
                if d.retryPhase then d.retryPhase("prepare")end
                local accepted,generation=d.restoreRules(job.recipes,false)
                current()
                assert(accepted==true and type(generation)=="number","Saved bot instructions were rejected")
                job.prepared=generation
                return false
            end
            if job.play and not job.progress and not job.scene.core.present and d.prepareLaunch then
                d.prepareLaunch(false,#job.recipes>0)
                current()
            end
            if d.retryPhase then d.retryPhase(job.play and "arm"or "prepare")end
            if job.prepared then
                assert(d.armRetryRules(job.recipes,job.prepared)==true,"Saved bot instructions were rejected")
            else
                assert(d.restoreRules(job.recipes,job.play)==true,"Saved bot instructions were rejected")
            end
            current()
            if job.play then
                if d.retryPhase then d.retryPhase("release")end
                assert(d.startCore(job.scene)==true,"Saved Core motion was rejected")
                current()
                if d.retryPhase then d.retryPhase("manual")end
                if d.startManualRules then assert(d.startManualRules()==true,"A bot could not start")end
                current()
                if d.retryPhase then d.retryPhase("finish")end
            end
            return true
        end)
        advancing=false
        if ok and not done then
            if not reset then
                reset=job;self.retrying=true
                waiting=true;heldRetry=false;status="Restoring setup";notify()
            end
            return false
        end
        reset=nil;self.retrying=false
        self.busy=false;operationEpoch=nil
        if not ok then failed(done,job.recovery);error(done,0)end
        waiting=not job.play;heldRetry=waiting;self.retryCount=self.retryCount+1
        restoreGeneration=restoreGeneration+1
        startCaptureFailed=false;retryUnavailable=nil
        if d.resetSceneEdits then d.resetSceneEdits(checkpoint)end
        if d.layoutCheckpoint then d.layoutCheckpoint(true) end
        status=waiting and "Setup restored. Start when ready."or "Drill running"
        notify()
        return true
    end
    function self:progressRetry()
        if not reset or advancing then return false end
        return advanceReset(reset)
    end
    local function cancelReset()
        -- A synchronous native callback can cancel a pass in progress. Leave
        -- its epoch in place so current() rejects any following write.
        if not reset or advancing then return end
        reset=nil;self.retrying=false;self.busy=false;operationEpoch=nil
    end
    local function retry(runNow,confirm,continuation)
        admit(true)
        if confirm and not pendingRetry then return false,"retryCancelled"end
        if runNow==nil then runNow=not self.retryHold end
        assert(type(runNow)=="boolean","Invalid Retry mode")
        assert(checkpoint,retryUnavailable or "Start a setup first")
        self.busy=true
        operationEpoch=cancellationEpoch
        local previous=continuation or pendingRetry
        pendingRetry,reconstruction=nil,nil
        local preflight,request=pcall(function()
            local present=existingParticipants()
            assert(d.validate(present,"retry")==true,"Saved setup cannot be restored")
            current()
            local latest=capturedRules(false)
            local edits=d.retryEdits and scalarCopy(d.retryEdits(present))or {}
            current()
            if continuation or next(missing) or next(edits)or not equal(latest,checkpointRules)then
                return {recipes=latest,edits=edits,runNow=runNow,missing=scalarCopy(missing)}
            end
        end)
        if not preflight then refusePreflight(request,previous~=nil)end
        -- Neither a repeat of the shortcut nor a confirmation left over
        -- from a different set of edits can authorize a destructive reset.
        if continuation and not equal(previous,request)then
            refusePreflight("Practice changed while restoring bots. Retry again.",true)
        end
        if not continuation and ((request and (not confirm or not equal(previous,request)))or (confirm and not request))then
            self.busy=false;operationEpoch=nil
            pendingRetry=request
            pendingChanges=nil
            if request then
                local ok,changes=pcall(describeChanges,request)
                if ok and changes.count>0 then pendingChanges=changes end
            end
            notify()
            return false,request and "confirmRetry"or "retryCancelled"
        end
        if next(missing)then
            -- No native writes until the full edited setup has been confirmed.
            -- Spawn with no rules. Only the normal validated reset below may
            -- restore instructions, launch the Core or start the drill.
            local plan={}
            for _,row in ipairs(checkpoint.participants)do
                if missing[row.token]then
                    if not row.botLayout then refusePreflight("Missing saved bot setup",true)end
                    plan[#plan+1]={token=row.token,row=scalarCopy(row.botLayout)}
                end
            end
            request.missing={}
            reconstruction={plan=plan,request=request}
            self.busy=false;operationEpoch=nil
            notify()
            return false,"restoreBots",plan
        end
        local ready,recipes,restoring=pcall(function()
            local specs=copyRecipes(checkpointRules)
            if runNow and #specs>0 and d.validateRetryRules then
                assert(d.validateRetryRules(specs,true)==true,"Saved bot sequence is not ready")
                current()
            end
            if d.beforeRetry then d.beforeRetry();current()end
            return specs,scalarCopy(checkpoint)
        end)
        if not ready then refusePreflight(recipes,previous~=nil)end
        local ok,why=pcall(d.stopRules,"Restoring saved setup")
        if not ok then
            self.busy=false;operationEpoch=nil
            failed(why);error(why,0)
        end
        -- Both modes own the pause through the same readiness checks. Only
        -- Play may prepare a missing serve and arm the bots during Retry.
        local progress=d.stageRetry and {play=runNow,hasRules=#recipes>0}or nil
        advanceReset({scene=restoring,recipes=recipes,play=runNow,progress=progress})
        return self:snapshot()
    end
    function self:retry(runNow)return retry(runNow,false)end
    function self:confirmRetry(runNow)return retry(runNow,true)end
    function self:resumeBotRetry(plan)
        assert(reconstruction and reconstruction.plan==plan and not next(missing),"Practice bot restoration expired")
        return retry(reconstruction.request.runNow,false,reconstruction.request)
    end
    local function validateStart()
        if d.validateEdit then
            local restored=d.stageRetry and heldRetry and checkpoint and scalarCopy(checkpoint.participants) or nil
            assert(d.validateEdit(restored)==true,"Setup is not ready to start")
        else
            assert(checkpoint and d.validate(scalarCopy(checkpoint),"start")==true,"Saved setup cannot be started")
        end
    end
    function self:start()
        if cleanupPending and not self.busy and not stopped then
            current()
            self.busy=true
            local ok,why=release("Finishing the previous setup reset")
            self.busy=false
            if ok then status="Practice resumed. Open Setup to start again."end
            notify()
            assert(ok,why)
            return self:snapshot()
        end
        admit(false)
        assert(waiting,"Open Setup before starting a drill")
        local prompted=pendingRetry~=nil
        pendingRetry=nil
        self.busy=true
        operationEpoch=cancellationEpoch
        local preflight,recipes,needsCore=pcall(function()
            validateStart()
            current()
            local latest,required=capturedRules(true)
            current()
            -- Range observers and immediate commands bind the actual Core.
            -- Refuse an invalid placement before arming or releasing pause.
            if d.prepareLaunch then required=d.prepareLaunch(required,#latest>0);current()end
            return latest,required
        end)
        if not preflight then refusePreflight(recipes,prompted)end
        local nextCheckpoint,captureIssue
        local function beforeResume()
            -- The adapter has resolved held timers and velocity. Physics and
            -- immediate bot actions have not yet advanced the starting scene.
            local ready,data,scene=pcall(function()
                local before=current()
                local captured=d.captureRun()
                return checkedCheckpoint(before,captured,recipes,needsCore),captured
            end)
            current()
            -- The checkpoint owns its detached copy. The adapter may now
            -- apply the validated starting scene before releasing the pause.
            if ready then
                nextCheckpoint=data
                return scene
            end
            -- An active cast can require world ticks to finish. Release
            -- the pause without firing the drill or replacing its baseline.
            captureIssue=tostring(data)
            d.stopRules("Setup capture unavailable: "..captureIssue)
            current()
        end
        local ok,result=pcall(function()
            -- Re-arm before releasing the Core, so the first crossing cannot
            -- fall between motion release and observer installation.
            assert(d.restoreRules(copyRecipes(recipes),true)==true,"Current bot instructions were rejected")
            current()
            assert(d.resume(beforeResume)==true,"Practice could not resume")
            current()
            assert(nextCheckpoint or captureIssue,"Practice did not capture the starting state")
            if nextCheckpoint and d.startManualRules then assert(d.startManualRules()==true,"A bot could not start")end
            current()
        end)
        self.busy=false;operationEpoch=nil
        if not ok then failed(result);error(result,0)end
        waiting=false;heldRetry=false
        if nextCheckpoint then
            commitCheckpoint(nextCheckpoint,recipes,true)
            status="Drill running"
        else
            startCaptureFailed=true
            status="Free play resumed. Start again when the field is clear."
            retryUnavailable=status
            if d.log then pcall(d.log,"SCENARIO capture refused: "..captureIssue)end
        end
        notify();return self:snapshot()
    end
    -- Native character/map replacement needs world ticks. Keep the user's
    -- editing intent while the coordinator completes that bounded operation.
    function self:suspendEdit()
        available(false)
        if not waiting then return false end
        pendingRetry=nil
        self.busy=true;operationEpoch=cancellationEpoch
        local ok,clean,why
        ok,clean,why=pcall(function()
            local accepted,reason=d.resume()
            current();return accepted,reason
        end)
        self.busy=false;operationEpoch=nil
        if not ok or clean~=true then failed(ok and why or clean);error(ok and why or clean,0)end
        waiting=false;heldRetry=false;status="Preparing setup change";notify();return true
    end
    function self:invalidate(reason)
        cancellationEpoch=cancellationEpoch+1
        cancelReset()
        invalid=tostring(reason or "Practice setup changed");waiting=false
        pendingRetry=nil;startCaptureFailed=false
        status="Start a new setup after changing the participants or arena"
        pcall(d.stopRules,invalid);local clean,why=release(invalid)
        if not clean then status="Select Start to resume Practice."end
        notify();return clean,why
    end
    function self:stop(reason)
        if stopped and not cleanupPending and not releasing then return true end
        if not stopped then
            cancellationEpoch=cancellationEpoch+1
            cancelReset()
            stopped=true;waiting=false;status=tostring(reason or "Practice ended")
            pcall(d.stopRules,status);checkpoint=nil;checkpointRules=nil;pendingRetry=nil;retryUnavailable=nil
        end
        if releasing then return false,"Practice reset cleanup is finishing"end
        local clean,why=release(status)
        notify();return clean,why
    end
    function self:snapshot(checkAvailability)
        local canRetry=checkpoint~=nil and not self.busy and not stopped and not invalid and not fault and not cleanupPending
        local canStart=(waiting or cleanupPending~=nil)and not self.busy and not stopped
        local unavailable,startUnavailable
        if checkAvailability and canRetry then
            self.busy=true
            local ok,why=pcall(function()
                current()
                assert(d.validate(existingParticipants(),"retry")==true,"Saved setup is not ready")
                current()
            end)
            self.busy=false
            -- A cast can finish without any UI generation event. Keep Retry
            -- clickable and let its mandatory action-time preflight explain a
            -- temporary wait, rather than caching a permanently disabled row.
            if not ok then unavailable=tostring(why)
            end
        end
        if checkAvailability and canStart and not cleanupPending then
            self.busy=true
            local startOK,startWhy=pcall(function()validateStart();current()end)
            self.busy=false
            if not startOK then canStart=false;startUnavailable=tostring(startWhy)end
        end
        return {saved=checkpoint~=nil,retryPending=pendingRetry~=nil,restoreGeneration=restoreGeneration,
            retryChanges=pendingRetry and scalarCopy(pendingChanges) or nil,
            startCaptureFailed=startCaptureFailed==true,canRetry=canRetry,retryHold=self.retryHold,heldRetry=waiting and heldRetry==true,
            retryFromRun=checkpoint~=nil and fromStart==true,retryUnavailableReason=retryUnavailable,
            retryKeepsHazards=keepsHazards==true,
            retryKeepsGoals=checkpoint~=nil and checkpoint.goals~=nil and checkpoint.goals.keepsLive==true,
            canSave=not self.busy and not stopped,readyToStart=canStart,canStart=canStart,waiting=waiting,paused=waiting,
            canEdit=not self.busy and not stopped and not cleanupPending,
            busy=self.busy,retrying=self.retrying==true,generation=self.generation,participantCount=checkpoint and #checkpoint.participants or 0,
            ruleCount=checkpoint and checkpoint.ruleCount or 0,retryCount=self.retryCount,status=status,error=fault or invalid,
            cleanupPending=cleanupPending~=nil,cleanupError=cleanupPending,
            unavailableReason=unavailable,startUnavailableReason=startUnavailable,movingCore=checkpoint and hasMotion(checkpoint)or false}
    end
    return self
end
return M
