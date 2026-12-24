-- Development-only session effects adapter: UE 5.1.0 / UE4SS 265115c0.
-- SOURCE PREPARATION ONLY. Requiring this file installs no hooks or effects.
--
-- Contract (synchronous game-thread calls only):
--   start(getContext, {markers=false, localNiagara=false, onFailure=nil,
--     preserveReplicationHost=false}) -> ok, errorOrNil
--     getContext() must return the session's currently admitted world, PC, GM,
--     GS, or raise when admission is lost. The session owns matchmaking,
--     travel, readiness and keeper initialization. Provider/callback closures
--     must not capture UObject wrappers. start configures one exact-world BP.
--     Stop an active entry before calling start again; repeated start does not
--     reconfigure a running helper or silently change its cosmetic options.
--   stop(reason) -> stoppedOrWorldGone, errorOrNil
--     Disarms all Lua callbacks before attempting native BP Stop. Safe to
--     repeat. Call before travel; Stop can still work after admission expires.
--   status() -> fresh table of primitive diagnostic values only.
--
-- No pawn is retained: callbacks reacquire the current pawn, permitting native
-- character changes/respawn. Previous-pawn projectiles are skipped. A failed
-- control cannot restart in that same world/controller; return/re-enter first.
-- Deduplication retains at most 256 primitive actor identities. The BP's native
-- empty-array guard remains the final duplicate defense after ring eviction.
--
-- BP owns renderer, Niagara components, typed following array and native managed
-- lifetime. Lua passes actor/PS/id/rotation/scale and reads scalar receipts.
-- The two authored scale callbacks also borrow the typed component receipt,
-- verify native managed-array membership, then retain only its primitive ID.
-- No role/authority writes, gameplay changes, idle polling or
-- following-effect post-hook. A scoped Character_Base OnDeath POST restores
-- only the stock knockout VFX/audio, using original POD event arguments.
-- PlayerState_Game TryPlayLevelUpFX POST similarly restores its authored
-- milestone cosmetics; progression, unlocks and level notifications run once.
-- Markers and shared local Niagara routing are separate opt-in PRE
-- parameter changes. Both preserve the native payload apart from enum 1 -> 0.
-- Explicit preserveReplicationHost requires distinct admitted host context and
-- copied helper. It rejects both parameter rewrites; only established local
-- cosmetic/following callbacks are reused while native replication continues.
--
-- Remaining runtime gates: shared local Niagara routing; managed lifetime and
-- spatial following; Volley; current-pawn switching/respawn; repeat entry,
-- stop/travel; optional markers; combined movement/UI/effects soak. UE4SS PRE
-- dispatch/member lookup remains and the earlier crash cause is not resolved.
local H = require("UEHelpers")
-- The standalone install has no party context module. An installed context
-- provides separate single-player and presentation-only host admission methods.
local hasAdapterContext, adapterContext = pcall(require, "practice_adapter_context")
if not hasAdapterContext then adapterContext = nil end
local hasActorAudio, actorAudioModule = pcall(require, "local_practice_actor_audio")
if not hasActorAudio then actorAudioModule = nil end
local actorAudio
local hasCreationEffects, creationEffectsModule = pcall(require, "local_practice_creation_effects")
if not hasCreationEffects then creationEffectsModule = nil end
local creationEffects
local M = {}

local HELPER = "/Game/Mods/OSPlusDebugPracticeEffects/ModActor.ModActor_C"
local HOST_HELPER = "/Game/Mods/OSPlusPartyPracticeEffects/ModActor.ModActor_C"
local OWNER_HOOK = "/Script/Prometheus.PMPredictedActor:GetOwnerPlayerState"
local MARKER_HOOK = "/Script/Prometheus.PMGameplayStatics:SpawnHitIndicator"
local NIAGARA_ID_HOOK = "/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId"
local NIAGARA_TEMPLATE_HOOK = "/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystem"
local CHARACTER_BASE = "/Game/Prometheus/Blueprints/Core/Character_Base.Character_Base_C"
local DEATH_HOOK = CHARACTER_BASE .. ":OnDeath"
local KNOCKOUT_VFX = "/Game/Prometheus/Commons/VFX/KnockOut/NS_VFX_KnockOut.NS_VFX_KnockOut"
local KNOCKOUT_AUDIO = "/Game/WwiseAudio/Events/sfx/sfx_cha/sfx_cha_generic/sfx_cha_generic_knockout/"
local PLAYER_STATE_GAME = "/Game/Prometheus/Blueprints/Core/PlayerState_Game.PlayerState_Game_C"
local LEVEL_UP_HOOK = PLAYER_STATE_GAME .. ":TryPlayLevelUpFX"
local LEVEL_UP_VFX = "/Game/Prometheus/Commons/VFX/LevelUp/NS_VFX_LevelUp.NS_VFX_LevelUp"
local LEVEL_UP_AUDIO = "/Game/WwiseAudio/Events/sfx/sfx_cha/sfx_cha_generic/sfx_cha_generic_levelUp.sfx_cha_generic_levelUp"
local SLOW_AREA = "/Game/Prometheus/Characters/NimbleBlaster/Abilities/SlowBomb/HV_SlowArea.HV_SlowArea_C"
local SLOW_AREA_CHILD = "/Game/Prometheus/Characters/NimbleBlaster/Abilities/SlowBomb/HV_SlowArea_Child.HV_SlowArea_Child_C"
local SLOW_AREA_COLOR_HOOK = SLOW_AREA .. ":SetTeamColor"
local SLOW_AREA_MATERIAL = "/Game/Prometheus/Materials/Shared/M_Circle_TransparentIndicator.M_Circle_TransparentIndicator"
local SLAM_WALL = "/Game/Prometheus/Characters/StalwartProtector/Abilities/BarrageWall/HV_SlamWall.HV_SlamWall_C"
local SLAM_WALL_HOOK = SLAM_WALL .. ":ReceiveBeginPlay"
local MAX_IDENTITIES = 256
local MAX_ROSTER = 12 -- Same bound as Practice controls, including six bots and guests.
local vyce = {
    projectile="/Game/Prometheus/Characters/RockOni/Abilities/Secondary/Proj_Thunderstruck.Proj_Thunderstruck_C",
    marker="/Game/Prometheus/Characters/Healer/Abilities/Special/A_HealDashTeleporMarker.A_HealDashTeleporMarker_C",
    character="/Game/Prometheus/Characters/RockOni/C_RockOni.C_RockOni_C",
    markerOwners={
        ["/Game/Prometheus/Characters/RockOni/C_RockOni.C_RockOni_C"]="ThunderstruckBlinkMarkerInstance",
        ["/Game/Prometheus/Characters/Healer/C_Healer.C_Healer_C"]="BlinkMarkerInstance",
    },
}
local oniChain = {
    base="/Game/Prometheus/Characters/SharedOni/Abilities/Proj_OniChainAttack_Base.Proj_OniChainAttack_Base_C",
    classes={
        ["/Game/Prometheus/Characters/EDMOni/Abilities/Primary/Proj_EDMOniChainLightning.Proj_EDMOniChainLightning_C"]=true,
        ["/Game/Prometheus/Characters/RockOni/Abilities/Primary/Proj_RockOniChainLightning.Proj_RockOniChainLightning_C"]=true,
    },
}
local specs = {
    HV_Sphere_Strike_C = {
        path="/Game/Prometheus/Blueprints/Gameplay/HV_Sphere_Strike.HV_Sphere_Strike_C", id="Strike"},
    -- These classes execute the inherited sphere BeginPlay (Zentaro directly,
    -- X through its explicit parent call), including the same Strike recipe.
    HV_Sphere_Strike_FlashySwordsman_C = {
        path="/Game/Prometheus/Blueprints/Gameplay/HV_Sphere_Strike_FlashySwordsman.HV_Sphere_Strike_FlashySwordsman_C", id="Strike"},
    HV_XBrawl_Sphere_Strike_C = {
        path="/Game/Prometheus/Blueprints/Gameplay/HV_XBrawl_Sphere_Strike.HV_XBrawl_Sphere_Strike_C", id="Strike"},
    Proj_Volley_C = {
        path="/Game/Prometheus/Characters/TempoSniper/Abilities/Volley/Proj_Volley.Proj_Volley_C", id="VolleyProjectile"},
    Proj_BarrageWall_C = {
        path="/Game/Prometheus/Characters/StalwartProtector/Abilities/BarrageWall/Proj_BarrageWall.Proj_BarrageWall_C", id="WallProjectile"},
    Proj_HomingMissile_C = {
        path="/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/HomingMissile/Proj_HomingMissile.Proj_HomingMissile_C", id="HomingMissileProj"},
    Proj_BigRocket_C = {
        path="/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/BigRocket/Proj_BigRocket.Proj_BigRocket_C", id="BigRocketProj"},
    Proj_Thunderstruck_C = {
        path="/Game/Prometheus/Characters/RockOni/Abilities/Secondary/Proj_Thunderstruck.Proj_Thunderstruck_C", id="BigRocketProj"},
    Proj_BigBlast_C = {
        path="/Game/Prometheus/Characters/SpeedySkirmisher/Abilities/BigBlast/Proj_BigBlast.Proj_BigBlast_C", id="BigBlastProj"},
    Proj_Blast_C = {
        path="/Game/Prometheus/Characters/SpeedySkirmisher/Abilities/Blast/Proj_Blast.Proj_Blast_C", id="BlastProj", field="NiagaraID"},
    Proj_RockOniChainLightning_C = {
        path="/Game/Prometheus/Characters/RockOni/Abilities/Primary/Proj_RockOniChainLightning.Proj_RockOniChainLightning_C", id="PrimaryProj"},
    Proj_EDMOniChainLightning_C = {
        path="/Game/Prometheus/Characters/EDMOni/Abilities/Primary/Proj_EDMOniChainLightning.Proj_EDMOniChainLightning_C", id="SonicBoomProj"},
    HV_Clever_Summoner_Sphere_Strike_C = {
        path="/Game/Prometheus/Blueprints/Gameplay/HV_Clever_Summoner_Sphere_Strike.HV_Clever_Summoner_Sphere_Strike_C", id="Strike"},
    HV_Box_Strike_C = {
        path="/Game/Prometheus/Characters/UmbrellaUser/Abilities/Strike_Umbrella_Closed/HV_Box_Strike.HV_Box_Strike_C", id="Strike", beginEvent=true},
    Proj_StrikeProjectile_C = {
        path="/Game/Prometheus/Characters/FlashySwordsman/Abilities/EnergyStrike/Proj_StrikeProjectile.Proj_StrikeProjectile_C", id="StrikePassive"},
    Proj_CrystalCannon_C = {
        path="/Game/Prometheus/Characters/MagicalPlaymaker/Abilities/CrystalCannon/Proj_CrystalCannon.Proj_CrystalCannon_C",
        id="CannonProj", scaleEvent="OnRep_ModifiedArea", scaleKind="cannon", beginEvent=true},
    Proj_PowerOrb_C = {
        path="/Game/Prometheus/Characters/MagicalPlaymaker/Abilities/PowerOrb/Proj_PowerOrb.Proj_PowerOrb_C",
        id="PowerOrbProjectile", scaleEvent="OnRep_CurrentScale", scaleKind="orb", beginEvent=true},
}
local ownerHookAttempted, ownerHookReady, markerHookAttempted, markerHookReady = false, false, false, false
local niagaraIdHookAttempted, niagaraIdHookReady = false, false
local niagaraTemplateHookAttempted, niagaraTemplateHookReady = false, false
local deathHookAttempted, deathHookReady, deathBusy = false, false, false
local levelUpHookAttempted, levelUpHookReady, levelUpBusy = false, false, false
local slowAreaHookAttempted, slowAreaHookReady, slowAreaBusy = false, false, false
local slamWallHookAttempted, slamWallHookReady, slamWallBusy = false, false, false
-- Exact shipping cosmetic slices. Continuous visual interpolation stays in a
-- short-lived stock Blueprint actor, never a Lua tick or world inventory.
local visualRecipes = {
    {key="core_flip_activation",path="/Game/Prometheus/Blueprints/Gameplay/HV_Sphere_Dribble.HV_Sphere_Dribble_C"},
    {key="nao_healdash",path="/Game/Prometheus/Characters/Healer/Abilities/Special/HV_BlindingAegisHealerStun.HV_BlindingAegisHealerStun_C"},
    {key="nao_hover",path="/Game/Prometheus/Characters/Healer/Abilities/Primary/HV_GrowingBomb.HV_GrowingBomb_C",
        motionTarget="SM_Healer_Default_Props",motionValue="DroneCicle",driverMethod="ConfigureDroneHover"},
    {key="dubu_landing",path="/Game/Prometheus/Blueprints/Gameplay/HV_BellyFlop.HV_BellyFlop_C"},
    {key="dubu_log_roll",path="/Game/Prometheus/Characters/StalwartProtector/Abilities/Flay/Proj_Flay.Proj_Flay_C",
        motionTarget="LogMeshVisual",motionValue="RotationSpeed",driverMethod="ConfigureVelocityRoll",
        -- Source-reviewed data-only skins inherit this same BeginPlay body.
        derived={
            ["/Game/Prometheus/Characters/StalwartProtector/Abilities/Flay/Proj_Flay_Ghost.Proj_Flay_Ghost_C"]=true,
            ["/Game/Prometheus/Characters/StalwartProtector/Abilities/Flay/Proj_Flay_Ludwig.Proj_Flay_Ludwig_C"]=true,
            ["/Game/Prometheus/Characters/StalwartProtector/Abilities/Flay/Proj_Flay_SummerSplash.Proj_Flay_SummerSplash_C"]=true,
            ["/Game/Prometheus/Characters/StalwartProtector/Abilities/Flay/Proj_Flay_WhiteTiger.Proj_Flay_WhiteTiger_C"]=true,
        }},
    -- The authoritative channel body spawns this HV before applying its size
    -- buff. Its POST has both the final parent scale and exact ActiveHitVolume;
    -- spawning at HV BeginPlay inherited that later growth and buried the rim.
    {key="mako_drumroll",path="/Game/Prometheus/Characters/DrumOni/Abilities/Secondary/GA_DrumRoll.GA_DrumRoll_C",
        kind="ability",event="OnChannelingStarted",attachedTail=true,
        attachedActorPath="/Game/Prometheus/Characters/DrumOni/Abilities/Secondary/HV_DrumRollActive.HV_DrumRollActive_C"},
    {key="octavia_bassdrop",path="/Game/Prometheus/Characters/EDMOni/Abilities/Special/HV_BassDropAttached.HV_BassDropAttached_C",attachedTail=true},
    {key="octavia_bassdrop_charge",path="/Game/Prometheus/Characters/EDMOni/Abilities/Special/HV_BassDropHead.HV_BassDropHead_C"},
    {key="juno_friends_impact",path="/Game/Prometheus/Characters/CleverSummoner/Abilities/Friends/Proj_Friends.Proj_Friends_C",
        projectileImpact=true,derived={
            ["/Game/Prometheus/Characters/CleverSummoner/Abilities/Friends/Proj_Friends_SummerSplash.Proj_Friends_SummerSplash_C"]=true,
            ["/Game/Prometheus/Characters/CleverSummoner/Cafe/Abilities/Proj_Friends_Child_Cafe.Proj_Friends_Child_Cafe_C"]=true}},
    {key="luna_rocket_impact",path="/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/BigRocket/Proj_BigRocket.Proj_BigRocket_C",projectileImpact=true},
    {key="aimi_orb_impact",path="/Game/Prometheus/Characters/MagicalPlaymaker/Abilities/PowerOrb/Proj_PowerOrb.Proj_PowerOrb_C",projectileImpact=true},
    {key="rasmus_lasso",path="/Game/Prometheus/Characters/WhipFighter/Abilities/Lasso/Proj_Lasso.Proj_Lasso_C"},
    {key="kazan_sting",path="/Game/Prometheus/Characters/UmbrellaUser/Abilities/FloatSting/HV_Sting.HV_Sting_C",attachedTail=true},
    {key="kazan_strike_indicator",path="/Game/Prometheus/Characters/UmbrellaUser/Abilities/Strike_Umbrella_Closed/HV_Box_Strike.HV_Box_Strike_C",
        event="ForceInitialOffset_Multicast"},
    {key="asher_beam",path="/Game/Prometheus/Characters/Shieldz/Abilities/Beam/HV_ArcBeam.HV_ArcBeam_C"},
    {key="asher_creation",path="/Game/Prometheus/Characters/Shieldz/Abilities/Pathcarver/Proj_Pathcarver_Arrow.Proj_Pathcarver_Arrow_C",
        event="DoAllCreationChanges"},
    {key="x_brawl_state",path="/Game/Prometheus/Characters/HulkingBeast/C_HulkingBeast.C_HulkingBeast_C",
        event="OnRep_XBrawlVFXState",kind="character",perEvent=true,refreshReady=true},
    {key="rune_arrow",path="/Game/Prometheus/Characters/ManipulatingMastermind/C_ManipulatingMastermind.C_ManipulatingMastermind_C",
        event="SetupArrowVFX",kind="character",perEvent=true,refreshReady=true},
    {key="kazan_form",path="/Game/Prometheus/Characters/UmbrellaUser/C_UmbrellaUser.C_UmbrellaUser_C",
        event="OnRep_IsFormOpen",kind="character",perEvent=true},
    {key="atlas_arena_radius",path="/Game/Prometheus/Maps/GameMap/LevelActors/HV_ProjectExpanseHalo.HV_ProjectExpanseHalo_C",
        event="OnRep_CurrentRTCP",kind="arena",perEvent=true},
    {key="vyce_circle",path=vyce.projectile},
    {key="vyce_marker",path=vyce.marker,event="OnRep_RecastDuration",kind="player_state_actor"},
    {key="era_ray", path="/Game/Prometheus/Characters/EmpoweringEnchanter/Abilities/DimensionRay/HV_DimensionRay.HV_DimensionRay_C"},
    {key="era_swarm_grow", path="/Game/Prometheus/Characters/EmpoweringEnchanter/Abilities/Swarm/Proj_Swarm.Proj_Swarm_C"},
    {key="era_swarm_shoot", path="/Game/Prometheus/Characters/EmpoweringEnchanter/Abilities/Swarm/Proj_Swarm.Proj_Swarm_C",
        event="ShootProjectile_Multicast"},

    {key="banish", path="/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/Banish/Proj_Banish.Proj_Banish_C"},
    {key="teleport", path="/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/TeleportCircle/Proj_TeleportCircle.Proj_TeleportCircle_C"},
    {key="teleport_pool", path="/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/TeleportCircle/A_TeleportCircle.A_TeleportCircle_C",
        kind="player_state_actor"},
    {key="teleport_pressed", path="/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/TeleportCircle/GA_TeleportCircleTeleport.GA_TeleportCircleTeleport_C",
        kind="ability", event="OnChannelingStarted", perEvent=true},
    -- Secondary's data-only DashPillar inherits both parent cosmetic tails.
    {key="pillar", path="/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/Pillar/HV_Pillar.HV_Pillar_C",
        derived={["/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/Pillar/HV_DashPillar.HV_DashPillar_C"]=true}},
    {key="pillar_end", path="/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/Pillar/HV_Pillar.HV_Pillar_C",
        event="OnDisabledAndMarkedForDestruction", allowDisabled=true,
        derived={["/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/Pillar/HV_DashPillar.HV_DashPillar_C"]=true}},
    {key="halo", path="/Game/Prometheus/Characters/AngelicSupport/Abilities/Halo/HV_Halo.HV_Halo_C"},
    {key="guardian", path="/Game/Prometheus/Characters/AngelicSupport/Abilities/GuardianSpirit/HV_GuardianSpiritHealZone.HV_GuardianSpiritHealZone_C"},
    {key="rockwave", path="/Game/Prometheus/Characters/RockOni/Abilities/Special/HV_RockWave.HV_RockWave_C"},
    {key="rockwave_finish", path="/Game/Prometheus/Characters/RockOni/Abilities/Special/HV_RockWaveFinish.HV_RockWaveFinish_C"},
    {key="team_haste", path="/Game/Prometheus/Blueprints/Buffs/Buff_EmpoweringEnchanterTeamHaste.Buff_EmpoweringEnchanterTeamHaste_C",
        event="OnInitialized", kind="buff"},
}
local recipeBusy = false
local projectileImpact = {busy=false}
local session, epoch, busy, failedWorld, failedController = nil, 0, false, nil, nil

local function log(message)
    local line = "[LocalPracticeEffects " .. os.date("%H:%M:%S") .. "] " .. message .. "\n"
    print(line)
    local trace = io.open("F:/SteamLibrary/steamapps/common/OmegaStrikers/OmegaStrikers/Binaries/Win64/Mods/OmegaStrikersExplorer/local-practice.log", "a")
    if trace then trace:write(line) trace:close() end
end
local function valid(object) return object ~= nil and object:IsValid() end
local function class(object) return valid(object) and object:GetClass():GetFName():ToString() or "none" end
local function path(object) return valid(object) and object:GetFullName():match("^[^ ]+ (.+)$") or nil end
local function unwrap(value)
    if type(value) ~= "userdata" then return value end
    local ok, result = pcall(function() return value:get() end)
    return ok and result or value
end
local function finite(number)
    return type(number) == "number" and number == number and math.abs(number) < math.huge
end
local function nativeValidity()
    -- Avoid the weaker/shadowing UObject userdata IsValid method.
    local fn = StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")
    local library = H.GetKismetSystemLibrary()
    assert(valid(fn) and class(fn) == "Function" and valid(library), "Native validity function unavailable")
    assert(fn(library, library) == true and fn(library, nil) == false, "Native validity controls failed")
    return function(object) return valid(object) and fn(library, object) == true end
end

local function admitted(s, engineValid)
    local world, pc, gm, gs = s.getContext()
    assert(engineValid(world) and engineValid(pc) and engineValid(gm) and engineValid(gs), "Admitted session context unavailable")
    assert(world:GetAddress() == s.world and pc:GetAddress() == s.controller, "Admitted world/controller changed")
    assert(((not s.preserveReplicationHost and world:GetFName():ToString() == "GameMapPractice" and not valid(world.NetDriver)
            and H.GetKismetSystemLibrary():IsStandalone(world))
            or (adapterContext and not s.preserveReplicationHost and adapterContext.validate(world, pc) == true)
            or (s.preserveReplicationHost and adapterContext and adapterContext.validateHost(world, pc) == true))
        and class(pc) == "PlayerController_Practice_C"
        and pc:HasAuthority() and pc:IsLocalController() and class(gm) == "GameMode_Practice_C"
        and class(gs) == "GameState_Tutorial_C" and gs:HasAuthority(), "Outside local authoritative Practice")
    local gameplay = H.GetGameplayStatics()
    local currentPC, currentGS = gameplay:GetPlayerController(world, 0), gameplay:GetGameState(world)
    local currentGM = gameplay:GetGameMode(world)
    assert(engineValid(currentPC) and currentPC:GetAddress() == s.controller
        and engineValid(currentGS) and currentGS:GetAddress() == gs:GetAddress()
        and engineValid(currentGM) and currentGM:GetAddress() == gm:GetAddress(), "Session provider returned mismatched current actors")
    return world, pc, gm, gs
end

local function currentPlayer(pc, gs, world, engineValid)
    local ps, pawn, keeper = pc.PlayerState, pc.Pawn, gs.NiagaraKeeper
    -- Pawn replacement/death is an expected transient state, not a restart.
    if not engineValid(ps) or not engineValid(pawn) or pawn:IsDead() then return nil end
    assert(ps:IsLocalPlayer() and ps:HasAuthority() and pawn:HasAuthority() and pawn:IsLocallyControlled(),
        "Current player lost local authority")
    local pawnState, pawnWorld = pawn.PlayerState, pawn:GetWorld()
    assert(engineValid(pawnState) and pawnState:GetAddress() == ps:GetAddress()
        and engineValid(pawnWorld) and pawnWorld:GetAddress() == world:GetAddress(), "Current pawn state/world mismatch")
    assert(engineValid(keeper) and class(keeper) == "PMNiagaraKeeper", "Session NiagaraKeeper unavailable")
    local keeperWorld, keeperOwner = keeper:GetWorld(), keeper:GetOwner()
    assert(engineValid(keeperWorld) and keeperWorld:GetAddress() == world:GetAddress()
        and engineValid(keeperOwner) and keeperOwner:GetAddress() == gs:GetAddress(), "Session NiagaraKeeper ownership mismatch")
    return ps, pawn
end

local function hostHumanPlayer(world, host, gs, ps, engineValid, allowDead)
    -- Presentation only: the predicted actor must belong to a current human
    -- native controller. Do not call GetOwnerPlayerState inside its PRE hook.
    local function same(a, b)
        return engineValid(a) and engineValid(b) and a:GetAddress() == b:GetAddress()
    end
    if not engineValid(ps) or not ps:HasAuthority() or ps:IsABot()
        or not same(ps:GetWorld(), world) then return nil end
    local controller, pawn = ps:GetOwner(), ps:GetPawn()
    if not engineValid(controller) or class(controller) ~= "PlayerController_Practice_C"
        or not controller:HasAuthority() or not same(controller:GetWorld(), world)
        or not same(controller.PlayerState, ps) or not engineValid(pawn)
        or not pawn:HasAuthority() or not same(pawn:GetWorld(), world)
        or not pawn:IsFullyInitialized() or pawn:IsActorBeingDestroyed() or (not allowDead and pawn:IsDead())
        or not same(pawn.PlayerState, ps) or not same(pawn.Controller, controller)
        or not same(controller.Pawn, pawn) then return nil end
    if same(controller, host) then
        if not controller:IsLocalController() or not ps:IsLocalPlayer() or not pawn:IsLocallyControlled() then return nil end
    else
        if controller:IsLocalController() or ps:IsLocalPlayer() or pawn:IsLocallyControlled() then return nil end
        local connection, driver = controller.NetConnection, world.NetDriver
        if not engineValid(connection) or not engineValid(driver)
            or not same(controller.Player, connection) or not same(connection.PlayerController, controller)
            or not same(connection.OwningActor, controller) or not same(connection.Driver, driver) then return nil end
        local count, matches = driver.ClientConnections:GetArrayNum(), 0
        if count < 1 or count > 2 then return nil end
        for index=1,count do
            if same(unwrap(driver.ClientConnections[index]), connection) then matches = matches + 1 end
        end
        if matches ~= 1 then return nil end
    end
    local count, matches = gs.PlayerArray:GetArrayNum(), 0
    if count < 2 or count > MAX_ROSTER then return nil end
    for index=1,count do
        if same(unwrap(gs.PlayerArray[index]), ps) then matches = matches + 1 end
    end
    if matches ~= 1 then return nil end
    local keeper = gs.NiagaraKeeper
    assert(engineValid(keeper) and class(keeper) == "PMNiagaraKeeper"
        and same(keeper:GetWorld(), world) and same(keeper:GetOwner(), gs), "Host following keeper ownership mismatch")
    return ps, pawn
end

-- Only the Party Practice helper supports AI-owned effects. A server AI pawn
-- can be locally controlled without being the local player's character. Use
-- the actual cast owner, never the selected bot, a display name or a team.
-- This runs inside GetOwnerPlayerState PRE too. Never re-enter that getter.
local function effectPlayerState(ps,engineValid)
    if not engineValid(ps) then return false end
    if class(ps)=="PlayerState_Game_C" then return true end
    local base=StaticFindObject("/Script/Prometheus.PMPlayerState")
    return engineValid(base) and ps:IsA(base)
end
local function effectOwner(s, world, pc, gs, ps, engineValid)
    if not engineValid(ps) then return nil end
    local function same(a,b)
        return engineValid(a) and engineValid(b) and a:GetAddress()==b:GetAddress()
    end
    if same(ps,pc.PlayerState) or s.helperPath~=HOST_HELPER then
        if s.preserveReplicationHost then return hostHumanPlayer(world,pc,gs,ps,engineValid) end
        return currentPlayer(pc,gs,world,engineValid)
    end
    if not effectPlayerState(ps,engineValid) then return nil end
    if not ps:IsABot() then
        if s.preserveReplicationHost then return hostHumanPlayer(world,pc,gs,ps,engineValid) end
        return nil
    end
    if not ps:HasAuthority() or ps:IsLocalPlayer() or ps:IsActorBeingDestroyed()
        or not same(ps:GetWorld(),world) or (ps.AssignedTeam~=1 and ps.AssignedTeam~=2) then return nil end
    local controller=ps:GetOwner()
    local ai=StaticFindObject("/Script/Prometheus.PMAIController")
    local mathLibrary=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
    if not engineValid(controller) or not engineValid(ai) or not engineValid(mathLibrary)
        or not mathLibrary:ClassIsChildOf(controller:GetClass(),ai)
        or not controller:HasAuthority() or controller:IsActorBeingDestroyed()
        or not same(controller:GetWorld(),world) or not same(controller.PlayerState,ps) then return nil end
    local pawn=ps:GetPawn()
    if not engineValid(pawn) or not same(controller:K2_GetPawn(),pawn) or not same(pawn:GetController(),controller)
        or not same(pawn.PlayerState,ps) or not same(pawn:GetWorld(),world)
        or not pawn:HasAuthority() or pawn:IsActorBeingDestroyed() or not pawn:IsBotControlled()
        or not pawn:IsFullyInitialized() or pawn:IsDead() then return nil end
    local count,matches=gs.PlayerArray:GetArrayNum(),0
    if count<2 or count>MAX_ROSTER then return nil end
    for i=1,count do
        if same(unwrap(gs.PlayerArray[i]),ps) then matches=matches+1 end
    end
    local keeper=gs.NiagaraKeeper
    if matches~=1 or not engineValid(keeper) or class(keeper)~="PMNiagaraKeeper"
        or not same(keeper:GetWorld(),world) or not same(keeper:GetOwner(),gs) then return nil end
    return ps,pawn,true
end

