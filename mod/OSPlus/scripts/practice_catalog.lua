-- Practice catalog domain adapter. Native catalog/assets own availability;
-- Lua returns context-free metadata. BP owns selection, rendering and textures.
-- No UI state, hooks, equip calls or UObject cache lives here. Archived data
-- assets may be loaded by exact generated path when a catalog is requested.
-- Invoke readers/resolvers on the game thread with a current admitted context.
-- Returned asset wrappers are for immediate same-callback use only.
--
-- readCharacters(nativeCatalog?) / readAwakenings(trainingSetup) /
-- readMaps(normalFormat) -> rows, byId, error
--   rows/byId contain {kind, id, name, asset_path, sort_position}; no UObjects.
--   kind=1 is a character; kind=2 is a validated awakening; kind=4 is a map.
--   Map rows also carry map_path, streaming_id and persistent_level.
--   Map IDs are mod-owned local command keys using verified GTD_ asset names;
--   they are not native service IDs or GetIdentifierString() return values.
-- resolveCharacter(id, nativeCatalog?) / resolveAwakening(id, trainingSetup) /
-- resolveMap(id, normalFormat) -> asset, row, error
--   Resolves one generated identity and validates its native type/crossrefs;
--   never resolves an arbitrary caller-supplied path.
-- Supply a freshly verified catalog in isolated add-ons. An omitted catalog
-- lazily uses the existing production catalog adapter; no service is cached here.
-- Failure returns nil, nil, error. No partial catalog is offered as actionable.
-- See docs/engine/awakenings.md and docs/architecture/domain-boundaries.md.

local M = {}

local CHARACTER_ROOT = "/Game/Prometheus/DataAssets/CharacterData/"
local TRAINING_ROOT = "/Game/Prometheus/DataAssets/TrainingData/"
local MAP_ROOT = "/Game/Prometheus/DataAssets/GameMapData/"
local CONTENT = require("game_content_catalog")

local function unwrap(value)
    if type(value) ~= "userdata" then return value end
    local ok, result = pcall(function() return value:get() end)
    return ok and result or value
end

local function nativeString(value)
    if type(value) == "string" then return value end
    if value == nil then return nil end
    return value:ToString()
end

local function valid(object)
    if object == nil or not object:IsValid() then return false end
    local kismet = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    local check = StaticFindObject("/Script/Engine.KismetSystemLibrary:IsValid")
    return check(kismet, object) == true
end

local function hasType(object, typeName)
    return valid(object) and object:IsA(StaticFindObject("/Script/Prometheus." .. typeName))
end

local function identifier(value, prefix)
    local text = nativeString(value)
    assert(type(text) == "string" and #text <= 128
        and text:match("^" .. prefix .. "[A-Za-z0-9_]+$"), "Invalid native Practice catalog identifier")
    return text
end

local function assetPath(asset, root, id)
    local fullName = asset:GetFullName()
    local result = type(fullName) == "string" and fullName:match("^[^ ]+ (.+)$") or nil
    assert(result == root .. id .. "." .. id, "Native Practice identifier and asset path differ")
    return result
end

local function displayRow(asset, id, asset_path, kind)
    -- Both fields are ordinary inherited properties on PMEntitlementBaseData.
    -- Do not read OdyUI bindings or soft icon references through Lua.
    local name = nativeString(asset.InGameName)
    local sortPosition = asset.SortPosition
    assert(type(name) == "string" and name ~= "", "Native Practice display name unavailable")
    assert(type(sortPosition) == "number", "Native Practice display ordering unavailable")
    return {kind=kind, id=id, name=name, asset_path=asset_path, sort_position=sortPosition}
end

