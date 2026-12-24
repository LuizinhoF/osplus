"""Actual Clarion selected-tag transition-finish tail; no rendering claim."""
import hashlib
import json
import sys

import floor_presentation_fixtures as base
from lupa.lua54 import LuaRuntime

SETUP = base.SETUP + r'''
ACTIVATIONS=0;UNHIDES=0
function niagara(actor,name)
 local c=obj(name or 'NS_Authored');c.owner=actor;c.world=W;c.bHiddenInGame=true;c.active=false
 c.class=obj('NiagaraComponent');c.class.full='Class /Script/Niagara.NiagaraComponent'
 local asset=obj('/Game/AuthoredNiagara');asset.class=obj('NiagaraSystem');asset.class.full='Class /Script/Niagara.NiagaraSystem';c.asset=asset
 function c:IsA(class)return self.isNiagara~=false and class.name=='/Script/Niagara.NiagaraComponent'end
 function c:GetAsset()if READ then READ('asset',self)end;return self.asset end
 function c:SetActive(active,reset)
  assert(active==true and reset==true);ACTIVATIONS=ACTIVATIONS+1;self.active=active
  WRITES[#WRITES+1]={'active',self.name,active,reset};if WRITE then WRITE('active',self)end
 end
 function c:SetHiddenInGame(hidden,propagate)
  assert(hidden==false and propagate==false);UNHIDES=UNHIDES+1
  WRITES[#WRITES+1]={'unhide',self.name,hidden,propagate}
  if not self.noHide then self.bHiddenInGame=hidden end
  if WRITE then WRITE('unhide',self)end
 end
 actor.niagara=actor.niagara or{};actor.niagara[#actor.niagara+1]=c
 return c
end
function visual(v)
 clarion(v);N=niagara(SELECTED);O=niagara(OTHER,'NS_Other');return N
end
function noActivation()
 make();assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==0 and UNHIDES==0)
end
'''

CASES = [
    ('selected direct Niagara receives exact native reset and unhide once',
     "visual();prepare();assert(ACTIVATIONS==1 and UNHIDES==1 and N.active and not N.bHiddenInGame);local s=A:status();assert(s.niagaraAttempts==1 and s.niagaraActivated==1 and s.niagaraShown==1 and #WRITES==7)"),
    ('other variant Niagara remains untouched',
     "visual();prepare();assert(O.bHiddenInGame and not O.active)"),
    ('native active selected component still receives one authored reset',
     "visual();N.active=true;N.bHiddenInGame=false;prepare();assert(ACTIVATIONS==1 and UNHIDES==1)"),
    ('repeat preparation performs no inventory or repeated reset',
     "visual();prepare();local e,i=ENUMS,INVS;A:prepare();assert(e==ENUMS and i==INVS and ACTIVATIONS==1 and UNHIDES==1)"),
    ('duplicate selected tag actor and component cannot duplicate playback',
     "visual();TAGGED.Expanse[2]=SELECTED;SELECTED.niagara[2]=N;prepare();assert(ACTIVATIONS==1 and UNHIDES==1)"),
    ('selected scenery direct component is included',
     "visual();local a=decoration('SelectedScenery',{Expanse=true},SCENE);local n=niagara(a);TAGGED.Expanse[2]=a;prepare();assert(ACTIVATIONS==2 and not n.bHiddenInGame)"),
    ('unselected loaded component and unrelated child are not traversed',
     "visual();local a=decoration('Unselected',{ClarionCorpTerrain=true});local n=niagara(a);SELECTED.child=a;TAGGED.ClarionCorpTerrain[3]=a;prepare();assert(ACTIVATIONS==1 and n.bHiddenInGame)"),
    ('foreign loaded level selected actor is not adopted',
     "visual();local l=obj('UnselectedLevel');l.OwningWorld=W;local a=decoration('Old',{Expanse=true},l);local n=niagara(a);TAGGED.Expanse[2]=a;prepare();assert(ACTIVATIONS==1 and n.bHiddenInGame)"),
    ('native guest does not discover or change Niagara',
     "visual();guest();prepare();assert(ACTIVATIONS==0 and UNHIDES==0 and INVS==0 and ENUMS==0)"),
    ('no selected Niagara is a valid native empty loop',
     "clarion();prepare();assert(A:status().niagaraAttempts==0 and #WRITES==5)"),
    ('authored null system preserves native activation no-op and unhide',
     "visual();N.asset=nil;prepare();assert(ACTIVATIONS==1 and UNHIDES==1 and A:status().prepared)"),
    ('stop preserves native completed state without restarting or destroying',
     "visual();prepare();W.live=false;assert(A:stop());assert(ACTIVATIONS==1 and UNHIDES==1 and N.active and not N.bHiddenInGame)"),
    ('component slot and LevelTag Blueprint fields are never read',
     "visual();setmetatable(TRANS,{__index=function(_,k)if k=='LevelTag'then error('borrowed field')end end});setmetatable(SELECTED,{__index=function(_,k)if k=='NS_HitVFX'then error('borrowed field')end end});prepare();assert(ACTIVATIONS==1)"),
]
for variant in ['Expanse', 'Maelstrom', 'Obscura', 'Thunderstruck', 'Xeno']:
    CASES.append((f'{variant} exact selected native tag',
                  f"visual('{variant}');prepare();assert(ACTIVATIONS==1 and UNHIDES==1 and not N.bHiddenInGame and O.bHiddenInGame)"))