local function playerStateActorPlayer(s, actor, engineValid)
    -- A_TeleportCircle is a stock Actor owned by its PlayerState. It has no
    -- PMPredictedActor owner/instigator APIs or disabled-state property.
    if not engineValid(actor) or not actor:HasAuthority() or actor:IsActorBeingDestroyed() then return nil end
    local world, pc, _, gs = admitted(s, engineValid)
    local owner = actor:GetOwner()
    if not effectPlayerState(owner,engineValid)
        or not owner:HasAuthority() or (s.helperPath~=HOST_HELPER and owner:IsABot())
        or not engineValid(owner:GetWorld()) or owner:GetWorld():GetAddress() ~= s.world then return nil end
    local ps, pawn, bot = effectOwner(s,world,pc,gs,owner,engineValid)
    if not ps or ps:GetAddress() ~= owner:GetAddress() or pawn:IsActorBeingDestroyed() or not pawn:IsFullyInitialized()
        or not engineValid(owner:GetPawn()) or owner:GetPawn():GetAddress() ~= pawn:GetAddress()
        or not engineValid(actor:GetInstigator()) or actor:GetInstigator():GetAddress() ~= pawn:GetAddress() then return nil end
    return ps, pawn, bot
end

local function helperInWorld(s, world, engineValid, expectedAddress)
    if expectedAddress then
        -- Startup inventories the helper once. Event callbacks resolve its
        -- primitive identity afresh instead of enumerating every live Actor.
        assert(type(s.helperObjectPath) == "string" and type(s.helperFullName) == "string"
            and world:GetFullName() == s.helperWorldName, "Recorded effects helper world changed")
        local actor = StaticFindObject(s.helperObjectPath)
        assert(engineValid(actor) and actor:GetAddress() == expectedAddress
            and actor:GetFullName() == s.helperFullName and path(actor:GetClass()) == s.helperPath,
            "Recorded effects helper is unavailable")
        local actorWorld = actor:GetWorld()
        assert(engineValid(actorWorld) and actorWorld:GetAddress() == world:GetAddress()
            and actorWorld:GetFullName() == s.helperWorldName, "Recorded effects helper world changed")
        assert(actor:HasAuthority() and not actor:IsActorBeingDestroyed(), "Effects helper is not live authority")
        return actor
    end
    local found
    for _, actor in ipairs(FindAllOf("Actor") or {}) do
        if valid(actor) and engineValid(actor) and path(actor:GetClass()) == s.helperPath then
            local actorWorld = actor:GetWorld()
            if engineValid(actorWorld) and actorWorld:GetAddress() == world:GetAddress() then
                assert(not found, "Multiple exact current-world effects helpers")
                assert(actor:HasAuthority() and not actor:IsActorBeingDestroyed(), "Effects helper is not live authority")
                found = actor
            end
        end
    end
    return found
end
local function scalarResult(helper)
    local succeeded, result = helper.LastSucceeded, helper.LastResult
    local attempts, successes = helper.AttemptCount, helper.SuccessCount
    assert(type(succeeded) == "boolean", "Unexpected BP success value")
    for _, value in ipairs({result, attempts, successes}) do
        assert(finite(value) and value >= 0 and value == math.floor(value), "Unexpected BP result/counter")
    end
    return succeeded, result, attempts, successes
end
local function configure(s, world, pc, engineValid)
    local helper = helperInWorld(s, world, engineValid)
    if not helper then
        local blueprintClass = StaticFindObject(s.helperPath)
        if not valid(blueprintClass) then
            blueprintClass = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
                PackageName=H.FindOrAddFName(s.helperPath:match("^(.+)%.ModActor_C$")), AssetName=H.FindOrAddFName("ModActor_C")})
        end
        assert(engineValid(blueprintClass) and class(blueprintClass) == "BlueprintGeneratedClass" and path(blueprintClass) == s.helperPath,
            "Exact cooked effects helper class unavailable")
        local transform = {Translation={X=0.0,Y=0.0,Z=0.0}, Rotation={X=0.0,Y=0.0,Z=0.0,W=1.0}, Scale3D={X=1.0,Y=1.0,Z=1.0}}
        local gameplay = H.GetGameplayStatics()
        helper = gameplay:BeginDeferredActorSpawnFromClass(world, blueprintClass, transform, 1, pc)
        assert(engineValid(helper), "Effects helper deferred spawn failed")
        s.helper = helper:GetAddress()
        gameplay:FinishSpawningActor(helper, transform)
        helper = helperInWorld(s, world, engineValid)
        assert(helper and helper:GetAddress() == s.helper, "Effects helper inventory changed during spawn")
    end
    s.helper = helper:GetAddress()
    s.helperObjectPath, s.helperFullName, s.helperWorldName = path(helper), helper:GetFullName(), world:GetFullName()
    -- Re-entry/reconfiguration preserves BP counters; use exact scalar baselines.
    local _, _, attempts, successes = scalarResult(helper)
    s.configured = true -- A failed/uncertain native call must never be retried.
    log("epoch=" .. s.epoch .. " before_configure")
    if s.preserveReplicationHost then
        adapterContext.admitHostHelper(helper, world, pc)
    elseif adapterContext then adapterContext.admitHelper(helper, world, pc) end
    helper:OSPlusDebug_ConfigureEffects(pc)
    local succeeded, result, nowAttempts, nowSuccesses = scalarResult(helper)
    assert(not succeeded and result == 0 and nowAttempts == attempts and nowSuccesses == successes,
        "Effects Configure rejected or changed counters; result=" .. tostring(result))
    s.bpAttempts, s.bpSuccesses = attempts, successes
end

local function stopNative(s)
    if not s.helper or s.stopped then return end
    local engineValid = nativeValidity()
    -- Stop needs the current viewport, not continued session admission.
    local viewport = H.GetGameViewportClient()
    assert(engineValid(viewport), "Viewport unavailable for effects Stop")
    local world = viewport:GetWorld()
    assert(engineValid(world), "Current world unavailable for effects Stop")
    if world:GetAddress() ~= s.world then s.stopped = true return end
    local pc = H.GetGameplayStatics():GetPlayerController(world, 0)
    assert(engineValid(pc) and pc:GetAddress() == s.controller, "Controller changed; no old-controller helper call")
    local helper = helperInWorld(s, world, engineValid, s.helper)
    log("epoch=" .. s.epoch .. " before_stop")
    helper:OSPlusDebug_StopEffects()
    if s.visualDriverPrepared then
        assert(not engineValid(helper.VisualDriverClass), "Native Stop did not release visual driver class")
        s.visualDriverRetained = false
    end
    local succeeded, result, attempts, successes = scalarResult(helper)
    assert(not succeeded, "BP Stop did not clear last-success value")
    s.lastResult, s.bpAttempts, s.bpSuccesses, s.stopped = result, attempts, successes, true
end

function M.stop(reason)
    local s = session
    if not s then return true end
    s.active, s.markers, s.localNiagara, s.getContext, s.onFailure = false, false, false, nil, nil
    if actorAudio then
        local called, stopped, problem = pcall(actorAudio.stop)
        s.actorAudioStopError = not called and tostring(stopped) or (not stopped and tostring(problem) or nil)
    end
    if creationEffects then
        local called, stopped, problem = pcall(creationEffects.stop)
        s.creationStopError = not called and tostring(stopped) or (not stopped and tostring(problem) or nil)
    end
    s.identities, s.identityRing, s.nextIdentity, s.scaledFollowing = {}, {}, 1, {}
    local cleanupOK,cleanupError=pcall(vyce.retireMarkers,s,true)
    s.vyceCleanupError=not cleanupOK and tostring(cleanupError) or nil
    local chainOK,chainError=pcall(oniChain.retire,s)
    s.oniChainCleanupError=not chainOK and tostring(chainError) or nil
    local ok, err = pcall(function() stopNative(s) end)
    if not cleanupOK then log("VYCE cleanup_error="..s.vyceCleanupError) end
    if not chainOK then log("ONI_CHAIN cleanup_error="..s.oniChainCleanupError) end
    if not chainOK then
        err=(not ok and tostring(err).."; " or "").."Oni chain cleanup: "..s.oniChainCleanupError
        ok=false
    end
    if s.actorAudioStopError then
        err=(not ok and tostring(err).."; " or "").."Actor audio cleanup: "..s.actorAudioStopError
        ok=false
    end
    if s.creationStopError then
        err=(not ok and tostring(err).."; " or "").."Creation cleanup: "..s.creationStopError
        ok=false
    end
    s.stopError = not ok and tostring(err) or nil
    log("epoch=" .. s.epoch .. " stopped=" .. tostring(ok) .. " reason=" .. tostring(reason or "requested")
        .. " successes=" .. s.successes .. " duplicates=" .. s.duplicates
        .. " local_niagara=" .. s.localNiagaraCalls
        .. (ok and "" or " error=" .. tostring(err)))
    return ok, not ok and tostring(err) or nil
end
local function fail(s, reason)
    if session ~= s then return end
    s.failed, s.error = true, tostring(reason)
    failedWorld, failedController = s.world, s.controller
    local onFailure = s.onFailure
    M.stop("failure: " .. tostring(reason))
    if onFailure then
        local ok, err = pcall(onFailure, tostring(reason))
        if not ok then log("onFailure callback failed: " .. tostring(err)) end
    end
end

local function seen(s, address, fullName)
    local key = tostring(address) .. "|" .. fullName
    if s.identities[key] then return true end
    local old = s.identityRing[s.nextIdentity]
    if old then s.identities[old] = nil end
    s.identityRing[s.nextIdentity], s.identities[key] = key, true
    s.nextIdentity = s.nextIdentity % MAX_IDENTITIES + 1
    return false
end
local function transform(actor, spec, engineValid)
    local angle, scale
    if spec.id == "Strike" then
        local direction = actor.HitData.NormalizedDirection
        local normal = {X=direction.X,Y=direction.Y,Z=direction.Z}
        for _, value in pairs(normal) do assert(finite(value), "Invalid Strike direction") end
        assert(normal.X * normal.X + normal.Y * normal.Y + normal.Z * normal.Z > 0, "Zero Strike direction")
        local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
        assert(engineValid(mathLibrary), "Rotation conversion unavailable")
        angle = mathLibrary:Conv_VectorToRotator(normal)
        local size = actor.VolumeSize.X / 250.0
        assert(finite(size) and size > 0, "Invalid Strike scale")
        scale = {X=size,Y=size,Z=size}
    else
        angle, scale = actor:K2_GetActorRotation(), {X=1.0,Y=1.0,Z=1.0}
    end
    local rotation = {Pitch=angle.Pitch,Yaw=angle.Yaw,Roll=angle.Roll}
    for _, value in pairs(rotation) do assert(finite(value), "Invalid following rotation") end
    return rotation, scale
end

local function followingScale(actor,spec,engineValid)
    local source
    if spec.scaleKind=="cannon" then
        if not actor.NeedsVFXSpawn then return nil end
        local collision=actor.HitCollision
        if not engineValid(collision) or not engineValid(collision:GetOwner())
            or collision:GetOwner():GetAddress()~=actor:GetAddress() then return nil end
        local actual,original=collision:K2_GetComponentScale(),actor.OriginalCollisionSize
        source={}
        for _,axis in ipairs({"X","Y","Z"})do
            if not finite(original[axis]) or original[axis]<=0 then return nil end
            source[axis]=actual[axis]/original[axis]
        end
    elseif spec.scaleKind=="orb" then source=actor.CurrentScale
    else return nil end
    local scale={X=source.X,Y=source.Y,Z=source.Z}
    for _,value in pairs(scale)do if not finite(value) or value<=0 then return nil end end
    return scale
end

local function ownerPre(contextValue,scaleEvent)
    local s = session
    if not s or not s.active or busy then return end
    busy = true
    local checkingBot=false
    local ok, err = pcall(function()
        local actor = unwrap(contextValue)
        if not valid(actor) then return end
        local engineValid = nativeValidity()
        if not engineValid(actor) then return end
        local spec = specs[class(actor)]
        if not spec or path(actor:GetClass()) ~= spec.path then return end
        -- Native getters also run during construction. AiMi scales are ready
        -- only after their authored replication callback (or bounded Begin).
        if spec.scaleEvent and scaleEvent~=spec.scaleEvent and scaleEvent~="ReceiveBeginPlay" then return end
        if actor.bDisabledAndMarkedForDestruction or actor:IsActorBeingDestroyed() then return end
        local world, pc, _, gs = admitted(s, engineValid)
        local ps, pawn, bot = effectOwner(s,world,pc,gs,actor:GetOwner(),engineValid)
        if not ps then return end
        checkingBot=bot==true
        local actorWorld, owner = actor:GetWorld(), actor:GetOwner()
        local instigator = actor:GetInstigator()
        if not engineValid(actorWorld) or actorWorld:GetAddress() ~= s.world
            or not engineValid(owner) or owner:GetAddress() ~= ps:GetAddress()
            or not engineValid(instigator) or instigator:GetAddress() ~= pawn:GetAddress() then return end
        -- Never call GetOwnerPlayerState inside its own PRE callback.
        local instigatorCharacter, root = actor:GetInstigatorCharacter(), actor.RootComponent
        if not engineValid(instigatorCharacter) or instigatorCharacter:GetAddress() ~= pawn:GetAddress() then return end
        assert(actor:HasAuthority() and engineValid(root), "Following actor authority/root mismatch")
        local rootOwner = root:GetOwner()
        assert(engineValid(rootOwner) and rootOwner:GetAddress() == actor:GetAddress(), "Following actor root owner mismatch")
        assert(actor[spec.field or "NiagaraId"]:ToString() == spec.id, "Authored following effect ID differs")
        local desired=spec.scaleEvent and followingScale(actor,spec,engineValid) or nil
        if spec.scaleEvent and not desired then return end
        local identity=tostring(actor:GetAddress()).."|"..actor:GetFullName()
        local receipt=s.scaledFollowing and s.scaledFollowing[identity]
        local function applyScale(component)
            -- Read-only native array membership prevents a pooled/replaced
            -- component being adopted from another cast; Lua never writes it.
            local entries=actor.FollowingNiagaraComponents
            if entries:GetArrayNum()~=1 then return false end
            local entry=unwrap(entries[1]);local managed=entry.NiagaraComponent
            if not engineValid(component) or not engineValid(managed) or not entry.bManageLifeSpan
                or managed:GetAddress()~=component:GetAddress() or class(component)~="NiagaraComponent"
                or not engineValid(component:GetWorld()) or component:GetWorld():GetAddress()~=s.world
                or not engineValid(component:GetOwner()) or component:GetOwner():GetAddress()~=gs.NiagaraKeeper:GetAddress()
                or session~=s or not s.active or actor:IsActorBeingDestroyed() or actor.bDisabledAndMarkedForDestruction then return false end
            local livePS,livePawn
            livePS,livePawn=effectOwner(s,world,pc,gs,actor:GetOwner(),engineValid)
            if not livePS or livePS:GetAddress()~=ps:GetAddress() or livePawn:GetAddress()~=pawn:GetAddress() then return false end
            if spec.scaleKind=="orb" then
                local old=actor.ProjVFX
                if engineValid(old) and old:GetAddress()~=component:GetAddress() then return false end
                actor.ProjVFX=component
                if not engineValid(actor.ProjVFX) or actor.ProjVFX:GetAddress()~=component:GetAddress() then return false end
            end
            local set=StaticFindObject("/Script/Engine.SceneComponent:SetWorldScale3D")
            assert(valid(set) and class(set)=="Function","Following scale function unavailable")
            set(component,desired)
            if session~=s or not s.active or not engineValid(actor) or actor:IsActorBeingDestroyed() then return false end
            livePS,livePawn=effectOwner(s,world,pc,gs,actor:GetOwner(),engineValid)
            if not livePS or livePS:GetAddress()~=ps:GetAddress() or livePawn:GetAddress()~=pawn:GetAddress() then return false end
            if spec.scaleKind=="cannon" then actor.NeedsVFXSpawn=false end
            s.followingScaleUpdates=(s.followingScaleUpdates or 0)+1
            return true
        end
        if receipt then
            local component=StaticFindObject(receipt.path)
            if engineValid(component) and component:GetAddress()==receipt.address and component:GetFullName()==receipt.name then
                applyScale(component)
            end
            return
        end
        if seen(s, actor:GetAddress(), actor:GetFullName()) then s.duplicates = s.duplicates + 1 return end
        local rotation, scale = transform(actor, spec, engineValid)
        -- Actor data can be incomplete during a bot spawn. From here on
        -- failures can affect the shared helper, so require a valid receipt.
        checkingBot=false
        local helper = helperInWorld(s, world, engineValid, s.helper)
        s.calls = s.calls + 1
        local restore
        if bot then
            restore=helper.OSPlusParty_RestoreBotFollowingEffect
            if not valid(restore) or class(restore)~="Function" then
                s.botFollowingRejected=s.botFollowingRejected+1
                s.botFollowingError="Bot following helper unavailable"
                return
            end
        elseif s.preserveReplicationHost then restore = helper.OSPlusParty_RestoreFollowingEffect
        else restore = helper.OSPlusDebug_RestoreFollowingEffect end
        assert(valid(restore) and class(restore) == "Function", "Effects Restore function unavailable")
        if spec.id == "WallProjectile" then s.barrageAttempts = s.barrageAttempts + 1 end
        restore(helper, actor, ps, H.FindOrAddFName(spec.id), rotation, scale)
        local succeeded, result, attempts, successes = scalarResult(helper)
        s.lastResult = result
        -- Bot guard failures (e.g. possession changed during this dispatch)
        -- leave the shared renderer usable if its counters are consistent.
        if bot and not succeeded and result~=2 and result~=0 and helper.EffectsActive~=false and successes==s.bpSuccesses
            and (attempts==s.bpAttempts or attempts==s.bpAttempts+1) then
            s.bpAttempts=attempts
            s.botFollowingRejected=s.botFollowingRejected+1
            s.botFollowingError=spec.id.." result="..tostring(result)
            return
        end
        if result == 2 and not succeeded and attempts == s.bpAttempts and successes == s.bpSuccesses then
            s.nativeDuplicates = s.nativeDuplicates + 1
        else
            assert(succeeded and result == 1 and attempts == s.bpAttempts + 1 and successes == s.bpSuccesses + 1,
                "BP following result/counters differ; result=" .. tostring(result))
            s.successes = s.successes + 1
            if bot then s.botFollowingReturns=s.botFollowingReturns+1 end
            if spec.id == "WallProjectile" then s.barrageReturns = s.barrageReturns + 1 end
            if spec.scaleEvent then
                local component=helper.LastFollowingComponent
                if applyScale(component) then
                    s.scaledFollowing=s.scaledFollowing or {}
                    -- The existing identity ring bounds receipts as well.
                    for key in pairs(s.scaledFollowing)do if not s.identities[key] then s.scaledFollowing[key]=nil end end
                    s.scaledFollowing[identity]={address=component:GetAddress(),path=path(component),name=component:GetFullName()}
                end
            end
        end
        s.bpAttempts, s.bpSuccesses = attempts, successes
    end)
    busy = false
    if not ok and checkingBot then
        s.botFollowingRejected=s.botFollowingRejected+1
        s.botFollowingError=tostring(err)
    elseif not ok then fail(s, err) end
end

local function markerPre(contextValue, locationValue, rotation, shape, size, lifetime, kind, material,
    ownerValue, replication, mesh, attach, keep)
    local s = session
    if not s or not s.active or not s.markers or busy then return end
    busy = true
    local ok, err = pcall(function()
        if unwrap(replication) ~= 1 then return end
        local engineValid = nativeValidity()
        local world, pc, _, gs = admitted(s, engineValid)
        local ps = currentPlayer(pc, gs, world, engineValid)
        local owner = unwrap(ownerValue)
        if not ps or not engineValid(owner) or owner:GetAddress() ~= ps:GetAddress() then return end
        -- Proven isolated rewrite: LocalAndReplicated -> LocalOnly in the
        -- admitted standalone or explicitly zero-peer world. Native payload and role stay intact.
        replication:set(0)
        assert(unwrap(replication) == 0, "Local marker parameter readback failed")
        s.markerCalls = s.markerCalls + 1
    end)
    busy = false
    if not ok then fail(s, err) end
end

-- Exact signatures: installed UHTHeaderDump/Prometheus/Public/PMGameplayStatics.h
-- lines 122/125; both return void. The PRE context precedes the declared args.
-- Native PS dispatch (WithId 0x141F68700, template 0x141F68560) sends Authority
-- enum 1/2 to multicast. Its enum-1 local-player suppression is verified by
-- 0x141F68BA0/0x141F68EF0 -> IsLocalPlayer 0x141F53C40 (exec 0x141E63640).
-- Enum 0 instead selects the existing local body. EHitIndicatorReplicationType
-- is LocalOnly=0, LocalAndReplicated=1, Replicated=2. Shipping EXE SHA256 starts
-- 2100F77FD72283B4. This cannot restore requests skipped earlier by Blueprint.
local function localNiagaraPre(route, ownerValue, replication)
    local s = session
    if not s or not s.active or not s.localNiagara then return end
    if busy then s.localNiagaraBusySkips = s.localNiagaraBusySkips + 1 return end
    busy = true
    local ok, err = pcall(function()
        if unwrap(replication) ~= 1 then
            s.localNiagaraUnchanged = s.localNiagaraUnchanged + 1
            return
        end
        local engineValid = nativeValidity()
        local world, pc = admitted(s, engineValid)
        local ps, owner = pc.PlayerState, unwrap(ownerValue)
        if not engineValid(ps) or not engineValid(owner) or owner:GetAddress() ~= ps:GetAddress() then
            s.localNiagaraOwnerSkips = s.localNiagaraOwnerSkips + 1
            return
        end
        local playerWorld = ps:GetWorld()
        assert(ps:IsLocalPlayer() and ps:HasAuthority() and engineValid(playerWorld)
            and playerWorld:GetAddress() == world:GetAddress(), "Local Niagara player authority/world mismatch")
        -- The native call remains responsible for template lookup, attachment,
        -- lifetime, activation and cleanup. No other parameter is read or set;
        -- no Niagara component wrapper or return value is requested here.
        replication:set(0)
        assert(unwrap(replication) == 0, "Local Niagara parameter readback failed")
        s.localNiagaraCalls = s.localNiagaraCalls + 1
        if route == "with_id" then s.localNiagaraWithIdCalls = s.localNiagaraWithIdCalls + 1
        else s.localNiagaraTemplateCalls = s.localNiagaraTemplateCalls + 1 end
        log("epoch=" .. s.epoch .. " LOCAL_NIAGARA route=" .. route .. " rewrite=" .. s.localNiagaraCalls
            .. " replication=1->0; native body completion and visibility unverified")
    end)
    busy = false
    if not ok then fail(s, err) end
end
local function niagaraWithIdPre(contextValue, systemId, ownerValue, location, rotation, scale,
    lifetime, attach, teamColors, autoDestroy, autoActivate, preCull, replication)
    localNiagaraPre("with_id", ownerValue, replication)
end
local function niagaraTemplatePre(contextValue, systemTemplate, ownerValue, location, rotation, scale,
    attach, teamColors, autoDestroy, autoActivate, preCull, replication)
    localNiagaraPre("template", ownerValue, replication)
end

local function knockoutPost(contextValue, normalValue, locationValue)
    local s = session
    if not s or not s.active or deathBusy then return end
    deathBusy = true
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        local world, pc, _, gs = admitted(s, engineValid)
        local pawn = unwrap(contextValue)
        if not engineValid(pawn) or not pawn:HasAuthority() or pawn:IsActorBeingDestroyed() then return end
        local level = pawn:GetLevel()
        if not engineValid(level) or not engineValid(level.OwningWorld)
            or level.OwningWorld:GetAddress() ~= world:GetAddress() then return end
        local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
        local base, ps, localPS = StaticFindObject(CHARACTER_BASE), pawn.PlayerState, pc.PlayerState
        assert(engineValid(mathLibrary) and engineValid(base)
            and mathLibrary:ClassIsChildOf(pawn:GetClass(), base), "KO source differs from Character_Base")
        if not engineValid(ps) or not engineValid(localPS) or not ps:HasAuthority() then return end
        local controller = pawn:GetController()
        if not engineValid(controller) or not engineValid(controller.PlayerState)
            or controller.PlayerState:GetAddress() ~= ps:GetAddress()
            or not engineValid(controller:K2_GetPawn()) or controller:K2_GetPawn():GetAddress() ~= pawn:GetAddress()
            or not engineValid(ps:GetPawn()) or ps:GetPawn():GetAddress() ~= pawn:GetAddress() then return end
        if ps:GetAddress() == localPS:GetAddress() then
            if controller:GetAddress() ~= pc:GetAddress() or not ps:IsLocalPlayer() then return end
        elseif s.preserveReplicationHost and not ps:IsABot() then
            local target, currentPawn = hostHumanPlayer(world, pc, gs, ps, engineValid, true)
            if not target or currentPawn:GetAddress() ~= pawn:GetAddress() then return end
        else
            local ai = StaticFindObject("/Script/Prometheus.PMAIController")
            if not engineValid(ai) or not ps:IsABot() or ps:IsLocalPlayer() or not pawn:IsBotControlled()
                or not controller:HasAuthority() or not mathLibrary:ClassIsChildOf(controller:GetClass(), ai) then return end
        end
        local count, member = gs.PlayerArray:GetArrayNum(), false
        assert(count <= MAX_ROSTER, "KO source roster exceeds admitted Practice bound")
        for index=1,count do
            local candidate = unwrap(gs.PlayerArray[index])
            if engineValid(candidate) and candidate:GetAddress() == ps:GetAddress() then member = true break end
        end
        if not member then return end
        local function vector(value)
            value = unwrap(value)
            local result = {X=value.X, Y=value.Y, Z=value.Z}
            assert(finite(result.X) and finite(result.Y) and finite(result.Z), "KO event vector is not finite")
            return result
        end
        local normal, deathLocation = vector(normalValue), vector(locationValue)
        local floatingText = pawn.WBP_FloatingTextRefRoot
        if engineValid(floatingText) then floatingText:FloatingTextOnRespawn() end
        local rotation = {} -- Finite checks below must prove native out writeback.
        local rotationFunction = StaticFindObject(CHARACTER_BASE .. ":GetKnockOutFXRotation")
        assert(valid(rotationFunction) and class(rotationFunction) == "Function", "Authored KO orientation unavailable")
        rotationFunction(pawn, normal, rotation)
        assert(finite(rotation.Pitch) and finite(rotation.Yaw) and finite(rotation.Roll), "Authored KO orientation is not finite")
        local keeper, template = gs.NiagaraKeeper, StaticFindObject(KNOCKOUT_VFX)
        assert(engineValid(keeper) and class(keeper) == "PMNiagaraKeeper"
            and engineValid(keeper:GetOwner()) and keeper:GetOwner():GetAddress() == gs:GetAddress(), "KO keeper ownership mismatch")
        assert(engineValid(template) and class(template) == "NiagaraSystem", "Authored KO VFX asset unavailable")
        local gameplay = StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        local create = StaticFindObject("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached")
        assert(engineValid(gameplay) and valid(create) and class(create) == "Function", "Authored KO renderer unavailable")
        -- Character_Base's OnDeath client slice (ops75-97). Keep original PS,
        -- location and authored orientation, and discard the component result.
        -- CreateSystemAttached -> PMNiagaraKeeper has no Authority return.
        s.knockoutCalls = s.knockoutCalls + 1
        create(gameplay, ps, template, deathLocation, rotation, {X=1,Y=1,Z=1}, false, true, true, false)
        s.knockoutVfxReturns = s.knockoutVfxReturns + 1
        -- The stock OnRespawn consumes/clears this cosmetic latch. It does
        -- not control native death, damage, spawn position or respawn timing.
        pawn.HasBeenKOd = true
        local team = gameplay:GetAssignedTeam(pawn)
        local sameTeam = team == localPS.AssignedTeam
        assert((team == 1 or team == 2)
            and (localPS.AssignedTeam == 1 or localPS.AssignedTeam == 2), "KO team is unassigned")
        local cue = sameTeam and "sfx_cha_generic_knockout_local" or "sfx_cha_generic_knockout_remote"
        local event = StaticFindObject(KNOCKOUT_AUDIO .. cue .. "." .. cue)
        local stopCue = "sfx_cha_stop_on_knockout"
        local stopEvent = StaticFindObject(KNOCKOUT_AUDIO .. stopCue .. "." .. stopCue)
        local audio = StaticFindObject("/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C")
        local atLocation = StaticFindObject("/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventLocation")
        local atActor = StaticFindObject("/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventActor")
        assert(engineValid(audio) and engineValid(event) and engineValid(stopEvent)
            and class(event) == "AkAudioEvent" and class(stopEvent) == "AkAudioEvent"
            and valid(atLocation) and valid(atActor), "Authored KO audio unavailable")
        atLocation(audio, event, pawn:K2_GetActorLocation(), pawn, pawn)
        atActor(audio, stopEvent, pawn, pawn)
        s.knockoutAudioReturns = s.knockoutAudioReturns + 1
        log("epoch=" .. s.epoch .. " KO cosmetic_returned=" .. s.knockoutCalls
            .. " bot=" .. tostring(ps:IsABot()) .. " same_team=" .. tostring(sameTeam)
            .. "; native death/gameplay was not replayed")
    end)
    deathBusy = false
    if not ok then
        -- A cosmetic failure does not replay an uncertain effect or stop the
        -- working session. Keep its exact evidence for the next live check.
        s.knockoutError = tostring(err)
        log("epoch=" .. s.epoch .. " KO cosmetic_error=" .. s.knockoutError)
    end
end

