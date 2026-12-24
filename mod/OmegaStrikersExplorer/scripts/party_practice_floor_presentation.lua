-- Settle the authored floor presentation omitted by fixed-terrain Practice.
-- RGM's temporary floor is hidden at the end of its phase-12 reveal. Clarion's
-- floor colors/fades are client-only in SetupTransition and its 2.5s timeline.
-- The same timeline's finish enables the selected tag's direct Niagara components.
-- Source: terrain-r32/floors/extraction-receipt.json. No phase/gameplay replay.
local H=require("UEHelpers")
local M={}
local ART="/Game/Prometheus/Maps/EnvironmentArt/Arenas/"
local MPC=ART.."ClarionCorp/MPC_ClarionCorp_Transitions.MPC_ClarionCorp_Transitions"
local SPAWN=ART.."Commons/BP_Arena_VisualMaster.BP_Arena_VisualMaster_C:SpawnArena"
local RGM={
    GTD_AboutFaceXL={terrain="MapAboutFaceXL",master="BP_Arena_RGM_AboutFaces_Master",lod="BP_Arena_RGM_Finii_AboutFace"},
    GTD_BackToBackXL={terrain="MapBackToBackXL",master="BP_Arena_RGM_BackToBack_Master",lod="BP_Arena_RGM_Finii_BackToBack"},
    GTD_CornerGoalXL={terrain="MapCornerGoalXL",master="BP_Arena_RGM_CornerGoal_Master",lod="BP_Arena_RGM_Finii_CornerGoal"},
    GTD_FlippedXL={terrain="MapFlippedXL",master="BP_Arena_RGM_Flipped_Master",lod="BP_Arena_RGM_Finii_Flipped"},
}
-- Exact shipping child-CDO values. Native component APIs below avoid caching
-- properties from short-lived arena Blueprint classes across full map travel.
local CLARION={
    Expanse={a={R=0.0295570008456707,G=0.0295570008456707,B=0.021219000220298767,A=1},b={R=0.01600000075995922,G=0.01600000075995922,B=0.011486000381410122,A=1}},
    Maelstrom={a={R=0.03688900172710419,G=0.01680699922144413,B=0.149959996342659,A=1},b={R=0.02092600055038929,G=0.009534000419080257,B=0.08506900072097778,A=1}},
    Obscura={a={R=0.01680699922144413,G=0.020289000123739243,B=0.2422810047864914,A=1},b={R=0.010719000361859798,G=0.012938999570906162,B=0.15451399981975555,A=1}},
    Thunderstruck={a={R=0.0015180000336840749,G=0.03688900172710419,B=0.26225098967552185,A=1},b={R=0.0009350000182166696,G=0.022710999473929405,B=0.16145800054073334,A=1}},
    Xeno={a={R=0.03688900172710419,G=0.0262410007417202,B=0.04518600180745125,A=1},b={R=0.024095000699162483,G=0.017139999195933342,B=0.029513999819755554,A=1}},
}
local active,hookInstalled,hookAttempted
local function text(v)return type(v)=="string"and v or v:ToString()end
local function unwrap(v)
    if type(v)=="userdata"then local ok,x=pcall(function()return v:get()end);if ok then return x end end
    return v