local function add(rows, byId, assets, row, asset)
    assert(byId[row.id] == nil, "Duplicate native Practice catalog identifier")
    rows[#rows + 1], byId[row.id], assets[row.id] = row, row, asset
end

local function readCharacterCatalog(native)
    if native == nil then native = require("catalog").getCatalog() end
    assert(hasType(native, "PMCatalogUIData"), "Native character catalog unavailable")
    local rows, byId, assets = {}, {}, {}
    -- Native WBP_Settings_Practice uses GetAllCharacterUIData. Its shipping
    -- body (0x141FC4F10) copies Catalog.Characters (+0x108), then sorts. Neither
    -- this body nor Build Character List filters OwnedCharacters/IsHidden.
    -- Using the same map preserves Practice availability without binding reads.
    native.Characters:ForEach(function(key, value)
        local character = unwrap(value)
        assert(hasType(character, "PMCharacterUIData"), "Invalid native character catalog entry")
        local asset = character.DataAsset
        assert(hasType(asset, "PMCharacterData"), "Native character data unavailable")
        local id = identifier(asset:GetCharacterId(), "CD_")
        assert(identifier(unwrap(key), "CD_") == id, "Native character catalog key differs from data")
        add(rows, byId, assets, displayRow(asset, id, assetPath(asset, CHARACTER_ROOT, id), 1), asset)
    end)
    assert(#rows > 0, "Native character catalog is empty")
    table.sort(rows, function(a, b)
        if a.sort_position ~= b.sort_position then return a.sort_position < b.sort_position end
        return a.id < b.id
    end)
    return rows, byId, assets
end

-- Resolve only generated, shipping-pinned metadata. The asset registry helper
-- loads a known data asset when an archived entry is not already resident; no
-- ability, training instance, or arbitrary caller-supplied package is loaded.
local function knownAsset(path, className)
    local asset = StaticFindObject(path)
    if not valid(asset) then
        local H = require("UEHelpers")
        local package, name = path:match("^(.+)%.([^%.]+)$")
        assert(package and name, "Invalid generated content path")
        local library = StaticFindObject("/Script/AssetRegistry.Default__AssetRegistryHelpers")
        assert(valid(library), "Native asset registry unavailable")
        asset = library:GetAsset({PackageName=H.FindOrAddFName(package), AssetName=H.FindOrAddFName(name)})
    end
    assert(hasType(asset, className), "Generated content asset has an invalid native type")
    assert(asset:GetFullName():match("^[^ ]+ (.+)$") == path, "Generated content asset path differs")
    return asset
end

local function awakeningAsset(spec, language)
    local asset = knownAsset(spec.asset_path, "PMTrainingData")
    assert(identifier(asset:GetTrainingId(), "TD_") == spec.id, "Native awakening identifier differs")
    local native = displayRow(asset, spec.id, spec.asset_path, 2)
    spec.name, spec.sort_position = native.name, native.sort_position
    local locale = (language == "pt" or language == "pt-BR") and "pt-BR" or "en"
    -- Suffix follows the native localized name; current backend membership
    -- takes precedence over a packaged legacy/rework relationship.
    if spec.legacy_counterpart and spec.rotation ~= "current" then
        spec.name = spec.name .. spec.legacy_suffix[locale]
    end
    if spec.variant_description then spec.description = spec.variant_description[locale] end
    return asset, spec
end

local function readAwakeningCatalog(trainingSetup, rotation, language)
    assert(hasType(trainingSetup, "PMTrainingsSetupData"), "Native Practice training setup unavailable")
    local definitions = CONTENT.readAwakenings(rotation)
    local rows, byId, assets = {}, {}, {}
    for _, spec in ipairs(definitions) do
        local asset, row = awakeningAsset(spec, language)
        add(rows, byId, assets, row, asset)
    end
    -- Name is localized by the native data asset. Keep current rotation first.
    table.sort(rows, function(a, b)
        if (a.rotation == "current") ~= (b.rotation == "current") then return a.rotation == "current" end
        if a.name ~= b.name then return a.name < b.name end
        return a.id < b.id
    end)
    return rows, byId, assets
end

local function mapContext(normalFormat)
    assert(hasType(normalFormat, "PMGameFormatData"), "Native Normal format unavailable")
    assert(normalFormat:GetFullName():match("^[^ ]+ (.+)$") ==
        "/Game/Prometheus/DataAssets/GameFormatData/GFD_Normal.GFD_Normal"
        and normalFormat.FormatType == 2, "Native Normal format identity differs")
end

local function mapAssets(spec, maps, formats)
    local map = maps[spec.map_path]
    if not map then
        map = knownAsset(spec.map_path, "PMGameMapData")
        assert(nativeString(map.PersistentLevelName) == spec.persistent_level, "Native map wrapper differs")
        maps[spec.map_path] = map
    end
    local format = formats[spec.format_path]
    if not format then
        format = knownAsset(spec.format_path, "PMGameFormatData")
        assert(format.FormatType == spec.format_type, "Native map format type differs")
        formats[spec.format_path] = format
    end
    return map, format
end

local function terrainIndex(map, formatType)
    local found, result = false, {}
    map.PerFormatAvailableTerrains:ForEach(function(key, value)
        if unwrap(key) ~= formatType then return end
        assert(not found, "Duplicate native terrain format entry")
        found = true
        local array = unwrap(value).Array
        local count = array:GetArrayNum()
        assert(count > 0 and count <= 64, "Invalid native terrain count")
        for i = 1, count do
            local terrain = unwrap(array[i])
            assert(hasType(terrain, "PMGameTerrainData"), "Invalid native terrain type")
            local path = terrain:GetFullName():match("^[^ ]+ (.+)$")
            assert(path and not result[path], "Duplicate native terrain path")
            result[path] = terrain
        end
    end)
    assert(found, "Native map does not support the declared format")
    return result
end

local function terrainRow(spec, terrain)
    assert(terrain and identifier(terrain:GetFName(), "GTD_") == spec.id, "Native terrain membership differs")
    assert(nativeString(terrain.StreamingId) == spec.streaming_id, "Native terrain streaming identifier differs")
    spec.name = nativeString(terrain.Name)
    assert(type(spec.name) == "string" and spec.name ~= "", "Native terrain name unavailable")
    spec.allowed_for_bots, spec.can_have_weight = terrain.bAllowedForBotGames, terrain.bCanHaveWeight
    spec.native_customs = terrain.bIsAllowedInCustomGames
    assert(type(spec.allowed_for_bots) == "boolean" and type(spec.can_have_weight) == "boolean"
        and type(spec.native_customs) == "boolean", "Native terrain flags unavailable")
    return terrain, spec
end

local function readMapCatalog(normalFormat, rotation)
    mapContext(normalFormat)
    local definitions = CONTENT.readMaps(rotation)
    local rows, byId, assets, maps, formats, indices = {}, {}, {}, {}, {}, {}
    for _, spec in ipairs(definitions) do
        local map = mapAssets(spec, maps, formats)
        local key = spec.map_path .. ":" .. tostring(spec.format_type)
        if not indices[key] then indices[key] = terrainIndex(map, spec.format_type) end
        local terrain, row = terrainRow(spec, indices[key][spec.asset_path])
        add(rows, byId, assets, row, terrain)
    end
    table.sort(rows, function(a, b)
        if (a.rotation == "current") ~= (b.rotation == "current") then return a.rotation == "current" end
        if a.name ~= b.name then return a.name < b.name end
        return a.id < b.id
    end)
    return rows, byId, assets
end

local function read(reader, ...)
    local ok, rows, byId = pcall(reader, ...)
    if not ok then return nil, nil, tostring(rows) end
    return rows, byId, nil
end

local function resolve(reader, id, ...)
    if type(id) ~= "string" or id == "" then return nil, nil, "Practice selection identifier unavailable" end
    local ok, rows, byId, assets = pcall(reader, ...)
    if not ok then return nil, nil, tostring(rows) end
    if not byId[id] then return nil, nil, "Practice selection is absent from the current supported catalog" end
    return assets[id], byId[id], nil
end

function M.readCharacters(nativeCatalog)
    return read(readCharacterCatalog, nativeCatalog)
end

function M.readAwakenings(trainingSetup, rotation, language)
    return read(readAwakeningCatalog, trainingSetup, rotation, language)
end

function M.readMaps(normalFormat, rotation)
    return read(readMapCatalog, normalFormat, rotation)
end

function M.resolveCharacter(id, nativeCatalog)
    return resolve(readCharacterCatalog, id, nativeCatalog)
end

function M.resolveAwakening(id, trainingSetup, rotation, language)
    local ok, asset, row = pcall(function()
        assert(hasType(trainingSetup, "PMTrainingsSetupData"), "Native Practice training setup unavailable")
        local spec, reason = CONTENT.resolveAwakening(id, rotation)
        assert(spec, reason)
        return awakeningAsset(spec, language)
    end)
    if not ok then return nil, nil, tostring(asset) end
    return asset, row, nil
end

function M.resolveMap(id, normalFormat, rotation)
    local ok, asset, row = pcall(function()
        mapContext(normalFormat)
        local spec, reason = CONTENT.resolveMap(id, rotation)
        assert(spec, reason)
        local map = mapAssets(spec, {}, {})
        return terrainRow(spec, terrainIndex(map, spec.format_type)[spec.asset_path])
    end)
    if not ok then return nil, nil, tostring(asset) end
    return asset, row, nil
end

return M