local function levelUpPost(contextValue, oldValue, newValue)
    local s = session
    if not s or not s.active or levelUpBusy then return end
    levelUpBusy = true
    local ok, err = pcall(function()
        local engineValid = nativeValidity()
        local ps = unwrap(contextValue)
        if not engineValid(ps) or not ps:HasAuthority() or ps:IsActorBeingDestroyed() then return end
        local world, pc, _, gs = admitted(s, engineValid)
        local mathLibrary = StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
        local psClass = StaticFindObject(PLAYER_STATE_GAME)
        assert(engineValid(mathLibrary) and engineValid(psClass)
            and mathLibrary:ClassIsChildOf(ps:GetClass(), psClass), "Level-up source differs from PlayerState_Game")
        local psLevel, localPS = ps:GetLevel(), pc.PlayerState
        if not engineValid(psLevel) or not engineValid(psLevel.OwningWorld)
            or psLevel.OwningWorld:GetAddress() ~= world:GetAddress()
            or not engineValid(localPS) or not localPS:IsLocalPlayer() or not localPS:HasAuthority() then return end
        local count, member = gs.PlayerArray:GetArrayNum(), false
        assert(count <= MAX_ROSTER, "Level-up source roster exceeds admitted Practice bound")
        for index=1,count do
            local candidate = unwrap(gs.PlayerArray[index])
            if engineValid(candidate) and candidate:GetAddress() == ps:GetAddress() then member = true break end
        end
        if not member then return end
        -- GetPawn resolves native PawnPrivate, the same pawn used by the BP.
        -- Expected gaps during character replacement are skipped, never queued.
        local pawn = ps:GetPawn()
        if not engineValid(pawn) or not pawn:HasAuthority() or pawn:IsActorBeingDestroyed() then return end
        local characterClass = StaticFindObject("/Script/Prometheus.PMCharacter")
        assert(engineValid(characterClass)
            and mathLibrary:ClassIsChildOf(pawn:GetClass(), characterClass), "Level-up pawn is not PMCharacter")
        local pawnLevel, controller = pawn:GetLevel(), pawn:GetController()
        if not engineValid(pawnLevel) or not engineValid(pawnLevel.OwningWorld)
            or pawnLevel.OwningWorld:GetAddress() ~= world:GetAddress()
            or not engineValid(pawn.PlayerState) or pawn.PlayerState:GetAddress() ~= ps:GetAddress()
            or not engineValid(controller) or not controller:HasAuthority()
            or not engineValid(controller.PlayerState) or controller.PlayerState:GetAddress() ~= ps:GetAddress()
            or not engineValid(controller:K2_GetPawn()) or controller:K2_GetPawn():GetAddress() ~= pawn:GetAddress() then return end
        if ps:GetAddress() == localPS:GetAddress() then
            if controller:GetAddress() ~= pc:GetAddress() or not pawn:IsLocallyControlled() then return end
        elseif s.preserveReplicationHost and not ps:IsABot() then
            local target, currentPawn = hostHumanPlayer(world, pc, gs, ps, engineValid, true)
            if not target or currentPawn:GetAddress() ~= pawn:GetAddress() then return end
        else
            local ai = StaticFindObject("/Script/Prometheus.PMAIController")
            if not engineValid(ai) or not ps:IsABot() or ps:IsLocalPlayer() or not pawn:IsBotControlled()
                or not mathLibrary:ClassIsChildOf(controller:GetClass(), ai) then return end
        end
        local oldMilestone, newMilestone = unwrap(oldValue), unwrap(newValue)
        for _, value in ipairs({oldMilestone, newMilestone}) do
            assert(finite(value) and value == math.floor(value) and value >= -2147483648 and value <= 2147483647,
                "Level-up milestone payload is not int32")
        end
        assert(oldMilestone ~= nil and newMilestone ~= nil, "Level-up milestone payload is missing")
        s.levelUpObserved = s.levelUpObserved + 1
        s.levelUpLastOld, s.levelUpLastNew = oldMilestone, newMilestone
        -- TryPlayLevelUpFX ops0-12: Authority returns, then old != new,
        -- valid PMCharacter, !IsDead and GetCurrentLocalVisibility. Preserve
        -- its inequality policy; do not add a second progression decision.
        -- See docs/learnings/local-practice-authority-missing-bootstrap.md.
        if oldMilestone == newMilestone then s.levelUpUnchanged = s.levelUpUnchanged + 1 return end
        if pawn:IsDead() or not pawn:GetCurrentLocalVisibility() then
            s.levelUpVisibilitySkips = s.levelUpVisibilitySkips + 1
            return
        end
        local root = pawn:K2_GetRootComponent()
        assert(engineValid(root) and engineValid(root:GetOwner())
            and root:GetOwner():GetAddress() == pawn:GetAddress(), "Level-up root owner mismatch")
        local position = pawn:K2_GetActorLocation()
        local location = {X=position.X, Y=position.Y, Z=position.Z}
        assert(finite(location.X) and finite(location.Y) and finite(location.Z), "Level-up location is not finite")
        local niagara = StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
        local spawn = StaticFindObject("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached")
        local template = StaticFindObject(LEVEL_UP_VFX)
        local audio = StaticFindObject("/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C")
        local atActor = StaticFindObject("/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventActor")
        local event = StaticFindObject(LEVEL_UP_AUDIO)
        assert(engineValid(niagara) and valid(spawn) and class(spawn) == "Function"
            and engineValid(template) and class(template) == "NiagaraSystem", "Authored level-up VFX unavailable")
        assert(engineValid(audio) and valid(atActor) and class(atActor) == "Function"
            and engineValid(event) and class(event) == "AkAudioEvent", "Authored level-up audio unavailable")
        if session ~= s or not s.active then return end
        s.levelUpCalls = s.levelUpCalls + 1
        -- Exact ops15-16: KeepWorldPosition=1, autoDestroy/autoActivate=true,
        -- pool=None=0, preCull=true. Native Niagara owns the returned component;
        -- Lua neither retains nor inspects it. Audio world context is this PS.
        spawn(niagara, template, root, H.FindOrAddFName("None"), location,
            {Pitch=0,Yaw=0,Roll=0}, 1, true, true, 0, true)
        s.levelUpVfxReturns = s.levelUpVfxReturns + 1
        if session ~= s or not s.active then return end
        local playingId = atActor(audio, event, pawn, ps)
        s.levelUpAudioReturns = s.levelUpAudioReturns + 1
        assert(finite(playingId) and playingId == math.floor(playingId), "Level-up audio return is not a scalar ID")
        s.levelUpLastPlayingId = playingId
        if playingId == 0 then s.levelUpAudioZeroReturns = s.levelUpAudioZeroReturns + 1 end
        log("epoch=" .. s.epoch .. " level_up cosmetic_returned=" .. s.levelUpCalls
            .. " old=" .. oldMilestone .. " new=" .. newMilestone .. " bot=" .. tostring(ps:IsABot())
            .. " playing_id=" .. playingId)
    end)
    levelUpBusy = false
    if not ok then
        -- Keep an uncertain cosmetic call as evidence; never retry it or replay
        -- OnPlayerLevelMilestoneChanged (which also calls TryUnlockSpecial).
        s.levelUpErrors, s.levelUpError = s.levelUpErrors + 1, tostring(err)
        log("epoch=" .. s.epoch .. " level_up cosmetic_error=" .. s.levelUpError)
    end
end

local function slowAreaColorPost(contextValue)
    local s = session
    if not s or not s.active or slowAreaBusy or (s.slowAreaDisabled and s.botSlowAreaDisabled) then return end
    local bot
    slowAreaBusy = true
    local ok, err = pcall(function()
        local actor = unwrap(contextValue)
        local engineValid = nativeValidity()
        if not engineValid(actor) or not actor:HasAuthority() or actor:IsActorBeingDestroyed() then return end
        local actorClass = path(actor:GetClass())
        if actorClass ~= SLOW_AREA and actorClass ~= SLOW_AREA_CHILD then return end
        local world, pc, _, gs = admitted(s, engineValid)
        local actorWorld, owner = actor:GetWorld(), actor:GetOwnerPlayerState()
        local ps,pawn
        ps,pawn,bot=effectOwner(s,world,pc,gs,owner,engineValid)
        if not ps or (bot and s.botSlowAreaDisabled) or (not bot and s.slowAreaDisabled) then return end
        if bot then
            local rawOwner=actor:GetOwner()
            if not engineValid(rawOwner) or rawOwner:GetAddress()~=ps:GetAddress() then return end
        end
        local instigator = actor:GetInstigatorCharacter()
        if not engineValid(actorWorld) or actorWorld:GetAddress() ~= s.world
            or not engineValid(owner) or owner:GetAddress() ~= ps:GetAddress()
            or not engineValid(instigator) or instigator:GetAddress() ~= pawn:GetAddress() then return end
        local cylinder = actor.Cylinder
        assert(engineValid(cylinder) and class(cylinder) == "StaticMeshComponent"
            and engineValid(cylinder:GetOwner()) and cylinder:GetOwner():GetAddress() == actor:GetAddress(),
            "SlowBomb cylinder ownership mismatch")
        if seen(s, actor:GetAddress(), actor:GetFullName()) then
            s.slowAreaDuplicates = s.slowAreaDuplicates + 1
            return
        end
        -- Shipped HV_SlowArea.SetTeamColor ops0-3 return on owner Authority.
        -- Its remaining body creates this transparent material on Cylinder,
        -- sets Color from GetHitIndicatorColor(1), and assigns slot0. The
        -- default Cylinder has a null override, leaving an opaque dark disc.
        -- The child inherits this same cosmetic function. Neither BeginPlay,
        -- collision/size, burn/slow gameplay, Niagara nor lifetime is replayed.
        local source = StaticFindObject(SLOW_AREA_MATERIAL)
        assert(engineValid(source) and class(source) == "Material", "Authored SlowBomb material unavailable")
        local nativeColor = owner:GetHitIndicatorColor(1)
        local color = {R=nativeColor.R, G=nativeColor.G, B=nativeColor.B, A=nativeColor.A}
        for _, value in pairs(color) do assert(finite(value), "SlowBomb indicator color is not finite") end
        s.slowAreaAttempts = s.slowAreaAttempts + 1
        local material = cylinder:CreateDynamicMaterialInstance(0, source, H.FindOrAddFName("None"))
        assert(engineValid(material) and class(material) == "MaterialInstanceDynamic"
            and engineValid(material:GetOuter()) and material:GetOuter():GetAddress() == cylinder:GetAddress(),
            "Owned SlowBomb material creation failed")
        local key = H.FindOrAddFName("Color")
        material:SetVectorParameterValue(key, color)
        cylinder:SetMaterial(0, material)
        local assigned, actual = cylinder:GetMaterial(0), material:K2_GetVectorParameterValue(key)
        assert(engineValid(assigned) and assigned:GetAddress() == material:GetAddress(), "SlowBomb material assignment failed")
        for _, channel in ipairs({"R", "G", "B", "A"}) do
            assert(finite(actual[channel]) and math.abs(actual[channel] - color[channel]) < 0.00001,
                "SlowBomb material color readback failed")
        end
        s.slowAreaReturns = s.slowAreaReturns + 1
        log("epoch=" .. s.epoch .. " SLOW_AREA material_restored=" .. s.slowAreaReturns
            .. " class=" .. class(actor) .. " native_size_lifetime_niagara=true")
    end)
    slowAreaBusy = false
    if not ok then
        -- Retire this repair alone after an uncertain cosmetic operation;
        -- keep the established effects and session running.
        if bot then s.botSlowAreaDisabled=true else s.slowAreaDisabled=true end
        s.slowAreaErrors, s.slowAreaError = s.slowAreaErrors + 1, tostring(err)
        log("epoch=" .. s.epoch .. " SLOW_AREA cosmetic_error=" .. s.slowAreaError)
    end
end

local function slamWallPost(contextValue)
    local s = session
    if not s or not s.active or slamWallBusy or (s.slamWallDisabled and s.botSlamWallDisabled) then return end
    local bot
    slamWallBusy = true
    local ok, err = pcall(function()
        local actor = unwrap(contextValue)
        local engineValid = nativeValidity()
        if not engineValid(actor) or path(actor:GetClass()) ~= SLAM_WALL
            or not actor:HasAuthority() or actor:IsActorBeingDestroyed()
            or actor.bDisabledAndMarkedForDestruction then return end
        if not engineValid(actor:GetWorld()) or actor:GetWorld():GetAddress() ~= s.world then return end
        local world, pc, _, gs = admitted(s, engineValid)
        local owner, instigator = actor:GetOwnerPlayerState(), actor:GetInstigatorCharacter()
        local ps,pawn
        ps,pawn,bot=effectOwner(s,world,pc,gs,owner,engineValid)
        if (bot and s.botSlamWallDisabled) or (not bot and s.slamWallDisabled) then return end
        if bot then
            local rawOwner=actor:GetOwner()
            if not engineValid(rawOwner) or rawOwner:GetAddress()~=ps:GetAddress() then return end
        end
        if not ps or not engineValid(owner) or owner:GetAddress() ~= ps:GetAddress()
            or not engineValid(instigator) or instigator:GetAddress() ~= pawn:GetAddress() then return end
        if seen(s, actor:GetAddress(), actor:GetFullName()) then
            s.slamWallDuplicates = s.slamWallDuplicates + 1
            return
        end
        local capsule, id, lifetime = actor.CollisionCapsule, actor.BarrageWallVFXId, actor.InitialLifeSpan
        assert(engineValid(capsule) and class(capsule) == "CapsuleComponent"
            and engineValid(capsule:GetOwner()) and capsule:GetOwner():GetAddress() == actor:GetAddress(),
            "Dubu wall capsule ownership mismatch")
        assert(id:ToString() == "WallPillar" and finite(lifetime) and lifetime > 0,
            "Dubu wall visual contract changed")
        local bucket = {}
        assert(instigator:GetNiagaraTemplate(id, bucket) == true
            and engineValid(bucket.OutTemplate) and class(bucket.OutTemplate) == "NiagaraSystem",
            "Dubu wall skin template unavailable")
        local niagara = StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
        local spawn = StaticFindObject("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached")
        local setFloat = StaticFindObject("/Script/Engine.FXSystemComponent:SetFloatParameter")
        assert(engineValid(niagara) and class(spawn) == "Function" and class(setFloat) == "Function",
            "Dubu wall renderer unavailable")
        if session ~= s or not s.active then return end
        -- Shipped HV_SlamWall BeginPlay: the authority branch enables collision
        -- and returns before ops17-33. Restore only its attached skin Niagara,
        -- relative Z=-30, auto destroy/activate, no pooling, native pre-culling,
        -- and authored LifeSpan. Do not replay scale, collision or overlap work.
        s.slamWallAttempts = s.slamWallAttempts + 1
        local component = spawn(niagara, bucket.OutTemplate, capsule, H.FindOrAddFName("None"),
            {X=0,Y=0,Z=-30}, {Pitch=0,Yaw=0,Roll=0}, 0, true, true, 0, true)
        if session ~= s or not s.active then return end
        if not engineValid(component) then
            s.slamWallCulled = s.slamWallCulled + 1
            return
        end
        assert(class(component) == "NiagaraComponent" and engineValid(component:GetOwner())
            and component:GetOwner():GetAddress() == actor:GetAddress(), "Dubu wall effect owner mismatch")
        setFloat(component, H.FindOrAddFName("LifeSpan"), lifetime)
        s.slamWallReturns = s.slamWallReturns + 1
        -- Native attachment and Niagara own cleanup; retain no component/pawn.
    end)
    slamWallBusy = false
    if not ok then
        if bot then s.botSlamWallDisabled=true else s.slamWallDisabled=true end
        s.slamWallErrors, s.slamWallError = s.slamWallErrors + 1, tostring(err)
        log("epoch=" .. s.epoch .. " SLAM_WALL cosmetic_error=" .. s.slamWallError)
    end
end

local function loadVisualClass(classPath, engineValid)
    local cls = StaticFindObject(classPath)
    if not valid(cls) or (engineValid and not engineValid(cls)) then
        cls = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
            PackageName=H.FindOrAddFName(classPath:match("^(.+)%.[^.]+$")),
            AssetName=H.FindOrAddFName(classPath:match("%.([^.]+)$"))})
    end
    assert(valid(cls) and (not engineValid or engineValid(cls))
        and class(cls)=="BlueprintGeneratedClass" and path(cls)==classPath,
        "Exact visual class unavailable: " .. classPath)
    return cls
end

local function visualVector(value, multiplier)
    local result = {X=value.X*(multiplier or 1),Y=value.Y*(multiplier or 1),Z=value.Z*(multiplier or 1)}
    for _, n in pairs(result) do assert(finite(n), "Nonfinite visual vector") end
    return result
end
local function visualUniform(n, z)
    assert(finite(n) and n>=0, "Invalid visual size")
    return {X=n,Y=n,Z=z or n}
end
local function visualComponent(actor, field, engineValid)
    local component = actor[field]
    assert(engineValid(component) and engineValid(component:GetOwner())
        and component:GetOwner():GetAddress()==actor:GetAddress(), "Visual component owner mismatch: " .. field)
    return component
end
local function visualNative(functionPath, target, ...)
    local fn=StaticFindObject(functionPath)
    assert(valid(fn) and class(fn)=="Function", "Visual native function unavailable: " .. functionPath)
    return fn(target, ...)
end
-- Observe only the authored SetTeamColor call. Inherited dispatch keeps the
-- base recipe; an actual Cannon override uses its own reviewed material and
-- ignores the base alpha/checker arguments, just as its shipping body does.
local projectileMaterials={
    helper="OSPlus_SetProjectileTeamColor",
    base="/Game/Prometheus/Blueprints/Core/Projectile_Base.Projectile_Base_C",
    materialRoot="/Game/Prometheus/Materials/Shared/",
    recipes={
        {key="base",path="/Game/Prometheus/Blueprints/Core/Projectile_Base.Projectile_Base_C",inherited=true},
        {key="cannon",path="/Game/Prometheus/Characters/MagicalPlaymaker/Abilities/CrystalCannon/Proj_CrystalCannon.Proj_CrystalCannon_C",material="M_Spirit_Temp",alpha=1},
        {key="swarm_full",path="/Game/Prometheus/Characters/EmpoweringEnchanter/Abilities/Swarm/Proj_Swarm.Proj_Swarm_C",event="SetTeamColorFullCharge",material="M_Team_Temp",alpha=1},
        {key="swarm_arrows",path="/Game/Prometheus/Characters/EmpoweringEnchanter/Abilities/Swarm/Proj_Swarm.Proj_Swarm_C",scalar=true},
        {key="trap",path="/Game/Prometheus/Blueprints/Trainings/Passive/HV_TrapMasterTrap.HV_TrapMasterTrap_C",component="TeamIndicator",material="M_Team_Temp_2",scalar=true},
        {key="familiar",path="/Game/Prometheus/Characters/CleverSummoner/Abilities/HV_Familiar.HV_Familiar_C",component="TeamIndicator",material="M_Team_Temp_2",scalar=true,
            -- Audited data-only children: no functions or new declared fields;
            -- inherited component fields retain each skin's authored defaults.
            derived={
                ["/Game/Prometheus/Characters/CleverSummoner/Abilities/HV_Familiar_SummerSplash.HV_Familiar_SummerSplash_C"]=true,
                ["/Game/Prometheus/Characters/CleverSummoner/Cafe/Abilities/HV_Familiar_Cafe.HV_Familiar_Cafe_C"]=true,
                ["/Game/Prometheus/Characters/CleverSummoner/Cafe/Abilities/HV_Familiar_Cafe_Matcha.HV_Familiar_Cafe_Matcha_C"]=true,
                ["/Game/Prometheus/Characters/CleverSummoner/Cafe/Abilities/HV_Familiar_Cafe_MilkTea.HV_Familiar_Cafe_MilkTea_C"]=true,
                ["/Game/Prometheus/Characters/CleverSummoner/Cafe/Abilities/HV_Familiar_Cafe_pumpkin.HV_Familiar_Cafe_Pumpkin_C"]=true,
                ["/Game/Prometheus/Characters/CleverSummoner/Cafe/Abilities/HV_Familiar_Cafe_Taro.HV_Familiar_Cafe_Taro_C"]=true,
                ["/Game/Prometheus/Characters/CleverSummoner/Cafe/Abilities/Bee/HV_Familiar_Bee.HV_Familiar_Bee_C"]=true,
            }},
        {key="seed",path="/Game/Prometheus/Characters/Healer/Abilities/Secondary/HV_Seed.HV_Seed_C",component="TeamIndicator",material="M_Team_Temp_2",scalar=true},
        {key="arc",path="/Game/Prometheus/Characters/Shieldz/Abilities/Beam/HV_ArcBeam.HV_ArcBeam_C",component="ArcLarge",material="M_Team_Temp",scalar=true},
    },
    cancelled={},
}
function projectileMaterials.current(s,actor,engineValid)
    if session~=s or not s.active or not engineValid(actor) or not actor:HasAuthority()
        or actor:IsActorBeingDestroyed() or actor.bDisabledAndMarkedForDestruction
        or not engineValid(actor:GetWorld()) or actor:GetWorld():GetAddress()~=s.world then return nil end
    local world,pc,_,gs=admitted(s,engineValid)
    local owner,instigator=actor:GetOwner(),actor:GetInstigatorCharacter()
    if not engineValid(owner) or not engineValid(instigator) then return nil end
    local ps,pawn,bot=effectOwner(s,world,pc,gs,owner,engineValid)
    if not ps or not pawn:IsFullyInitialized() or pawn:IsActorBeingDestroyed()
        or owner:GetAddress()~=ps:GetAddress() or instigator:GetAddress()~=pawn:GetAddress()
        or not engineValid(actor:GetInstigator()) or actor:GetInstigator():GetAddress()~=pawn:GetAddress() then return nil end
    return ps,world,bot
end
projectileMaterials.shield={
    path="/Game/Prometheus/Characters/Shieldz/HV_ShieldzShield.HV_ShieldzShield_C",
    classes={
        ["/Game/Prometheus/Characters/Shieldz/HV_ShieldzShield.HV_ShieldzShield_C"]=true,
        ["/Game/Prometheus/Characters/Shieldz/HV_ShieldzShield_Child_Strong.HV_ShieldzShield_Child_Strong_C"]=true,
        ["/Game/Prometheus/Characters/Shieldz/Moist/HV_ShieldzShield_Moist.HV_ShieldzShield_Moist_C"]=true,
        ["/Game/Prometheus/Characters/Shieldz/Moist/HV_ShieldzShield_Child_Strong_Moist.HV_ShieldzShield_Child_Strong_Moist_C"]=true,
        ["/Game/Prometheus/Characters/Shieldz/Shogun/HV_ShieldzShield_Shogun.HV_ShieldzShield_Shogun_C"]=true,
        ["/Game/Prometheus/Characters/Shieldz/Shogun/HV_ShieldzShield_Child_Strong_Shogun.HV_ShieldzShield_Child_Strong_Shogun_C"]=true,
        ["/Game/Prometheus/Characters/Shieldz/SummerSplash/HV_ShieldzShield_SummerSplash.HV_ShieldzShield_SummerSplash_C"]=true,
        ["/Game/Prometheus/Characters/Shieldz/SummerSplash/HV_ShieldzShield_Child_Strong_SummerSplash.HV_ShieldzShield_Child_Strong_SummerSplash_C"]=true,
    },
}
function projectileMaterials.shieldScalePost(contextValue)
    local s,route=session,projectileMaterials.shield
    if not s or not s.active or not s.asherShieldReady or s.asherShieldDisabled or route.busy then return end
    route.busy=true
    local began=os.clock()
    s.asherShieldCallbacks=(s.asherShieldCallbacks or 0)+1
    local ok,err=pcall(function()
        local actor,engineValid=unwrap(contextValue),nativeValidity()
        s.asherShieldOutcome="actor_not_current"
        if not engineValid(actor) or not route.classes[path(actor:GetClass())]
            or not actor:HasAuthority() or actor:IsActorBeingDestroyed() or actor.bDisabledAndMarkedForDestruction
            or not engineValid(actor:GetWorld()) or actor:GetWorld():GetAddress()~=s.world then return end
        local component=actor.ShieldForce
        s.asherShieldActor=path(actor)
        s.asherShieldOutcome="component_not_current"
        if not engineValid(component) or class(component)~="NiagaraComponent"
            or not engineValid(component:GetOwner()) or component:GetOwner():GetAddress()~=actor:GetAddress() then return end
        local value=component:K2_GetComponentScale()
        local scale={X=value.X,Y=value.Y,Z=value.Z}
        for _,number in pairs(scale)do assert(finite(number),"Asher shield effect scale is not finite")end
        s.asherShieldBefore=scale.X..","..scale.Y..","..scale.Z
        -- Stock BeginPlay finishes native actor/collision sizing, then unwinds
        -- to a client-only suffix which normalizes this Niagara's world Z to X.
        -- Observe that exact lifecycle event; no Tick, timer or scan is added.
        -- A repeated Begin notification with the correct scale needs no work.
        if math.abs(scale.Z-scale.X)<=1e-6*math.max(1,math.abs(scale.X)) then
            s.asherShieldUnchanged=(s.asherShieldUnchanged or 0)+1
            s.asherShieldOutcome="already_normalized"
            return
        end
        local function current()
            if session~=s or not s.active or not engineValid(actor) or not engineValid(component)
                or not engineValid(actor.ShieldForce) or actor.ShieldForce:GetAddress()~=component:GetAddress()
                or not engineValid(component:GetOwner()) or component:GetOwner():GetAddress()~=actor:GetAddress() then return false end
            local admittedOK,ps=pcall(projectileMaterials.current,s,actor,engineValid)
            return admittedOK and ps~=nil
        end
        s.asherShieldOutcome="admission_rejected"
        if not current() then return end
        local desired={X=scale.X,Y=scale.Y,Z=scale.X}
        s.asherShieldOutcome="native_write_started"
        visualNative("/Script/Engine.SceneComponent:SetWorldScale3D",component,desired)
        if not current() then return end
        local result=component:K2_GetComponentScale()
        local actual={X=result.X,Y=result.Y,Z=result.Z}
        if not current() then return end
        for _,axis in ipairs({"X","Y","Z"})do
            assert(finite(actual[axis]) and math.abs(actual[axis]-desired[axis])<=1e-5*math.max(1,math.abs(desired[axis])),
                "Asher shield effect scale readback differs")
        end
        s.asherShieldAfter=actual.X..","..actual.Y..","..actual.Z
        s.asherShieldWrites=(s.asherShieldWrites or 0)+1
        s.asherShieldOutcome="normalized"
    end)
    local elapsed=(os.clock()-began)*1000
    s.asherShieldTotalMs=(s.asherShieldTotalMs or 0)+elapsed
    s.asherShieldMaxMs=math.max(s.asherShieldMaxMs or 0,elapsed)
    route.busy=false
    if not ok and session==s and s.active then
        s.asherShieldDisabled=true
        s.asherShieldError=tostring(err)
        s.asherShieldOutcome="error"
    end
end
function projectileMaterials.prepareShieldScale(s)
    local route=projectileMaterials.shield
    if not route.attempted then
        route.attempted=true -- Never repeat an uncertain hook registration.
        local ok,err=pcall(function()
            loadVisualClass(route.path)
            local hook=route.path..":ReceiveBeginPlay"
            assert(class(StaticFindObject(hook))=="Function","Native Asher shield event unavailable")
            -- Pinned /Game hooks run after the actual Blueprint event.
            RegisterHook(hook,projectileMaterials.shieldScalePost)
            route.ready=true
        end)
        if not ok then route.error=tostring(err)end
    end
    s.asherShieldReady=route.ready==true
    s.asherShieldError=route.error
end
function projectileMaterials.scalar(recipe,s,actor,ps,engineValid)
    local function check(component)
        local currentPS=projectileMaterials.current(s,actor,engineValid)
        if not currentPS or currentPS:GetAddress()~=ps:GetAddress() then error(projectileMaterials.cancelled,0) end
        if component then
            assert(engineValid(component) and engineValid(component:GetOwner()) and component:GetOwner():GetAddress()==actor:GetAddress(),
                "Projectile cosmetic component owner changed")
        end
    end
    local function component(field)
        check();local value=actor[field];check(value)
        assert(value:IsA(StaticFindObject("/Script/Engine.PrimitiveComponent")),"Projectile cosmetic component type mismatch")
        return value
    end
    local function material(assetPath)
        local value=StaticFindObject(assetPath)
        assert(engineValid(value) and class(value)=="Material","Authored scalar projectile material unavailable")
        return value
    end
    local function call(functionPath,target,owned,...)
        check(owned);local result=visualNative(functionPath,target,...);check(owned);return result
    end
    if recipe.key=="swarm_arrows" then
        check();local relationship=ps:GetRelationshipToLocalPlayer();check()
        if relationship~=3 then return 0 end -- source only shows opponent arrows
        local first,second=component("ArrowMesh1"),component("ArrowMesh2")
        local fire=material("/Game/Prometheus/Rock/RockMain/Meshes/M_Fireball.M_Fireball")
        call("/Script/Engine.SceneComponent:SetVisibility",first,first,true,false)
        call("/Script/Engine.SceneComponent:SetVisibility",second,second,true,false)
        call("/Script/Engine.PrimitiveComponent:SetMaterial",first,first,0,fire)
        call("/Script/Engine.PrimitiveComponent:SetMaterial",second,second,0,fire)
        return 2 -- shipping repeats the identical second SetMaterial; no effect to replay
    end
    local mesh=component(recipe.component)
    local source=material(projectileMaterials.materialRoot..recipe.material.."."..recipe.material)
    check();local hit=ps:GetHitIndicatorColor(1);local color={R=hit.R,G=hit.G,B=hit.B,A=hit.A};check()
    for _,value in pairs(color)do assert(finite(value),"Invalid projectile hit color")end
    local mid=call("/Script/Engine.PrimitiveComponent:CreateDynamicMaterialInstance",mesh,mesh,0,source,H.FindOrAddFName("None"))
    assert(engineValid(mid) and class(mid)=="MaterialInstanceDynamic","Projectile dynamic material unavailable")
    call("/Script/Engine.MaterialInstanceDynamic:SetVectorParameterValue",mid,mesh,H.FindOrAddFName("Color"),color)
    call("/Script/Engine.PrimitiveComponent:SetMaterial",mesh,mesh,0,mid)
    if recipe.key=="familiar" or recipe.key=="seed" then
        check();local red=ps:GetTeamColor().R;check();assert(finite(red),"Invalid projectile team tint")
        if recipe.key=="familiar" then
            local blob=component("SK_CleverSummoner_Blob_Default")
            call("/Script/Engine.MeshComponent:SetScalarParameterValueOnMaterials",blob,blob,H.FindOrAddFName("EnemyTint"),red)
        else
            local seed=component("SkeletalMesh")
            local asset=red==0 and "/Game/Prometheus/Maps/EnvironmentArt/ArenaMain4/Arena/Materials/HealerSecondaryMaterial.HealerSecondaryMaterial"
                or "/Game/Prometheus/Maps/EnvironmentArt/Debug_Materials/EnvironmentDebug_Red.EnvironmentDebug_Red"
            call("/Script/Engine.PrimitiveComponent:SetMaterial",seed,seed,0,material(asset))
        end
        return 2
    end
    return 1
