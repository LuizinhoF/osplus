-- BP owns key capture/focus, selector display and the ordinary input component.
-- Lua owns persisted chords, current Practice admission and command routing.
-- Engine input emits only configured keys; no Lua key polling or new timer.
-- No game instance mapping or native Controls save data is modified.
local H = require("UEHelpers")
local M = {}
local ROOT = "/Game/Mods/OSPlusPracticeUI/Input/"
local INPUT = ROOT .. "BP_PracticeHotkeyInput.BP_PracticeHotkeyInput_C"
local SETTINGS = ROOT .. "WBP_PracticeHotkeySettings.WBP_PracticeHotkeySettings_C"
local NATIVE = "/Game/Prometheus/UI/OutOfGame/HomeHub/Settings/WBP_Settings_PCKeyboard.WBP_Settings_PCKeyboard_C"
local NATIVE_ROW = "/Game/Prometheus/UI/OutOfGame/HomeHub/Settings/WBP_KeyBindingRow.WBP_KeyBindingRow_C"
local NATIVE_ENTRY = "/Game/Prometheus/UI/OutOfGame/HomeHub/Settings/WBP_KeyBindingEntry.WBP_KeyBindingEntry_C"
-- Slot 5 now starts the setup. Keep the legacy identifier to preserve chords.
-- The saved identifiers and first seven actor/selector indices are stable.
local ACTIONS = {
    "reset_cooldowns", "fill_energy", "respawn_core", "switch_team",
    "run_bot_rule", "stop_bot_rules", "retry_setup",
    "open_strikers", "open_awakenings", "open_maps",
    "open_bot_studio", "open_players", "open_train", "open_controls",
}
local CONTROLS = 14
local HOST_ONLY = {
    respawn_core=true, run_bot_rule=true, stop_bot_rules=true, retry_setup=true,
    open_maps=true, open_bot_studio=true, open_train=true,
}
local function fixedChord(k,mod)
    -- Ctrl+Shift+F11 is handled independently by UE4SS for restoring settings.
    return k=="F11" and (mod&3)==3
end
local RESERVED = {Escape=true, Enter=true, Tab=true, F6=true, AnyKey=true}
local MODIFIERS = {{"LeftShift","RightShift"}, {"LeftControl","RightControl"}, {"LeftAlt","RightAlt"}, {"LeftCommand","RightCommand"}}
local FLAGS = {"bShift", "bCtrl", "bAlt", "bCmd"}
local provider, record, section, bindings, initialized, savedConfig
local prepared, preparationAttempted = false, false
local retainedClasses
local serial, handling, capturing, starting = 0, false, nil, false
local captureGeneration=0
local function setCapture(index)
    if capturing~=index then capturing=index;captureGeneration=captureGeneration+1 end
end
local counts = {pressed=0, dispatched=0, rejected=0, saved=0, errors=0}
local function valid(x)
    -- UE4SS's wrapper survives native pending-kill. Call the reflected static
    -- function explicitly: kismet:IsValid would resolve the wrapper method.
    return x ~= nil and x:IsValid()
        and StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(H.GetKismetSystemLibrary(),x) == true
end
local function same(a,b) return valid(a) and valid(b) and a:GetAddress() == b:GetAddress() end
local function path(x) return valid(x) and x:GetFullName():match("^[^ ]+ (.+)$") or nil end
local function text(x) return type(x)=="string" and x or x:ToString() end
local function unwrap(x)
    if type(x)~="userdata" then return x end
    local ok,v=pcall(function() return x:get() end); return ok and v or x
end
local function key(name) return {KeyName=H.FindOrAddFName(name ~= "" and name or "None")} end
local function chord(b)
    return {Key=key(b.key), bShift=(b.mod&1)~=0, bCtrl=(b.mod&2)~=0, bAlt=(b.mod&4)~=0, bCmd=(b.mod&8)~=0}
end
local function copy(b) return {key=b.key,mod=b.mod} end
local function defaultBindings()
    local values={};for i=1,#ACTIONS do values[i]={key="",mod=0}end
    values[4]={key="F10",mod=2};return values
