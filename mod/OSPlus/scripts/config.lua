local M = {}

M.VERSION = "v52-chat-usability-overhaul"
M.DEBUG = false

M.LOG_DIR  = os.getenv("LOCALAPPDATA") .. "\\OSPlus"
M.LOG_FILE = M.LOG_DIR .. "\\test_events.log"

M.PING_DURATION    = 5.0
M.LINE_TRACE_DIST  = 50000.0
M.MAX_ACTIVE_PINGS = 30
M.SFX_COOLDOWN     = 0.2

M.PI     = 3.14159265
M.TWO_PI = M.PI * 2

M.COLORS = {
    WHITE   = { R = 1.0, G = 1.0, B = 1.0, A = 1.0 },
    RED     = { R = 1.0, G = 0.2, B = 0.2, A = 1.0 },
    GREEN   = { R = 0.2, G = 1.0, B = 0.4, A = 1.0 },
    YELLOW  = { R = 1.0, G = 0.9, B = 0.2, A = 1.0 },
    CYAN    = { R = 0.0, G = 0.86, B = 1.0, A = 1.0 },
    PURPLE  = { R = 0.7, G = 0.3, B = 1.0, A = 1.0 },
    NONE    = { R = 0,   G = 0,   B = 0,   A = 0   },
}

M.PING_TYPES = {
    { key = "GENERIC", name = "Ping",      color = M.COLORS.WHITE,  label = "Lbl_Ping"    },
    { key = "DANGER",  name = "Danger",    color = M.COLORS.RED,    label = "Lbl_Danger"  },
    { key = "ASSIST",  name = "Assist",    color = M.COLORS.CYAN,   label = "Lbl_Assist"  },
    { key = "OMW",     name = "On My Way", color = M.COLORS.GREEN,  label = "Lbl_OMW"     },
    { key = "RETREAT", name = "Retreat",   color = M.COLORS.YELLOW, label = "Lbl_Retreat"  },
    { key = "AWAKEN",  name = "Awaken",    color = M.COLORS.PURPLE, label = "Lbl_Awaken"  },
}

M.PING_SPRITE_MATS = {
    GENERIC  = "/Game/CustomPings/VFX/MI_PingSprite_Generic",
    DANGER   = "/Game/CustomPings/VFX/MI_PingSprite_Danger",
    ASSIST   = "/Game/CustomPings/VFX/MI_PingSprite_Assist",
    OMW      = "/Game/CustomPings/VFX/MI_PingSprite_OMW",
    RETREAT  = "/Game/CustomPings/VFX/MI_PingSprite_Retreat",
    AWAKEN   = "/Game/CustomPings/VFX/MI_PingSprite_Awaken",
}

M.PING_SFX = {
    DANGER = "/Game/CustomPings/SFX/SFX_Danger",
}

M.ANIM_POP_DUR      = 0.15
M.ANIM_SETTLE_DUR   = 0.15
M.ANIM_SHRINK_DUR   = 1.5
M.ANIM_POP_SCALE    = 1.2
M.ANIM_PULSE_AMP    = 0.05
M.ANIM_PULSE_CYCLES = 3

M.ANIM_POP_END      = M.ANIM_POP_DUR
M.ANIM_SETTLE_END   = M.ANIM_POP_END + M.ANIM_SETTLE_DUR
M.ANIM_SHRINK_START  = M.PING_DURATION - M.ANIM_SHRINK_DUR

M.WHEEL_KEY       = 0x56  -- V
M.WHEEL_START_ANG = -M.PI / 2
M.WHEEL_DEADZONE  = 30

M.VIS_VISIBLE              = 0
M.VIS_COLLAPSED            = 1
M.VIS_HIDDEN               = 2
M.VIS_HIT_TEST_INVISIBLE   = 3
M.VIS_SELF_HIT_TEST_INVIS  = 4