end
function projectileMaterials.post(recipe,context,alphaValue,checkeredValue)
    local s=session
    if not s or not s.active or projectileMaterials.busy then return end
    local count=s.projectileMaterials and s.projectileMaterials[recipe.key]
    if not count or count.disabled and s.botProjectileMaterials[recipe.key].disabled then return end
    projectileMaterials.busy=true
    local ok,err=pcall(function()
        local engineValid=nativeValidity()
        local actor=unwrap(context)
        local ps,world,bot=projectileMaterials.current(s,actor,engineValid)
        if bot then count=s.botProjectileMaterials[recipe.key] end
        if count.disabled then return end
        if not ps then count.rejected=count.rejected+1;return end
        local classObject=StaticFindObject(recipe.path)
        local actorClassPath=path(actor:GetClass())
        if not engineValid(classObject) or not actor:IsA(classObject)
            or (not recipe.inherited and actorClassPath~=recipe.path and not (recipe.derived and recipe.derived[actorClassPath])) then count.rejected=count.rejected+1;return end
        if recipe.scalar then
            count.attempted=count.attempted+1
            local rendered=projectileMaterials.scalar(recipe,s,actor,ps,engineValid)
            count.returned=count.returned+1;count.components=count.components+rendered
            return
        end
        -- SetTeamColor's actual positional signature is AlphaAmount(double),
        -- UseCheckered(bool). No input replacement or lifecycle invocation.
        local alpha,checkered=unwrap(alphaValue),unwrap(checkeredValue)
        if recipe.alpha then alpha,checkered=recipe.alpha,false end
        if not finite(alpha) or math.abs(alpha)>=1000000 or type(checkered)~="boolean" then count.rejected=count.rejected+1;return end
        local name=recipe.material or (checkered and "M_Team_Temp_Checkered" or "M_Team_Temp")
        local material=StaticFindObject(projectileMaterials.materialRoot..name.."."..name)
        assert(engineValid(material) and class(material)=="Material","Reviewed projectile team material unavailable")
        local helper=helperInWorld(s,world,engineValid,s.helper)
        local method=bot and "OSPlus_SetBotProjectileTeamColor" or projectileMaterials.helper
        local fn=StaticFindObject(s.helperPath..":"..method)
        assert(engineValid(fn) and class(fn)=="Function","Typed projectile material helper unavailable")
        local currentPS=projectileMaterials.current(s,actor,engineValid)
        if not currentPS or currentPS:GetAddress()~=ps:GetAddress() then count.rejected=count.rejected+1;return end
        count.attempted=count.attempted+1
        fn(helper,actor,ps,material,alpha)
        if session~=s or not s.active then return end
        currentPS=projectileMaterials.current(s,actor,engineValid)
        if not currentPS or currentPS:GetAddress()~=ps:GetAddress() then count.rejected=count.rejected+1;return end
        assert(helper.ProjectileMaterialsSucceeded==true and helper.ProjectileMaterialsResult==1,
            "Typed projectile material helper rejected: "..tostring(helper.ProjectileMaterialsResult))
        local components=helper.ProjectileMaterialsCount
        assert(type(components)=="number" and components>=0 and components<=64 and components%1==0,"Invalid projectile material receipt")
        count.returned=count.returned+1;count.components=count.components+components
    end)
    projectileMaterials.busy=false
    if not ok then
        if err==projectileMaterials.cancelled then count.rejected=count.rejected+1
        else count.errors=count.errors+1;count.disabled=true;count.error=tostring(err) end
    end
end
function projectileMaterials.prepare(s)
    s.projectileMaterials={}
    s.botProjectileMaterials={}
    local helperReady=class(StaticFindObject(s.helperPath..":"..projectileMaterials.helper))=="Function"
    for _,recipe in ipairs(projectileMaterials.recipes)do
        local readyForRecipe=helperReady or recipe.scalar
        local count={attempted=0,returned=0,rejected=0,components=0,errors=0,disabled=not readyForRecipe}
        s.projectileMaterials[recipe.key]=count
        if readyForRecipe and not recipe.attempted then
            local ok,err=pcall(function()
                loadVisualClass(recipe.path)
                local hook=recipe.path..":"..(recipe.event or "SetTeamColor")
                assert(class(StaticFindObject(hook))=="Function","Authored projectile team-color function unavailable")
                recipe.attempted=true -- uncertain native registration is never retried
                RegisterHook(hook,function(...)projectileMaterials.post(recipe,...)end)
                recipe.ready=true
            end)
            if not ok then recipe.error=tostring(err) end
        end
        count.disabled=count.disabled or not recipe.ready
        count.error=recipe.error
        s.botProjectileMaterials[recipe.key]={attempted=0,returned=0,rejected=0,components=0,errors=0,
            disabled=count.disabled or s.helperPath~=HOST_HELPER}
    end
end
function projectileMaterials.coverage(counts)
    local rows={}
    for _,recipe in ipairs(projectileMaterials.recipes)do
        local c=counts and counts[recipe.key]
        if c then rows[#rows+1]=recipe.key..":"..c.attempted.."/"..c.returned.."/"..c.components.."/"..c.rejected.."/"..c.errors
            ..(c.disabled and ":disabled" or "")..(c.error and ":"..c.error or "") end
    end
    return table.concat(rows,",")
end
local function startActorAudio(s)
    if not actorAudioModule and not creationEffectsModule then return end -- Earlier bundle schemas remain usable.
    if (actorAudioModule and not actorAudio) or (creationEffectsModule and not creationEffects) then
        local function audioValid(object)
            return valid(object) and StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(
                H.GetKismetSystemLibrary(), object) == true
        end
        local providers = {
            active=function() return session ~= nil and session.active == true end,
            valid=audioValid, objectPath=path, findObject=StaticFindObject,
            loadClass=function(classPath) return loadVisualClass(classPath, audioValid) end,
            invoke=visualNative, name=H.FindOrAddFName,
            prepare=function(key,actor,pawn)
                assert(key=="atlas_halo","Unreviewed actor audio preparation")
                local current=session
                if not current or not current.active or not audioValid(actor.ParticleRef) then return false end
                local particle,root=actor.ParticleRef,actor.NiagaraRoot
                if class(particle)~="NiagaraComponent" or not audioValid(root) or not audioValid(root:GetOwner())
                    or root:GetOwner():GetAddress()~=actor:GetAddress() or not audioValid(particle:GetAttachParent())
                    or particle:GetAttachParent():GetAddress()~=root:GetAddress() then return false end
                local world=admitted(current,audioValid)
                local helper=helperInWorld(current,world,audioValid,current.helper)
                local owner=actor:GetOwnerPlayerState()
                assert(audioValid(owner) and audioValid(owner:GetPawn()) and owner:GetPawn():GetAddress()==pawn:GetAddress(),"Atlas audio owner changed")
                local fn
                if current.helperPath==HOST_HELPER and owner:IsABot() then fn=helper.OSPlus_BindBotAtlasHaloDestroyed
                else fn=helper.OSPlus_BindAtlasHaloDestroyed end
                assert(valid(fn) and class(fn)=="Function","Cooked Atlas audio binding unavailable")
                local before=helper.AtlasAudioBindReturns
                assert(finite(before) and before>=0 and before==math.floor(before),"Atlas audio binding counter unavailable")
                fn(helper,actor,owner)
                assert(helper.AtlasAudioBound==true and helper.AtlasAudioBindResult==1
                    and helper.AtlasAudioBindReturns==before+1,"Atlas audio binding rejected")
                return session==current and current.active
            end,
            world=function()
                local viewport=H.GetGameViewportClient()
                return audioValid(viewport) and viewport:GetWorld() or nil
            end,
            resolve=function(actor, ending)
                local current = session
                if not current or not current.active or not audioValid(actor) or not actor:HasAuthority()
                    or (not ending and (actor:IsActorBeingDestroyed() or actor.bDisabledAndMarkedForDestruction)) then return nil end
                local world, pc, _, gs = admitted(current, audioValid)
                local actorWorld, owner, instigator = actor:GetWorld(), actor:GetOwner(), actor:GetInstigator()
                if not audioValid(actorWorld) or actorWorld:GetAddress() ~= current.world
                    or not audioValid(owner) or not audioValid(instigator) then return nil end
                local ps, pawn, bot = effectOwner(current,world,pc,gs,owner,audioValid)
                if not ps or owner:GetAddress() ~= ps:GetAddress() or instigator:GetAddress() ~= pawn:GetAddress()
                    or not pawn:IsFullyInitialized() or pawn:IsActorBeingDestroyed()
                    or not audioValid(actor:GetInstigatorCharacter())
                    or actor:GetInstigatorCharacter():GetAddress() ~= pawn:GetAddress() then return nil end
                return pawn,bot
            end,
        }
        if actorAudioModule and not actorAudio then actorAudio = actorAudioModule.new(providers) end
        if creationEffectsModule and not creationEffects then creationEffects = creationEffectsModule.new(providers) end
    end
    s.actorAudioReady = actorAudio and actorAudio.start() or false
    s.creationReady = creationEffects and creationEffects.start() or false
end

local coreFlipHit={path="/Game/Prometheus/Blueprints/Core/Rock_Base.Rock_Base_C",attempted=false,ready=false,busy=false}
function coreFlipHit.post(contextValue,unusedHitData,playerValue,unusedActor,unusedType,clearedValue)
    local s=session
    if not s or not s.active or coreFlipHit.busy or unwrap(clearedValue)~=true then return end
    coreFlipHit.busy=true
    local ok,err=pcall(function()
        local engineValid=nativeValidity()
        local core,player=unwrap(contextValue),unwrap(playerValue)
        local world,pc,_,gs=admitted(s,engineValid)
        local function current()
            if session~=s or not s.active or not engineValid(core) or not core:HasAuthority()
                or path(core:GetClass())~=coreFlipHit.path or core:IsActorBeingDestroyed()
                or not engineValid(core:GetWorld()) or core:GetWorld():GetAddress()~=world:GetAddress()
                or not engineValid(gs.CurrentRock) or gs.CurrentRock:GetAddress()~=core:GetAddress() then return false end
            local ps=effectOwner(s,world,pc,gs,player,engineValid)
            return ps and engineValid(player) and ps:GetAddress()==player:GetAddress()
        end
        if not current()then return end
        local mesh=core.Mesh
        assert(engineValid(mesh) and engineValid(mesh:GetOwner()) and mesh:GetOwner():GetAddress()==core:GetAddress(),"Core Flip mesh owner changed")
        local template=StaticFindObject("/Game/Prometheus/Commons/VFX/Strike/FilpStrike/NS_VFX_FlipStrike_Hit.NS_VFX_FlipStrike_Hit")
        local library=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
        assert(engineValid(template) and engineValid(library),"Core Flip hit renderer unavailable")
        if not current()then return end
        -- Rock_Base.OnKnockedBack entry2338 branches authority away from
        -- 2931..3081. Restore only the bDidHitClearFlip burst at2973; do not
        -- replay OnKnockedBack, knockback text, hit data or gameplay timers.
        s.coreFlipHitAttempts=(s.coreFlipHitAttempts or 0)+1
        local component=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library,
            template,mesh,H.FindOrAddFName("Rock_Center"),{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=90},0,true,true,0,true)
        if current()then
            if engineValid(component)then s.coreFlipHitReturns=(s.coreFlipHitReturns or 0)+1
            else s.coreFlipHitEmpty=(s.coreFlipHitEmpty or 0)+1 end
        end
    end)
    coreFlipHit.busy=false
    if not ok and session==s and s.active then
        s.coreFlipHitErrors=(s.coreFlipHitErrors or 0)+1;s.coreFlipHitError=tostring(err)
    end
end
function coreFlipHit.prepare(s)
    if not coreFlipHit.attempted then
        local ok,err=pcall(function()
            loadVisualClass(coreFlipHit.path)
            local event=coreFlipHit.path..":OnKnockedBack"
            assert(class(StaticFindObject(event))=="Function","Core Flip hit event unavailable")
            coreFlipHit.attempted=true
            RegisterHook(event,coreFlipHit.post)
            coreFlipHit.ready=true
        end)
        if not ok then s.coreFlipHitError=tostring(err)end
    end
end
-- Ordinary knockback's multicast implementation exits on Authority before
-- calling Character_Base.SpawnHitEffects, so observe the multicast POST too.
-- The separate no-knockback hit route still reaches the native parent renderer.
-- These native routes are exclusive on Authority; neither callback replays
-- the original multicast, movement, damage, or Blueprint audio/gameplay.
-- Only borrowed POD fields cross Lua. Owning hit/skin maps remain native/BP.
local characterHit = {
    hook="/Script/Prometheus.PMCharacter:SpawnHitEffects",
    knockbackHook="/Script/Prometheus.PMCharacter:ApplyKnockBackResults_Multicast",
    cancelled={},
}
function characterHit.current(s, target, instigator, engineValid)
    local ok,world,pc,_,gs=pcall(admitted,s,engineValid)
    if not ok then return nil,"session" end
    local characterClass=StaticFindObject("/Script/Prometheus.PMCharacter")
    if not engineValid(characterClass) then return nil,"class" end
    local function same(a,b)
        return engineValid(a) and engineValid(b) and a:GetAddress()==b:GetAddress()
    end
    local function currentPawn(pawn)
        if not engineValid(pawn) or not pawn:IsA(characterClass) then return false,"character" end
        if not pawn:HasAuthority() then return false,"authority" end
        if pawn:IsActorBeingDestroyed() or not pawn:IsFullyInitialized() then return false,"lifecycle" end
        if not same(pawn:GetWorld(),world) then return false,"world" end
        local ps=pawn.PlayerState
        if not engineValid(ps) or not ps:HasAuthority() or not same(ps:GetWorld(),world)
            or not same(ps:GetPawn(),pawn) then return false,"player_state" end
        local count,matches=gs.PlayerArray:GetArrayNum(),0
        if count<1 or count>32 then return false,"roster_bound" end
        for index=1,count do if same(unwrap(gs.PlayerArray[index]),ps) then matches=matches+1 end end
        if matches~=1 then return false,"roster" end
        -- Bots are genuine hit targets/instigators in Practice. Human pawns
        -- additionally retain the session's controller/connection admission.
        if not ps:IsABot() then
            if s.preserveReplicationHost then
                local _,human=hostHumanPlayer(world,pc,gs,ps,engineValid,true)
                if not same(human,pawn) then return false,"human_connection" end
            elseif not same(pc.PlayerState,ps) or not same(pc.Pawn,pawn)
                or not ps:IsLocalPlayer() or not pawn:IsLocallyControlled() then return false,"local_player" end
        end
        return true
    end
    local targetOK,targetReason=currentPawn(target)
    if not targetOK then return nil,"target_"..targetReason end
    local instigatorOK,instigatorReason=currentPawn(instigator)
    if not instigatorOK then return nil,"instigator_"..instigatorReason end
    local keeper=gs.NiagaraKeeper
    if not engineValid(keeper) or class(keeper)~="PMNiagaraKeeper"
        or not same(keeper:GetWorld(),world) or not same(keeper:GetOwner(),gs) then return nil,"keeper" end
    return world
end
function characterHit.audio(s,target,instigator,data,fxId,engineValid)
    if s.characterHitAudioDisabled then return end
    local ok,err=pcall(function()
        local function current()
            if session~=s or not s.active or not characterHit.current(s,target,instigator,engineValid) then
                error(characterHit.cancelled,0)
            end
        end
        local function invoke(pathName,receiver,...)
            local fn=StaticFindObject(pathName)
            assert(engineValid(receiver) and valid(fn) and class(fn)=="Function","Character hit audio function unavailable")
            current()
            local result=fn(receiver,...)
            current()
            return result
        end
        local function rtpc(value)
            assert(finite(value),"Character hit audio amount is not finite")
            local library=StaticFindObject("/Script/AkAudio.Default__AkGameplayStatics")
            local parameter=StaticFindObject("/Game/WwiseAudio/Game_Parameters/Default_Work_Unit/cha/Knockback.Knockback")
            assert(engineValid(parameter) and class(parameter)=="AkRtpc","Character hit Knockback audio parameter unavailable")
            invoke("/Script/AkAudio.AkGameplayStatics:SetRTPCValue",library,parameter,value,0,target,H.FindOrAddFName("None"))
            s.characterHitAudioRtpcReturns=(s.characterHitAudioRtpcReturns or 0)+1
        end
        local function play(kind,event,emitter,mixOwner)
            assert(engineValid(event) and class(event)=="AkAudioEvent","Character hit audio event unavailable")
            local library=StaticFindObject("/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C")
            current()
            s.characterHitAudioAttempts=(s.characterHitAudioAttempts or 0)+1
            local id
            if kind=="AkEventActor" then
                id=invoke("/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:"..kind,library,event,emitter,target)
            else
                id=invoke("/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:"..kind,library,event,emitter,mixOwner,target)
            end
            assert(finite(id) and id==math.floor(id),"Character hit audio returned no playing ID")
            s.characterHitAudioReturns=(s.characterHitAudioReturns or 0)+1
            if id==0 then s.characterHitAudioZeroReturns=(s.characterHitAudioZeroReturns or 0)+1
            else s.characterHitAudioPlaying=(s.characterHitAudioPlaying or 0)+1 end
        end
        current()
        local name=H.FindOrAddFName(fxId)
        -- Character_Base.ShouldPlayHitSounds tests an empty, never-written
        -- local IgnoreList. Its non-const FName ref cannot be seeded through
        -- pinned UE4SS's out-only scalar marshaller. Preserve the verified
        -- empty-list result; Rock_Base has a separate policy, not used here.
        -- Original AbilitySpecificSoundSetups: only Flurry writes Amount.
        if fxId=="Flurry" then rtpc(data.Amount) end
        local output={}
        local found=invoke("/Script/Prometheus.PMCharacter:GetHitSoundEvent",instigator,name,output)
        assert(type(found)=="boolean","Character hit sound lookup returned no result")
        if found and engineValid(output.OutEvent) then
            local locallyControlled=target:IsLocallyControlled();current()
            local location=target:K2_GetActorLocation();current()
            local point={X=location.X,Y=location.Y,Z=location.Z}
            for _,value in pairs(point) do assert(finite(value),"Character hit sound location is not finite") end
            play("AkEventLocation",output.OutEvent,point,locallyControlled and target or instigator)
        else
            s.characterHitAudioMissing=(s.characterHitAudioMissing or 0)+1
        end
        -- The remaining SpawnHitEffects audio suffix belongs to the local
        -- victim, independently of the optional ability-specific cue above.
        local locallyControlled=target:IsLocallyControlled();current()
        if locallyControlled then
            rtpc(data.PlayerKnockbackPostMitAmount)
            local event=StaticFindObject("/Game/WwiseAudio/Events/sfx/sfx_cha/sfx_cha_generic/sfx_cha_generic_takedamage.sfx_cha_generic_takedamage")
            play("AkEventActor",event,target,target)
        end
    end)
    if not ok and err~=characterHit.cancelled and session==s and s.active then
        s.characterHitAudioErrors=(s.characterHitAudioErrors or 0)+1
        s.characterHitAudioError=tostring(err)
        s.characterHitAudioDisabled=true -- Never repeat an uncertain audio call.
    end
end
function characterHit.dispatch(contextValue, instigatorValue, dataValue, boundary)
    local s=session
    if not s then return end
    -- Record the event boundary before any admission or readiness filtering.
    -- F6 can distinguish an absent callback from a rejected/inactive pawn.
    s.characterHitObserved=(s.characterHitObserved or 0)+1
    local observed=boundary=="knockback" and "characterHitKnockbackObserved" or "characterHitDirectObserved"
    s[observed]=(s[observed] or 0)+1
    if not s.active then s.characterHitInactiveObserved=(s.characterHitInactiveObserved or 0)+1 return end
    if not s.characterHitReady then s.characterHitUnreadyObserved=(s.characterHitUnreadyObserved or 0)+1 return end
    if s.characterHitDisabled then s.characterHitDisabledObserved=(s.characterHitDisabledObserved or 0)+1 return end
    if characterHit.busy then s.characterHitReentrant=(s.characterHitReentrant or 0)+1 return end
    characterHit.busy=true
    local ok,err=pcall(function()
        local engineValid=nativeValidity()
        local target,instigator=unwrap(contextValue),unwrap(instigatorValue)
        local world,rejected=characterHit.current(s,target,instigator,engineValid)
        if not world then
            s.characterHitRejected=(s.characterHitRejected or 0)+1
            s.characterHitLastRejected=rejected
            return
        end
        local data=unwrap(dataValue)
        local direction=data.NormalizedDirection
        local vector={X=direction.X,Y=direction.Y,Z=direction.Z}
        for _,value in pairs(vector) do assert(finite(value),"Character hit direction is not finite") end
        local hitType=data.HitType
        assert(finite(hitType) and hitType==math.floor(hitType) and hitType>=0 and hitType<5,
            "Character hit type is outside the native enum")
        local fxId=data.FXId:ToString()
        assert(type(fxId)=="string" and #fxId<=256,"Character hit effect ID is invalid")
        local helper=helperInWorld(s,world,engineValid,s.helper)
        local fn=StaticFindObject(s.helperPath..":OSPlus_RenderCharacterHit")
        assert(engineValid(fn) and class(fn)=="Function","Character hit helper is unavailable")
        if session~=s or not s.active or not characterHit.current(s,target,instigator,engineValid) then return end
        s.characterHitAttempts=(s.characterHitAttempts or 0)+1
        fn(helper,target,instigator,vector,H.FindOrAddFName(fxId),hitType)
        if session~=s or not s.active then return end
        if not characterHit.current(s,target,instigator,engineValid) then return end
        helper=helperInWorld(s,world,engineValid,s.helper)
        local result=helper.CharacterHitResult
        assert(finite(result) and result==math.floor(result) and (result==1
            or (result>=10 and result<=16) or (result>=100 and result<=112)),
            "Character hit helper result is outside its contract")
        s.characterHitReturns=(s.characterHitReturns or 0)+1
        s.characterHitOutcomes=s.characterHitOutcomes or {}
        s.characterHitOutcomes[result]=(s.characterHitOutcomes[result] or 0)+1
        s.characterHitLastResult=result
        s.characterHitLastId=fxId
        -- The helper distinguishes no authored template/native empty return from a
        -- created component. A successful dispatch is never visual acceptance.
        if result==1 then
            s.characterHitCreated=(s.characterHitCreated or 0)+1
        end
        -- The direct parent event continues into its shipping Blueprint audio
        -- after this hook. Only the upstream Authority return skips that suffix.
        if boundary=="knockback" then characterHit.audio(s,target,instigator,data,fxId,engineValid) end
    end)
    characterHit.busy=false
    if not ok and session==s and s.active then
        s.characterHitErrors=(s.characterHitErrors or 0)+1
        s.characterHitError=tostring(err)
        s.characterHitDisabled=true -- Do not retry an uncertain native dispatch.
    end
end
function characterHit.post(contextValue, instigatorValue, dataValue)
    characterHit.dispatch(contextValue,instigatorValue,dataValue,"direct")
end
function characterHit.knockbackPost(contextValue, dataValue, _, instigatorValue)
    -- Exact native RPC order is Data, InstigatingPlayer, InstigatingActor,
    -- KnockingActor, KnockBackType, Speed, Duration, StunDuration, Rotation,
    -- bIsStaggered. Read only the same three fields used by SpawnHitEffects.
    characterHit.dispatch(contextValue,instigatorValue,dataValue,"knockback")
end
function characterHit.prepare(s)
    local fn=StaticFindObject(s.helperPath..":OSPlus_RenderCharacterHit")
    if not valid(fn) or class(fn)~="Function" then return end -- Earlier bundles.
    if not characterHit.attempted then
        characterHit.attempted=true
        local ok,err=pcall(function()
            assert(class(StaticFindObject(characterHit.hook))=="Function","Native character hit event is unavailable")
            assert(class(StaticFindObject(characterHit.knockbackHook))=="Function","Native knockback result event is unavailable")
            RegisterHook(characterHit.hook,function() end,characterHit.post)
            RegisterHook(characterHit.knockbackHook,function() end,characterHit.knockbackPost)
            characterHit.ready=true
        end)
        if not ok then characterHit.error=tostring(err) end
    end
    s.characterHitReady=characterHit.ready==true
    s.characterHitError=characterHit.error
end
local function visualScale(component, scale)
    visualNative("/Script/Engine.SceneComponent:SetWorldScale3D", component, scale)
end
local visualCancelled={}
local function visualContinue(s, actor, engineValid, component)
    if session~=s or not s.active or not engineValid(actor) or actor:IsActorBeingDestroyed()
        or not engineValid(actor:GetWorld()) or actor:GetWorld():GetAddress()~=s.world then
        error(visualCancelled,0)
    end
    if component and (not engineValid(component) or not engineValid(component:GetOwner())
        or component:GetOwner():GetAddress()~=actor:GetAddress()) then error(visualCancelled,0) end
    if session~=s or not s.active then error(visualCancelled,0) end
end
local function visualColor(s, actor, component, ps, engineValid)
    visualContinue(s,actor,engineValid,component)
    local color=ps:GetHitIndicatorColor(1)
    visualContinue(s,actor,engineValid,component)
    local copy={R=color.R,G=color.G,B=color.B,A=color.A}
    for _, n in pairs(copy) do assert(finite(n), "Invalid visual team color") end
    visualNative("/Script/Engine.FXSystemComponent:SetColorParameter",component,H.FindOrAddFName("TeamColor"),copy)
end
local function visualTemplate(s, pawn, id, engineValid)
    local bucket={}
    if pawn:GetNiagaraTemplate(id,bucket)~=true or not engineValid(bucket.OutTemplate) then
        s.visualTemplatesMissing=(s.visualTemplatesMissing or 0)+1
        s.visualLastMissingTemplate=id:ToString()
        return nil
    end
    assert(class(bucket.OutTemplate)=="NiagaraSystem", "Visual template class mismatch")
    return bucket.OutTemplate
end

-- The two Oni primary projectiles inherit their visual event from a shared
-- parent. Observe its actual multicast, never the gameplay DoHitEffects body.
-- Exact native spawn calls retain current skin templates. Owned beam receipts
-- replace only the skipped cosmetic array entry and retire on native destruction
-- or Stop; the game's owning array is not read/written from Lua.
function oniChain.identity(object)
    return {address=object:GetAddress(),path=path(object),name=object:GetFullName()}
end
function oniChain.matches(object,receipt,engineValid)
    return receipt and engineValid(object) and object:GetAddress()==receipt.address
        and object:GetFullName()==receipt.name and path(object)==receipt.path
end
function oniChain.current(s,actor,from,to,engineValid)
    if session~=s or not s.active or not engineValid(actor) or not actor:HasAuthority()
        or actor:IsActorBeingDestroyed() or not oniChain.classes[path(actor:GetClass())]
        or actor.bShouldPropagate~=true or not engineValid(from) or not engineValid(to) then return nil end
    local world,pc,_,gs=admitted(s,engineValid)
    for _,endpoint in ipairs({actor,from,to})do
        if not engineValid(endpoint) or endpoint:IsActorBeingDestroyed()
            or not engineValid(endpoint:GetWorld()) or endpoint:GetWorld():GetAddress()~=s.world then return nil end
    end
    local owner,instigator=actor:GetOwner(),actor:GetInstigatorCharacter()
    local ps,pawn=effectOwner(s,world,pc,gs,owner,engineValid)
    if not ps or not engineValid(owner) or owner:GetAddress()~=ps:GetAddress()
        or not engineValid(instigator) or instigator:GetAddress()~=pawn:GetAddress()
        or not pawn:IsFullyInitialized() then return nil end
    return pawn
end
function oniChain.destroy(s,receipt,engineValid)
    if receipt.retired then return end
    receipt.retired=true
    local viewport=H.GetGameViewportClient()
    if not engineValid(viewport) or not engineValid(viewport:GetWorld())
        or viewport:GetWorld():GetAddress()~=s.world then return end
    local component=StaticFindObject(receipt.component.path)
    if not oniChain.matches(component,receipt.component,engineValid) or class(component)~="NiagaraComponent"
        or not oniChain.matches(component:GetOwner(),receipt.owner,engineValid)
        or not engineValid(component:GetWorld()) or component:GetWorld():GetAddress()~=s.world then return end
    -- K2_DestroyComponent admits the component itself as its explicit Object.
    visualNative("/Script/Engine.ActorComponent:K2_DestroyComponent",component,component)
    s.oniChainCleaned=(s.oniChainCleaned or 0)+1
end
function oniChain.retire(s,actor)
    if not s.oniChainBeams then return end
    local engineValid=nativeValidity()
    local problem
    for key,group in pairs(s.oniChainBeams)do
        if not actor or oniChain.matches(actor,group.actor,engineValid) then
            s.oniChainBeams[key]=nil
            for _,receipt in ipairs(group.beams)do
                s.oniChainPending=math.max(0,(s.oniChainPending or 0)-1)
                local ok,err=pcall(oniChain.destroy,s,receipt,engineValid)
                if not ok then problem=problem or tostring(err) end
            end
        end
    end
    if problem then error(problem,0) end
end
function oniChain.post(context,fromValue,toValue)
    local s=session
    if not s then return end
    s.oniChainObserved=(s.oniChainObserved or 0)+1
    if not s.active or not s.oniChainReady or s.oniChainDisabled or oniChain.busy then return end
    oniChain.busy=true
    local ok,err=pcall(function()
        local actor,from,to=unwrap(context),unwrap(fromValue),unwrap(toValue)
        local engineValid=nativeValidity()
        local pawn=oniChain.current(s,actor,from,to,engineValid)
        if not pawn then s.oniChainRejected=(s.oniChainRejected or 0)+1 return end
        local function current()
            if not oniChain.current(s,actor,from,to,engineValid) then error(visualCancelled,0) end
        end
        local root=from:K2_GetRootComponent()
        if not engineValid(root) or not engineValid(root:GetOwner())
            or root:GetOwner():GetAddress()~=from:GetAddress() then return end
        local template=visualTemplate(s,pawn,actor.ChainNiagaraId,engineValid)
        if not template then return end -- Source skips the later impact too.
        current()
        if (s.oniChainPending or 0)>=MAX_IDENTITIES then
            s.oniChainRejected=(s.oniChainRejected or 0)+1 return
        end
        local library=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
        assert(engineValid(library),"Oni chain Niagara library unavailable")
        s.oniChainAttempts=(s.oniChainAttempts or 0)+1
        local component=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library,
            template,root,H.FindOrAddFName("None"),{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0},0,true,false,0,true)
        if not engineValid(component) then s.oniChainEmpty=(s.oniChainEmpty or 0)+1 return end
        assert(class(component)=="NiagaraComponent" and engineValid(component:GetOwner())
            and component:GetOwner():GetAddress()==from:GetAddress()
            and engineValid(component:GetAttachParent()) and component:GetAttachParent():GetAddress()==root:GetAddress(),
            "Oni chain beam ownership differs")
        local receipt={component=oniChain.identity(component),owner=oniChain.identity(from)}
        local function currentComponent()
            current()
            if not oniChain.matches(component,receipt.component,engineValid)
                or not oniChain.matches(component:GetOwner(),receipt.owner,engineValid)
                or not engineValid(component:GetAttachParent())
                or component:GetAttachParent():GetAddress()~=root:GetAddress() then error(visualCancelled,0) end
        end
        -- Stop can happen inside the native renderer before its result returns.
        if not oniChain.current(s,actor,from,to,engineValid) then
            oniChain.destroy(s,receipt,engineValid);error(visualCancelled,0)
        end
        local key=tostring(actor:GetAddress()).."|"..actor:GetFullName()
        s.oniChainBeams=s.oniChainBeams or {}
        local group=s.oniChainBeams[key]
        if not group then group={actor=oniChain.identity(actor),beams={}};s.oniChainBeams[key]=group end
        group.beams[#group.beams+1]=receipt;s.oniChainPending=(s.oniChainPending or 0)+1
        s.oniChainCreated=(s.oniChainCreated or 0)+1
        currentComponent()
        visualNative("/Script/Niagara.NiagaraComponent:SetVariableObject",component,H.FindOrAddFName("EndActor"),to)
        currentComponent()
        visualNative("/Script/Engine.ActorComponent:SetActive",component,true,true)
        currentComponent()
        template=visualTemplate(s,pawn,actor.ChainHitNiagaraId,engineValid)
        if not template then return end
        current()
        local p=to:K2_GetActorLocation();local location={X=p.X,Y=p.Y,Z=p.Z}
        for _,n in pairs(location)do assert(finite(n),"Oni chain impact location differs")end
        current()
        local impact=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAtLocation",library,
            actor,template,location,{Pitch=0,Yaw=0,Roll=0},{X=2,Y=2,Z=2},true,true,0,true)
        s.oniChainImpactReturns=(s.oniChainImpactReturns or 0)+1
        if engineValid(impact) then s.oniChainImpacts=(s.oniChainImpacts or 0)+1 end
    end)
    oniChain.busy=false
    if not ok and err~=visualCancelled then
        s.oniChainErrors=(s.oniChainErrors or 0)+1;s.oniChainError=tostring(err);s.oniChainDisabled=true
        -- A failed cosmetic suffix must not leave its already-created beams
        -- alive until a later gameplay event. Retire only this family's receipts.
        local cleaned,cleanupError=pcall(oniChain.retire,s)
        if not cleaned then s.oniChainCleanupError=tostring(cleanupError) end
    end
