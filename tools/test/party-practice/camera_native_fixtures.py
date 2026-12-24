"""Exercise production camera admission/phase repair; native framing is a live gate."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE_PATH = ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice.lua'
if '--source' in sys.argv:
    SOURCE_PATH = Path(sys.argv[sys.argv.index('--source') + 1])
SOURCE = SOURCE_PATH.read_text(encoding='utf-8')
START = SOURCE.find('local RGM_CAMERA_TERRAINS =')
if START < 0:
    START = SOURCE.index('local function localCamera(')
CHUNK = SOURCE[START:SOURCE.index('function M.cameraSnapshot()', START)]
CATALOG_PATH = ROOT / 'mod/OSPlus/scripts/game_content_catalog_data.lua'
CATALOG = CATALOG_PATH.read_text(encoding='utf-8')

SETUP = r'''
local serial=0
function obj(name)
 serial=serial+1
 local o={name=name,address=serial,alive=true,localPlayer=true,localController=true}
 function o:GetAddress()return self.address end
 function o:GetFullName()return self.name end
 function o:GetFName()return {ToString=function()return self.name end}end
 function o:GetClass()return self.class end
 function o:GetLevel()return self.level end
 function o:GetOwner()return self.owner end
 function o:IsActorBeingDestroyed()return self.destroying==true end
 function o:IsLocalPlayer()return self.localPlayer end
 function o:IsLocalController()return self.localController end
 function o:GetViewTarget()return self.target end
 return o
end
function valid(o)return type(o)=='table'and o.alive==true end
function path(o)return valid(o)and o.name or nil end
function class(o)return o.className end
function log(message)LOGS[#LOGS+1]=message end
ARENAS={GameMapPractice=true}
for _,row in ipairs(CATALOG.maps)do ARENAS[row.persistent_level]=true end
LARGE='/Game/Prometheus/Blueprints/Core/Camera_MapLarge.Camera_MapLarge_C'
XL='/Game/Prometheus/Blueprints/Core/Camera_MapXL.Camera_MapXL_C'
function configure(row,team)
 LOGS={};PHASE_CALLS=0
 WORLD=obj(row.persistent_level);LEVEL=obj('PersistentLevel');LEVEL.OwningWorld=WORLD
 PC=obj('LocalController');PS=obj('LocalPlayerState');GS=obj('GameState')
 for _,a in ipairs({PC,PS,GS})do a.level=LEVEL end
 PC.PlayerState=PS;PS.owner=PC;PS.AssignedTeam=team or 1
 GS.CurrentMatchPhase=5;GS.CurrentMapData=obj(row.map_path);GS.CurrentTerrainData=obj(row.asset_path)
 CAMERA=obj('MapCamera');CAMERA.level=LEVEL;PC.GameCamera=CAMERA;PC.target=CAMERA
 CAMERA.class=obj(row.persistent_level=='GameMapRGM'and XL or LARGE)
 CAMERA.CameraComponent=obj('CameraComponent');CAMERA.CameraComponent.owner=CAMERA
 CAMERA.CameraComponent.FieldOfView=row.persistent_level=='GameMapRGM'and 37.5 or 33
 CAMERA.CurrentTargetTeam=0;CAMERA.authoredRotation={Pitch=-55,Yaw=180,Roll=0}
 CAMERA.ZoomLimits={authored=true};CAMERA.transform={authored=true}
 ENTRY={world=WORLD.address,pc=PC.address,mapName=WORLD.name,role='host'}
 PHASE=obj('/Script/Prometheus.PMCameraActor:MatchPhaseChanged');PHASE.className='Function'
 setmetatable(PHASE,{__call=function(_,camera,old,new)
  assert(camera==CAMERA and old==0 and new==5)
  PHASE_CALLS=PHASE_CALLS+1
  if PHASE_ERROR then error('native phase fixture failure')end
 end})
 function StaticFindObject(p)assert(p==PHASE.name);return PHASE end
 P=assert(load('local entry=ENTRY\n'..CHUNK..'\nreturn {resolve=localCamera,refresh=refreshCamera}'))()
end
function refresh()return P.refresh(WORLD,PC,GS)end
function rejection(fragment)
 local ok,why=pcall(refresh)
 assert(not ok and tostring(why):find(fragment,1,true),tostring(why))
 assert(PHASE_CALLS==0 and CAMERA.CurrentTargetTeam==0)
end
function accepted()
 local fov=CAMERA.CameraComponent.FieldOfView
 local rotation,zoom,transform=CAMERA.authoredRotation,CAMERA.ZoomLimits,CAMERA.transform
 assert(refresh()==true and refresh()==true)
 assert(CAMERA.CurrentTargetTeam==PS.AssignedTeam and PHASE_CALLS==(ENTRY.role=='host'and 1 or 0))
 assert(CAMERA.CameraComponent.FieldOfView==fov and CAMERA.authoredRotation==rotation
  and CAMERA.ZoomLimits==zoom and CAMERA.transform==transform)
end
BASE={persistent_level='GameMapPractice',map_path='/Game/Prometheus/DataAssets/GameMapData/GMD_Practice.GMD_Practice',
 asset_path='/Game/Prometheus/DataAssets/GameTerrainData/CompetitiveTerrains/GTD_AhtenCity.GTD_AhtenCity'}
RGM={persistent_level='GameMapRGM',map_path='/Game/Prometheus/DataAssets/GameMapData/GMD_RGM.GMD_RGM',
 asset_path='/Game/Prometheus/DataAssets/GameTerrainData/RGMTerrains/GTD_AboutFaceXL.GTD_AboutFaceXL'}
configure(BASE,1)
'''

CASES = {
    'legacy Practice host uses one native phase notification': 'accepted()',
    'guest keeps native phase ownership': "configure(RGM,2);ENTRY.role='guest';accepted()",
    'local team switch updates only native team input': '''
      configure(RGM,1);accepted();PS.AssignedTeam=2;accepted();assert(PHASE_CALLS==1)
    ''',
    'new current camera receives its own single phase notification': '''
      configure(RGM,1);accepted();CAMERA.address=CAMERA.address+100;refresh();assert(PHASE_CALLS==2)
    ''',
    'RGM rejects normal-map camera': "configure(RGM,1);CAMERA.class=obj(LARGE);rejection('class='..LARGE)",
    'normal map rejects XL camera': "CAMERA.class=obj(XL);rejection('terrain='..BASE.asset_path)",
    'RGM rejects Mobile-only child class': "configure(RGM,1);CAMERA.class=obj('/Game/Prometheus/Blueprints/Core/Camera_MapXL_Mobile_Child.Camera_MapXL_Mobile_Child_C');rejection('Unexpected Practice camera')",
    'RGM rejects foreign terrain': "configure(RGM,1);GS.CurrentTerrainData=obj(BASE.asset_path);rejection('expected=nil')",
    'RGM rejects missing terrain': "configure(RGM,1);GS.CurrentTerrainData=nil;rejection('terrain=nil')",
    'RGM rejects different native map data': "configure(RGM,1);GS.CurrentMapData=obj(BASE.map_path);rejection('expected=nil')",
    'rejects unsupported persistent map': "WORLD.name='ForeignMap';ENTRY.mapName=WORLD.name;rejection('map=ForeignMap')",
    'rejects receipt from another persistent map': "ENTRY.mapName='GameMapRGM';rejection('Unexpected Practice camera')",
    'rejects another controller receipt': "ENTRY.pc=999;rejection('admitted local')",
    'rejects another world receipt': "ENTRY.world=999;rejection('admitted local')",
    'rejects nonlocal controller': "PC.localController=false;rejection('admitted local')",
    'rejects nonlocal player': "PS.localPlayer=false;rejection('player/team mismatch')",
    'rejects foreign player owner': "PS.owner=obj('ForeignPC');rejection('player/team mismatch')",
    'rejects team zero': "PS.AssignedTeam=0;rejection('player/team mismatch')",
    'rejects non InGame phase': "GS.CurrentMatchPhase=0;rejection('admitted local')",
    'rejects foreign GameState level': "GS.level=obj('ForeignLevel');GS.level.OwningWorld=obj('ForeignWorld');rejection('world mismatch')",
    'waits for camera in current world': "CAMERA.level=obj('ForeignLevel');CAMERA.level.OwningWorld=obj('ForeignWorld');assert(refresh()==false and PHASE_CALLS==0)",
    'waits for camera which is not being destroyed': "CAMERA.destroying=true;assert(refresh()==false and PHASE_CALLS==0)",
    'waits for actual camera view target': "PC.target=PC;assert(refresh()==false and PHASE_CALLS==0 and CAMERA.CurrentTargetTeam==0)",
    'rejects camera component owned by another actor': "CAMERA.CameraComponent.owner=PC;rejection('component owner mismatch')",
    'native phase failure is not blindly replayed': '''
      PHASE_ERROR=true;local ok=pcall(refresh);assert(not ok and PHASE_CALLS==1)
      PHASE_ERROR=false;refresh();assert(PHASE_CALLS==1 and ENTRY.camera.phaseReturned==false)
    ''',
}
catalog_lua = LuaRuntime(unpack_returned_tuples=True)
catalog = catalog_lua.execute(CATALOG)
maps = list(catalog['maps'].values())
assert len(maps) == 18
for row in maps:
    for team in (1, 2):
        CASES[f"{row['id']} preserves authored camera for team {team}"] = (
            f"configure(CATALOG.maps[{next(i for i,r in catalog['maps'].items() if r['id']==row['id'])}],{team});accepted()")

results = []
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().CHUNK = CHUNK
    lua.globals().CATALOG = lua.execute(CATALOG)
    try:
        lua.execute(SETUP)
        lua.execute(body)
    except Exception as exc:
        results.append({'case': name, 'passed': False, 'error': str(exc)})
    else:
        results.append({'case': name, 'passed': True})
result = {'source_sha256': hashlib.sha256(SOURCE_PATH.read_bytes()).hexdigest(),
          'catalog_sha256': hashlib.sha256(CATALOG_PATH.read_bytes()).hexdigest(),
          'passed': sum(row['passed'] for row in results), 'total': len(results), 'cases': results}
if '--output' in sys.argv:
    Path(sys.argv[sys.argv.index('--output')+1]).write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
print(json.dumps(result, indent=2))
raise SystemExit(0 if result['passed'] == result['total'] else 1)
