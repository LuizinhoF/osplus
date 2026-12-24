#include "PracticeEffectsSchema.h"
#include "Components/SceneComponent.h"
#include "LocalPracticeSchema.h"

static_assert(sizeof(FFollowingNiagaraComponentInfo) == 16, "Native following entry size differs");
static_assert(alignof(FFollowingNiagaraComponentInfo) == 8, "Native following entry alignment differs");
static_assert(STRUCT_OFFSET(FFollowingNiagaraComponentInfo, NiagaraComponent) == 0, "Native effect pointer offset differs");
static_assert(STRUCT_OFFSET(FFollowingNiagaraComponentInfo, bManageLifeSpan) == 8, "Native managed flag offset differs");

APMCharacter* APMPredictedActor::GetInstigatorCharacter() const { return Cast<APMCharacter>(GetInstigator()); }
APMPlayerState* APMPredictedActor::GetOwnerPlayerState() const { return Cast<APMPlayerState>(GetOwner()); }
APMNiagaraKeeper::APMNiagaraKeeper()
{
    AttacherComponent = CreateDefaultSubobject<USceneComponent>(TEXT("AttacherComponent"));
    SetRootComponent(AttacherComponent);
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = false;
}