end
function oniChain.ended(value)
    local s=session
    if not s then return end
    local actor=unwrap(value)
    local ok,err=pcall(function()
        if valid(actor) and oniChain.classes[path(actor:GetClass())] then oniChain.retire(s,actor) end
    end)
    if not ok then s.oniChainError=tostring(err);s.oniChainErrors=(s.oniChainErrors or 0)+1 end
end
function oniChain.prepare(s)
    if not oniChain.attempted then
        oniChain.attempted=true
        local ok,err=pcall(function()
            loadVisualClass(oniChain.base)
            for _,event in ipairs({"MulticastChainEffects","ReceiveDestroyed"})do
                assert(valid(StaticFindObject(oniChain.base..":"..event)),"Oni chain source event unavailable")
            end
            RegisterHook(oniChain.base..":MulticastChainEffects",oniChain.post)
            RegisterHook(oniChain.base..":ReceiveDestroyed",oniChain.ended)
            oniChain.ready=true
        end)
        if not ok then oniChain.error=tostring(err) end
    end
    s.oniChainReady=oniChain.ready==true;s.oniChainError=oniChain.error
end

-- Vyce's native secondary owns targeting, damage, teleport and marker lifetime.
-- Nao's ultimate uses the same marker class and skin ID, with BlinkMarkerInstance
-- as its exact current-owner receipt. Her skin resolves that ID to LifeGrip_Marker.
-- Only the three authority-skipped cosmetic slices are restored here. Receipts
-- contain scalar identities; cleanup does not depend on the old pawn remaining
-- current. Shipping graphs and pinned container source: vyce-secondary-recipe.md.
function vyce.identity(object)
    return {address=object:GetAddress(),path=path(object),name=object:GetFullName(),class=path(object:GetClass())}
end
function vyce.matches(object, receipt, engineValid)
    return receipt and engineValid(object) and object:GetAddress()==receipt.address
        and path(object)==receipt.path and object:GetFullName()==receipt.name
        and path(object:GetClass())==receipt.class
end
function vyce.current(s,actor,engineValid,destroying)
    if session~=s or not s.active or not engineValid(actor) or not actor:HasAuthority()
        or (not destroying and actor:IsActorBeingDestroyed()) or not engineValid(actor:GetWorld())
        or actor:GetWorld():GetAddress()~=s.world then error(visualCancelled,0) end
    local world,pc,_,gs=admitted(s,engineValid)
    local actorClass=path(actor:GetClass())
    local owner,instigator
    if actorClass==vyce.projectile then
        owner,instigator=actor:GetOwnerPlayerState(),actor:GetInstigatorCharacter()
    elseif actorClass==vyce.marker then
        owner,instigator=actor:GetOwner(),actor:GetInstigator()
    else error(visualCancelled,0) end
    local ps,pawn,bot=effectOwner(s,world,pc,gs,owner,engineValid)
    if not ps or not engineValid(pawn) or not pawn:IsFullyInitialized()
        or pawn:IsActorBeingDestroyed() or pawn:IsDead()
        or not engineValid(owner) or owner:GetAddress()~=ps:GetAddress()
        or not engineValid(instigator) or instigator:GetAddress()~=pawn:GetAddress() then error(visualCancelled,0) end
    local ownedPawn=owner:GetPawn()
    if not engineValid(ownedPawn) or ownedPawn:GetAddress()~=pawn:GetAddress() then error(visualCancelled,0) end
    if actorClass==vyce.marker then
        local markerField=vyce.markerOwners[path(pawn:GetClass())]
        if not markerField then error(visualCancelled,0) end
        local currentMarker=pawn[markerField]
        if not engineValid(currentMarker) or currentMarker:GetAddress()~=actor:GetAddress()
            then error(visualCancelled,0) end
    elseif path(pawn:GetClass())~=vyce.character then error(visualCancelled,0)
    end
    if session~=s or not s.active then error(visualCancelled,0) end
    return ps,pawn,gs,bot
end
function vyce.cleanupMarker(s,receipt)
    if receipt.retired then return end
    receipt.retireRequested=true
    if not receipt.component then return end -- A reentrant Stop may precede the spawn return.
    receipt.retired=true -- An uncertain native cleanup is never repeated.
    local engineValid=nativeValidity()
    local viewport=H.GetGameViewportClient()
    if not engineValid(viewport) or not engineValid(viewport:GetWorld())
        or viewport:GetWorld():GetAddress()~=s.world then return end
    local component=StaticFindObject(receipt.component.path)
    if not vyce.matches(component,receipt.component,engineValid) or class(component)~="NiagaraComponent"
        or not engineValid(component:GetWorld()) or component:GetWorld():GetAddress()~=s.world
        or not vyce.matches(component:GetOwner(),receipt.keeper,engineValid) then return end
    -- Niagara's stock constructor allows destruction; using the exact captured
    -- component as Object is also explicitly admitted by K2_DestroyComponent.
    visualNative("/Script/Engine.ActorComponent:K2_DestroyComponent",component,component)
    s.vyceMarkerCleanups=(s.vyceMarkerCleanups or 0)+1
end
function vyce.retireMarkers(s,all)
    local firstError
    for key,receipt in pairs(s.vyceMarkers or {}) do
        local ok,err=pcall(function()
            local retire=all
            if not retire then
                local engineValid=nativeValidity()
                local viewport=H.GetGameViewportClient()
                if not engineValid(viewport) or not engineValid(viewport:GetWorld())
                    or viewport:GetWorld():GetAddress()~=s.world then retire=true
                else
                    local actor=StaticFindObject(receipt.actor.path)
                    retire=not vyce.matches(actor,receipt.actor,engineValid) or actor:IsActorBeingDestroyed()
                    if not retire then
                        local owner=actor:GetOwner()
                        retire=not vyce.matches(owner,receipt.owner,engineValid)
                            or not vyce.matches(owner:GetPawn(),receipt.pawn,engineValid)
                    end
                end
            end
            if retire then vyce.cleanupMarker(s,receipt);s.vyceMarkers[key]=nil end
        end)
        if not ok then
            s.vyceMarkers[key]=nil -- Do not repeat an uncertain cleanup.
            firstError=firstError or tostring(err)
        end
    end
    if all then s.vyceProjectiles={} end
    if firstError then s.vyceCleanupError=firstError;error(firstError,0) end
end
function vyce.circle(s,actor,engineValid)
    local ps,pawn,_,bot=vyce.current(s,actor,engineValid)
    local life,radius=actor.ComputedLifeSpan,actor.SweetSpotRadius*actor.VFXRadiusModifier
    assert(finite(life) and life>0 and life<=30 and finite(radius) and radius>0,"Vyce targeting values unavailable")
    local location=visualVector(actor.PredictedImpactPoint)
    location.Z=location.Z+2 -- Authored landing-indicator offset.
    s.vyceProjectiles=s.vyceProjectiles or {}
    local key=actor:GetFullName()
    local count=0;for _ in pairs(s.vyceProjectiles) do count=count+1 end
    assert(count<MAX_IDENTITIES,"Too many live Vyce projectile receipts")
    s.vyceProjectiles[key]={actor=vyce.identity(actor),owner=vyce.identity(ps),pawn=vyce.identity(pawn)}
    local material=StaticFindObject(SLOW_AREA_MATERIAL)
    assert(engineValid(material) and path(material)==SLOW_AREA_MATERIAL,"Vyce targeting material unavailable")
    vyce.current(s,actor,engineValid)
    local helper=helperInWorld(s,actor:GetWorld(),engineValid,s.helper)
    local fn
    if bot then fn=helper.OSPlus_RestoreBotVyceTargeting else fn=helper.OSPlus_RestoreVyceTargeting end
    assert(valid(fn) and class(fn)=="Function","Cooked Vyce targeting helper unavailable")
    local before=helper.VyceTargetingReturns
    assert(finite(before) and before>=0 and before==math.floor(before),"Vyce targeting counter unavailable")
    vyce.current(s,actor,engineValid)
    -- Keep MaterialOverrideInfo and its owning maps entirely inside BP. The
    -- cooked helper uses Context/FinalFunction for the hooked native marker
    -- call; shipping SpawnHitIndicators uses the unsafe nested CallMath path.
    fn(helper,actor,ps,location,{X=radius,Y=radius,Z=radius},life,material)
    vyce.current(s,actor,engineValid)
    helper=helperInWorld(s,actor:GetWorld(),engineValid,s.helper)
    assert(helper.VyceTargetingSucceeded==true and helper.VyceTargetingResult==1
        and helper.VyceTargetingReturns==before+1,
        "Vyce targeting helper rejected; result="..tostring(helper.VyceTargetingResult))
end
function vyce.markerSpawn(s,actor,engineValid)
    local ps,pawn,gs=vyce.current(s,actor,engineValid)
    local duration=actor.RecastDuration
    assert(finite(duration) and duration>0 and duration<=30,"Vyce recast duration unavailable")
    if engineValid(actor.SpawnedVFX) then return end
    local id=actor.ThunderSturckMarkerVFXId
    assert(id:ToString()=="ThunderstruckBlinkMarker","Vyce marker skin ID differs")
    local target=visualComponent(actor,"VFX",engineValid)
    local template=visualTemplate(s,pawn,id,engineValid)
    vyce.current(s,actor,engineValid)
    if not template then return end
    local location=visualVector(target:K2_GetComponentLocation())
    vyce.current(s,actor,engineValid);visualContinue(s,actor,engineValid,target)
    local raw=target:K2_GetComponentRotation()
    local rotation={Pitch=raw.Pitch,Yaw=raw.Yaw,Roll=raw.Roll}
    for _,n in pairs(rotation) do assert(finite(n),"Invalid Vyce marker rotation") end
    vyce.current(s,actor,engineValid);visualContinue(s,actor,engineValid,target)
    local scale=visualVector(target:K2_GetComponentScale())
    vyce.current(s,actor,engineValid);visualContinue(s,actor,engineValid,target)
    local keeper=gs.NiagaraKeeper
    assert(engineValid(keeper) and class(keeper)=="PMNiagaraKeeper"
        and engineValid(keeper:GetWorld()) and keeper:GetWorld():GetAddress()==s.world,"Vyce marker keeper unavailable")
    s.vyceMarkers=s.vyceMarkers or {}
    local count=0;for _ in pairs(s.vyceMarkers) do count=count+1 end
    assert(count<MAX_IDENTITIES,"Too many live Vyce marker receipts")
    local receipt={actor=vyce.identity(actor),owner=vyce.identity(ps),pawn=vyce.identity(pawn),keeper=vyce.identity(keeper)}
    s.vyceMarkers[actor:GetFullName()]=receipt
    local ok,err=pcall(function()
        vyce.current(s,actor,engineValid)
        visualContinue(s,actor,engineValid,target)
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library),"Vyce marker native library unavailable")
        local component=visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,
            ps,template,location,rotation,scale,true,true,true,false)
        if not engineValid(component) then s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1 return end
        assert(class(component)=="NiagaraComponent" and vyce.matches(component:GetOwner(),receipt.keeper,engineValid),
            "Vyce marker component keeper differs")
        receipt.component=vyce.identity(component)
        vyce.current(s,actor,engineValid)
        if receipt.retireRequested then error(visualCancelled,0) end
        assert(not engineValid(actor.SpawnedVFX),"Vyce marker native component changed")
        actor.SpawnedVFX=component
        vyce.current(s,actor,engineValid)
        assert(vyce.matches(actor.SpawnedVFX,receipt.component,engineValid),"Vyce marker component readback failed")
        s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
    end)
    if not ok then vyce.cleanupMarker(s,receipt);error(err,0) end
end
function vyce.destroyed(contextValue)
    local s=session
    if not s then return end
    local actor=unwrap(contextValue)
    local engineValid=nativeValidity()
    if not engineValid(actor) then return end
    local actorClass=path(actor:GetClass())
    local key=actor:GetFullName()
    if actorClass==vyce.marker then
        local receipt=(s.vyceMarkers or {})[key]
        if receipt and vyce.matches(actor,receipt.actor,engineValid) then
            local ok,err=pcall(vyce.cleanupMarker,s,receipt)
            s.vyceMarkers[key]=nil
            if not ok then s.vyceCleanupError=tostring(err);log("VYCE marker_cleanup_error="..s.vyceCleanupError) end
        end
        return
    end
    if actorClass~=vyce.projectile or not s.active or vyce.busy then return end
    local receipt=(s.vyceProjectiles or {})[key]
    if not receipt then return end
    s.vyceProjectiles[key]=nil -- One attempt, including cancellation or failure.
    vyce.busy=true
    local ok,err=pcall(function()
        if not vyce.matches(actor,receipt.actor,engineValid) then return end
        local ps,pawn=vyce.current(s,actor,engineValid,true)
        if not vyce.matches(ps,receipt.owner,engineValid) or not vyce.matches(pawn,receipt.pawn,engineValid) then return end
        local function current()
            local owner,character=vyce.current(s,actor,engineValid,true)
            if not vyce.matches(owner,receipt.owner,engineValid)
                or not vyce.matches(character,receipt.pawn,engineValid) then error(visualCancelled,0) end
        end
        local id=actor.ExplosionNiagaraId
        assert(id:ToString()=="BigRocketExplosion","Vyce impact skin ID differs")
        local template=visualTemplate(s,pawn,id,engineValid)
        current()
        if not template then return end
        local scale=visualUniform(actor.TotalRadius*0.009999999776482582)
        local position=visualVector(actor:K2_GetActorLocation())
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library),"Vyce impact native library unavailable")
        -- Pinned LuaUObject reuses the same table for FStruct out parameters;
        -- FVector fields are written directly (unlike named UObject outputs).
        local output={X=0,Y=0,Z=0}
        current()
        local found=visualNative("/Script/Prometheus.PMGameplayStatics:FindFloorLocation",library,actor,
            {X=position.X,Y=position.Y,Z=position.Z+500},{X=position.X,Y=position.Y,Z=position.Z-1000},output)
        current()
        local location=visualVector(found==true and output or actor.PredictedImpactPoint)
        if found==true then location.Z=location.Z+2 end
        -- Native local renderer is equivalent to the skipped nonattached,
        -- lifetime=-1 Niagara ID request. Preserve replication and all damage.
        visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,
            ps,template,location,{Pitch=0,Yaw=0,Roll=0},scale,true,true,true,false)
        s.vyceImpactReturns=(s.vyceImpactReturns or 0)+1
    end)
    vyce.busy=false
    if not ok and err~=visualCancelled then s.vyceImpactError=tostring(err);log("VYCE impact_error="..s.vyceImpactError) end
end
-- Projectile destruction also finishes native creation/damage work. These two
-- exact client suffixes are skipped by authority, independently of the repaired
-- flight renderer. BeginPlay retains only scalar identity; the real destruction
-- event consumes it once. Never replay ReceiveDestroyed or spawn a gameplay actor.
function projectileImpact.current(s,recipe,actor,engineValid,destroying)
    if session~=s or not s.active or not engineValid(actor) or not actor:HasAuthority()
        or (not destroying and actor:IsActorBeingDestroyed()) or not engineValid(actor:GetWorld())
        or actor:GetWorld():GetAddress()~=s.world then error(visualCancelled,0) end
    local actorClass=path(actor:GetClass())
    if actorClass~=recipe.path and not (recipe.derived and recipe.derived[actorClass]) then error(visualCancelled,0) end
    local world,pc,_,gs=admitted(s,engineValid)
    local owner,instigator=actor:GetOwnerPlayerState(),actor:GetInstigatorCharacter()
    local ps,pawn,bot=effectOwner(s,world,pc,gs,owner,engineValid)
    if not ps or not engineValid(owner) or owner:GetAddress()~=ps:GetAddress()
        or not engineValid(instigator) or instigator:GetAddress()~=pawn:GetAddress()
        or not pawn:IsFullyInitialized() or pawn:IsActorBeingDestroyed() or pawn:IsDead()
        or not engineValid(owner:GetPawn()) or owner:GetPawn():GetAddress()~=pawn:GetAddress()
        or session~=s or not s.active then error(visualCancelled,0) end
    return ps,pawn,bot
end
function projectileImpact.remember(s,recipe,actor,engineValid)
    if s.projectileImpactDisabled and s.projectileImpactDisabled[recipe.key] then return end
    local ps,pawn=projectileImpact.current(s,recipe,actor,engineValid,false)
    s.projectileImpacts=s.projectileImpacts or {}
    local count=0;for _ in pairs(s.projectileImpacts)do count=count+1 end
    assert(count<MAX_IDENTITIES,"Too many live projectile cosmetic receipts")
    s.projectileImpacts[actor:GetFullName()]={actor=vyce.identity(actor),owner=vyce.identity(ps),pawn=vyce.identity(pawn),key=recipe.key}
end
function projectileImpact.warning(s,recipe,actor,engineValid)
    local ps,pawn,bot=projectileImpact.current(s,recipe,actor,engineValid,false)
    local life=actor.ComputedLifeSpan
    assert(finite(life) and life>0 and life<=30,"Luna warning lifetime unavailable")
    local location=visualVector(actor.PredictedImpactPoint);location.Z=location.Z+2
    local radii={actor.TotalRadius,actor.SweetSpotRadius}
    for _,radius in ipairs(radii)do assert(finite(radius) and radius>0,"Luna warning radius unavailable")end
    local material=StaticFindObject(SLOW_AREA_MATERIAL)
    assert(engineValid(material) and path(material)==SLOW_AREA_MATERIAL,"Luna warning material unavailable")
    local helper=helperInWorld(s,actor:GetWorld(),engineValid,s.helper)
    local fn
    if bot then fn=helper.OSPlus_RestoreBotVyceTargeting else fn=helper.OSPlus_RestoreVyceTargeting end
    assert(valid(fn) and class(fn)=="Function","Cooked projectile warning helper unavailable")
    for _,radius in ipairs(radii)do
        local owner,character=projectileImpact.current(s,recipe,actor,engineValid,false)
        if owner:GetAddress()~=ps:GetAddress() or character:GetAddress()~=pawn:GetAddress() then error(visualCancelled,0)end
        local before=helper.VyceTargetingReturns
        assert(finite(before) and before>=0 and before==math.floor(before),"Projectile warning counter unavailable")
        -- The cooked helper owns MaterialOverrideInfo/Color map and dispatches
        -- the hooked native marker as Context/FinalFunction, never CallMath.
        fn(helper,actor,ps,location,visualUniform(radius*2),life,material)
        assert(helper.VyceTargetingSucceeded==true and helper.VyceTargetingResult==1
            and helper.VyceTargetingReturns==before+1,"Luna warning helper rejected")
        s.lunaWarningReturns=(s.lunaWarningReturns or 0)+1
    end
end
function projectileImpact.destroyed(recipe,contextValue)
    local s=session
    if not s or not s.active or projectileImpact.busy then return end
    local actor=unwrap(contextValue)
    local engineValid=nativeValidity()
    if not engineValid(actor) then return end
    local key=actor:GetFullName()
    local receipt=(s.projectileImpacts or {})[key]
    if not receipt or receipt.key~=recipe.key then return end
    s.projectileImpacts[key]=nil -- Consume before any native call or reentry.
    if s.projectileImpactDisabled and s.projectileImpactDisabled[recipe.key] then return end
    projectileImpact.busy=true
    local ok,err=pcall(function()
        local function current()
            if not vyce.matches(actor,receipt.actor,engineValid) then error(visualCancelled,0) end
            local ps,pawn=projectileImpact.current(s,recipe,actor,engineValid,true)
            if not vyce.matches(ps,receipt.owner,engineValid) or not vyce.matches(pawn,receipt.pawn,engineValid)
                then error(visualCancelled,0) end
            return ps,pawn
        end
        local ps,pawn=current()
        local position=visualVector(actor:K2_GetActorLocation());current()
        if recipe.key=="juno_friends_impact" then
            -- Proj_Friends 72 -> native Spawn Familiar -> 1037 exits. Only
            -- clients execute 1042..1243: the skin's independent landing burst.
            local template=visualTemplate(s,pawn,actor["Template Id"],engineValid);current()
            if not template then return end
            local library=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
            assert(engineValid(library),"Juno landing visual library unavailable")
            current()
            visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAtLocation",library,
                actor,template,position,{Pitch=0,Yaw=0,Roll=0},{X=1,Y=1,Z=1},true,true,1,true)
            current()
        elseif recipe.key=="aimi_orb_impact" then
            -- Proj_PowerOrb destruction 840 keeps authority in restore/damage;
            -- 1660..2183 is only the client's skin-owned pop and sound.
            local collision=actor.HitCollision
            local function collisionCurrent()
                current()
                if not engineValid(collision) or not engineValid(actor.HitCollision)
                    or collision:GetAddress()~=actor.HitCollision:GetAddress()
                    or not engineValid(collision:GetOwner())
                    or collision:GetOwner():GetAddress()~=actor:GetAddress() then error(visualCancelled,0) end
            end
            collisionCurrent()
            local template=visualTemplate(s,pawn,actor.PowerOrbVFXId,engineValid);collisionCurrent()
            if not template then return end
            local location=visualVector(collision:K2_GetComponentLocation());collisionCurrent()
            local sourceRotation=collision:K2_GetComponentRotation()
            local rotation={Pitch=sourceRotation.Pitch,Yaw=sourceRotation.Yaw,Roll=sourceRotation.Roll};collisionCurrent()
            assert(finite(rotation.Pitch) and finite(rotation.Yaw) and finite(rotation.Roll),"AiMi pop rotation unavailable")
            local scale=visualVector(collision:K2_GetComponentScale());collisionCurrent()
            local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
            assert(engineValid(library),"AiMi pop native library unavailable")
            visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,
                ps,template,location,rotation,scale,true,true,true,false)
            current()
        elseif recipe.key=="luna_rocket_impact" then
            -- Proj_BigRocket 1928 keeps authority in native damage; clients
            -- reach 2713..3457. Preserve that cosmetic floor query separately
            -- from the server's different damage trace and OverlapLocation.
            local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
            assert(engineValid(library),"Luna impact native library unavailable")
            local output={X=0,Y=0,Z=0}
            current()
            local found=visualNative("/Script/Prometheus.PMGameplayStatics:FindFloorLocation",library,actor,
                {X=position.X,Y=position.Y,Z=position.Z+500},{X=position.X,Y=position.Y,Z=position.Z-1000},output)
            current()
            local location=visualVector(found==true and output or actor.PredictedImpactPoint)
            if found==true then location.Z=location.Z+2 end
            local radius=actor.TotalRadius
            assert(finite(radius) and radius>0,"Luna impact radius unavailable")
            local scale=visualUniform(radius*0.009999999776482582)
            local template=visualTemplate(s,pawn,actor.ExplosionNiagaraId,engineValid);current()
            if not template then return end
            -- Equivalent local renderer for the authored nonattached Niagara
            -- ID request, lifetime=-1 and flags false,true,true,true,false,0.
            visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,
                ps,template,location,{Pitch=0,Yaw=0,Roll=0},scale,true,true,true,false)
            current()
        else error("Unreviewed projectile impact recipe") end
        s.projectileImpactReturns=s.projectileImpactReturns or {}
        s.projectileImpactReturns[recipe.key]=(s.projectileImpactReturns[recipe.key] or 0)+1
    end)
    projectileImpact.busy=false
    if not ok and err~=visualCancelled then
        s.projectileImpactDisabled=s.projectileImpactDisabled or {};s.projectileImpactDisabled[recipe.key]=true
        s.projectileImpactErrors=(s.projectileImpactErrors or 0)+1
        s.projectileImpactError=recipe.key..": "..tostring(err)
        log("epoch="..s.epoch.." PROJECTILE impact_error="..s.projectileImpactError)
    end
end

local function visualAttached(s, actor, pawn, target, id, absolute, autoDestroy, rotation, engineValid)
    visualContinue(s,actor,engineValid,target)
    local template=visualTemplate(s,pawn,id,engineValid)
    if not template or session~=s or not s.active then return nil end
    visualContinue(s,actor,engineValid,target)
    if not engineValid(actor) or actor:IsActorBeingDestroyed() or not engineValid(target) then return nil end
    local library=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
    assert(engineValid(library), "Visual attachment library unavailable")
    local location=absolute and visualVector(actor:K2_GetActorLocation()) or {X=0,Y=0,Z=0}
    visualContinue(s,actor,engineValid,target)
    local component=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library,
        template,target,H.FindOrAddFName("None"),location,rotation or {Pitch=0,Yaw=0,Roll=0},
        absolute and 1 or 0,autoDestroy,true,0,true)
    if session~=s or not s.active or not engineValid(actor) or actor:IsActorBeingDestroyed() then return nil end
    if not engineValid(component) then
        s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1
        return nil -- Native spawn may pre-cull; observe without retrying.
    end
    assert(class(component)=="NiagaraComponent" and engineValid(component:GetOwner())
        and component:GetOwner():GetAddress()==actor:GetAddress(), "Attached visual owner mismatch")
    s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
    return component