end
local function localContext()
    local viewport=H.GetGameViewportClient(); if not valid(viewport) then return end
    local world=viewport:GetWorld(); if not valid(world) then return end
    local pc=H.GetGameplayStatics():GetPlayerController(world,0)
    if not valid(pc) or not pc:IsLocalController() or not same(pc:GetWorld(),world) then return end
    return world,pc
end
local function liveContext()
    local ctx=provider and provider.context()
    if not ctx or not record or ctx.token~=record.token or ctx.revision~=record.revision then return end
    local world,pc=localContext()
    if not same(world,ctx.world) or not same(pc,ctx.pc) or world:GetAddress()~=record.world or pc:GetAddress()~=record.pc then return end
    return ctx
end
local function resolve(r,class)
    if not r then return end
    local x=StaticFindObject(r.path)
    if valid(x) and x:GetAddress()==r.address and path(x:GetClass())==class then return x end
end
local function engineKey(name)
    if name=="" then return true end
    if type(name)~="string" or #name>64 or not name:match("^[A-Za-z0-9_]+$") or RESERVED[name] then return false end
    local lib=StaticFindObject("/Script/Engine.Default__KismetInputLibrary")
    return valid(lib) and lib:Key_IsValid(key(name)) and lib:Key_IsKeyboardKey(key(name)) and not lib:Key_IsModifierKey(key(name))
end
local function configPath()
    return provider.configPath or ((os.getenv("LOCALAPPDATA") or "") .. "\\OSPlus\\practice-hotkeys.ini")
end
local function parse(raw)
    if type(raw)~="string" or #raw>4096 then return nil end
    local result, seen = {}, {}
    local version=raw:match("^OSPlusPracticeHotkeys=([12])\r?\n")
    if not version then return nil end
    local header="OSPlusPracticeHotkeys="..version
    for line in raw:gmatch("[^\r\n]+") do
        if line~=header then
            local name,serialized,k=line:match("^([a-z_]+)=(%d+):([A-Za-z0-9_]*)$")
            local mod=tonumber(serialized)
            local index; for i,action in ipairs(ACTIONS) do if action==name then index=i end end
            if not index or seen[index] or not mod or mod>(version=="1" and 4 or 15)
                or not engineKey(k) or k=="" and mod~=0 then return nil end
            -- v1 used one modifier's ordinal; v2 stores the full chord bitmask.
            -- Reading never rewrites the user's profile. A successful edit
            -- upgrades it through the same atomic save path as ordinary edits.
            if version=="1" then mod=({[0]=0,1,2,4,8})[mod] end
            result[index]={key=k,mod=mod}; seen[index]=true
        end
    end
    for i=1,4 do if not result[i] then return nil end end
    -- Preserve every saved chord, including an explicitly cleared HUD binding.
    local needsControls = not result[CONTROLS]
    for i=5,#ACTIONS do result[i]=result[i] or {key="",mod=0} end
    for i=1,#ACTIONS do for j=i+1,#ACTIONS do if result[i].key~="" and result[i].key==result[j].key and result[i].mod==result[j].mod then return nil end end end
    return result,needsControls
