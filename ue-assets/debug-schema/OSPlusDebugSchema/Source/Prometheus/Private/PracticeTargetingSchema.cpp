#include "PracticeTargetingSchema.h"
FOSPlusCharacterHitCapture UPMGameplayStatics::CharacterHitCapture;
UNiagaraComponent* UPMGameplayStatics::CreateSystemAttached(const APMPlayerState* OwnerPlayerState,UNiagaraSystem* SystemTemplate,
    FVector WorldLocation,FRotator WorldRotation,FVector WorldScale,bool bApplyTeamColors,bool bAutoActivate,bool bAutoDestroy,bool bPreCullCheck)
{
    auto& C=CharacterHitCapture;++C.Calls;C.Owner=const_cast<APMPlayerState*>(OwnerPlayerState);C.Template=SystemTemplate;
    C.Location=WorldLocation;C.Rotation=WorldRotation;C.Scale=WorldScale;C.TeamColors=bApplyTeamColors;C.Activate=bAutoActivate;C.Destroy=bAutoDestroy;C.PreCull=bPreCullCheck;
    return C.ReturnComponent;
}
FOSPlusTargetingCapture UPMGameplayStatics::Capture;
void UPMGameplayStatics::SpawnHitIndicator(FVector SpawnLocation,FRotator SpawnRotation,ETargetingShape TargetingShape,
    FVector TargetingSize,float Lifetime,EHitIndicatorType HitIndicatorType,FMaterialOverrideInfo MaterialOverrideInfo,
    APMPlayerState* OwnerPlayerState,EHitIndicatorReplicationType IndicatorReplicationType,UStaticMesh* MeshOverride,
    bool bShouldAttachToInstigator,bool bShouldKeepTransform)
{
    ++Capture.Calls;Capture.Location=SpawnLocation;Capture.Rotation=SpawnRotation;Capture.Shape=TargetingShape;
    Capture.Size=TargetingSize;Capture.Lifetime=Lifetime;Capture.Type=HitIndicatorType;Capture.Material=MaterialOverrideInfo;
    Capture.Owner=OwnerPlayerState;Capture.Replication=IndicatorReplicationType;Capture.Mesh=MeshOverride;
    Capture.Attach=bShouldAttachToInstigator;Capture.Keep=bShouldKeepTransform;
}
