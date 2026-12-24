"""Run the real locale module against travel/startup/hook recovery boundaries."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE = ROOT / 'mod/OSPlus/scripts/localization.lua'
SETUP = r'''
HOOKS, CUSTOM, EVENTS, LOGS = {}, {}, {}, {}
READS, SCANS, NOW = 0, 0, 1
function object(fields)
 fields = fields or {}
 fields.alive = true
 function fields:IsValid() return self.alive end
 return fields
end
function instance(language)
 local gi = object({language=language})
 function gi:GetTextLanguage() return self.language end
 return gi
end
GI = instance('en')
VIEWPORT = object({GameInstance=GI})
KISMET = {
 GetCurrentCulture=function() return CULTURE end,
 GetCurrentLanguage=function() return CULTURE end,
 GetCurrentLocale=function() return CULTURE end,
}
package.preload.config = function()
 return {DATA_DIR_CANDIDATES={}, LOCALIZATION_FILES={}, EMOTE_CATALOG_FILE='none'}
end
package.preload.json = function() return {decode=function() return {} end} end
package.preload.log = function() return {log=function(s) LOGS[#LOGS+1]=s end} end
package.preload.UEHelpers = function()
 return {GetGameViewportClient=function() READS=READS+1; return VIEWPORT end}
end
function FindFirstOf() SCANS=SCANS+1; error('Global object scan forbidden') end
function FindAllOf() SCANS=SCANS+1; error('Global object scan forbidden') end
function StaticFindObject(path)
 assert(path=='/Script/Engine.Default__KismetInternationalizationLibrary')
 return KISMET
end
function RegisterHook(path, callback) HOOKS[path]=callback end
function RegisterCustomEvent(name, callback) CUSTOM[name]=callback end
os.getenv=function(name) assert(name=='OSPLUS_LOCALE'); return ENV end
os.time=function() return NOW end
function ticks(n) for i=1,n do M.tick() end end
function init()
 M.onLocaleChanged(function(locale) EVENTS[#EVENTS+1]=locale end)
 M.init()
end
function nativeLanguage(language)
 HOOKS['/Script/Prometheus.PMGameInstance:SetTextLanguage']({}, {get=function() return language end})
end
'''

CASES = {
    'saved game language wins over OS culture': "GI.language='pt-BR'; CULTURE='en'; init(); assert(M.currentLocale()=='pt-BR')",
    'missing viewport allows nonlocking startup culture': "VIEWPORT=nil; CULTURE='pt-BR'; init(); assert(M.currentLocale()=='pt-BR' and not M.isAuthoritative())",
    'invalid viewport never exposes its instance': "VIEWPORT.alive=false; CULTURE='en'; GI.language='pt-BR'; init(); assert(M.currentLocale()=='en')",
    'invalid instance never supplies language': "GI.alive=false; GI.language='pt-BR'; CULTURE='en'; init(); assert(M.currentLocale()=='en')",
    'absent instance recovers without restarting': "VIEWPORT.GameInstance=nil; init(); assert(M.currentLocale()=='en'); VIEWPORT.GameInstance=instance('pt-BR'); ticks(30); assert(M.currentLocale()=='pt-BR')",
    'late saved language replaces startup default': "init(); GI.language='pt-BR'; ticks(30); assert(M.currentLocale()=='pt-BR' and EVENTS[1]=='pt-BR')",
    'viewport replacement uses new current instance': "init(); GI.language='en'; VIEWPORT=object({GameInstance=instance('pt-BR')}); ticks(30); assert(M.currentLocale()=='pt-BR')",
    'instance replacement inside same viewport is observed': "init(); VIEWPORT.GameInstance=instance('pt-BR'); ticks(30); assert(M.currentLocale()=='pt-BR')",
    'travel gap preserves last resolved language': "GI.language='pt-BR'; init(); VIEWPORT=nil; ticks(660); assert(M.currentLocale()=='pt-BR')",
    'return after travel gap observes replacement': "init(); VIEWPORT=nil; ticks(660); VIEWPORT=object({GameInstance=instance('pt-BR')}); ticks(30); assert(M.currentLocale()=='pt-BR')",
    'unreadable language getter retains property fallback': "GI.GetTextLanguage=function() error('not ready') end; GI.TextLanguage='pt-BR'; init(); assert(M.currentLocale()=='pt-BR')",
    'second game language field fallback is retained': "GI.language=nil; GI.CurrentTextLanguage='pt-BR'; init(); assert(M.currentLocale()=='pt-BR')",
    'environment override bypasses viewport': "ENV='pt-BR'; init(); ticks(3000); assert(M.currentLocale()=='pt-BR' and M.isAuthoritative() and READS==0)",
    'native hook uses new parameter despite stale getter': "init(); nativeLanguage('pt-BR'); assert(GI.language=='en' and M.currentLocale()=='pt-BR' and M.isAuthoritative())",
    'blueprint language notification remains supported': "init(); CUSTOM.SetTextLanguage({}, {get=function() return 'pt-BR' end}); assert(M.currentLocale()=='pt-BR')",
    'unreadable native hook falls back to current game': "init(); GI.language='pt-BR'; nativeLanguage(nil); assert(M.currentLocale()=='pt-BR')",
    'unreadable culture hook does not lock transient OS culture': "init(); CULTURE='pt-BR'; HOOKS['/Script/Engine.KismetInternationalizationLibrary:SetCurrentCulture']({}, {}); assert(not M.isAuthoritative()); ticks(30); assert(M.currentLocale()=='en')",
    'missed runtime language event still recovers': "init(); ticks(660); GI.language='pt-BR'; ticks(30); assert(M.currentLocale()=='pt-BR')",
    'runtime recovery poll ignores OS culture after startup': "init(); ticks(660); GI.language=nil; CULTURE='pt-BR'; ticks(30); assert(#EVENTS==0)",
    'unchanged language emits no repeated UI updates': "init(); ticks(3000); assert(#EVENTS==0 and SCANS==0)",
    'lazy localization reads use current viewport without scans': "init(); ticks(660); VIEWPORT=object({GameInstance=instance('pt-BR')}); NOW=2; assert(M.currentLocale()=='pt-BR' and SCANS==0)",
    'initialization remains idempotent': "init(); local reads=READS; M.init(); assert(READS==reads)",
}

results = []
for name, case in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP)
    lua.globals().M = lua.execute(SOURCE.read_text(encoding='utf-8-sig'))
    try:
        lua.execute(case + '; assert(SCANS==0)')
    except Exception as exc:
        raise AssertionError(name) from exc
    results.append(name)
print(json.dumps({'passed': True, 'count': len(results), 'cases': results,
                  'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest()}, indent=2))