end
local function visualDriver(s, actor, target, method, engineValid, ...)
    local args={...}
    -- Event adapters may require stronger owner/field checks across reentrant
    -- native spawn boundaries. Consume the Lua validator before BP arguments.
    local validate=type(args[#args])=="function" and table.remove(args) or nil
    local function current()
        visualContinue(s,actor,engineValid,target)
        if validate then validate()end
    end
    current()
    local world=actor:GetWorld()
    -- Native Class storage keeps this lazily loaded package reachable between
    -- covered preparation and the first cast. Lua retains scalar receipts only.
    local helper=helperInWorld(s,world,engineValid,s.helper)
    local cls=helper.VisualDriverClass
    s.visualDriverRetained=engineValid(cls) and class(cls)=="BlueprintGeneratedClass"
        and path(cls)==s.visualDriverPath and cls:GetAddress()==s.visualDriverClassAddress
    assert(s.visualDriverPrepared and s.visualDriverRetained,
        "Native retained visual driver unavailable: "..tostring(s.visualDriverPath))
    local identity={Translation={X=0,Y=0,Z=0},Rotation={X=0,Y=0,Z=0,W=1},Scale3D={X=1,Y=1,Z=1}}
    local gameplay=H.GetGameplayStatics()
    current()
    local driver=gameplay:BeginDeferredActorSpawnFromClass(world,cls,identity,1,actor)
    assert(engineValid(driver), "Visual driver spawn failed")
    local ok,err=pcall(function()
        current()
        gameplay:FinishSpawningActor(driver,identity)
        current()
        assert(engineValid(driver) and engineValid(driver:GetOwner())
            and driver:GetOwner():GetAddress()==actor:GetAddress(), "Visual driver owner mismatch")
        local fn=driver[method]
        assert(valid(fn) and class(fn)=="Function", "Visual driver configuration unavailable")
        local configured=fn(driver,target,table.unpack(args))
        current()
        assert(configured==true and engineValid(driver) and driver.Active==true,
            "Visual driver rejected configuration")
        s.visualDriverUses=(s.visualDriverUses or 0)+1
    end)
    if not ok then
        local viewport=H.GetGameViewportClient()
        if engineValid(driver) and not driver:IsActorBeingDestroyed() and engineValid(viewport) and engineValid(viewport:GetWorld())
            and viewport:GetWorld():GetAddress()==s.world then driver:K2_DestroyActor() end
        error(err,0)
    end
    -- BP retains native component references, ticks only during this effect,
    -- and retires itself on completion/destruction. No Lua objects are retained.
end

local function observeBanishOutcome(s, actor, pawn, engineValid)
    -- SetupVFX can return normally when either skin lookup is empty. Observe
    -- its endpoints once, without spawning, retrying, logging or retaining UE objects.
    local ok,err=pcall(function()
        local fields,shadowAsset,destinationAsset={}
        local function current()
            visualContinue(s,actor,engineValid)
            assert(engineValid(pawn) and engineValid(actor:GetInstigatorCharacter())
                and actor:GetInstigatorCharacter():GetAddress()==pawn:GetAddress(),"Rune observation pawn changed")
        end
        local function probe(label,read)
            current()
            local success,value=pcall(read)
            current()
            fields[#fields+1]=label.."="..(success and tostring(value):gsub("%s+"," ") or "unavailable")
        end
        probe("template",function()
            local bucket={}
            local found=pawn:GetNiagaraTemplate(actor.NiagaraId,bucket)
            current()
            return tostring(found==true)..":"..(engineValid(bucket.OutTemplate) and path(bucket.OutTemplate) or "none")
        end)
        probe("shadow",function()
            local bucket={}
            local found=pawn:GetSkeletalAttachmentInstance(actor.ShadowMeshId,bucket)
            current()
            if found~=true or not engineValid(bucket.OutAttachment) then return "false:none" end
            assert(engineValid(bucket.OutAttachment:GetOwner())
                and bucket.OutAttachment:GetOwner():GetAddress()==pawn:GetAddress(),"Rune observation shadow owner differs")
            shadowAsset=bucket.OutAttachment:GetSkeletalMeshAsset()
            current()
            return "true:"..(engineValid(shadowAsset) and path(shadowAsset) or "none")
        end)
        probe("destination",function()
            local mesh=visualComponent(actor,"SkeletalMesh",engineValid)
            destinationAsset=mesh:GetSkeletalMeshAsset()
            current()
            return engineValid(destinationAsset) and path(destinationAsset) or "none"
        end)
        probe("mesh_matches",function()
            if not engineValid(shadowAsset) or not engineValid(destinationAsset) then return "unavailable" end
            return shadowAsset:GetAddress()==destinationAsset:GetAddress() and path(shadowAsset)==path(destinationAsset)
        end)
        current()
        s.runeBanishOutcome=table.concat(fields,";")
    end)
    if not ok and err~=visualCancelled and session==s and s.active then
        s.runeBanishOutcome="diagnostic_unavailable"
    end
end

local function observeCreationComponent(s,key,actor,component,template,target,engineValid)
    -- Read only at the actual spawn event. A returned component is not evidence
    -- that it is active, visible, correctly placed, or attached to the intended
    -- parent. Keep scalars only, and never let optional diagnostics stop a repair.
    local fields={}
    local function read(label,fn)
        if session~=s or not s.active then return end
        local ok,value=pcall(fn)
        if session==s and s.active then fields[#fields+1]=label.."="..(ok and tostring(value) or "unavailable")end
    end
    local function object(value)
        if not engineValid(value)then return "none"end
        return path(value).."@"..tostring(value:GetAddress())
    end
    local function vector(value)
        local v=visualVector(value);return v.X..","..v.Y..","..v.Z
    end
    local function rotation(value)
        return tostring(value.Pitch)..","..tostring(value.Yaw)..","..tostring(value.Roll)
    end
    read("actor",function()return object(actor)end)
    read("template",function()return object(template)end)
    read("component",function()return object(component)end)
    read("class",function()return path(component:GetClass())end)
    read("asset",function()return object(component.Asset)end)
    read("active",function()return component:IsActive()end)
    read("visible",function()return component:IsVisible()end)
    read("hidden",function()return component.bHiddenInGame end)
    read("world",function()return object(component:GetWorld())end)
    read("world_location",function()return vector(component:K2_GetComponentLocation())end)
    read("world_rotation",function()return rotation(component:K2_GetComponentRotation())end)
    read("world_scale",function()return vector(component:K2_GetComponentScale())end)
    read("relative_location",function()return vector(component.RelativeLocation)end)
    read("relative_rotation",function()return rotation(component.RelativeRotation)end)
    read("relative_scale",function()return vector(component.RelativeScale3D)end)
    read("parent",function()return object(component:GetAttachParent())end)
    read("parent_class",function()return path(component:GetAttachParent():GetClass())end)
    read("parent_matches",function()return engineValid(component:GetAttachParent()) and engineValid(target)
        and component:GetAttachParent():GetAddress()==target:GetAddress()end)
    read("owner",function()return object(component:GetOwner())end)
    read("target_visible",function()return target:IsVisible()end)
    read("target_hidden",function()return target.bHiddenInGame end)
    read("actor_hidden",function()return actor.bHidden end)
    read("actor_initial_life",function()return actor.InitialLifeSpan end)
    read("actor_remaining_life",function()return actor:GetLifeSpan()end)
    if session~=s or not s.active then return end
    local prefix=key=="teleport_pool" and "runePortal" or "makoSecondary"
    s[prefix.."Readbacks"]=(s[prefix.."Readbacks"] or 0)+1
    s[prefix.."Outcome"]=table.concat(fields,";")
    -- The first eight casts provide evidence even when no F6 snapshot is taken.
    -- Later casts still update the scalar F6 receipt without growing the log.
    if s[prefix.."Readbacks"]<=8 then log("epoch="..s.epoch.." CREATION_READBACK key="..key.." "..s[prefix.."Outcome"])end
end

local function restoreVisualRecipe(s, recipe, actor, pawn, ps, engineValid, subject)
    visualContinue(s,actor,engineValid)
    local key=recipe.key
    if recipe.projectileImpact then
        projectileImpact.remember(s,recipe,actor,engineValid)
        if key=="luna_rocket_impact" then projectileImpact.warning(s,recipe,actor,engineValid)end
    elseif key=="nao_healdash" then
        -- Shipping BeginPlay sizes the collision sphere, then Authority skips
        -- its LifeGrip arrival system. Restore only the exact LocalOnly
        -- cosmetic request; overlap healing and its all-role heal multicast
        -- already execute natively and must never be replayed here.
        local function current()
            visualContinue(s,actor,engineValid)
            local owner=projectileMaterials.current(s,actor,engineValid)
            if not owner or owner:GetAddress()~=ps:GetAddress()
                or not engineValid(pawn) or pawn:IsDead()
                or path(pawn:GetClass())~="/Game/Prometheus/Characters/Healer/C_Healer.C_Healer_C"
                or not engineValid(actor:GetInstigatorCharacter())
                or actor:GetInstigatorCharacter():GetAddress()~=pawn:GetAddress() then error(visualCancelled,0) end
        end
        current()
        local id=actor.LifegripVFXID
        assert(id:ToString()=="LifeGrip","Nao arrival visual ID differs from shipping contract")
        local location=visualVector(actor:K2_GetActorLocation());current()
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library),"Nao arrival native visual library unavailable")
        current()
        -- The native renderer resolves the live skin and team color, owns
        -- the one-shot lifetime and auto-destroys its component. No attachment,
        -- timer, retained component or replication request is introduced.
        visualNative("/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId",library,
            id,ps,location,{Pitch=0,Yaw=0,Roll=0},{X=1,Y=1,Z=1},
            -1,false,true,true,true,true,0)
    elseif key=="kazan_strike_indicator" then
        -- HV_Box_Strike BeginPlay 1691 -> 414 initializes Box, then the
        -- authority path 448 -> 471 sends this offset event and exits at 494.
        -- Only clients reach the PMHitIndicator spawn at 499..973. Restore
        -- that actor alone after the native offset event, leaving its native
        -- following component, collision, Niagara and gameplay untouched.
        local function current()
            visualContinue(s,actor,engineValid)
            local currentPS=projectileMaterials.current(s,actor,engineValid)
            if not currentPS or currentPS:GetAddress()~=ps:GetAddress()
                or not engineValid(actor:GetInstigatorCharacter())
                or actor:GetInstigatorCharacter():GetAddress()~=pawn:GetAddress() then error(visualCancelled,0) end
        end
        current()
        if engineValid(actor.SpawnedIndicator) then s.kazanStrikeIndicatorOutcome="already_present";return end
        local size=visualVector(actor.VolumeSize)
        for _,value in pairs(size)do assert(value>0,"Kazan Strike indicator has invalid size")end
        local indicatorClass=StaticFindObject("/Script/Prometheus.PMHitIndicator")
        local math=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
        local gameplay=H.GetGameplayStatics()
        assert(engineValid(indicatorClass) and engineValid(math) and engineValid(gameplay),"Native Kazan Strike indicator dependencies unavailable")
        local location=visualVector(actor:K2_GetActorLocation());current()
        local angle=actor:K2_GetActorRotation();current()
        local rotation={Pitch=angle.Pitch,Yaw=angle.Yaw,Roll=angle.Roll}
        for _,value in pairs(rotation)do assert(finite(value),"Kazan Strike indicator rotation is invalid")end
        local transform=math:MakeTransform(location,rotation,{X=1,Y=1,Z=1});current()
        local indicator=gameplay:BeginDeferredActorSpawnFromClass(actor,indicatorClass,transform,1,ps)
        -- The shipping SpawnedIndicator property retains this local-only
        -- actor; ReceiveDestroyed already destroys it at offsets 10..89.
        local ok,problem=pcall(function()
            current()
            assert(engineValid(indicator) and path(indicator:GetClass())=="/Script/Prometheus.PMHitIndicator"
                and engineValid(indicator:GetOwner()) and indicator:GetOwner():GetAddress()==ps:GetAddress()
                and engineValid(indicator:GetWorld()) and indicator:GetWorld():GetAddress()==s.world,
                "Kazan Strike indicator spawn ownership differs")
            assert(not engineValid(actor.SpawnedIndicator),"Kazan Strike indicator appeared during spawn")
            indicator.Size=size
            local readback=visualVector(indicator.Size)
            for axis,value in pairs(size)do assert(readback[axis]==value,"Kazan Strike indicator size readback failed")end
            current()
            local finished=gameplay:FinishSpawningActor(indicator,transform);current()
            assert(engineValid(finished) and finished:GetAddress()==indicator:GetAddress(),"Kazan Strike indicator finish changed identity")
            actor.SpawnedIndicator=indicator
            assert(engineValid(actor.SpawnedIndicator) and actor.SpawnedIndicator:GetAddress()==indicator:GetAddress(),
                "Kazan Strike indicator retention failed")
            -- Snap location, keep world rotation/scale, no physics welding:
            -- these are exactly the shipping client attachment arguments.
            indicator:K2_AttachToActor(actor,H.FindOrAddFName("None"),2,1,1,false);current()
            s.kazanStrikeIndicatorOutcome="created"
            s.kazanStrikeIndicators=(s.kazanStrikeIndicators or 0)+1
        end)
        if not ok then
            -- A partially constructed local visual has no native owner
            -- cleanup yet; retire it once without touching the hit volume.
            if engineValid(indicator) and engineValid(indicator:GetWorld()) and indicator:GetWorld():GetAddress()==s.world then
                pcall(function()indicator:K2_DestroyActor()end)
            end
            error(problem,0)
        end
        return
    elseif key=="octavia_bassdrop_charge" then
        -- BeginPlay 208 chooses the authority timer and skips 340..747.
        -- Restore only its skin-owned charge system. The native timer, pulse
        -- hit volumes, attachment and end-gameplay event remain untouched.
        local target=visualComponent(actor,"Scene",engineValid)
        local function current()
            visualContinue(s,actor,engineValid,target)
            local owner=projectileMaterials.current(s,actor,engineValid)
            if not owner or owner:GetAddress()~=ps:GetAddress()
                or not engineValid(actor:GetInstigatorCharacter())
                or actor:GetInstigatorCharacter():GetAddress()~=pawn:GetAddress()
                or not engineValid(actor.Scene) or actor.Scene:GetAddress()~=target:GetAddress() then error(visualCancelled,0) end
        end
        current()
        local template=visualTemplate(s,pawn,actor.BassDropPulseVFX,engineValid)
        current()
        if not template then return end
        local library=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
        assert(engineValid(library),"Octavia charge native visual library unavailable")
        current()
        local component=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library,
            template,target,H.FindOrAddFName("None"),{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0},0,false,true,0,true)
        current()
        if not engineValid(component) then s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1;return end
        assert(class(component)=="NiagaraComponent" and engineValid(component:GetWorld())
            and component:GetWorld():GetAddress()==s.world and engineValid(component:GetAttachParent())
            and component:GetAttachParent():GetAddress()==target:GetAddress(),"Octavia charge attachment differs")
        s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
    elseif key=="nao_hover" then
        -- HV_GrowingBomb BeginPlay initializes native growth/collision, then
        -- authority returns at1261. The skipped1262..1820 suffix owns BOTH
        -- the growing ground system and the flying drone's system/arrival.
        -- The previous adapter restored only bobbing of an unlit mesh.
        local target=visualComponent(actor,"SM_Healer_Default_Props",engineValid)
        local ground=visualComponent(actor,"VFXSpawn",engineValid)
        local timeline=actor.DroneSpawn
        local function current()
            visualContinue(s,actor,engineValid,target)
            visualContinue(s,actor,engineValid,ground)
            local owner=projectileMaterials.current(s,actor,engineValid)
            if not owner or owner:GetAddress()~=ps:GetAddress()
                or not engineValid(actor:GetInstigatorCharacter()) or actor:GetInstigatorCharacter():GetAddress()~=pawn:GetAddress()
                or not engineValid(actor.SM_Healer_Default_Props) or actor.SM_Healer_Default_Props:GetAddress()~=target:GetAddress()
                or not engineValid(actor.VFXSpawn) or actor.VFXSpawn:GetAddress()~=ground:GetAddress() then error(visualCancelled,0) end
        end
        current()
        local life,phase=actor.InitialLifeSpan,actor.DroneCicle
        assert(finite(life) and life>0 and finite(phase) and phase>=0 and phase<=1,"Nao authored visual lifetime/phase unavailable")
        assert(class(target)=="StaticMeshComponent" and engineValid(timeline) and class(timeline)=="TimelineComponent"
            and engineValid(timeline:GetOwner()) and timeline:GetOwner():GetAddress()==actor:GetAddress(),"Nao arrival timeline unavailable")
        local library=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
        local gameplay=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library) and engineValid(gameplay),"Nao native visual libraries unavailable")
        local created,drone={},nil
        local ok,problem=pcall(function()
            local function spawn(parent,id,colored)
                local template=visualTemplate(s,pawn,id,engineValid);current()
                if not template then return nil end
                local component=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library,
                    template,parent,H.FindOrAddFName("None"),{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0},0,true,true,0,true)
                -- Capture fresh results before any reentrant admission check.
                if engineValid(component) then created[#created+1]={component=component,parent=parent} end
                current()
                if not engineValid(component) then s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1;return nil end
                assert(class(component)=="NiagaraComponent" and engineValid(component:GetWorld())
                    and component:GetWorld():GetAddress()==s.world and engineValid(component:GetAttachParent())
                    and component:GetAttachParent():GetAddress()==parent:GetAddress(),"Nao visual attachment differs")
                visualNative("/Script/Engine.FXSystemComponent:SetFloatParameter",component,H.FindOrAddFName("LifeSpan"),life)
                current()
                if colored then
                    visualNative("/Script/Prometheus.PMGameplayStatics:ApplyTeamColorToNiagaraComponent",gameplay,component,ps)
                    current()
                end
                s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
                return component
            end
            spawn(ground,actor["Template Id"],true)
            drone=spawn(target,actor.DroneVFXId,false)
            current()
            -- This exact wrapper is cosmetic-only. Its native Ak_Bomb field
            -- already owns all-role Tick RTPC updates and Destroy deactivation.
            if not engineValid(actor.Ak_Bomb) then
                visualNative(recipe.path..":SFX_Bomb",actor)
                current()
                s.naoBombAudioStarts=(s.naoBombAudioStarts or 0)+1
            end
            visualNative("/Script/Engine.TimelineComponent:Play",timeline);current()
            -- The stock timeline writes arrival pose; the existing driver adds
            -- the stock hover displacement to its current position afterward.
            -- Its new method accepts only this exact non-colliding FX child.
            if drone then visualDriver(s,actor,target,"ConfigureDroneHoverWithEffect",engineValid,phase,drone,current)
            else visualDriver(s,actor,target,recipe.driverMethod,engineValid,phase,current) end
            s.naoBombAppearanceReturns=(s.naoBombAppearanceReturns or 0)+1
        end)
        if not ok then
            local viewport=H.GetGameViewportClient()
            if engineValid(viewport) and engineValid(viewport:GetWorld()) and viewport:GetWorld():GetAddress()==s.world then
                for _,entry in ipairs(created)do
                    local component,parent=entry.component,entry.parent
                    if engineValid(component) and class(component)=="NiagaraComponent" and engineValid(component:GetWorld())
                        and component:GetWorld():GetAddress()==s.world and engineValid(parent) and engineValid(component:GetAttachParent())
                        and component:GetAttachParent():GetAddress()==parent:GetAddress() then
                        pcall(visualNative,"/Script/Engine.ActorComponent:K2_DestroyComponent",component,component)
                    end
                end
            end
            error(problem,0)
        end
    elseif recipe.driverMethod then
        local target=visualComponent(actor,recipe.motionTarget,engineValid)
        assert(class(target)=="StaticMeshComponent","Authored motion target is not a static mesh")
        local function current()
            visualContinue(s,actor,engineValid,target)
            local currentPS=projectileMaterials.current(s,actor,engineValid)
            if not currentPS or currentPS:GetAddress()~=ps:GetAddress()
                or not engineValid(actor:GetInstigatorCharacter()) or actor:GetInstigatorCharacter():GetAddress()~=pawn:GetAddress()
                or not engineValid(actor[recipe.motionTarget]) or actor[recipe.motionTarget]:GetAddress()~=target:GetAddress() then
                error(visualCancelled,0)
            end
        end
        current()
        local value=actor[recipe.motionValue]
        assert(finite(value),"Authored cosmetic motion value is unavailable")
        -- The short-lived native BP driver owns interpolation and retires with
        -- this actor. Lua only reacts to the real BeginPlay after native sizing.
        visualDriver(s,actor,target,recipe.driverMethod,engineValid,value,current)
    elseif recipe.attachedTail then
        -- Source-verified cosmetic suffixes only. Mako runs after its channel
        -- body applies the size buff; other tails run after their HV BeginPlay.
        -- Native collision sizing, attachment and hit data already executed.
        local target=visualComponent(actor,"VFXSpawn",engineValid)
        local function current(component)
            visualContinue(s,actor,engineValid,target)
            if recipe.attachedActorPath then
                -- The ability is reused across casts. Borrow its current HV
                -- only for this callback, and cancel if any native call ends
                -- the channel, replaces the HV, or changes its owning pawn.
                if not engineValid(subject) or path(subject:GetClass())~=recipe.path or not subject:K2_HasAuthority()
                    or not engineValid(subject.ActiveHitVolume) or subject.ActiveHitVolume:GetAddress()~=actor:GetAddress()
                    or not engineValid(subject:GetOwningCharacter()) or subject:GetOwningCharacter():GetAddress()~=pawn:GetAddress()
                    or not engineValid(subject:GetOwningPlayerState()) or subject:GetOwningPlayerState():GetAddress()~=ps:GetAddress()
                    or path(actor:GetClass())~=recipe.attachedActorPath then error(visualCancelled,0) end
            end
            local currentPS=projectileMaterials.current(s,actor,engineValid)
            if not currentPS or currentPS:GetAddress()~=ps:GetAddress()
                or not engineValid(actor:GetInstigatorCharacter()) or actor:GetInstigatorCharacter():GetAddress()~=pawn:GetAddress()
                or not engineValid(actor.VFXSpawn) or actor.VFXSpawn:GetAddress()~=target:GetAddress() then error(visualCancelled,0) end
            if component then
                assert(engineValid(component) and class(component)=="NiagaraComponent" and engineValid(component:GetWorld())
                    and component:GetWorld():GetAddress()==s.world,"Attached tail component is unavailable")
                -- UE5.1 may force world pooling even for PoolingMethod=None.
                -- Native SpawnSystemAttached still sets this exact attachment;
                -- the pool's outer/owner is not a reliable ownership boundary.
                local parent=component:GetAttachParent()
                if key=="kazan_sting" then
                    local _,_,_,gs=admitted(s,engineValid)
                    local keeper=gs.NiagaraKeeper
                    assert(engineValid(keeper) and class(keeper)=="PMNiagaraKeeper" and engineValid(parent)
                        and engineValid(parent:GetOwner()) and parent:GetOwner():GetAddress()==keeper:GetAddress(),"Sting visual attachment changed")
                else
                    assert(engineValid(parent) and parent:GetAddress()==target:GetAddress(),"Attached tail component attachment changed")
                end
            end
            visualContinue(s,actor,engineValid,target)
        end
        current()
        local multiplier=key=="mako_drumroll" and actor.BassDropPulseVFX_ScaleXY
            or key=="octavia_bassdrop" and 0.0010000000474974513 or 0.009999999776482582
        assert(finite(multiplier),"Attached tail scale is unavailable")
        local scale=visualVector(actor.VolumeSize,multiplier)
        local template=visualTemplate(s,pawn,key=="kazan_sting" and actor.VFXId or actor.BassDropPulseVFX,engineValid)
        current()
        if not template then s.attachedVisualOutcomes[key]="template_missing";return end
        local library=StaticFindObject(key=="kazan_sting" and "/Script/Prometheus.Default__PMGameplayStatics"
            or "/Script/Niagara.Default__NiagaraFunctionLibrary")
        assert(engineValid(library),"Attached tail native library is unavailable")
        local component
        if key=="kazan_sting" then
            -- Keeper ownership and initial XYZ scale are authored. The native
            -- suffix then flattens only the emitted component's world Z to 1.
            local location=visualVector(target:K2_GetComponentLocation());current()
            component=visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,
                ps,template,location,{Pitch=0,Yaw=0,Roll=0},scale,true,true,true,false)
        else
            current()
            component=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library,
                template,target,H.FindOrAddFName("None"),{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0},0,true,true,0,true)
        end
        current()
        if not engineValid(component) then
            s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1
            s.attachedVisualOutcomes[key]="spawn_empty";return
        end
        current(component)
        s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
        if key~="kazan_sting" then
            local gameplay=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
            assert(engineValid(gameplay),"Attached tail native team-color library is unavailable")
            current(component)
            visualNative("/Script/Prometheus.PMGameplayStatics:ApplyTeamColorToNiagaraComponent",gameplay,component,ps)
            current(component)
        end
        local finalScale={X=scale.X,Y=scale.Y,Z=1}
        visualScale(component,finalScale);current(component)
        local readback=visualVector(component:K2_GetComponentScale());current(component)
        s.attachedVisualOutcomes[key]="created:"..path(template)..":"..readback.X..","..readback.Y..","..readback.Z
        if key=="mako_drumroll"then observeCreationComponent(s,key,actor,component,template,target,engineValid)end
    elseif key=="x_brawl_state" or key=="rune_arrow" or key=="kazan_form" then
        local function current(component)
            visualContinue(s,actor,engineValid,component)
            local world,pc,_,gs=admitted(s,engineValid)
            local currentPS,currentPawn=effectOwner(s,world,pc,gs,actor.PlayerState,engineValid)
            if not currentPS or currentPS:GetAddress()~=ps:GetAddress() or currentPawn:GetAddress()~=actor:GetAddress()
                or not actor:IsFullyInitialized() then error(visualCancelled,0) end
        end
        current()
        if key=="x_brawl_state" then
            local state=actor.XBrawlVFXState==true
            for _,id in ipairs({"REnergy","LEnergy"})do
                local out={};local found=actor:GetStaticAttachmentInstance(H.FindOrAddFName(id),out);current()
                if found==true and engineValid(out.OutAttachment) then
                    current(out.OutAttachment)
                    visualNative("/Script/Engine.SceneComponent:SetVisibility",out.OutAttachment,state,false)
                end
            end
            local effect=actor.XBrawlAttachedVFX
            if engineValid(effect) then
                current(effect)
                if state then visualNative("/Script/Engine.ActorComponent:Activate",effect,true)
                else visualNative("/Script/Engine.ActorComponent:Deactivate",effect)end
            end
        elseif key=="rune_arrow" then
            local component=visualComponent(actor,"VFXArrowSystem",engineValid)
            local template=visualTemplate(s,actor,H.FindOrAddFName("Arrow"),engineValid);current(component)
            if template then
                local existing=component:GetAsset();current(component)
                if not engineValid(existing) or existing:GetAddress()~=template:GetAddress() then
                    visualNative("/Script/Niagara.NiagaraComponent:SetAsset",component,template,true)
                end
            end
        elseif actor:GetCurrentLocalVisibility() then
            current()
            local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
            assert(engineValid(library),"Kazan form visual library unavailable")
            local location=visualVector(actor:K2_GetActorLocation());current()
            visualNative("/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId",library,
                actor.FormchangeVFXId,ps,location,{Pitch=0,Yaw=0,Roll=0},{X=1,Y=1,Z=1},
                -1,true,true,true,true,true,0)
        end
        return
    elseif key=="atlas_arena_radius" then
        local radius=actor.CurrentRTCP
        assert(finite(radius),"Atlas arena audio radius is not finite")
        local library=StaticFindObject("/Script/AkAudio.Default__AkGameplayStatics")
        local rtpc=StaticFindObject("/Game/WwiseAudio/Game_Parameters/Default_Work_Unit/cha/cha_atlas_expanse_radius.cha_atlas_expanse_radius")
        assert(engineValid(library) and engineValid(rtpc),"Atlas arena radius audio parameter unavailable")
        visualContinue(s,actor,engineValid)
        visualNative("/Script/AkAudio.AkGameplayStatics:SetRTPCValue",library,rtpc,radius,0,actor,H.FindOrAddFName("None"))
        return
    end
    if key=="asher_beam" then
        -- BeginPlay already scaled ArcCenter/ArcLarge and applied gameplay.
        -- Its authority exit skips only the skin Niagara at VFX's world
        -- transform. Those hidden collision meshes are not the beam visual.
        local target=visualComponent(actor,"VFX",engineValid)
        local function current()
            visualContinue(s,actor,engineValid,target)
            local currentPS=projectileMaterials.current(s,actor,engineValid)
            if not currentPS or currentPS:GetAddress()~=ps:GetAddress()
                or not engineValid(actor.VFX) or actor.VFX:GetAddress()~=target:GetAddress() then error(visualCancelled,0) end
        end
        current()
        local template=visualTemplate(s,pawn,actor.ArcBeamVFXId,engineValid)
        current()
        if not template then s.asherBeamOutcome="template_missing";return end
        local location=visualVector(target:K2_GetComponentLocation());current()
        local angle=target:K2_GetComponentRotation();current()
        local rotation={Pitch=angle.Pitch,Yaw=angle.Yaw,Roll=angle.Roll}
        for _,value in pairs(rotation)do assert(finite(value),"Invalid Asher beam rotation")end
        local scale=visualVector(target:K2_GetComponentScale());current()
        local fields={"template="..path(template),
            "source_scale="..scale.X..","..scale.Y..","..scale.Z}
        -- One cast-time observation of authored geometry, exposed by F6.
        -- Do not change visibility/scale to conceal an unidentified regression.
        for _,field in ipairs({"ArcCenter","ArcLarge"})do
            local ok,detail=pcall(function()
                current()
                local component=visualComponent(actor,field,engineValid)
                local visible=component:IsVisible();current()
                local size=visualVector(component:K2_GetComponentScale());current()
                return tostring(visible)..":"..tostring(component.bHiddenInGame)
                    ..":"..size.X..","..size.Y..","..size.Z
            end)
            current()
            fields[#fields+1]=field.."="..(ok and detail or "unavailable")
        end
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library),"Native Asher beam keeper library unavailable")
        current()
        local component=visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,
            ps,template,location,rotation,scale,false,true,true,true)
        current()
        if engineValid(component) then
            assert(class(component)=="NiagaraComponent" and engineValid(component:GetWorld())
                and component:GetWorld():GetAddress()==s.world,"Asher beam component world/type mismatch")
            s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
            fields[#fields+1]="component="..path(component)
            local observed,detail=pcall(function()
                current()
                local actual=visualVector(component:K2_GetComponentScale())
                current()
                return actual.X..","..actual.Y..","..actual.Z
                    ..";render_visible="..tostring(component:IsVisible())..":"..tostring(component.bHiddenInGame)
            end)
            current()
            fields[#fields+1]="render_scale="..(observed and detail or "unavailable")
        else
            s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1
            fields[#fields+1]="component=none"
        end
        s.asherBeamOutcome=table.concat(fields,";")
    elseif key=="asher_creation" then
        -- DoAllCreationChanges has already performed ExpandAndTurnIntoCreation
        -- and UpdateForwardVelocity on authority. Only its cosmetic tail is
        -- reproduced here, never the conversion or gameplay lifecycle.
        local function current(component)
            visualContinue(s,actor,engineValid,component)
            local currentPS=projectileMaterials.current(s,actor,engineValid)
            if not currentPS or currentPS:GetAddress()~=ps:GetAddress() then error(visualCancelled,0) end
        end
        local old=actor.VFX_MeshPhase1
        if engineValid(old) then
            current(old)
            visualNative("/Script/Engine.ActorComponent:K2_DestroyComponent",old,actor)
        end
        for _,field in ipairs({"VFX_R2","VFX_R1","VFX_L1","VFX_L2","VFX_MeshPhase2"})do
            local component=visualComponent(actor,field,engineValid)
            current(component)
            visualNative("/Script/Engine.ActorComponent:Activate",component,false)
        end
        local mesh=visualComponent(actor,"VFX_MeshPhase2",engineValid)
        current(mesh)
        visualNative("/Script/Engine.SceneComponent:SetVisibility",mesh,true,false)
    elseif key=="vyce_circle" then
        vyce.circle(s,actor,engineValid)
    elseif key=="vyce_marker" then
        vyce.markerSpawn(s,actor,engineValid)
    elseif key=="core_flip_activation" then
        -- Let native ability logic decide when this HV exists. Its BeginPlay
        -- attaches gameplay first, then authority skips this keeper-owned
        -- blue burst. Use the final Sphere world transform.
        local sphere=visualComponent(actor,"Sphere",engineValid)
        local function current()
            visualContinue(s,actor,engineValid,sphere)
            if not engineValid(actor.Sphere) or actor.Sphere:GetAddress()~=sphere:GetAddress() then error(visualCancelled,0) end
            local owner=projectileMaterials.current(s,actor,engineValid)
            if not owner or owner:GetAddress()~=ps:GetAddress()
                or not engineValid(actor:GetInstigatorCharacter())
                or actor:GetInstigatorCharacter():GetAddress()~=pawn:GetAddress() then error(visualCancelled,0) end
        end
        current()
        local template=StaticFindObject("/Game/Prometheus/Commons/VFX/Strike/FilpStrike/NS_VFX_FlipStrike.NS_VFX_FlipStrike")
        assert(engineValid(template) and class(template)=="NiagaraSystem","Core Flip activation template unavailable")
        local scale=visualVector(sphere:K2_GetComponentScale())
        current()
        local angle=sphere:K2_GetComponentRotation()
        local rotation={Pitch=angle.Pitch,Yaw=angle.Yaw,Roll=angle.Roll}
        for _,value in pairs(rotation)do assert(finite(value),"Core Flip activation rotation is invalid")end
        current()
        local location=visualVector(sphere:K2_GetComponentLocation())
        current()
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library),"Core Flip activation visual keeper unavailable")
        current()
        visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,ps,template,
            location,rotation,scale,true,true,true,false)
    elseif key=="dubu_landing" then
        -- BellyFlop BeginPlay scales gameplay capsules before its authority
        -- exit. Restore only the skipped skin-specific JumpCracks system;
        -- the native keeper owns its one-shot lifetime and team treatment.
        local function current()
            visualContinue(s,actor,engineValid)
            local owner=projectileMaterials.current(s,actor,engineValid)
            if not owner or owner:GetAddress()~=ps:GetAddress()
                or not engineValid(actor:GetInstigatorCharacter())
                or actor:GetInstigatorCharacter():GetAddress()~=pawn:GetAddress() then error(visualCancelled,0) end
        end
        current()
        local template=visualTemplate(s,pawn,actor.NiagaraId,engineValid)
        current()
        if not template then return end
        local location=visualVector(actor:K2_GetActorLocation())
        current()
        local scale=visualVector(actor.VolumeSize)
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library),"Dubu landing visual keeper unavailable")
        current()
        visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,ps,template,
            location,{Pitch=0,Yaw=0,Roll=0},scale,true,true,true,false)
    elseif key=="team_haste" then
        -- Native OnInitialized's client-only cast visual. The buff's overlap,
        -- gameplay-effect application and reapplication already ran once.
        assert(engineValid(subject), "Era buff no longer valid")
        local radius=subject.Range
        local id=subject.VFXTemplateId
        assert(finite(radius) and radius>0, "Invalid Era buff visual range")
        local template=visualTemplate(s,pawn,id,engineValid)
        if not template or session~=s or not s.active then return end
        visualContinue(s,pawn,engineValid)
        if not engineValid(subject) then return end
        local location=visualVector(pawn:K2_GetActorLocation())
        location.Z=1
        visualContinue(s,pawn,engineValid)
        if not engineValid(subject) then return end
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library), "Native buff visual keeper unavailable")
        visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,ps,template,
            location,{Pitch=0,Yaw=0,Roll=0},
            {X=radius*0.009999999776482582,Y=radius*0.009999999776482582,Z=radius*0.0020000000949949026},
            true,true,true,false)
    elseif key=="banish" then
        -- SetupVFX is ungated and cosmetic-only; BeginPlay's authority branch
        -- skips it. Native skin attachment/template handling stays intact.
        visualNative(recipe.path..":SetupVFX",actor)
        observeBanishOutcome(s,actor,pawn,engineValid)
    elseif key=="teleport" then
        local target=visualComponent(actor,"ProjectileRoot",engineValid)
        local mesh=visualComponent(actor,"SkeletalMeshVisual",engineValid)
        local bucket={}
        local found=pawn:GetSkeletalAttachmentInstance(H.FindOrAddFName("VFXShadow"),bucket)
        visualContinue(s,actor,engineValid,mesh)
        if found==true and engineValid(bucket.OutAttachment) then
            assert(engineValid(bucket.OutAttachment:GetOwner())
                and bucket.OutAttachment:GetOwner():GetAddress()==pawn:GetAddress(), "Rune shadow source owner mismatch")
            local asset=bucket.OutAttachment:GetSkeletalMeshAsset()
            if engineValid(asset) and session==s and s.active then
                visualContinue(s,actor,engineValid,mesh)
                mesh:SetSkinnedAssetAndUpdate(asset,true)
            end
        end
        visualContinue(s,actor,engineValid,target)
        visualAttached(s,actor,pawn,target,H.FindOrAddFName("TeleportCircleProj"),false,true,nil,engineValid)
    elseif key=="teleport_pressed" then
        -- GA_TeleportCircleTeleport.OnChannelingStarted skips TeleportBackPressed
        -- on Authority. Restore only that native scalar Niagara request, once
        -- for this event, even if a cancelled activation reuses the same pool.
        if path(pawn:GetClass())~="/Game/Prometheus/Characters/ManipulatingMastermind/C_ManipulatingMastermind.C_ManipulatingMastermind_C" then return end
        local pool=pawn.CurrentTeleportCircle
        if not engineValid(pool) or path(pool:GetClass())~=
            "/Game/Prometheus/Characters/ManipulatingMastermind/Abilities/TeleportCircle/A_TeleportCircle.A_TeleportCircle_C" then return end
        local function current()
            visualContinue(s,pawn,engineValid)
            visualContinue(s,pool,engineValid)
            if not engineValid(subject) or not subject:K2_HasAuthority() then error(visualCancelled,0) end
            local owner,character=subject:GetOwningPlayerState(),subject:GetOwningCharacter()
            if not engineValid(owner) or owner:GetAddress()~=ps:GetAddress()
                or not engineValid(character) or character:GetAddress()~=pawn:GetAddress()
                or not engineValid(pawn.CurrentTeleportCircle)
                or pawn.CurrentTeleportCircle:GetAddress()~=pool:GetAddress() then error(visualCancelled,0) end
            local ok,poolOwner,poolPawn=pcall(playerStateActorPlayer,s,pool,engineValid)
            if not ok or not engineValid(poolOwner) or poolOwner:GetAddress()~=ps:GetAddress()
                or not engineValid(poolPawn) or poolPawn:GetAddress()~=pawn:GetAddress() then error(visualCancelled,0) end
            visualContinue(s,pool,engineValid)
            if not engineValid(subject) then error(visualCancelled,0) end
        end
        current()
        local location=visualVector(pool:K2_GetActorLocation())
        current()
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library),"Native Rune activation visual library unavailable")
        current()
        -- Exact TeleportBackPressed flags; LocalOnly emits no additional RPC.
        -- The native renderer resolves the current skin, color and lifetime.
        visualNative("/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId",library,
            H.FindOrAddFName("TeleportPressed"),ps,location,{Pitch=0,Yaw=0,Roll=0},{X=1,Y=1,Z=1},
            -1,false,true,true,true,false,0)
    elseif key=="teleport_pool" then
        -- A_TeleportCircle.SetupVFX ops15-31, skipped on the listen host.
        -- The ground pool is separate from the moving teleport projectile.
        -- Keep native skeletal animation/materials, owner, lifetime and Tick.
        local function current(component)
            visualContinue(s,actor,engineValid,component)
            local ok, owner, character = pcall(playerStateActorPlayer,s,actor,engineValid)
            if not ok or not engineValid(owner) or owner:GetAddress()~=ps:GetAddress()
                or not engineValid(character) or character:GetAddress()~=pawn:GetAddress() then error(visualCancelled,0) end
            visualContinue(s,actor,engineValid,component)
        end
        current()
        local target=visualComponent(actor,"VFXSpawn",engineValid)
        local mesh=visualComponent(actor,"SkeletalMesh",engineValid)
        local bucket={}
        local found=pawn:GetSkeletalAttachmentInstance(H.FindOrAddFName("VFXShadow"),bucket)
        current(mesh)
        if found==true and engineValid(bucket.OutAttachment) then
            assert(engineValid(bucket.OutAttachment:GetOwner())
                and bucket.OutAttachment:GetOwner():GetAddress()==pawn:GetAddress(),"Rune pool shadow source owner mismatch")
            local asset=bucket.OutAttachment:GetSkeletalMeshAsset()
            current(mesh)
            if engineValid(asset) then mesh:SetSkinnedAssetAndUpdate(asset,true) end
        end
        current(target)
        local template=visualTemplate(s,pawn,H.FindOrAddFName("TeleportCirclePool"),engineValid)
        current(target)
        if not template then return end
        local library=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
        assert(engineValid(library),"Native Rune pool visual library unavailable")
        local component=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library,
            template,target,H.FindOrAddFName("None"),{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0},0,true,true,0,true)
        current()
        if not engineValid(component) then
            s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1
            return
        end
        assert(class(component)=="NiagaraComponent","Rune pool visual class mismatch")
        current(component)
        s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
        local color=ps:GetHitIndicatorColor(1)
        current(component)
        local copy={R=color.R,G=color.G,B=color.B,A=color.A}
        for _, n in pairs(copy) do assert(finite(n),"Invalid Rune pool team color") end
        visualNative("/Script/Engine.FXSystemComponent:SetColorParameter",component,H.FindOrAddFName("TeamColor"),copy)
        observeCreationComponent(s,key,actor,component,template,target,engineValid)
    elseif key=="era_ray" then
        -- HV_DimensionRay BeginPlay client slice, ops6-22. The native host has
        -- already configured the hit volume; only create its skin-owned beam.
        local box=visualComponent(actor,"Box",engineValid)
        local template=visualTemplate(s,pawn,actor.NiagaraId,engineValid)
        if not template then return end
        visualContinue(s,actor,engineValid,box)
        local rotation=box:K2_GetComponentRotation()
        visualContinue(s,actor,engineValid,box)
        local angle={Pitch=rotation.Pitch,Yaw=rotation.Yaw,Roll=rotation.Roll}
        for _,n in pairs(angle) do assert(finite(n),"Invalid Era beam rotation") end
        local location=visualVector(box:K2_GetComponentLocation())
        visualContinue(s,actor,engineValid,box)
        local size=visualVector(actor.VolumeSize)
        local mathLibrary=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(mathLibrary) and engineValid(library),"Era beam visual library unavailable")
        local forward=visualVector(visualNative("/Script/Engine.KismetMathLibrary:GetForwardVector",mathLibrary,angle))
        local origin={X=location.X-forward.X*size.X,Y=location.Y-forward.Y*size.X,Z=location.Z-forward.Z*size.X}
        visualContinue(s,actor,engineValid,box)
        local component=visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,
            ps,template,origin,angle,{X=1,Y=1,Z=1},true,true,true,false)
        visualContinue(s,actor,engineValid)
        if not engineValid(component) then
            s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1
            return
        end
        assert(class(component)=="NiagaraComponent","Era beam visual class mismatch")
        -- PMGameplayStatics owns this component through its native keeper;
        -- actor ownership is not the attachment contract of this API.
        s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
        visualNative("/Script/Engine.FXSystemComponent:SetVectorParameter",component,H.FindOrAddFName("BoxSize"),
            visualVector(size,0.019999999552965164))
    elseif key=="era_swarm_grow" then
        -- Proj_Swarm BeginPlay ops130-142. Native host growth updates the
        -- CylinderVisual transform, so its attached particle needs no driver.
        local target=visualComponent(actor,"CylinderVisual",engineValid)
        if engineValid(actor.SwarmGrowParticle) then return end
        local lifetime,size=actor.InitialLifeSpan,actor.InitialParticleSize
        assert(finite(lifetime) and finite(size),"Era swarm visual parameters unavailable")
        local template=visualTemplate(s,pawn,actor.VFXTemplateId,engineValid)
        if not template then return end
        local library=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
        assert(engineValid(library),"Era swarm attachment library unavailable")
        visualContinue(s,actor,engineValid,target)
        -- This authored grow call explicitly disables pre-culling; the shared
        -- visualAttached helper uses pre-culling and cannot substitute here.
        local component=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library,
            template,target,H.FindOrAddFName("None"),{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0},0,false,true,0,false)
        visualContinue(s,actor,engineValid)
        if not engineValid(component) then
            s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1
            return
        end
        assert(class(component)=="NiagaraComponent","Era swarm visual class mismatch")
        visualContinue(s,actor,engineValid,component)
        s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
        visualNative("/Script/Engine.FXSystemComponent:SetFloatParameter",component,H.FindOrAddFName("LifeSpan"),lifetime)
        visualContinue(s,actor,engineValid,component)
        visualNative("/Script/Engine.FXSystemComponent:SetFloatParameter",component,H.FindOrAddFName("Size"),size)
        visualContinue(s,actor,engineValid,component)
        actor.SwarmGrowParticle=component
        visualColor(s,actor,component,ps,engineValid)
    elseif key=="era_swarm_shoot" then
        -- ShootProjectile_Multicast POST: FinalizeMove and collision/velocity
        -- work have completed. Restore only client grow cleanup and shot VFX.
        local target=visualComponent(actor,"CylinderVisual",engineValid)
        if engineValid(actor.ShootVFX) then return end
        local charge=actor.ChargeAlpha
        assert(finite(charge),"Era swarm charge unavailable")
        local grow=actor.SwarmGrowParticle
        if engineValid(grow) then
            assert(class(grow)=="NiagaraComponent","Era swarm grow visual class mismatch")
            visualContinue(s,actor,engineValid,grow)
            visualNative("/Script/Engine.ActorComponent:K2_DestroyComponent",grow,actor)
        end
        visualContinue(s,actor,engineValid,target)
        local template=visualTemplate(s,pawn,actor.VFXTemplateId2,engineValid)
        if not template then return end
        local library=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
        assert(engineValid(library),"Era swarm attachment library unavailable")
        visualContinue(s,actor,engineValid,target)
        local component=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library,
            template,target,H.FindOrAddFName("None"),{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0},0,false,true,0,true)
        visualContinue(s,actor,engineValid)
        if engineValid(component) then
            assert(class(component)=="NiagaraComponent","Era swarm shot visual class mismatch")
            visualContinue(s,actor,engineValid,component)
            s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
            actor.ShootVFX=component
            visualNative("/Script/Engine.FXSystemComponent:SetBoolParameter",component,H.FindOrAddFName("FullCharge"),not(charge<1))
            visualColor(s,actor,component,ps,engineValid)
        else
            s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1
        end
        for _,field in ipairs({"ArrowMesh2","ArrowMesh1"}) do
            local arrow=visualComponent(actor,field,engineValid)
            visualContinue(s,actor,engineValid,arrow)
            visualNative("/Script/Engine.SceneComponent:SetVisibility",arrow,false,false)
        end
    elseif key=="pillar" then
        local target=visualComponent(actor,"VFXAttach",engineValid)
        local source=visualComponent(actor,"Cylinder",engineValid)
        local initial=visualVector(visualNative("/Script/Engine.SceneComponent:K2_GetComponentScale",source))
        visualContinue(s,actor,engineValid,target)
        visualScale(target,initial)
        local angle=actor:K2_GetActorRotation()
        local component=visualAttached(s,actor,pawn,target,actor.NiagaraId,false,true,
            {Pitch=angle.Pitch,Yaw=angle.Yaw,Roll=angle.Roll},engineValid)
        if component then
            visualColor(s,actor,component,ps,engineValid)
            visualDriver(s,actor,target,"ConfigureMirrorScale",engineValid,source)
        end
    elseif key=="rasmus_lasso" then
        -- Proj_Lasso 615 -> authority timers -> 1700 exits. The separate
        -- client suffix owns only this relative attachment and team color.
        local target=visualComponent(actor,"VFXRoot",engineValid)
        local function current()
            local owner,character=projectileImpact.current(s,recipe,actor,engineValid,false)
            if owner:GetAddress()~=ps:GetAddress() or character:GetAddress()~=pawn:GetAddress()
                or not engineValid(actor.VFXRoot) or actor.VFXRoot:GetAddress()~=target:GetAddress() then error(visualCancelled,0) end
            visualContinue(s,actor,engineValid,target)
        end
        current()
        local template=visualTemplate(s,pawn,actor.LassoVFXId,engineValid);current()
        if not template then return end
        local library=StaticFindObject("/Script/Niagara.Default__NiagaraFunctionLibrary")
        assert(engineValid(library),"Rasmus lasso attachment library unavailable")
        current()
        local component=visualNative("/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached",library,
            template,target,H.FindOrAddFName("None"),{X=0,Y=0,Z=0},{Pitch=0,Yaw=0,Roll=0},0,false,true,0,true)
        current()
        if not engineValid(component) then s.visualSpawnsEmpty=(s.visualSpawnsEmpty or 0)+1;return end
        assert(class(component)=="NiagaraComponent","Rasmus lasso visual class mismatch")
        visualContinue(s,actor,engineValid,component)
        s.visualComponentsCreated=(s.visualComponentsCreated or 0)+1
        visualColor(s,actor,component,ps,engineValid)
    elseif key=="halo" or key=="guardian" then
        local target=visualComponent(actor,key=="halo" and "NiagaraRoot" or "Capsule",engineValid)
        -- Native clients store this reference for their authored visual work.
        if engineValid(actor.ParticleRef) then return end
        if key=="halo" then
            assert(actor.StartScaleDivisor==100, "Atlas visual/collision scale contract differs")
            visualScale(target,visualUniform(actor.StartScale,1))
        end
        local component=visualAttached(s,actor,pawn,target,actor.NiagaraId,true,false,nil,engineValid)
        if component then
            actor.ParticleRef=component
            visualContinue(s,actor,engineValid,component)
            visualScale(component,visualVector(actor.VolumeSize,0.009999999776482582))
            visualColor(s,actor,component,ps,engineValid)
            visualContinue(s,actor,engineValid,component)
            if key=="guardian" then
                visualNative("/Script/Engine.PrimitiveComponent:SetTranslucentSortPriority",component,-100)
            else
                local sphere=visualComponent(actor,"OuterSphere",engineValid)
                visualDriver(s,actor,target,"ConfigureMirrorRadius",engineValid,sphere,100.0)
            end
        end
    elseif key=="rockwave" then
        -- BeginPlay already sets the skin asset and initial gameplay radius.
        -- Restore only native team-color application and visual interpolation.
        local component=visualComponent(actor,"Niagara",engineValid)
        local start=actor.InitialSize*actor.VFXSizeMultiplier
        local finish=start*(1+actor.SizeTuningMultiplier)
        local duration=actor.MaxTimeIncrease
        assert(finite(duration) and duration>0 and duration<=30, "Vyce visual duration differs")
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library), "Native team-color library unavailable")
        visualNative("/Script/Prometheus.PMGameplayStatics:ApplyTeamColorToNiagaraComponent",library,component,ps)
        visualDriver(s,actor,component,"ConfigureLinear",engineValid,visualUniform(start),visualUniform(finish),duration)
    elseif key=="rockwave_finish" or key=="pillar_end" then
        local template=visualTemplate(s,pawn,key=="pillar_end" and actor.DespawnNiagaraId or actor.RockWaveEndVFXId,engineValid)
        if not template or session~=s or not s.active then return end
        visualContinue(s,actor,engineValid)
        local library=StaticFindObject("/Script/Prometheus.Default__PMGameplayStatics")
        assert(engineValid(library), "Native visual keeper library unavailable")
        local location=visualVector(key=="pillar_end" and actor:K2_GetActorLocation() or actor:GetHitIndicatorSpawnLocation())
        visualContinue(s,actor,engineValid)
        visualNative("/Script/Prometheus.PMGameplayStatics:CreateSystemAttached",library,ps,template,
            location,
            {Pitch=0,Yaw=0,Roll=0},key=="pillar_end" and visualUniform(1) or visualUniform(actor.VolumeSize.X*actor.VFXMultiplier),
            true,true,true,false)
    end