M.CHAT_KEY            = 0x0D  -- Enter (VK_RETURN)
M.CHAT_CANCEL_KEY     = 0x1B  -- Escape (VK_ESCAPE)
M.CHAT_CHANNEL_KEY    = 0x09  -- Tab
M.CHAT_MAX_MESSAGES   = 50
M.CHAT_PLAYER_NAME    = "Me"
M.CHAT_FEED_TICKS     = 333   -- ~10 seconds at the 30ms UI polling cadence
M.CHAT_PASSIVE_HEIGHT = 124
M.CHAT_FOCUSED_HEIGHT = 280
M.CHAT_FOCUSED_MIN_HEIGHT = 220
M.CHAT_FOCUSED_MAX_HEIGHT = 420
M.CHAT_NOTIFICATION_SFX = "/Game/Mods/OSPlus/UI/Sounds/SFX_OSPlus_UI_Click"
M.CHAT_NOTIFICATION_VOLUME = 0.35

M.IPC_DIR     = M.LOG_DIR
M.OUTBOX_FILE = M.IPC_DIR .. "\\outbox.jsonl"
M.INBOX_FILE  = M.IPC_DIR .. "\\inbox.jsonl"
M.HEARTBEAT_FILE = M.IPC_DIR .. "\\heartbeat.txt"
M.DATA_DIR_CANDIDATES = {
    ".\\Mods\\OSPlus\\data",
    ".\\ue4ss\\Mods\\OSPlus\\data",
    M.LOG_DIR .. "\\data",
}
M.EMOTE_CATALOG_FILE = "emotes\\catalog.json"
M.LOCALIZATION_FILES = {
    "localization\\screens\\emote_loadout.json",
    "localization\\screens\\update_notification.json",
}
M.INBOX_POLL_INTERVAL = 10  -- game-thread ticks; at least ~300ms, longer during stalls
-- File-only background timer; independent of game-thread ticks and loading.
-- Sidecar exits if heartbeat hasn't been touched in HEARTBEAT_TIMEOUT_MS (see sidecar/index.js).
M.HEARTBEAT_INTERVAL_MS = 5000

-- These choices belong to this OS user. Keep them outside installer-managed
-- content and independent of native settings, the relay and striker loadouts.
local path = M.LOG_DIR .. "\\preferences.json"
local previous, pending = path .. ".previous", path .. ".pending"
local values = {matchChat = true, osplusEmotes = true}

local function read(file)
    local f = io.open(file, "rb")
    if not f then return end
    local data = f:read(4097)
    f:close()
    if not data or #data > 4096 then return end
    local ok, decoded = pcall(require("json").decode, data)
    if ok and type(decoded) == "table" then return decoded end
end

function M.loadPreferences()
    local saved = read(path) or read(previous) or {}
    for key in pairs(values) do
        values[key] = saved[key] ~= false
    end
    return values
end

local function save()
    local f, err = io.open(pending, "wb")
    if not f then return nil, err end
    local wrote, writeErr = f:write(require("json").encode(values), "\n")
    local closed, closeErr = f:close()
    if not wrote or not closed then return nil, writeErr or closeErr end

    -- Windows rename cannot replace an existing file. Retain the old
    -- preferences until the new file is closed and in place.
    local old = io.open(path, "rb")
    if old then
        old:close()
        os.remove(previous)
        local moved, moveErr = os.rename(path, previous)
        if not moved then return nil, moveErr end
    end
    local ok, renameErr = os.rename(pending, path)
    if not ok then
        if old then os.rename(previous, path) end
        return nil, renameErr
    end
    os.remove(previous)
    return true
end

function M.setPreference(key, enabled)
    if values[key] == nil or type(enabled) ~= "boolean" then return false end
    values[key] = enabled
    -- A read-only profile must still allow an immediate opt-out.
    local ok, err = save()
    if not ok then
        os.remove(pending)
        require("log").log("[Preferences] Change applies this session only: " .. tostring(err))
    end
    return ok
end

return M
