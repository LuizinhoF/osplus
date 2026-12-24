-- Shared scalar content inventory. No hooks, scans, loads or retained UObjects.
-- Availability is separate from packaged membership. Map rotation comes from
-- the separately sourced, dated official-site snapshot in generated metadata.
local data = require("game_content_catalog_data")
local M = {}
local trainingById, mapById = {}, {}
for _, row in ipairs(data.trainings) do trainingById[row.id] = row end
for _, row in ipairs(data.maps) do mapById[row.id] = row end

local function copy(value)
    if type(value) ~= "table" then return value end
    local out = {}
    for k, v in pairs(value) do out[k] = copy(v) end
    return out
end

local function stringValue(value)
    if type(value) == "string" then return value end
    return value and value:ToString() or nil
end

local function validateRotation(rotation)
    if type(rotation) ~= "table" or rotation.source ~= "native_active_training_cache"
        or type(rotation.timestamp) ~= "string" or #rotation.timestamp == 0 or #rotation.timestamp > 128
        or type(rotation.trainings) ~= "table" or #rotation.trainings > 512 then return nil end
    local byId = {}
    for _, row in ipairs(rotation.trainings) do
        if type(row) ~= "table" or type(row.id) ~= "string" or #row.id > 128
            or not row.id:match("^TD_[A-Za-z0-9_]+$") or byId[row.id]
            or type(row.active) ~= "boolean" or type(row.available_for_customs) ~= "boolean" then return nil end
        byId[row.id] = row
    end
    return byId
end

local function decorate(spec, rotation, localize)
    local row = copy(spec)
    row.rotation = "unknown"
    if rotation then
        local state = rotation[row.id]
        row.rotation = state and state.active and "current" or "other"
        if row.kind == 2 then
            row.available_for_customs = state and state.available_for_customs or false
            -- Backend membership supersedes old packaged loadout classification.
            if state and (state.active or state.available_for_customs) then row.category = "awakening" end
        end
    end
    if localize and row.name_table and row.name_key then
        local ok, name = pcall(localize, row.name_table, row.name_key)
        if ok and type(name) == "string" and name ~= "" then row.name = name end
    end
    return row
end

