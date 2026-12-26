--[[
    OSPlus - Match Chat (feature 1 of N)
    ===================================
    In-match text chat with team and all-player audiences via WebSocket relay.

    Keybinds:
      Enter    = Open chat input
      Escape   = Cancel chat input
      Tab      = Change chat audience

    Slash commands remain available as a compatibility fallback.
]]

local cfg    = require("config")
local log    = require("log")
local utils  = require("utils")
local assets = require("assets")
-- DISABLED: ping system (dead code, kept for future re-enablement)
-- local pings  = require("pings")
-- local wheel  = require("wheel")
local ipc    = require("ipc")
local i18n   = require("localization")
-- identity: required for the side effect of its module-load RegisterHook
-- on PMIdentitySubsystem:GetIdentityState during cold-start engine init
-- (BEFORE login completes). Per ADR 0001 R-B substrate +
-- ue4ss-cold-start-hook-install-pattern learning, a keypress-driven or
-- lazy install would miss the identity-flow window. profile.lua reads
-- the resolved PID through identity.onPrometheusIdResolved, while chat.lua
-- consumes the same module for local sender and presence names.
require("identity")
local chat   = require("chat")
local chatSettings = chat.settings
-- profile: subscribes to identity.onPrometheusIdResolved at init() time and
-- emits a single profile_upsert IPC message once display name is also
-- resolved. The sidecar then PUTs /api/profiles/{pid} on the relay. Per
-- ADR 0002 + in-game-profile-mvp Slice 1-C.
local profile = require("profile")
local update_notification = require("update_notification")

-- Wire cross-module callbacks
-- DISABLED: ping callbacks
-- pings.onPingFired   = function(pingType, posVec) ipc.writePingToOutbox(pingType, posVec) end
-- ipc.spawnRemotePing = pings.spawn
chat.onChatSent       = function(sender, text, audience, targetTeam) ipc.writeChatToOutbox(sender, text, audience, targetTeam) end
ipc.onChatReceived    = function(sender, text, audience, targetTeam) chat.addMessage(sender, text, audience, targetTeam, true) end
chat.onRoomChange     = function(room, username, team, isSpectator, revealOpponents, presenceRevision)
    ipc.writeRoomChange(room, username, team, isSpectator, revealOpponents, presenceRevision)
end
chat.onRoomLeave      = function() ipc.writeRoomLeave() end
chat.onSettingsNavigation = chatSettings.onNavigation
chatSettings.isEnabled = chat.isEnabled
chatSettings.onChanged = function(enabled)
    if chat.setEnabled(enabled) then cfg.setPreference("matchChat", enabled) end
end
ipc.onPresenceReceived = function(members, room, revision, revealOpponents)
    chat.setPresence(members, room, revision, revealOpponents)
end
update_notification.onUpdateCheckRequested = function(reason) return ipc.writeUpdateCheck(reason) end
ipc.onUpdateAvailable = function(latestVersion, installedVersion, releaseUrl, assetUrl)
    update_notification.onUpdateAvailable(latestVersion, installedVersion, releaseUrl, assetUrl)
end
chat.onMatchEnded = function()
    update_notification.onMatchCompleted()
end

-- Wire each feature's engine integration. Per .cursor/rules/mod-architecture.mdc
-- "feature owns its engine integration": each module's M.init() registers
-- its own keybinds, UFunction hooks, and native delegates — main.lua just
-- triggers them once. Engine-global lifecycle (map load, below) is the one
-- exception, multiplexed here because it crosses features.
-- Both mods use the same fixed-purpose launcher. On Windows even a hidden
-- child started with os.execute gets a cmd.exe parent. Keep this shell-free.
local function sidecarLauncher()
    for _,dll in ipairs({[[.\Mods\OSPlus\sidecar\OSPlusLaunch.dll]],
                         [[.\ue4ss\Mods\OSPlus\sidecar\OSPlusLaunch.dll]]}) do
        local prepare = package.loadlib(dll, "Prepare")
        if prepare then
            -- The launcher returns its sole argument on success, nil on failure.
            local ready = prepare(true) == true
            local launch = package.loadlib(dll, "StartSidecar")
            return launch, ready
        end
    end