end
local function encode(values)
    local out={"OSPlusPracticeHotkeys=2"}
    for i,action in ipairs(ACTIONS) do out[#out+1]=action.."="..values[i].mod..":"..values[i].key end
    return table.concat(out,"\n").."\n"
end
local function readConfig()
    if provider.readConfig then return provider.readConfig() end
    local f=io.open(configPath(),"rb"); if not f then return nil end
    local raw=f:read(4097); f:close(); return raw
end
local function writeConfig(raw)
    if provider.writeConfig then return provider.writeConfig(raw) end
    local target=configPath(); local temporary=target..".pending"; local backup=target..".previous"
    local f,problem=io.open(temporary,"wb"); if not f then return false,problem end
    local written,why=f:write(raw); local closed,closeWhy=f:close()
    if not written or not closed then os.remove(temporary); return false,why or closeWhy end
    local old=io.open(target,"rb"); local exists=old~=nil; if old then old:close() end
    if exists then
        local prior=io.open(backup,"rb"); if prior then prior:close(); os.remove(temporary); return false,"Previous binding backup needs recovery" end
        local moved,err=os.rename(target,backup); if not moved then os.remove(temporary); return false,err end
    end
    local moved,err=os.rename(temporary,target)
    if not moved then if exists then os.rename(backup,target) end; os.remove(temporary); return false,err end
    if exists then os.remove(backup) end
    return true
end
local function report(problem)
    counts.errors=counts.errors+1; counts.lastError=tostring(problem)
    if provider and provider.log then provider.log("Hotkeys: "..tostring(problem)) end
end
local function label(en,pt) return section and section.portuguese and pt or en end
local function widgetFor()
    local widget=resolve(section,SETTINGS); local world,pc=localContext()
    if widget and same(widget:GetWorld(),world) and same(widget:GetOwningPlayer(),pc) then return widget,world,pc end
end
-- The actor and pooled keyboard page have independent lifetimes.
-- Starting Practice should not repaint all selectors, nor should rebuilding
-- the native Controls page reconfigure the input actor.
local function publishKeys()
    local actor=resolve(record,INPUT)
    if not actor or record.keysVersion==counts.saved then return end
    local values={}
    for i,b in ipairs(bindings)do values[i]=key(b.key)end
    actor:OSPlus_SetKeys(table.unpack(values))
    record.keysVersion=counts.saved
end
local function publishPage(widget,message,index)
    local values={}
    for i,b in ipairs(bindings)do values[i]=chord(b)end
    widget:OSPlus_SetBindings(table.unpack(values))
    widget:OSPlus_SetStatus(message or "",index or 0)
    section.keysVersion,section.feedback=counts.saved,message~=nil
end
local function publish(message,index)
    -- A rejected chord must also reset the selector to its last accepted value.
    local widget=widgetFor()
    if widget then publishPage(widget,message,index) end
    publishKeys()
end
local function modifiers(pc)
    local mask=0
    for i,pair in ipairs(MODIFIERS) do
        if pc:IsInputKeyDown(key(pair[1])) or pc:IsInputKeyDown(key(pair[2])) then mask=mask|(1<<(i-1)) end
    end
    return mask
end
local function nativeConflict(pc,k,context)
    if k=="" then return false end
    local contexts={}
    if valid(context) then contexts[#contexts+1]=context end
    if valid(pc.CurrentGameMappingContext) then contexts[#contexts+1]=pc.CurrentGameMappingContext end
    assert(#contexts>0,"Native binding context is unavailable")
    local lib=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
    for _,mapping in ipairs(contexts) do if valid(lib:IsKeyBoundToAnyActionBP(mapping,key(k))) then return true end end
    return false
end
-- F8 is a new default, never a fixed capture. Give an existing F8 owner
-- priority on upgrades. No implicit fallback is written to the user's file.
local function defaultControls(pc)
    for _,name in ipairs({"F8","F9"}) do
        local used=false
        for _,b in ipairs(bindings)do if b.key==name and b.mod==0 then used=true end end
        local ok,conflict=pcall(nativeConflict,pc,name)
        if not used and (not ok or not conflict) then
            bindings[CONTROLS]={key=name,mod=0}
            return
        end
    end
end
-- Only the scalar generation and display string cross into the HUD. Resolve
-- native conflicts on entry, binding changes and return from native settings.
-- Every actual press separately checks the current native mapping.
function M.playAccess(previous,revision,world,pc)
    if not record or not record.configured or record.revision~=revision
        or record.world~=world:GetAddress() or record.pc~=pc:GetAddress() then return end
    local version=record.epoch..":"..counts.saved
    if previous==version then return version,nil,counts.commands end
    local b=bindings[CONTROLS]
    local ok,used=pcall(nativeConflict,pc,b.key)
    if not ok or used or b.key=="" or fixedChord(b.key,b.mod) then return version,"",counts.commands end
    local display={}
    for _,part in ipairs({{2,"Ctrl"},{1,"Shift"},{4,"Alt"},{8,"Cmd"}}) do
        if (b.mod & part[1])~=0 then display[#display+1]=part[2] end
    end
    display[#display+1]=b.key
    return version,table.concat(display,"+"),counts.commands
end
-- The UI-only picker receives no player input events. Publish the same two
-- accepted chords once per visit or binding change to its focus-aware handler.
function M.trialKeys(previous)
    if not bindings or previous==counts.saved or not prepared then return end
    local ctx=liveContext()
    if not ctx or not ctx.canEditArena then return end
    local function safe(index)
        local b=bindings[index]
        local ok,inUse=pcall(nativeConflict,ctx.pc,b.key)
        if not ok or inUse or fixedChord(b.key,b.mod) then return chord({key="",mod=0}) end
        return chord(b)
    end
    return counts.saved,safe(5),safe(7)
end
local function selectionRequested(widget,index,value)
    local owned,_,pc=widgetFor(); if not same(owned,widget) or type(index)~="number" or index<1 or index>#ACTIONS or index%1~=0 then return end
    local panel=StaticFindObject(section.panel)
    assert(valid(panel) and panel:GetAddress()==section.panelAddress and same(panel:GetOwningPlayer(),pc),"Native Controls owner changed")
    local k=text(value.Key.KeyName); if k=="None" then k="" end
    -- BP captures the complete FKeyEvent chord at key-down. Re-reading Slate or
    -- PlayerInput here would lose modifiers released before the selector ends.
    local mod=0; for i,flag in ipairs(FLAGS) do if value[flag]==true then mod=mod|(1<<(i-1)) end end
    local function feedback(en,pt) publish(label(en,pt),index) end
    if not engineKey(k) or k=="" and mod~=0 or fixedChord(k,mod) then
        feedback("This key is reserved or unsupported.","Esta tecla é reservada ou não é compatível.")
        return
    end
    if nativeConflict(pc,k,panel.CurrentMappingContext) then feedback("That key is already used by a game control.","Esta tecla já é usada por um controle do jogo."); return end
    for i,b in ipairs(bindings) do if i~=index and k~="" and b.key==k and b.mod==mod then feedback("That shortcut is already used by Practice.","Este atalho já é usado no treino."); return end end
    local nextValues={}; for i,b in ipairs(bindings) do nextValues[i]=copy(b) end; nextValues[index]={key=k,mod=k=="" and 0 or mod}
    local saved,problem=writeConfig(encode(nextValues))
    if not saved then feedback("Could not save the shortcut. Existing bindings were kept.","Não foi possível salvar. Os atalhos anteriores foram mantidos."); report(problem); return end
    bindings=nextValues; counts.saved=counts.saved+1; if k=="" then feedback("Shortcut cleared.","Atalho removido.") else feedback("Shortcut saved.","Atalho salvo.") end
end
local function pressed(actor,k,epoch)
    if handling then return end
    local ctx=liveContext(); if not ctx or not same(actor,resolve(record,INPUT)) or epoch~=record.epoch or actor.Active~=true
        or not same(actor:GetWorld(),ctx.world) or not same(actor:GetOwner(),ctx.pc) or actor.bReplicates~=false then return end
    local name=text(k.KeyName); local mod=modifiers(ctx.pc)
    local action
    for i,b in ipairs(bindings) do if b.key==name and b.mod==mod then action=ACTIONS[i]; break end end
    if not action then return end
    counts.pressed=counts.pressed+1
    -- Menu navigation and Retry/Start are usable during setup. The live UI
    -- still owns modal, text focus, placement and per-page permission checks.
    local menuAction=action:sub(1,5)=="open_" and action or nil
    local paused=H.GetGameplayStatics():IsGamePaused(ctx.world)==true
    local function reject() counts.rejected=counts.rejected+1 end
    if capturing or fixedChord(name,mod) or HOST_ONLY[action] and ctx.canEditArena~=true
        or paused and not menuAction and action~="retry_setup" and action~="run_bot_rule"
        or provider.inputBlocked(ctx.world,ctx.pc,menuAction) or nativeConflict(ctx.pc,name) then
        reject();return
    end
    local again=liveContext()
    if not again or again.token~=ctx.token or again.revision~=ctx.revision
        or HOST_ONLY[action] and again.canEditArena~=true or capturing then reject();return end
    handling=true
    local ok,problem=pcall(provider.request,action,again)
    handling=false
    if not ok then report(problem)
    elseif (menuAction or action=="run_bot_rule" or action=="retry_setup") and problem==false then reject()
    else
        counts.dispatched=counts.dispatched+1
        if not menuAction then counts.commands=(counts.commands or 0)+1 end
    end
end
local function loadClass(class)
    local cls=StaticFindObject(class)
    if not valid(cls) then cls=StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({PackageName=H.FindOrAddFName(class:match("^(.+)%.[^.]+$")),AssetName=H.FindOrAddFName(class:match("%.([^.]+)$"))}) end
    assert(valid(cls) and path(cls)==class and cls:IsAnyClass(),"Practice shortcut asset unavailable")
    if retainedClasses and retainedClasses.classes[class] then
        assert(cls:GetAddress()==retainedClasses.classes[class],"Retained Practice shortcut class changed")
    end
    return cls
end
local function retainedContext(world,pc)
    local currentWorld,currentPC=localContext()
    local instance=H.GetGameViewportClient().GameInstance
    assert(same(currentWorld,world) and same(currentPC,pc) and valid(instance)
        and same(instance:GetWorld(),world),"Practice shortcut game instance unavailable")
    if retainedClasses then
        assert(instance:GetAddress()==retainedClasses.address and path(instance)==retainedClasses.path,
            "Practice shortcut game instance changed")
    end
    return instance
end
local function retainHelperClasses(world,pc)
    local instance=retainedContext(world,pc)
    local identity={address=instance:GetAddress(),path=path(instance),classes={}}
    -- UGameInstance's native RegisterReferencedObject is AddUnique on this
    -- reflected GC ledger. Keep the two classes for the same GI lifetime as
    -- UE4SS property lookups, including travel and ordinary Practice stops.
    -- A Lua wrapper or a per-world actor would not keep their metadata alive.
    for _,class in ipairs({INPUT,SETTINGS}) do
        local cls=loadClass(class)
        assert(same(retainedContext(world,pc),instance),"Practice shortcut game instance changed while loading")
        local references=instance.ReferencedObjects
        local count=references:GetArrayNum()
        assert(type(count)=="number" and count%1==0 and count>=0 and count<4096,
            "Practice shortcut reference ledger is unavailable")
        local found=false
        for i=1,count do if same(unwrap(references[i]),cls) then found=true;break end end
        if not found then
            references[count+1]=cls
            assert(references:GetArrayNum()==count+1 and same(unwrap(references[count+1]),cls),
                "Practice shortcut class retention did not apply")
        end
        identity.classes[class]=cls:GetAddress()
    end
    retainedClasses=identity -- scalar receipt only; the game instance owns the strong references.
end
local function appendSection(box,widget)
    local count=box:GetChildrenCount()
    assert(type(count)=="number" and count%1==0 and count>=0 and count<=128,
        "Native Controls child list is unavailable")
    local parent=widget:GetParent()
    if same(parent,box) and count>0 and same(box:GetChildAt(count-1),widget) then return end
    -- Native ClearEntries removes only its tracked rows. Rebuilding then appends
    -- those rows after our retained section. Move only our widget to the end;
    -- AddChild removes its prior slot itself. Native rows and mappings stay owned
    -- by the game. UserWidget Slate may survive removal while another Slate
    -- owner holds its wrapper; reconcile actual selectors instead of assuming
    -- that reparenting canceled capture.
    local expected=count+(same(parent,box) and 0 or 1)
    box:AddChild(widget)
    assert(same(widget:GetParent(),box) and box:GetChildrenCount()==expected
        and same(box:GetChildAt(expected-1),widget),"Practice shortcut section placement did not apply")
    local tree,selected=widget.WidgetTree,nil
    assert(valid(tree) and same(tree:GetOuter(),widget),"Practice shortcut capture tree is unavailable")
    for i=1,#ACTIONS do
        local selector=widget["Key"..i]
        assert(valid(selector) and path(selector:GetClass())=="/Script/UMG.InputKeySelector"
            and same(selector:GetOuter(),tree),"Practice shortcut capture owner is unavailable")
        if selector:GetIsSelectingKey()==true and (selected==nil or i==capturing) then selected=i end
    end
    setCapture(selected)
end
local function nativeStyleTemplates(panel,box,world,pc)
    local rows=panel.KeyBindingEntries
    local count=rows:GetArrayNum()
    if type(count)~="number" or count%1~=0 or count<0 or count>128 then return end
    local function ownedComponent(component,tree,class)
        return valid(component) and path(component:GetClass())==class and same(component:GetOuter(),tree)
    end
    for i=1,count do
        local row=unwrap(rows[i])
        if valid(row) and path(row:GetClass())==NATIVE_ROW and same(row:GetWorld(),world)
            and same(row:GetOwningPlayer(),pc) and same(row:GetParent(),box) then
            local tree=row.WidgetTree
            if valid(tree) and same(tree:GetOuter(),row) then
                local labelTemplate,entry=row.ActionText,row.ActionBinding0
                if ownedComponent(labelTemplate,tree,"/Script/UMG.TextBlock")
                    and ownedComponent(entry,tree,NATIVE_ENTRY) and same(entry:GetWorld(),world)
                    and same(entry:GetOwningPlayer(),pc) then
                    local entryTree=entry.WidgetTree
                    if valid(entryTree) and same(entryTree:GetOuter(),entry) then
                        local keyTemplate,bindTemplate,clearTemplate=entry.BindingText,entry.BindButton,entry.ClearButton
                        if ownedComponent(keyTemplate,entryTree,"/Script/UMG.TextBlock")
                            and ownedComponent(bindTemplate,entryTree,"/Script/UMG.Button")
                            and ownedComponent(clearTemplate,entryTree,"/Script/UMG.Button") then
                            return labelTemplate,keyTemplate,bindTemplate,clearTemplate
                        end
                    end
                end
            end
        end
    end
end
local function attach(panel)
    local world,pc=localContext()
    if not valid(panel) or path(panel:GetClass())~=NATIVE or not same(panel:GetWorld(),world) or not same(panel:GetOwningPlayer(),pc) then return false end
    assert(retainedClasses,"Practice shortcut classes are not retained")
    retainedContext(world,pc)
    local tree,box=panel.WidgetTree,panel.KeybindingVerticalBox
    if not valid(tree) or not same(tree:GetOuter(),panel) or not valid(box)
        or path(box:GetClass())~="/Script/UMG.VerticalBox" or not same(box:GetOuter(),tree) then return false end
    local widget=resolve(section,SETTINGS)
    if widget and section.panelAddress==panel:GetAddress() and section.panel==path(panel)
        and same(widget:GetWorld(),world) and same(widget:GetOwningPlayer(),pc) then
        local wasCapturing=capturing
        appendSection(box,widget)
        if section.keysVersion~=counts.saved or wasCapturing and not capturing then
            publishPage(widget)
        elseif section.feedback then
            widget:OSPlus_SetStatus("",0)
            section.feedback=false
        end
        return true
    end
    -- Copy the current game's row typography and controls through a typed BP
    -- boundary before the section builds Slate. Native row widgets/callbacks and
    -- input mapping data are never repurposed. An uninitialized pooled page
    -- waits for its InitializeKeyBindings completion instead of approximating it.
    local labelTemplate,keyTemplate,bindTemplate,clearTemplate=nativeStyleTemplates(panel,box,world,pc)
    if not labelTemplate then return false end
    if widget then widget:RemoveFromParent() end
    section=nil;setCapture(nil)
    widget=StaticFindObject("/Script/UMG.Default__WidgetBlueprintLibrary"):Create(world,loadClass(SETTINGS),pc)
    assert(valid(widget) and same(widget:GetOwningPlayer(),pc),"Practice shortcut section owner unavailable")
    assert(widget:OSPlus_ApplyNativeStyle(labelTemplate,keyTemplate,bindTemplate,clearTemplate)==true,
        "Practice shortcut native style did not apply")
    local language=text(H.GetGameViewportClient().GameInstance:GetTextLanguage()):lower():gsub("_","-")
    section={path=path(widget),address=widget:GetAddress(),panel=path(panel),panelAddress=panel:GetAddress(),portuguese=language=="pt" or language=="pt-br"}
    widget:OSPlus_SetLanguage(section.portuguese); publishPage(widget)
    assert(same(H.GetGameViewportClient():GetWorld(),world),"World changed while opening shortcut settings")
    appendSection(box,widget); return true
end
function M.attach(panel)
    local started=os.clock()
    local attached=attach(panel)
    if attached then
        local ms=math.max(0,(os.clock()-started)*1000)
        counts.attachments=(counts.attachments or 0)+1
        counts.firstAttachMs=counts.firstAttachMs or ms
        counts.maxAttachMs=math.max(ms,counts.maxAttachMs or 0)
    end
    return attached
end
function M.stop()
    local actor=resolve(record,INPUT)
    local viewport=H.GetGameViewportClient()
    local world=valid(viewport) and viewport:GetWorld() or nil
    assert(not actor or valid(world),"Practice input cleanup awaits the current world")
    if actor and valid(world) and world:GetAddress()==record.world then
        local owner=actor:GetOwner()
        local unconfigured=record.configured~=true and actor.Epoch==0 and actor.Active==false
        assert((actor.Epoch==record.epoch or unconfigured) and same(actor:GetWorld(),world)
            and valid(owner) and owner:GetAddress()==record.pc,"Practice input helper identity changed")
        actor:OSPlus_Stop(); assert(not valid(actor) or actor:IsActorBeingDestroyed(),"Practice input helper did not stop")
    end
    record,handling=nil,false;setCapture(nil)
end
local function start(ctx)
    assert(prepared,"Practice hotkeys are not ready")
    local world,pc=localContext()
    assert(ctx and same(ctx.world,world) and same(ctx.pc,pc) and ctx.token~=nil and ctx.revision~=nil,"Practice input scope unavailable")
    local token,revision=ctx.token,ctx.revision
    local function revalidate()
        local admitted=provider.context(); local nowWorld,nowPC=localContext()
        assert(admitted and admitted.token==token and admitted.revision==revision
            and same(admitted.world,world) and same(admitted.pc,pc)
            and same(nowWorld,world) and same(nowPC,pc),"Practice input admission expired")
        assert(retainedClasses,"Practice shortcut classes are not retained")
        retainedContext(world,pc)
    end
    revalidate()
    if record and record.configured==true and record.token==ctx.token and record.revision==ctx.revision and record.world==world:GetAddress() and record.pc==pc:GetAddress() then
        local active=resolve(record,INPUT)
        if active and active.Active==true and active.Epoch==record.epoch and same(active:GetOwner(),pc) and not active:IsActorBeingDestroyed() then return true end
    end
    M.stop(); serial=serial+1
    local transform={Translation={X=0,Y=0,Z=0},Rotation={X=0,Y=0,Z=0,W=1},Scale3D={X=1,Y=1,Z=1}}
    local cls=loadClass(INPUT); revalidate()
    local gameplay=H.GetGameplayStatics(); local actor=gameplay:BeginDeferredActorSpawnFromClass(world,cls,transform,1,pc)
    assert(valid(actor),"Practice input helper did not spawn")
    record={path=path(actor),address=actor:GetAddress(),world=world:GetAddress(),pc=pc:GetAddress(),epoch=serial,token=ctx.token,revision=ctx.revision}
    local ok,problem=pcall(function()
        gameplay:FinishSpawningActor(actor,transform); revalidate()
        assert(record and record.address==actor:GetAddress() and record.epoch==serial and same(actor:GetOwner(),pc),"Practice changed while creating input helper")
        publishKeys()
        actor:OSPlus_Configure(pc,serial); assert(actor.Active==true and actor.Epoch==serial and actor.bReplicates==false,"Practice input helper rejected its scope")
        revalidate()
        assert(record and record.address==actor:GetAddress() and record.epoch==serial,"Practice input helper retired during configuration")
        record.configured=true
    end)
    if not ok then pcall(M.stop); error(problem) end
    return true
end
function M.start(ctx)
    assert(not starting,"Practice input creation is already in progress")
    starting=true
    local ok,result=pcall(start,ctx)
    starting=false
    if not ok then error(result) end
    return result
end
function M.status()
    local out={active=record~=nil,capturing=capturing~=nil,captureGeneration=captureGeneration,bindings={},
        preparation=prepared and "ready" or preparationAttempted and "failed" or "pending"}
    for k,v in pairs(counts) do out[k]=v end
    for i,b in ipairs(bindings or {}) do out.bindings[ACTIONS[i]]=copy(b) end
    return out
end
function M.init(p)
    assert(not initialized,"Practice hotkeys already initialized"); provider=p
    -- Init runs on the Lua loader thread. Even key validation invokes a native
    -- UFunction, so keep all reflected work in the existing game-thread pump.
    RESERVED.F6=p.diagnostics==true
    savedConfig=readConfig(); bindings=defaultBindings()
    initialized=true
    RegisterCustomEvent("OSPlus_HotkeyPressed",function(self,k,epoch)
        local ok,problem=pcall(pressed,unwrap(self),unwrap(k),unwrap(epoch)); if not ok then report(problem) end
    end)
    RegisterCustomEvent("OSPlus_BindingRequested",function(self,index,value)
        local ok,problem=pcall(selectionRequested,unwrap(self),unwrap(index),unwrap(value)); if not ok then report(problem); pcall(publish,label("Could not change this shortcut.","Não foi possível alterar este atalho."),unwrap(index)) end
    end)
    RegisterCustomEvent("OSPlus_BindingCapture",function(self,index,selecting)
        local widget=widgetFor(); if not same(widget,unwrap(self)) then return end
        local which=unwrap(index)
        if type(which)~="number" or which%1~=0 or which<1 or which>#ACTIONS then return end
        if unwrap(selecting)==true then
            setCapture(which)
            widget:OSPlus_SetStatus("",0)
        elseif capturing==which then setCapture(nil) end
    end)
end
function M.prepare()
    assert(initialized,"Practice hotkeys not initialized")
    if preparationAttempted then return prepared end
    local world,pc=localContext()
    if not world or not pc then return false end
    preparationAttempted=true
    local ok,problem=pcall(function()
        local useDefault=true
        if savedConfig~=nil then
            local parsed,missing=parse(savedConfig)
            if parsed then bindings,useDefault=parsed,missing
            else report("Saved shortcut file is invalid; preserved without overwriting") end
        end
        if useDefault then defaultControls(pc) end
        savedConfig=nil
        retainHelperClasses(world,pc)
        loadClass(NATIVE)
        -- On pinned UE4SS 265115c0, non-native Blueprint hooks run from the
        -- ProcessLocalScriptFunction/ProcessInternal POST callbacks. There is
        -- no separate Lua post callback for these functions. Native rows have
        -- finished rebuilding when attach repairs our section's final position.
        RegisterHook(NATIVE..":InitializeKeyBindings",function(self)
            local attached,why=pcall(M.attach,unwrap(self)); if not attached then report(why) end
        end)
        -- One startup recovery scan for the pooled settings page. Native rebuild
        -- callbacks own later attachment, with no idle or per-press discovery.
        for _,panel in ipairs(FindAllOf("WBP_Settings_PCKeyboard_C") or {}) do
            local attached,why=pcall(M.attach,panel); if not attached then report(why) end
        end
        prepared=true
    end)
    savedConfig=nil
    if not ok then report(problem) end
    return prepared
end
return M
