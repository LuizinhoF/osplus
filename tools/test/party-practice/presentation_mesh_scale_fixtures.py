"""Exercise the real skin-readiness mesh adjustment, with native calls mocked."""
import json
import sys
import remote_skin_manager_fixtures as base

SETUP = base.SETUP + r'''
platform=0;scaleCalls={}
function scaleDefaults(pawn)
 pawn.DidMeshAdjustment=false;pawn.PCMeshMult=1.1;pawn.MobileMeshMult=1.33
 pawn.Mesh.RelativeScale3D={X=1,Y=2,Z=3}
end
for _,pawn in ipairs({PAWN,RPAWN,RPAWN2})do scaleDefaults(pawn)end
PLATFORM_LIB=object(700,'OdyUtilsStatics','/Script/OdyUtils.Default__OdyUtilsStatics')
PLATFORM=nativeFunction('/Script/OdyUtils.OdyUtilsStatics:GetPlatformType',function(lib)
 assert(lib==PLATFORM_LIB);if platformCallback then platformCallback()end;return platform
end)
SCALE=nativeFunction('/Script/Engine.SceneComponent:SetRelativeScale3D',function(mesh,value)
 scaleCalls[#scaleCalls+1]={mesh=mesh,value=value}
 if failScale then error('uncertain setter failure')end
 if not skipScale then mesh.RelativeScale3D=value end
 if scaleCallback then scaleCallback(mesh)end
end)
originalFind=StaticFindObject
function StaticFindObject(path)
 if path==PLATFORM.path then return PLATFORM elseif path==PLATFORM_LIB.path then return PLATFORM_LIB
 elseif path==SCALE.path then return SCALE end;return originalFind(path)
end
function localGood()
 local r=restore(WORLD,PC,PAWN,PS,nativeValid,false)
 assert(scans==0 and timers==0);return r
end
function close(a,b)assert(math.abs(a-b)<0.00001)end
'''

CASES = {
    'current PC multiplier scales a nonuniform root once': r'''
      PAWN.PCMeshMult=1.25
      local r=localGood();assert(r.skinManagerMeshScale=='restored' and PAWN.DidMeshAdjustment)
      close(PAWN.Mesh.RelativeScale3D.X,1.25);close(PAWN.Mesh.RelativeScale3D.Y,2.5);close(PAWN.Mesh.RelativeScale3D.Z,3.75)
      for i=1,8 do localGood()end;assert(#scaleCalls==1 and #initCalls==1)
      assert(scaleCalls[1].mesh==PAWN.Mesh and PAWN.RelativeScale3D==nil)
    ''',
    'both mobile and Nintendo branches use authored mobile multiplier': r'''
      platform=1;localGood();close(PAWN.Mesh.RelativeScale3D.X,1.33)
      platform=2;good();close(RPAWN.Mesh.RelativeScale3D.X,1.33);assert(#scaleCalls==3)
    ''',
    'unhandled native platform preserves both root and native flag': r'''
      platform=3;assert(localGood().skinManagerMeshScale=='native-platform-skip')
      assert(#scaleCalls==0 and not PAWN.DidMeshAdjustment and PAWN.Mesh.RelativeScale3D.Y==2)
    ''',
    'already adjusted native pawn is not multiplied again': r'''
      PAWN.DidMeshAdjustment=true;assert(localGood().skinManagerMeshScale=='native-adjusted');assert(#scaleCalls==0)
    ''',
    'skin replacement on same pawn cannot compound root scale': r'''
      localGood();PAWN.skin=skin(411);localGood();assert(#initCalls==2 and #scaleCalls==1)
    ''',
    'three admitted humans receive separate cosmetic adjustments': r'''
      good();good();assert(#scaleCalls==3 and RPAWN.DidMeshAdjustment and RPAWN2.DidMeshAdjustment)
    ''',
    'missing native field is isolated from successful skin initialization': r'''
      PAWN.DidMeshAdjustment=nil;local r=localGood()
      assert(r.skinManagerMeshScale=='unavailable' and r.skinManagerInitReturned and r.skinManagerPartsResolved==2)
      assert(#scaleCalls==0)
    ''',
    'invalid multiplier is isolated and never scales the component': r'''
      PAWN.PCMeshMult=0/0;local r=localGood();assert(r.skinManagerMeshScale=='unavailable' and #scaleCalls==0)
    ''',
    'overflow does not reach native setter': r'''
      PAWN.PCMeshMult=1e308;localGood();assert(#scaleCalls==0 and not PAWN.DidMeshAdjustment)
    ''',
    'uncertain setter return is not retried': r'''
      failScale=true;assert(localGood().skinManagerMeshScale=='unavailable')
      failScale=false;localGood();assert(#scaleCalls==1 and not PAWN.DidMeshAdjustment)
    ''',
    'failed readback does not mark native adjustment complete or replay': r'''
      skipScale=true;assert(localGood().skinManagerMeshScale=='unavailable')
      skipScale=false;localGood();assert(#scaleCalls==1 and not PAWN.DidMeshAdjustment)
    ''',
    'readiness loss in platform lookup prevents writes': r'''
      platformCallback=function()PAWN.dead=true end
      assert(not pcall(localGood));assert(#scaleCalls==0)
    ''',
    'mesh replacement during dispatch prevents native flag write': r'''
      scaleCallback=function()PAWN.Mesh=object(799,'SkeletalMeshComponent','/NewMesh');PAWN.Mesh.owner=PAWN end
      assert(not pcall(localGood));assert(#scaleCalls==1 and not PAWN.DidMeshAdjustment)
    ''',
    'native adjustment during platform callback is respected': r'''
      platformCallback=function()PAWN.DidMeshAdjustment=true end
      assert(localGood().skinManagerMeshScale=='native-adjusted');assert(#scaleCalls==0)
    ''',
    'reentrant refresh cannot duplicate a scale dispatch': r'''
      scaleCallback=function()localGood()end
      assert(localGood().skinManagerMeshScale=='restored');assert(#scaleCalls==1)
    ''',
    'guest cannot enter host cosmetic repair': r'''
      PC.authority=false;assert(not pcall(localGood));assert(#scaleCalls==0 and #initCalls==0)
    ''',
}

def run():
    results=[]
    for title, case in CASES.items():
        lua=base.LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(SETUP)
            lua.globals().M=lua.execute(base.SOURCE)
            lua.execute('prepare()')
            lua.execute(case)
            results.append({'case':title,'pass':True})
        except Exception as exc:
            results.append({'case':title,'pass':False,'error':str(exc)})
    assert base.SOURCE_PATH.read_bytes()==base.SOURCE_BYTES
    return {'pass':all(r['pass'] for r in results),'count':len(results),'cases':results}

if __name__=='__main__':
    report=run()
    print(json.dumps(report,indent=2))
    sys.exit(0 if report['pass'] else 1)