for label, code in {
    'wrong component owner': 'N.owner=OTHER',
    'wrong component native world': "N.world=obj('OtherWorld')",
    'wrong component native class': 'N.isNiagara=false',
    'pending-kill selected component': 'N.pendingKill=true',
    'pending-kill authored system': 'N.asset.pendingKill=true',
    'foreign system class': "N.asset.class.full='Class /Script/Engine.StaticMesh'",
    'selected tag disappeared': 'SELECTED.tags.Expanse=false',
    'too many selected direct components': 'for i=1,65 do niagara(SELECTED,tostring(i))end',
}.items():
    CASES.append((label+' rejects before any write',
                  'visual();'+code+';noActivation();assert(#WRITES==0)'))
CASES += [
    ('stop during system discovery rejects before any write',
     "visual();make();READ=function(k)if k=='asset'then A:stop()end end;assert(not pcall(function()A:prepare()end));assert(#WRITES==0 and ACTIVATIONS==0)"),
    ('world revision revoked during system read prevents activation',
     "visual();make();READ=function(k)if k=='asset'then REV=2 end end;assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==0 and UNHIDES==0)"),
    ('component owner changes after floor writes prevents activation',
     "visual();make();WRITE=function(k)if k=='scalar'then N.owner=OTHER end end;assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==0 and UNHIDES==0)"),
    ('template replacement before activation is rejected',
     "visual();make();WRITE=function(k)if k=='scalar'then N.asset=obj('Replacement')end end;assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==0 and UNHIDES==0)"),
    ('null system becoming a different live system before activation is rejected',
     "visual();local asset=N.asset;N.asset=nil;make();WRITE=function(k)if k=='scalar'then N.asset=asset end end;assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==0 and UNHIDES==0)"),
    ('native activation reentry cannot reset the component twice',
     "visual();make();WRITE=function(k)if k=='active'then assert(not pcall(function()A:prepare()end))end end;assert(A:prepare());assert(ACTIVATIONS==1 and UNHIDES==1)"),
    ('stop inside activation prevents following unhide',
     "visual();make();WRITE=function(k)if k=='active'then A:stop()end end;assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==1 and UNHIDES==0 and not A:status().prepared)"),
    ('role revoked inside activation prevents following unhide',
     "visual();make();WRITE=function(k)if k=='active'then PC.authority=false end end;assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==1 and UNHIDES==0 and not A:status().prepared)"),
    ('template changed inside activation prevents following unhide',
     "visual();make();WRITE=function(k)if k=='active'then N.asset=obj('Replacement')end end;assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==1 and UNHIDES==0)"),
    ('uncertain activation return stays latched without retry',
     "visual();make();WRITE=function(k)if k=='active'then error('native return uncertain')end end;assert(not pcall(function()A:prepare()end));assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==1 and UNHIDES==0 and A:status().failed)"),
    ('stop inside unhide does not publish completion',
     "visual();make();WRITE=function(k)if k=='unhide'then A:stop()end end;assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==1 and UNHIDES==1 and A:status().niagaraShown==0 and not A:status().prepared)"),
    ('no-op unhide cannot be claimed successful',
     "visual();N.noHide=true;make();assert(not pcall(function()A:prepare()end));assert(ACTIVATIONS==1 and UNHIDES==1 and A:status().niagaraShown==0)"),
]

def main():
    data = base.SOURCE.read_bytes()
    rows = []
    for label, code in CASES:
        lua = LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(SETUP)
            lua.globals().M = lua.execute(data.decode('utf-8-sig'))
            lua.execute(code)
            rows.append({'case': label, 'passed': True})
        except Exception as exc:
            rows.append({'case': label, 'passed': False, 'error': str(exc)})
    result = {'source_sha256': hashlib.sha256(data).hexdigest(),
              'passed': sum(r['passed'] for r in rows), 'total': len(rows), 'cases': rows}
    print(json.dumps(result, indent=2))
    return 0 if all(r['passed'] for r in rows) else 1

if __name__ == '__main__':
    sys.exit(main())