end

local function visualRecipePost(recipe, contextValue)
    local s=session
    if not s or not s.active or recipeBusy
        or (s.visualDisabled[recipe.key] and s.botVisualDisabled[recipe.key]) then return end
    recipeBusy=true
    local bot
    local ok,err=pcall(function()
        local subject=unwrap(contextValue)
        if not valid(subject) then return end
        local subjectClass=path(subject:GetClass())
        if subjectClass~=recipe.path and not (recipe.derived and recipe.derived[subjectClass]) then return end
        if recipe.attachedTail then
            s.attachedVisualOutcomes=s.attachedVisualOutcomes or {}
            s.attachedVisualObserved=s.attachedVisualObserved or {}
            s.attachedVisualObserved[recipe.key]=(s.attachedVisualObserved[recipe.key] or 0)+1
            s.attachedVisualOutcomes[recipe.key]="admission_rejected"
        end
        local engineValid=nativeValidity()
        if not engineValid(subject) then return end
        -- Buffs and abilities are UObjects; only their owning current character
        -- participates in actor/world checks, never the event source itself.
        local actor=subject
        if recipe.kind=="buff" then actor=subject:GetOwnerCharacter()
        elseif recipe.kind=="ability" then actor=subject:GetOwningCharacter() end
        if not engineValid(actor) or not actor:HasAuthority() or actor:IsActorBeingDestroyed()
            or (not recipe.kind and actor.bDisabledAndMarkedForDestruction and not recipe.allowDisabled) or not engineValid(actor:GetWorld())
            or actor:GetWorld():GetAddress()~=s.world then return end
        local ps,pawn
        if recipe.kind=="arena" then
            admitted(s,engineValid)
        elseif recipe.kind=="player_state_actor" then
            ps,pawn,bot=playerStateActorPlayer(s,actor,engineValid)
            if not ps then return end
        else
            local world,pc,_,gs=admitted(s,engineValid)
            if not engineValid(subject) then return end
            if recipe.kind=="ability" and not subject:K2_HasAuthority() then return end
            local owner
            if recipe.kind=="character" then owner=actor.PlayerState
            elseif recipe.kind=="ability" then owner=subject:GetOwningPlayerState()
            else owner=subject:GetOwnerPlayerState() end
            local instigator=(recipe.kind=="buff" or recipe.kind=="ability" or recipe.kind=="character") and actor or actor:GetInstigatorCharacter()
            ps,pawn,bot=effectOwner(s,world,pc,gs,owner,engineValid)
            if not ps or not engineValid(owner) or owner:GetAddress()~=ps:GetAddress()
                or not engineValid(instigator) or instigator:GetAddress()~=pawn:GetAddress() then return end
            if recipe.kind=="character" and not pawn:IsFullyInitialized() then return end
        end
        local disabled=bot and s.botVisualDisabled or s.visualDisabled
        if not engineValid(subject) or disabled[recipe.key] then return end
        if recipe.attachedActorPath then
            actor=subject.ActiveHitVolume
            if not engineValid(actor) or path(actor:GetClass())~=recipe.attachedActorPath
                or not actor:HasAuthority() or actor:IsActorBeingDestroyed() or actor.bDisabledAndMarkedForDestruction
                or not engineValid(actor:GetWorld()) or actor:GetWorld():GetAddress()~=s.world
                or not engineValid(actor:GetOwnerPlayerState()) or actor:GetOwnerPlayerState():GetAddress()~=ps:GetAddress()
                or not engineValid(actor:GetInstigatorCharacter()) or actor:GetInstigatorCharacter():GetAddress()~=pawn:GetAddress() then return end
        end
        -- Mako's reusable ability can channel many times; only its exact new HV
        -- is deduplicated. There is no parallel HV BeginPlay visual hook.
        local identity=recipe.attachedActorPath and actor or subject
        if not recipe.perEvent and seen(s,identity:GetAddress(),identity:GetFullName().."|visual:"..recipe.key) then
            if recipe.attachedTail then s.attachedVisualOutcomes[recipe.key]="duplicate" end
            s.visualDuplicates=s.visualDuplicates+1 return
        end
        s.visualAttempts=s.visualAttempts+1
        s.visualCounts[recipe.key]=(s.visualCounts[recipe.key] or 0)+1
        restoreVisualRecipe(s,recipe,actor,pawn,ps,engineValid,subject)
        if session==s and s.active then
            s.visualReturns=s.visualReturns+1
            if bot then s.botVisualReturns=s.botVisualReturns+1 end
        end
    end)
    recipeBusy=false
    if not ok and err~=visualCancelled then
        if recipe.attachedTail then s.attachedVisualOutcomes[recipe.key]="error" end
        if bot then s.botVisualDisabled[recipe.key]=true
        else s.visualDisabled[recipe.key]=true end
        s.visualErrors=s.visualErrors+1
        s.visualError=(bot and "bot " or "")..recipe.key..": "..tostring(err)
        log("epoch="..s.epoch.." VISUAL cosmetic_error="..s.visualError)
    end
end

local function ensureVisualHooks(s)
    oniChain.prepare(s)
    projectileMaterials.prepareShieldScale(s)
    -- Kazan's authoritative BeginPlay takes a direct HasAuthority branch and
    -- never queries GetOwnerPlayerState. Its own event must trigger the same
    -- once-per-actor following repair before the first overlap happens.
    for _,spec in pairs(specs)do
        if spec.beginEvent and not spec.beginAttempted then
            spec.beginAttempted=true
            local ok,err=pcall(function()
                loadVisualClass(spec.path)
                local hook=spec.path..":ReceiveBeginPlay"
                assert(valid(StaticFindObject(hook)),"Following BeginPlay event unavailable")
                RegisterHook(hook,function(context)ownerPre(context,"ReceiveBeginPlay")end)
                spec.beginReady=true
            end)
            if not ok then log("FOLLOWING begin_hook_unavailable="..spec.path..": "..tostring(err))end
        end
        if spec.scaleEvent and not spec.scaleAttempted then
            spec.scaleAttempted=true
            local ok,err=pcall(function()
                loadVisualClass(spec.path)
                local hook=spec.path..":"..spec.scaleEvent
                assert(valid(StaticFindObject(hook)),"Following scale event unavailable")
                -- Pinned /Game hooks execute POST: stock collision/actor scale
                -- updates finish before this purely cosmetic component update.
                RegisterHook(hook,function(context)ownerPre(context,spec.scaleEvent)end)
                spec.scaleReady=true
            end)
            if not ok then log("FOLLOWING scale_hook_unavailable="..spec.path..": "..tostring(err))end
        end
    end
    s.visualDriverPath=s.helperPath:gsub("ModActor%.ModActor_C$","VisualScaleDriver.VisualScaleDriver_C")
    local driverOK,driverError=pcall(function()
        local engineValid=nativeValidity()
        local world=admitted(s,engineValid)
        local helper=helperInWorld(s,world,engineValid,s.helper)
        local cls=loadVisualClass(s.visualDriverPath,engineValid)
        helper.VisualDriverClass=cls
        local retained=helper.VisualDriverClass
        assert(engineValid(retained) and class(retained)=="BlueprintGeneratedClass"
            and path(retained)==s.visualDriverPath and retained:GetAddress()==cls:GetAddress(),
            "Effects helper did not retain exact visual driver class")
        s.visualDriverClassAddress=retained:GetAddress()
        s.visualDriverPrepared,s.visualDriverRetained=true,true
    end)
    s.visualDriverError=not driverOK and tostring(driverError) or nil
    log("VISUAL driver_prepared="..tostring(driverOK).." native_retained="..tostring(s.visualDriverRetained==true)
        .." path="..s.visualDriverPath..(driverOK and "" or " error="..s.visualDriverError))
    if not vyce.hooksAttempted then
        vyce.hooksAttempted=true
        local ok,err=pcall(function()
            for _,classPath in ipairs({vyce.projectile,vyce.marker}) do
                loadVisualClass(classPath)
                local hook=classPath..":ReceiveDestroyed"
                assert(class(StaticFindObject(hook))=="Function","Vyce native destruction event unavailable")
                RegisterHook(hook,vyce.destroyed)
            end
            vyce.hooksReady=true
        end)
        if not ok then log("VYCE cleanup_hook_unavailable="..tostring(err)) end
    end
    for _, recipe in ipairs(visualRecipes) do
        if not recipe.attempted then
            recipe.attempted=true
            local ok,err=pcall(function()
                loadVisualClass(recipe.path)
                local hook=recipe.path..":"..(recipe.event or "ReceiveBeginPlay")
                assert(class(StaticFindObject(hook))=="Function", "Authored visual BeginPlay unavailable")
                RegisterHook(hook,function(context) visualRecipePost(recipe,context) end)
                if recipe.projectileImpact then
                    local ending=recipe.path..":ReceiveDestroyed"
                    assert(class(StaticFindObject(ending))=="Function","Authored projectile destruction unavailable")
                    RegisterHook(ending,function(context)projectileImpact.destroyed(recipe,context)end)
                end
                recipe.ready=true
            end)
            if not ok then log("VISUAL hook_unavailable="..recipe.key..": "..tostring(err)) end
        end
        if not recipe.ready or (not driverOK and (recipe.driverMethod or recipe.key=="pillar" or recipe.key=="halo" or recipe.key=="rockwave")) then
            s.visualDisabled[recipe.key]=true
        end
        if recipe.driverMethod and class(StaticFindObject(s.visualDriverPath..":"..recipe.driverMethod))~="Function" then
            s.visualDisabled[recipe.key]=true
        end
        if not vyce.hooksReady and (recipe.key=="vyce_circle" or recipe.key=="vyce_marker") then
            s.visualDisabled[recipe.key]=true
        end
        if s.visualDisabled[recipe.key] or s.helperPath~=HOST_HELPER then s.botVisualDisabled[recipe.key]=true end
    end