end
local launcherOK, launchSidecar, foldersReady = pcall(sidecarLauncher)
-- Initialize the log before the modules start appending their startup output.
local f = io.open(cfg.LOG_FILE, "w")
if f then
    f:write("=== OSPlus " .. cfg.VERSION .. " ===\n")
    f:write("Started: " .. os.date("%Y-%m-%d %H:%M:%S") .. "\n\n")
    f:close()
end
if launcherOK and foldersReady == false then log.log("[SIDECAR] Could not prepare the Practice folder") end

i18n.init()
assets.initUIAudio()
local saved = cfg.loadPreferences()
chat.setEnabled(saved.matchChat)
chatSettings.init()
chat.init()
profile.init()
update_notification.init()

local emote_loadout = require("emote_loadout")
emote_loadout.onViewChanged = function(useOSPlus)
    cfg.setPreference("osplusEmotes", useOSPlus)
end
emote_loadout.init(saved.osplusEmotes)

-- swap_test_a1 disarmed 2026-05-17 — production module (emote_loadout) supersedes
-- the throwaway validation experiments. Keeping the file in tree for future
-- debug reference; can delete entirely once we're comfortable.
-- local swap_test_a1 = require("swap_test_a1"); swap_test_a1.init()

-- ============================================================================
-- Initialization
-- ============================================================================

ipc.truncateInbox()
-- A sidecar surviving a rapid restart may still be in the old match.
-- A fresh process skips existing outbox entries, including this reset.
ipc.writeRoomLeave()
ipc.writeHeartbeat()  -- prime heartbeat before sidecar starts polling
local started, result = false, nil
if launcherOK and launchSidecar then started, result = pcall(launchSidecar, true) end
if started and result then
    log.log("[SIDECAR] Started or reused OSPlus.exe")
else
    log.log("[SIDECAR] Launcher unavailable or failed. Reinstall the complete OSPlus package.")
end

print("==============================================\n")
print("[OSPlus] " .. cfg.VERSION .. "\n")
print("[OSPlus] Keybinds:\n")
print("[OSPlus]   Enter = Open chat\n")
print("[OSPlus]   Esc   = Cancel chat\n")
print("[OSPlus]   Tab   = Change chat audience\n")
print("[OSPlus] IPC:    " .. cfg.IPC_DIR .. "\n")
print("==============================================\n")

RegisterLoadMapPostHook(function()
    log.log("[EVENT] Map loaded")
    ipc.truncateInbox()
    chatSettings.reset()
    chat.reset()
    update_notification.reset()
    chat.onMapLoaded()
    update_notification.onMapLoaded()
end)

-- Probe for the initial map (already loaded before mod starts)
chat.onMapLoaded()
update_notification.onMapLoaded()

local tickLoopStarted = false
local audioPrepared = false

-- Inbox callbacks touch widgets and can synchronously load notification audio.
-- Keep all engine-facing polling on the game thread, including that dispatch.
LoopInGameThreadWithDelay(30, function()
    if not tickLoopStarted then
        tickLoopStarted = true
        log.log("[TICK] Game-thread polling loop running")
    end

    pcall(chatSettings.tick)
    pcall(chat.tickMatchProbe)
    pcall(chat.pollPending)
    pcall(i18n.tick)
    pcall(profile.tick)
    pcall(ipc.poll)
    if not audioPrepared and update_notification.homeHubActive then
        audioPrepared = assets.prepareUI()
    end
end)

-- File-only liveness must continue while loading stalls the game thread.
LoopAsync(cfg.HEARTBEAT_INTERVAL_MS, function()
    pcall(ipc.writeHeartbeat)
    return false
end)

log.log(chat.isEnabled() and "Ready! Press Enter in-match to chat." or "Ready! Match chat disabled.")