local function rows(source, rotation, localize, includeGear)
    local list, index = {}, {}
    for _, spec in ipairs(source) do
        local row = decorate(spec, rotation, localize)
        if includeGear or row.category ~= "gear" then
            list[#list + 1], index[row.id] = row, row
        end
    end
    table.sort(list, function(a, b)
        if (a.rotation == "current") ~= (b.rotation == "current") then return a.rotation == "current" end
        if a.name ~= b.name then return a.name < b.name end
        return a.id < b.id
    end)
    return list, index, {rotation_known=rotation ~= nil, count=#list}
end

function M.readAwakenings(rotation, localize)
    local valid = validateRotation(rotation)
    local list, index, receipt = rows(data.trainings, valid, localize, false)
    receipt.source = valid and rotation.source or "unavailable"
    receipt.timestamp = valid and rotation.timestamp or nil
    return list, index, receipt
end

local function mapRotation()
    local snapshot = data.mapRotation
    if type(snapshot) ~= "table" or snapshot.source ~= "official_stats_snapshot"
        or snapshot.source_url ~= "https://stats.omegastrikers.gg/map_rotation"
        or type(snapshot.verified_at) ~= "string"
        or not snapshot.verified_at:match("^%d%d%d%d%-%d%d%-%d%dT%d%d:%d%d:%d%dZ$")
        or type(snapshot.ids) ~= "table" or #snapshot.ids == 0 or #snapshot.ids > #data.maps then return nil end
    local index = {}
    for _, id in ipairs(snapshot.ids) do
        if type(id) ~= "string" or not mapById[id] or index[id] then return nil end
        index[id] = {active=true}
    end
    return index, snapshot
end

function M.readMaps(_, localize)
    local rotation, snapshot = mapRotation()
    local list, index, receipt = rows(data.maps, rotation, localize, true)
    receipt.source = snapshot and snapshot.source or "unavailable"
    receipt.source_url = snapshot and snapshot.source_url or nil
    receipt.verified_at = snapshot and snapshot.verified_at or nil
    return list, index, receipt
end

function M.resolveAwakening(id, rotation, localize)
    local spec = type(id) == "string" and trainingById[id] or nil
    if not spec then return nil, "unknown_awakening" end
    local row = decorate(spec, validateRotation(rotation), localize)
    if row.category == "gear" then return nil, "packaged_gear" end
    return row
end

function M.resolveMap(id, _, localize)
    local spec = type(id) == "string" and mapById[id] or nil
    if not spec then return nil, "unknown_map" end
    return decorate(spec, mapRotation(), localize)
end

function M.metadata()
    return {schema=data.schema, gameExeSha256=data.gameExeSha256, inventorySha256=data.inventorySha256,
        training_count=#data.trainings, map_count=#data.maps, map_rotation=copy(data.mapRotation)}
end

-- Scoped async preparation input for the existing entry cover. Scalar paths
-- only; this function does not load or register any asset itself.
function M.preparationPaths()
    local seen, paths = {}, {}
    local function add(path)
        if type(path) == "string" and path:sub(1, 6) == "/Game/" and not seen[path] then
            seen[path], paths[#paths + 1] = true, path
        end
    end
    for _, row in ipairs(data.trainings) do
        add(row.asset_path); add(row.class_path); add(row.icon_path)
    end
    for _, row in ipairs(data.maps) do
        add(row.map_path); add(row.asset_path); add(row.icon_path)
        add(row.format_path)
    end
    table.sort(paths)
    return paths
end

-- Same callback only, game thread, current viewport world. Uses the existing
-- mixed bool/struct output convention (both buckets may collapse into first).
-- Reads native cache; never sends a service request. Any unavailable/malformed
-- state returns unknown rather than making packaged availability look current.
function M.readRotation(world, H)
    local ok, result = pcall(function()
        local function valid(o) return o and o:IsValid()
            and StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")(H.GetKismetSystemLibrary(), o) == true end
        local function same(a, b)
            return valid(a) and valid(b) and a:GetAddress() == b:GetAddress()
        end
        local function current()
            local vp = H.GetGameViewportClient()
            return valid(vp) and same(vp:GetWorld(), world)
        end
        assert(current(), "current_world_unavailable")
        local library = StaticFindObject("/Script/Prometheus.Default__PMServicesSubsystem")
        assert(valid(library), "services_library_unavailable")
        local model = library:GetActiveTrainingModel(world)
        assert(valid(model) and model:IsA("/Script/Prometheus.PMActiveTrainingModel"), "active_training_model_unavailable")
        local a, b = {}, {}
        model:GetCachedActiveTrainingDataV1(a, b)
        assert(a.WasCached == true or b.WasCached == true, "active_training_cache_unavailable")
        local response = a.Trainings ~= nil and a or b
        local timestamp = stringValue(response.Timestamp)
        local array = response.Trainings
        assert(array ~= nil, "active_training_rows_unavailable")
        local count = type(array) == "table" and #array or array:GetArrayNum()
        assert(count >= 0 and count <= 512, "active_training_count_invalid")
        local snapshot = {source="native_active_training_cache", timestamp=timestamp, trainings={}}
        for i = 1, count do
            local entry = array[i]
            if type(entry) == "userdata" then
                local unwrapped, value = pcall(function() return entry:get() end)
                if unwrapped then entry = value end
            end
            snapshot.trainings[i] = {id=stringValue(entry.AssetId), active=entry.Active,
                available_for_customs=entry.AvailableForCustoms}
        end
        assert(validateRotation(snapshot) and current() and same(library:GetActiveTrainingModel(world), model),
            "active_training_snapshot_invalidated")
        return snapshot
    end)
    if not ok then return nil, tostring(result) end
    return result
end

return M