end
local function bp(folder,name)return "BlueprintGeneratedClass "..ART..folder.."/"..name.."."..name.."_C"end
function M.new(provider,revision)
    assert(type(provider)=="function"and type(revision)=="number","Floor provider unavailable")
    local nativeValid=assert(StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid"))
    local function valid(o)return o~=nil and o:IsValid()and nativeValid(H.GetKismetSystemLibrary(),o)==true end
    local function ident(o)return {address=o:GetAddress(),name=o:GetFullName()}end
    local function same(o,i)return i and valid(o)and o:GetAddress()==i.address and o:GetFullName()==i.name end
    local function equal(a,b)return valid(a)and valid(b)and a:GetAddress()==b:GetAddress()and a:GetFullName()==b:GetFullName()end
    local function actorWorld(a,w)
        if not valid(a)or a:IsActorBeingDestroyed()then return false end
        local l=a:GetLevel();return valid(l)and equal(l.OwningWorld,w)
    end
    local self={prepared=false,stopped=false,failed=false,errors=0,rgmWrites=0,clarionWrites=0,meshWrites=0,qualityChanges=0,
        niagaraAttempts=0,niagaraActivated=0,niagaraShown=0}
    local receipt,busy,row,kind,variant,terrainID,rendered
    local niagaraReceipts={} -- Scalar identities only; native map teardown owns the components.
    local function current()
        local w,pc,gm,gs,rev=provider()
        assert(not self.stopped and rev==revision and valid(w)and valid(pc)and valid(gs)
            and actorWorld(pc,w)and actorWorld(gs,w)and equal(w.GameState,gs)
            and pc:IsLocalController()and pc:IsInPracticeGameMode()and gs.CurrentMatchPhase==5,
            "Floor presentation requires current admitted Practice")
        local host=pc:HasAuthority();local driver=w.NetDriver
        assert(valid(driver)and gs:HasAuthority()==host and ((host and not valid(driver.ServerConnection)
            and valid(gm)and actorWorld(gm,w)and gm:HasAuthority()and gm:GetClass():GetFName():ToString()=="GameMode_Practice_C")
            or(not host and valid(driver.ServerConnection)and not valid(gm))),"Floor role changed")
        assert(gs:GetClass():GetFName():ToString()=="GameState_Tutorial_C","Floor GameState changed")
        local t=gs.CurrentTerrainData;assert(valid(t),"Floor terrain unavailable")
        local tid=t:GetFName():ToString();local r=RGM[tid];local v=tid:match("^GTD_ClarionCorpProject(.+)$")
        local k=r and "rgm"or(v and CLARION[v]and"clarion"or nil)
        local expected=k=="rgm"and"GameMapRGM"or k=="clarion"and"GameMapClarionCorp"or nil
        if not k then return w,pc,gs,nil end
        assert(w:GetFName():ToString()==expected,"Floor wrapper differs from selected terrain")
        local streamID=r and r.terrain or("MapClarionCorpProject"..v)
        assert(text(t.StreamingId)==streamID,"Floor terrain stream changed")
        local stream=H.GetGameplayStatics():GetStreamingLevel(w,t.StreamingId)
        assert(valid(stream)and stream:IsLevelLoaded()and stream:IsLevelVisible()and not stream:IsStreamingStatePending(),"Floor terrain not visible")
        local level=stream:GetLoadedLevel();assert(valid(level)and equal(level.OwningWorld,w),"Floor level belongs to another world")
        local now={world=ident(w),pc=ident(pc),gs=ident(gs),driver=ident(driver),terrain=ident(t),level=ident(level),host=host}
        if receipt then
            for _,key in ipairs({"world","pc","gs","driver","terrain","level"})do assert(same(({world=w,pc=pc,gs=gs,driver=driver,terrain=t,level=level})[key],receipt[key]),"Floor "..key.." changed")end
            assert(host==receipt.host,"Floor local role changed")
        end
        local nw,np,_,ng,nr=provider()
        assert(nr==revision and equal(nw,w)and equal(np,pc)and equal(ng,gs)and not self.stopped,"Floor context changed during read")
        return w,pc,gs,k,level,now,r,v,tid
    end
    local function inLevel(a,w,l)return actorWorld(a,w)and equal(a:GetLevel(),l)end
    local function components(a,class,script)
        local nativeClass=assert(StaticFindObject("/Script/"..(script or "Engine").."."..class))
        assert(valid(nativeClass),"Floor native component class unavailable")
        local list=a:K2_GetComponentsByClass(nativeClass)
        assert(type(list)=="table"and #list<=64,"Floor component result is not a bounded copied array")
        return list,nativeClass
    end
    local function component(c,a,w)
        return valid(c)and equal(c:GetOwner(),a)and equal(c:GetWorld(),w)
    end
    local function rgm(w,level)
        local found={}
        for _,raw in ipairs(FindAllOf(row.lod.."_C")or{})do
            local a=unwrap(raw)
            if actorWorld(a,w)then
                assert(valid(a:GetClass())and a:GetClass():GetFullName()==bp("RGM_Finii",row.lod),"Unexpected RGM floor class")
                local owner=a:GetOwner()
                if inLevel(owner,w,level)then
                    assert(owner:GetClass():GetFullName()==bp("RGM_Finii",row.master),"RGM floor owner differs from selected terrain")
                    found[#found+1]={actor=a,owner=owner};assert(#found<=1,"Ambiguous RGM floor actor")
                end
            end
        end
        if #found==0 then return false end -- existing arena admission owns bounded readiness retry
        local a,owner=found[1].actor,found[1].owner;local aid,oid=ident(a),ident(owner)
        local target
        for _,raw in ipairs(components(a,"SceneComponent"))do
            local c=unwrap(raw)
            if valid(c)and c:GetFName():ToString()=="DefaultFloor"then assert(not target,"Duplicate RGM temporary floor");target=c end
        end
        assert(target and component(target,a,w)and target:GetClass():GetFName():ToString()=="SceneComponent","Authored RGM temporary floor unavailable")
        local cid=ident(target)
        local function check()
            current();assert(same(a,aid)and same(owner,oid)and equal(a:GetOwner(),owner)and inLevel(owner,w,level)
                and same(target,cid)and component(target,a,w),"RGM floor changed before write")
        end
        check()
        if rendered and rendered.address==cid.address and rendered.name==cid.name then return true end
        -- Exact terminal sink of all four native reveal timelines. It affects
        -- the SceneComponent's decorative children, never collision or scale.
        target:SetHiddenInGame(true,true);self.rgmWrites=self.rgmWrites+1
        check();assert(target.bHiddenInGame==true,"RGM temporary floor did not hide")
        rendered=cid;return true
    end
    local function clarion(w,level)
        local name="BP_ClarionCorp_Transition"..variant;local transition
        for _,raw in ipairs(FindAllOf(name.."_C")or{})do
            local a=unwrap(raw)
            if inLevel(a,w,level)then
                assert(a:GetClass():GetFullName()==bp("ClarionCorp",name)and a:HasAuthority(),"Clarion transition class or role mismatch")
                assert(not transition,"Ambiguous Clarion transition actor");transition=a
            end
        end
        if not transition then return false end
        local transitionID=ident(transition);local library=StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
        local mpc=StaticFindObject(MPC)
        assert(valid(library)and valid(mpc)and mpc:GetFullName()=="MaterialParameterCollection "..MPC,"Clarion authored material collection unavailable")
        local mpcID=ident(mpc);local plans,visuals={},{};local selected=0
        local scenery=H.GetGameplayStatics():GetStreamingLevel(w,H.FindOrAddFName("Arena_ClarionCorp"))
        assert(valid(scenery)and scenery:IsLevelLoaded()and scenery:IsLevelVisible()and not scenery:IsStreamingStatePending(),"Clarion scenery not visible")
        local sceneLevel=scenery:GetLoadedLevel();assert(valid(sceneLevel)and equal(sceneLevel.OwningWorld,w),"Clarion scenery world changed")
        local sceneID=ident(sceneLevel)
        local function allowed(a)return actorWorld(a,w)and(equal(a:GetLevel(),level)or equal(a:GetLevel(),sceneLevel))end
        for _,tag in ipairs({"ClarionCorpTerrain",variant})do
            local list={};H.GetGameplayStatics():GetAllActorsWithTag(w,H.FindOrAddFName(tag),list)
            assert(#list<=128,"Unbounded Clarion terrain decoration")
            for _,raw in ipairs(list)do
                local a=unwrap(raw)
                if allowed(a)then
                    assert(a:ActorHasTag(H.FindOrAddFName(tag)),"Clarion decoration tag changed")
                    if tag==variant then selected=selected+1 end
                    for _,cr in ipairs(components(a,"MeshComponent"))do
                        local c=unwrap(cr);assert(component(c,a,w),"Clarion mesh owner changed")
                        plans[tostring(c:GetAddress()).."|"..c:GetFullName()]={actor=a,aid=ident(a),component=c,cid=ident(c),tag=tag,value=tag==variant and 0 or 1}
                    end
                    if tag==variant then
                        local list,nativeClass=components(a,"NiagaraComponent","Niagara")
                        for _,cr in ipairs(list)do
                            local c=unwrap(cr)
                            assert(component(c,a,w)and c:IsA(nativeClass),"Clarion Niagara owner or native class changed")
                            local asset=c:GetAsset()
                            local assetID=false
                            if asset and asset:IsValid()then
                                assert(valid(asset)and asset:GetClass():GetFullName()=="Class /Script/Niagara.NiagaraSystem",
                                    "Clarion authored Niagara system unavailable")
                                assetID=ident(asset)
                            end
                            visuals[tostring(c:GetAddress()).."|"..c:GetFullName()]={actor=a,aid=ident(a),
                                actorClass=ident(a:GetClass()),component=c,cid=ident(c),asset=assetID}
                        end
                    end
                end
            end
        end
        assert(selected>0,"Selected Clarion terrain decorations unavailable")
        local function check()
            current();assert(same(transition,transitionID)and inLevel(transition,w,level)and same(mpc,mpcID)
                and same(sceneLevel,sceneID)and scenery:IsLevelLoaded()and scenery:IsLevelVisible()
                and not scenery:IsStreamingStatePending()and equal(scenery:GetLoadedLevel(),sceneLevel),"Clarion floor changed before write")
        end
        local count=0;for _ in pairs(plans)do count=count+1 end;assert(count<=256,"Unbounded Clarion floor components")
        local visualCount=0;for _ in pairs(visuals)do visualCount=visualCount+1 end
        assert(visualCount<=256,"Unbounded Clarion transition Niagara components")
        for _,p in pairs(plans)do
            check();assert(same(p.actor,p.aid)and allowed(p.actor)and p.actor:ActorHasTag(H.FindOrAddFName(p.tag))
                and same(p.component,p.cid)and component(p.component,p.actor,w),"Clarion floor mesh changed before write")
            p.component:SetScalarParameterValueOnMaterials(H.FindOrAddFName("FadeToOut"),p.value);self.meshWrites=self.meshWrites+1;check()
        end
        for _,suffix in ipairs({"A","B"})do
            check();local color=CLARION[variant][suffix=="A"and"a"or"b"]
            library:SetVectorParameterValue(w,mpc,H.FindOrAddFName("InFloorValue"..suffix),{R=color.R,G=color.G,B=color.B,A=color.A})
            self.clarionWrites=self.clarionWrites+1;check()
        end
        -- The native Wave curve terminates at exactly 1 after 2.5 seconds.
        check();library:SetScalarParameterValue(w,mpc,H.FindOrAddFName("In"),1);self.clarionWrites=self.clarionWrites+1;check()
        local function checkVisual(p)
            check()
            local nativeClass=StaticFindObject("/Script/Niagara.NiagaraComponent")
            assert(same(p.actor,p.aid)and same(p.actor:GetClass(),p.actorClass)and allowed(p.actor)
                and p.actor:ActorHasTag(H.FindOrAddFName(variant))and same(p.component,p.cid)
                and component(p.component,p.actor,w)and valid(nativeClass)and p.component:IsA(nativeClass),
                "Clarion transition Niagara changed before write")
            local asset=p.component:GetAsset()
            -- Native ActivateInternal permits a null system; preserve that
            -- no-op while rejecting replacement or pending-kill live assets.
            assert((p.asset==false and(not asset or not asset:IsValid()))or(p.asset~=false and same(asset,p.asset)),
                "Clarion transition Niagara system changed before write")
            check()
        end
        for key,p in pairs(visuals)do
            checkVisual(p)
            assert(not niagaraReceipts[key],"Clarion Niagara activation already attempted; not replayed")
            niagaraReceipts[key]={actor=p.aid,component=p.cid,asset=p.asset,returned=false}
            self.niagaraAttempts=self.niagaraAttempts+1
            -- Exact Timeline__FinishedFunc tail (2244 -> 1205/1420), not a
            -- collision burst replay. Only native APIs are accessed: no field
            -- cache or retained wrapper from a short-lived arena Blueprint.
            p.component:SetActive(true,true)
            checkVisual(p);self.niagaraActivated=self.niagaraActivated+1
            p.component:SetHiddenInGame(false,false)
            checkVisual(p);assert(p.component.bHiddenInGame==false,"Clarion Niagara did not unhide")
            niagaraReceipts[key].returned=true;self.niagaraShown=self.niagaraShown+1
        end
        return true
    end
    function self:prepare()
        assert(not self.stopped and not busy and not self.failed,"Floor preparation unavailable or reentered")
        if self.prepared then return true end
        busy=true
        local ok,result=pcall(function()
            local w,pc,_,k,level,now,r,v,tid=current()
            if not k then self.prepared=true;return true end
            receipt=receipt or now;row,kind,variant,terrainID=r,k,v,tid
            if kind=="clarion"and not pc:HasAuthority()then self.prepared=true;self.nativeGuest=true;return true end
            local done=kind=="rgm"and rgm(w,level)or(kind=="clarion"and clarion(w,level))
            if not done then return false end
            current();self.prepared=true
            if kind=="rgm"then
                active=self
                if not hookInstalled then
                    assert(not hookAttempted,"Uncertain arena spawn hook; restart required")
                    local fn=StaticFindObject(SPAWN);assert(valid(fn),"Native arena spawn hook unavailable")
                    hookAttempted=true
                    RegisterHook(SPAWN,function(value)
                        if active then active:onArenaSpawn(unwrap(value))end
                    end)
                    hookInstalled=true
                end
                current()
            end
            return true
        end)
        busy=false
        if not ok then self.failed=true;self.errors=self.errors+1;self.lastError=tostring(result);error(result)end
        return result
    end
    function self:onArenaSpawn(master)
        if self.stopped or self.failed or busy or kind~="rgm"or not valid(master)
            or master:GetClass():GetFullName()~=bp("RGM_Finii",row.master)then return end
        local ok,err=pcall(function()
            local w,_,_,_,level=current();if not inLevel(master,w,level)then return end
            self.prepared=false;self.qualityChanges=self.qualityChanges+1;self:prepare()
        end)
        if not ok and not self.failed then self.failed=true;self.errors=self.errors+1;self.lastError=tostring(err)end
    end
    function self:stop()
        self.stopped=true;if active==self then active=nil end
        -- These are native completed presentation states on map-owned actors.
        -- No component/timer is created; level teardown owns their lifetime.
        return true
    end
    function self:status()
        return {prepared=self.prepared,stopped=self.stopped,failed=self.failed,errors=self.errors,lastError=self.lastError,
            terrain=terrainID,nativeGuest=self.nativeGuest==true,rgmWrites=self.rgmWrites,clarionWrites=self.clarionWrites,
            meshWrites=self.meshWrites,qualityChanges=self.qualityChanges,niagaraAttempts=self.niagaraAttempts,
            niagaraActivated=self.niagaraActivated,niagaraShown=self.niagaraShown}
    end
    return self
end
return M