end

local function ensureHooks(markers, localNiagara)
    if not ownerHookAttempted then
        ownerHookAttempted = true
        RegisterHook(OWNER_HOOK, ownerPre)
        ownerHookReady = true
    end
    assert(ownerHookReady, "Owner PRE hook failed earlier; restart before retry")
    if markers and not markerHookAttempted then
        markerHookAttempted = true
        RegisterHook(MARKER_HOOK, markerPre)
        markerHookReady = true
    end
    assert(not markers or markerHookReady, "Marker PRE hook failed earlier; restart before retry")
    if localNiagara and not niagaraIdHookAttempted then
        niagaraIdHookAttempted = true
        assert(class(StaticFindObject(NIAGARA_ID_HOOK)) == "Function", "Shared Niagara ID function unavailable")
        RegisterHook(NIAGARA_ID_HOOK, niagaraWithIdPre)
        niagaraIdHookReady = true
    end
    assert(not localNiagara or niagaraIdHookReady, "Shared Niagara ID PRE hook failed earlier; restart before retry")
    if localNiagara and not niagaraTemplateHookAttempted then
        niagaraTemplateHookAttempted = true
        assert(class(StaticFindObject(NIAGARA_TEMPLATE_HOOK)) == "Function", "Shared Niagara template function unavailable")
        RegisterHook(NIAGARA_TEMPLATE_HOOK, niagaraTemplatePre)
        niagaraTemplateHookReady = true
    end
    assert(not localNiagara or niagaraTemplateHookReady, "Shared Niagara template PRE hook failed earlier; restart before retry")
    if not deathHookAttempted then
        deathHookAttempted = true
        assert(class(StaticFindObject(DEATH_HOOK)) == "Function", "Authored KO event unavailable")
        -- Pinned /Game RegisterHook invokes the supplied callback after the BP.
        RegisterHook(DEATH_HOOK, knockoutPost)
        deathHookReady = true
    end
    assert(deathHookReady, "KO POST hook failed earlier; restart before retry")
    if not levelUpHookAttempted then
        levelUpHookAttempted = true
        assert(class(StaticFindObject(LEVEL_UP_HOOK)) == "Function", "Authored level-up event unavailable")
        -- Pinned /Game RegisterHook is POST. Exact BP parameters are
        -- int32 OldMilsestone (authored typo), int32 NewMilestone, no return.
        RegisterHook(LEVEL_UP_HOOK, levelUpPost)
        levelUpHookReady = true
    end
    assert(levelUpHookReady, "Level-up POST hook failed earlier; restart before retry")
    if not slowAreaHookAttempted then
        -- The initial character need not be Drek'ar. Load the known cooked
        -- class, then register its exact no-argument BP function once; the
        -- pinned hook registry follows the name through later package reloads.
        slowAreaHookAttempted = true
        local ok, err = pcall(function()
            local blueprintClass = StaticFindObject(SLOW_AREA)
            if not valid(blueprintClass) then
                blueprintClass = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
                    PackageName=H.FindOrAddFName(SLOW_AREA:match("^(.+)%.[^.]+$")),
                    AssetName=H.FindOrAddFName("HV_SlowArea_C")})
            end
            assert(valid(blueprintClass) and class(blueprintClass) == "BlueprintGeneratedClass"
                and path(blueprintClass) == SLOW_AREA and class(StaticFindObject(SLOW_AREA_COLOR_HOOK)) == "Function",
                "Authored SlowBomb material function unavailable")
            RegisterHook(SLOW_AREA_COLOR_HOOK, slowAreaColorPost)
            slowAreaHookReady = true
        end)
        if not ok then
            log("SLOW_AREA hook_unavailable=" .. tostring(err) .. "; other effects remain enabled")
        end
    end
    if session and not slowAreaHookReady then session.slowAreaDisabled = true end
    if not slamWallHookAttempted then
        slamWallHookAttempted = true
        local ok, err = pcall(function()
            local blueprintClass = StaticFindObject(SLAM_WALL)
            if not valid(blueprintClass) then
                blueprintClass = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers"):GetAsset({
                    PackageName=H.FindOrAddFName(SLAM_WALL:match("^(.+)%.[^.]+$")),
                    AssetName=H.FindOrAddFName("HV_SlamWall_C")})
            end
            assert(valid(blueprintClass) and class(blueprintClass) == "BlueprintGeneratedClass"
                and path(blueprintClass) == SLAM_WALL and class(StaticFindObject(SLAM_WALL_HOOK)) == "Function",
                "Authored Dubu wall BeginPlay unavailable")
            -- Pinned UE4SS /Game hooks run POST and track package reloads.
            RegisterHook(SLAM_WALL_HOOK, slamWallPost)
            slamWallHookReady = true
        end)
        if not ok then log("SLAM_WALL hook_unavailable=" .. tostring(err) .. "; other effects remain enabled") end
    end
    if session and not slamWallHookReady then session.slamWallDisabled = true end
end

function M.start(getContext, options)
    if busy then return false, "Cannot start effects inside an effects callback" end
    if session and session.active then return false, "Effects already active; stop before another start" end
    local stopped, stopError = M.stop("reconfigure")
    if not stopped then return false, stopError end
    local ok, err = pcall(function()
        assert(type(getContext) == "function", "A synchronous admitted-context provider is required")
        options = options or {}
        assert(type(options) == "table" and (options.markers == nil or type(options.markers) == "boolean")
            and (options.localNiagara == nil or type(options.localNiagara) == "boolean")
            and (options.preserveReplicationHost == nil or type(options.preserveReplicationHost) == "boolean")
            and (options.onFailure == nil or type(options.onFailure) == "function"), "Invalid effects start options")
        -- The accepted solo rewrites deliberately replace enum1 with enum0.
        -- A party host may reuse only the local cosmetic/following callbacks;
        -- its shared rendering supplement lives in party_practice_host_effects.
        assert(not options.preserveReplicationHost or (not options.markers and not options.localNiagara
            and adapterContext and type(adapterContext.validateHost) == "function"
            and type(adapterContext.admitHostHelper) == "function"),
            "Party host effects require explicit admission and unchanged native replication")
        local engineValid = nativeValidity()
        local world, pc = getContext()
        assert(engineValid(world) and engineValid(pc), "Session has no admitted world/controller")
        assert(world:GetAddress() ~= failedWorld or pc:GetAddress() ~= failedController,
            "Effects failed in this world/controller; return and re-enter before another start")
        epoch = epoch + 1
        session = {epoch=epoch, active=false, markers=options.markers == true, localNiagara=options.localNiagara == true,
            preserveReplicationHost=options.preserveReplicationHost == true,
            getContext=getContext, onFailure=options.onFailure,
            helperPath=options.preserveReplicationHost and HOST_HELPER or (adapterContext and adapterContext.helperPath(HELPER) or HELPER),
            world=world:GetAddress(), controller=pc:GetAddress(), calls=0, successes=0, duplicates=0, nativeDuplicates=0,
            markerCalls=0, localNiagaraCalls=0, localNiagaraWithIdCalls=0, localNiagaraTemplateCalls=0,
            localNiagaraUnchanged=0, localNiagaraOwnerSkips=0, localNiagaraBusySkips=0,
            knockoutCalls=0, knockoutVfxReturns=0, knockoutAudioReturns=0,
            levelUpObserved=0, levelUpUnchanged=0, levelUpVisibilitySkips=0, levelUpCalls=0,
            levelUpVfxReturns=0, levelUpAudioReturns=0, levelUpAudioZeroReturns=0, levelUpErrors=0,
            slowAreaAttempts=0, slowAreaReturns=0, slowAreaDuplicates=0, slowAreaErrors=0,
            slamWallAttempts=0, slamWallReturns=0, slamWallCulled=0, slamWallDuplicates=0, slamWallErrors=0,
            barrageAttempts=0, barrageReturns=0,
            botFollowingReturns=0, botFollowingRejected=0, botVisualReturns=0, botVisualDisabled={},
            visualAttempts=0, visualReturns=0, visualDuplicates=0, visualErrors=0, visualDisabled={}, visualCounts={},
            lastResult=0, bpAttempts=0, bpSuccesses=0, identities={}, identityRing={}, nextIdentity=1}
        local admittedWorld, admittedPC = admitted(session, engineValid)
        ensureHooks(session.markers, session.localNiagara)
        configure(session, admittedWorld, admittedPC, engineValid)
        ensureVisualHooks(session)
        projectileMaterials.prepare(session)
        characterHit.prepare(session)
        coreFlipHit.prepare(session)
        session.active = true
        startActorAudio(session)
        log("epoch=" .. epoch .. " active=true markers=" .. tostring(session.markers)
            .. " local_niagara=" .. tostring(session.localNiagara) .. "; native managed following, runtime gates remain")
    end)
    if not ok then
        if session and session.getContext == getContext then fail(session, err) end
        return false, tostring(err)
    end
    return true
end

function M.refreshOwnedVisuals()
    -- Called only on existing presentation-readiness edges, after skin-manager
    -- initialization. A Rune pool can precede effects.start or finish spawning
    -- inside OnSkinInitialized, before its pawn is ready for BeginPlay repair.
    local s=session
    if not s or not s.active then return false,"Effects are not active" end
    local ok,result=pcall(function()
        vyce.retireMarkers(s,false)
        local engineValid=nativeValidity()
        local world,pc,_,gs=admitted(s,engineValid)
        local recipe
        for _,candidate in ipairs(visualRecipes) do
            if candidate.key=="teleport_pool" then recipe=candidate break end
        end
        local inspected=0
        local function refreshPawn(pawn,bot)
            if session~=s or not s.active then error(visualCancelled,0) end
            if not engineValid(pawn) or not pawn:IsFullyInitialized() or pawn:IsDead() or pawn:IsActorBeingDestroyed()
                or not engineValid(pawn:GetWorld()) or pawn:GetWorld():GetAddress()~=world:GetAddress() then return end
            local materialFunction=StaticFindObject(s.helperPath..":OSPlus_RefreshTeamMaterials")
            -- The typed mesh refresh requires a player controller. AI skin,
            -- ring and mesh readiness are handled by presentation.refreshBots.
            if not bot and valid(materialFunction) and class(materialFunction)=="Function" then
                if s.preserveReplicationHost then
                    local _,currentPawn=hostHumanPlayer(world,pc,gs,pawn.PlayerState,engineValid)
                    if not currentPawn or currentPawn:GetAddress()~=pawn:GetAddress() then return end
                end
                local base=StaticFindObject("/Game/Prometheus/Blueprints/Core/Character_Base.Character_Base_C")
                local mathLibrary=StaticFindObject("/Script/Engine.Default__KismetMathLibrary")
                assert(engineValid(base) and engineValid(mathLibrary)
                    and mathLibrary:ClassIsChildOf(pawn:GetClass(),base),"Team material target is not Character_Base")
                local existingCount=pawn.DynamicMaterialInstances:GetArrayNum()
                assert(existingCount>=0 and existingCount<=64,"Unexpected native team material inventory")
                local mesh=pawn.Mesh
                assert(engineValid(mesh) and engineValid(mesh:GetOwner()) and mesh:GetOwner():GetAddress()==pawn:GetAddress(),
                    "Team material mesh ownership changed")
                local helper=helperInWorld(s,world,engineValid,s.helper)
                materialFunction(helper,pawn)
                assert(session==s and s.active and helper.TeamMaterialsSucceeded==true,
                    "Team material helper rejected target; result="..tostring(helper.TeamMaterialsResult))
                assert(engineValid(pawn.Mesh) and pawn.Mesh:GetAddress()==mesh:GetAddress(),"Team material mesh replaced during refresh")
                local count=pawn.DynamicMaterialInstances:GetArrayNum()
                assert(count==helper.TeamMaterialsCount and count<=64,"Native team material inventory copy failed")
                local slots=mesh:GetNumMaterials()
                assert(slots>=0 and slots<=64,"Native team material slot count changed")
                local index=0
                for slot=0,slots-1 do
                    local material=mesh:GetMaterial(slot)
                    if engineValid(material) then
                        index=index+1
                        local stored=unwrap(pawn.DynamicMaterialInstances[index])
                        assert(engineValid(stored) and stored:GetAddress()==material:GetAddress()
                            and class(material)=="MaterialInstanceDynamic","Native team material slot readback failed")
                    end
                end
                assert(index==count,"Native team material inventory contains unrelated entries")
                s.teamMaterialRefreshes=(s.teamMaterialRefreshes or 0)+1
                s.teamMaterialsCreated=(s.teamMaterialsCreated or 0)+helper.TeamMaterialsCreated
                s.teamMaterialsChanged=(s.teamMaterialsChanged or 0)+helper.TeamMaterialsChanged
            end
            for _,candidate in ipairs(visualRecipes)do
                if candidate.refreshReady and candidate.path==path(pawn:GetClass()) then visualRecipePost(candidate,pawn)end
            end
            if path(pawn:GetClass())~="/Game/Prometheus/Characters/ManipulatingMastermind/C_ManipulatingMastermind.C_ManipulatingMastermind_C" then return end
            local pool=pawn.CurrentTeleportCircle
            if engineValid(pool) and path(pool:GetClass())==recipe.path then
                inspected=inspected+1
                visualRecipePost(recipe,pool)
            end
        end
        if not s.preserveReplicationHost then refreshPawn(pc.Pawn) end
        if s.helperPath==HOST_HELPER then
            local count=gs.PlayerArray:GetArrayNum()
            assert(count>=(s.preserveReplicationHost and 2 or 1) and count<=MAX_ROSTER,"Unexpected host visual roster")
            for index=1,count do
                local ps=unwrap(gs.PlayerArray[index])
                if engineValid(ps) then
                    if ps:IsABot() then
                        local _,pawn,bot=effectOwner(s,world,pc,gs,ps,engineValid)
                        if bot then refreshPawn(pawn,true) end
                    elseif s.preserveReplicationHost then refreshPawn(ps:GetPawn()) end
                end
            end
        end
        return {inspected=inspected}
    end)
    if not ok then return false,result==visualCancelled and "Owned visual refresh cancelled" or tostring(result) end
    return true,result
end

-- Synchronous borrowing only; the caller must not retain this UObject. Both
-- admitted solo and replication-preserving host helpers own the typed marker
-- API. Older cooked helpers return nil, so their Niagara routes still work.
function M.sharedMarkerHelper()
    local s=session
    if not s or not s.active
        or class(StaticFindObject(s.helperPath..":OSPlus_SharedMarkerBegin"))~="Function" then return nil end
    local engineValid=nativeValidity()
    local world=admitted(s,engineValid)
    return helperInWorld(s,world,engineValid,s.helper)
end

function M.status()
    local s = session
    local characterHitOutcomes={}
    for _,result in ipairs({1,10,11,12,13,14,15,16,100,101,102,103,104,105,106,107,108,109,110,111,112}) do
        if s and s.characterHitOutcomes and s.characterHitOutcomes[result] then
            characterHitOutcomes[#characterHitOutcomes+1]=result..":"..s.characterHitOutcomes[result]
        end
    end
    local visualCoverage,attachedVisualCoverage,projectileImpactCoverage={},{},{}
    for _,recipe in ipairs(visualRecipes) do
        visualCoverage[#visualCoverage+1]=recipe.key..":"..tostring(s and s.visualCounts[recipe.key] or 0)
            ..((s and s.visualDisabled[recipe.key]) and ":disabled" or "")
        if recipe.attachedTail then
            attachedVisualCoverage[#attachedVisualCoverage+1]=recipe.key..":"
                ..tostring(s and s.attachedVisualObserved and s.attachedVisualObserved[recipe.key] or 0)..":"
                ..tostring(s and s.attachedVisualOutcomes and s.attachedVisualOutcomes[recipe.key] or "not_observed")
        end
        if recipe.projectileImpact then
            projectileImpactCoverage[#projectileImpactCoverage+1]=recipe.key..":"
                ..tostring(s and s.projectileImpactReturns and s.projectileImpactReturns[recipe.key] or 0)
                ..(s and s.projectileImpactDisabled and s.projectileImpactDisabled[recipe.key] and ":disabled" or "")
        end
    end
    local audio = actorAudio and actorAudio.status() or nil
    local creation = creationEffects and creationEffects.status() or nil
    local creationCoverage, creationErrors = {}, 0
    for _, row in ipairs(creation and creation.recipes or {}) do
        creationErrors = creationErrors + row.failed
        creationCoverage[#creationCoverage+1] = row.key .. ":" .. row.observed .. "/" .. row.attempted
            .. "/" .. row.returned .. "/" .. row.rejected .. "/" .. row.failed
            .. (row.installed and "" or ":unavailable") .. ":" .. row.last
    end
    local audioCoverage, audioAttempts, audioReturns, audioErrors = {}, 0, 0, 0
    for _, row in ipairs(audio and audio.recipes or {}) do
        audioAttempts, audioReturns, audioErrors = audioAttempts + row.attempted, audioReturns + row.returned, audioErrors + row.failures
        audioCoverage[#audioCoverage+1] = row.key .. ":" .. row.attempted .. "/" .. row.returned
            .. "/" .. row.rejected .. "/" .. row.duplicates .. "/" .. row.failures
            .. ":id=" .. tostring(row.lastPlayingId) .. ":zero=" .. tostring(row.zeroReturns)
            .. (row.installed and "" or ":unavailable") .. (row.lastError ~= "none" and ":" .. row.lastError or "")
    end
    return {active=s ~= nil and s.active == true, epoch=s and s.epoch or 0,
        creationReady=s ~= nil and s.creationReady == true,
        botSlamWallDisabled=s~=nil and s.botSlamWallDisabled==true,
        botSlowAreaDisabled=s~=nil and s.botSlowAreaDisabled==true,
        botFollowingReturns=s and s.botFollowingReturns or 0,
        botFollowingRejected=s and s.botFollowingRejected or 0,
        botFollowingError=s and s.botFollowingError or nil,
        botVisualReturns=s and s.botVisualReturns or 0,
        coreFlipHitReady=coreFlipHit.ready,coreFlipHitAttempts=s and s.coreFlipHitAttempts or 0,
        coreFlipHitReturns=s and s.coreFlipHitReturns or 0,coreFlipHitEmpty=s and s.coreFlipHitEmpty or 0,
        coreFlipHitErrors=s and s.coreFlipHitErrors or 0,coreFlipHitError=s and s.coreFlipHitError or nil,
        creationActive=creation ~= nil and creation.active == true,
        creationOwned=creation and creation.owned or 0, creationErrors=creationErrors,
        creationCoverage=table.concat(creationCoverage,","), creationStopError=s and s.creationStopError or nil,
        runePortalReadbacks=s and s.runePortalReadbacks or 0, runePortalOutcome=s and s.runePortalOutcome or nil,
        makoSecondaryReadbacks=s and s.makoSecondaryReadbacks or 0, makoSecondaryOutcome=s and s.makoSecondaryOutcome or nil,
        projectileImpactCoverage=table.concat(projectileImpactCoverage,","),
        projectileImpactErrors=s and s.projectileImpactErrors or 0,
        projectileImpactError=s and s.projectileImpactError or nil,
        lunaWarningReturns=s and s.lunaWarningReturns or 0,
        oniChainReady=s ~= nil and s.oniChainReady==true,
        oniChainObserved=s and s.oniChainObserved or 0,
        oniChainRejected=s and s.oniChainRejected or 0,
        oniChainAttempts=s and s.oniChainAttempts or 0,
        oniChainCreated=s and s.oniChainCreated or 0,
        oniChainEmpty=s and s.oniChainEmpty or 0,
        oniChainImpactReturns=s and s.oniChainImpactReturns or 0,
        oniChainImpacts=s and s.oniChainImpacts or 0,
        oniChainPending=s and s.oniChainPending or 0,
        oniChainCleaned=s and s.oniChainCleaned or 0,
        oniChainErrors=s and s.oniChainErrors or 0,
        oniChainError=s and s.oniChainError or nil,
        oniChainDisabled=s ~= nil and s.oniChainDisabled==true,
        actorAudioReady=s ~= nil and s.actorAudioReady == true,
        actorAudioActive=audio ~= nil and audio.active == true, actorAudioLoops=audio and audio.loops or 0,
        botAudioReturns=audio and audio.botReturns or 0,
        actorAudioAttempts=audioAttempts, actorAudioReturns=audioReturns, actorAudioErrors=audioErrors,
        actorAudioCoverage=table.concat(audioCoverage,","), actorAudioStopError=s and s.actorAudioStopError or nil,
        projectileMaterialCoverage=projectileMaterials.coverage(s and s.projectileMaterials),
        botProjectileMaterialCoverage=projectileMaterials.coverage(s and s.botProjectileMaterials),
        characterHitReady=s ~= nil and s.characterHitReady == true,
        characterHitDisabled=s ~= nil and s.characterHitDisabled == true,
        characterHitObserved=s and s.characterHitObserved or 0,
        characterHitDirectObserved=s and s.characterHitDirectObserved or 0,
        characterHitKnockbackObserved=s and s.characterHitKnockbackObserved or 0,
        characterHitInactiveObserved=s and s.characterHitInactiveObserved or 0,
        characterHitUnreadyObserved=s and s.characterHitUnreadyObserved or 0,
        characterHitDisabledObserved=s and s.characterHitDisabledObserved or 0,
        characterHitAttempts=s and s.characterHitAttempts or 0,
        characterHitReturns=s and s.characterHitReturns or 0,
        characterHitCreated=s and s.characterHitCreated or 0,
        characterHitRejected=s and s.characterHitRejected or 0,
        characterHitLastRejected=s and s.characterHitLastRejected or nil,
        characterHitReentrant=s and s.characterHitReentrant or 0,
        characterHitErrors=s and s.characterHitErrors or 0,
        characterHitLastResult=s and s.characterHitLastResult or nil,
        characterHitLastId=s and s.characterHitLastId or nil,
        characterHitOutcomes=table.concat(characterHitOutcomes,","),
        characterHitError=s and s.characterHitError or nil,
        characterHitAudioAttempts=s and s.characterHitAudioAttempts or 0,
        characterHitAudioReturns=s and s.characterHitAudioReturns or 0,
        characterHitAudioPlaying=s and s.characterHitAudioPlaying or 0,
        characterHitAudioZeroReturns=s and s.characterHitAudioZeroReturns or 0,
        characterHitAudioRtpcReturns=s and s.characterHitAudioRtpcReturns or 0,
        characterHitAudioMissing=s and s.characterHitAudioMissing or 0,
        characterHitAudioErrors=s and s.characterHitAudioErrors or 0,
        characterHitAudioDisabled=s ~= nil and s.characterHitAudioDisabled == true,
        characterHitAudioError=s and s.characterHitAudioError or nil,
        markers=s ~= nil and s.markers == true, failed=s ~= nil and s.failed == true,
        localNiagara=s ~= nil and s.localNiagara == true,
        preserveReplicationHost=s ~= nil and s.preserveReplicationHost == true,
        calls=s and s.calls or 0, successes=s and s.successes or 0, duplicates=s and s.duplicates or 0,
        nativeDuplicates=s and s.nativeDuplicates or 0, markerCalls=s and s.markerCalls or 0,
        followingScaleUpdates=s and s.followingScaleUpdates or 0,
        teamMaterialRefreshes=s and s.teamMaterialRefreshes or 0,
        teamMaterialsCreated=s and s.teamMaterialsCreated or 0,
        teamMaterialsChanged=s and s.teamMaterialsChanged or 0,
        localNiagaraCalls=s and s.localNiagaraCalls or 0, localNiagaraWithIdCalls=s and s.localNiagaraWithIdCalls or 0,
        localNiagaraTemplateCalls=s and s.localNiagaraTemplateCalls or 0, localNiagaraUnchanged=s and s.localNiagaraUnchanged or 0,
        localNiagaraOwnerSkips=s and s.localNiagaraOwnerSkips or 0, localNiagaraBusySkips=s and s.localNiagaraBusySkips or 0,
        knockoutCalls=s and s.knockoutCalls or 0, knockoutVfxReturns=s and s.knockoutVfxReturns or 0,
        knockoutAudioReturns=s and s.knockoutAudioReturns or 0, knockoutError=s and s.knockoutError or nil,
        levelUpObserved=s and s.levelUpObserved or 0, levelUpUnchanged=s and s.levelUpUnchanged or 0,
        levelUpVisibilitySkips=s and s.levelUpVisibilitySkips or 0, levelUpCalls=s and s.levelUpCalls or 0,
        levelUpVfxReturns=s and s.levelUpVfxReturns or 0, levelUpAudioReturns=s and s.levelUpAudioReturns or 0,
        levelUpAudioZeroReturns=s and s.levelUpAudioZeroReturns or 0, levelUpErrors=s and s.levelUpErrors or 0,
        levelUpLastOld=s and s.levelUpLastOld or nil, levelUpLastNew=s and s.levelUpLastNew or nil,
        levelUpLastPlayingId=s and s.levelUpLastPlayingId or nil, levelUpError=s and s.levelUpError or nil,
        slowAreaAttempts=s and s.slowAreaAttempts or 0, slowAreaReturns=s and s.slowAreaReturns or 0,
        slowAreaDuplicates=s and s.slowAreaDuplicates or 0, slowAreaErrors=s and s.slowAreaErrors or 0,
        slowAreaError=s and s.slowAreaError or nil, slowAreaHookReady=slowAreaHookReady,
        slowAreaDisabled=s ~= nil and s.slowAreaDisabled == true,
        slamWallAttempts=s and s.slamWallAttempts or 0, slamWallReturns=s and s.slamWallReturns or 0,
        slamWallCulled=s and s.slamWallCulled or 0, slamWallDuplicates=s and s.slamWallDuplicates or 0,
        slamWallErrors=s and s.slamWallErrors or 0, slamWallError=s and s.slamWallError or nil,
        slamWallHookReady=slamWallHookReady, slamWallDisabled=s ~= nil and s.slamWallDisabled == true,
        barrageAttempts=s and s.barrageAttempts or 0, barrageReturns=s and s.barrageReturns or 0,
        visualAttempts=s and s.visualAttempts or 0, visualReturns=s and s.visualReturns or 0,
        visualDuplicates=s and s.visualDuplicates or 0, visualErrors=s and s.visualErrors or 0,
        visualTemplatesMissing=s and s.visualTemplatesMissing or 0,
        visualLastMissingTemplate=s and s.visualLastMissingTemplate or nil,
        visualSpawnsEmpty=s and s.visualSpawnsEmpty or 0,
        visualComponentsCreated=s and s.visualComponentsCreated or 0,
        runeBanishOutcome=s and s.runeBanishOutcome or nil,
        asherBeamOutcome=s and s.asherBeamOutcome or nil,
        asherShieldReady=s ~= nil and s.asherShieldReady == true,
        asherShieldDisabled=s ~= nil and s.asherShieldDisabled == true,
        asherShieldCallbacks=s and s.asherShieldCallbacks or 0,
        asherShieldUnchanged=s and s.asherShieldUnchanged or 0,
        asherShieldWrites=s and s.asherShieldWrites or 0,
        asherShieldBefore=s and s.asherShieldBefore or nil,
        asherShieldAfter=s and s.asherShieldAfter or nil,
        asherShieldActor=s and s.asherShieldActor or nil,
        asherShieldOutcome=s and s.asherShieldOutcome or nil,
        asherShieldMaxMs=s and s.asherShieldMaxMs or 0,
        asherShieldAverageMs=s and s.asherShieldCallbacks and s.asherShieldTotalMs/s.asherShieldCallbacks or 0,
        asherShieldError=s and s.asherShieldError or nil,
        vyceImpactReturns=s and s.vyceImpactReturns or 0,
        vyceMarkerCleanups=s and s.vyceMarkerCleanups or 0,
        vyceImpactError=s and s.vyceImpactError or nil,
        vyceCleanupError=s and s.vyceCleanupError or nil,
        visualError=s and s.visualError or nil, visualCoverage=table.concat(visualCoverage,","),
        attachedVisualCoverage=table.concat(attachedVisualCoverage,";"),
        kazanStrikeIndicators=s and s.kazanStrikeIndicators or 0,
        kazanStrikeIndicatorOutcome=s and s.kazanStrikeIndicatorOutcome or nil,
        naoBombAppearanceReturns=s and s.naoBombAppearanceReturns or 0,
        naoBombAudioStarts=s and s.naoBombAudioStarts or 0,
        visualDriverPrepared=s ~= nil and s.visualDriverPrepared==true,
        visualDriverRetained=s ~= nil and s.visualDriverRetained==true,
        visualDriverUses=s and s.visualDriverUses or 0,
        visualDriverError=s and s.visualDriverError or nil,
        lastResult=s and s.lastResult or 0, bpAttempts=s and s.bpAttempts or 0, bpSuccesses=s and s.bpSuccesses or 0,
        error=s and s.error or nil, stopError=s and s.stopError or nil}
end

return M
