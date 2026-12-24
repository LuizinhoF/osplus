#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GameFramework/GameStateBase.h"
#include "PracticeEffectsSchema.generated.h"

class APMCharacter;
class APMPlayerState;
class APMRockCharacter;
class UNiagaraComponent;
class USceneComponent;
class UPMPowerUpData;

// Complete native struct, unlike the deliberately partial authoring classes.
// Object dump: pointer offset0, bool offset8. Native append/cleanup stride16.
USTRUCT(BlueprintType)
struct PROMETHEUS_API FFollowingNiagaraComponentInfo
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Instanced, Category="OSPlusDebug")
    UNiagaraComponent* NiagaraComponent = nullptr;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug")
    bool bManageLifeSpan = false;
};

UCLASS(Blueprintable)
class PROMETHEUS_API APMPredictedActor : public AActor
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadOnly, Category="OSPlusDebug")
    bool bDisabledAndMarkedForDestruction = false;

    UPROPERTY(BlueprintReadWrite, Category="OSPlusDebug")
    TArray<FFollowingNiagaraComponentInfo> FollowingNiagaraComponents;

    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    APMCharacter* GetInstigatorCharacter() const;
    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    APMPlayerState* GetOwnerPlayerState() const;
};

UCLASS(Blueprintable)
class PROMETHEUS_API APMNiagaraKeeper : public AActor
{
    GENERATED_BODY()
public:
    APMNiagaraKeeper();

    UPROPERTY(BlueprintReadOnly, Instanced, Category="OSPlusDebug")
    USceneComponent* AttacherComponent;
};

// PMGameState's real intermediate base is unnecessary for the declared field;
// cooked reflected references retain /Script/Prometheus.PMGameState ownership.
UCLASS(Blueprintable)
class PROMETHEUS_API APMGameState : public AGameStateBase
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadOnly, Category="OSPlusDebug")
    APMNiagaraKeeper* NiagaraKeeper = nullptr;

    UPROPERTY(BlueprintReadOnly, Category="OSPlusDebug")
    APMRockCharacter* CurrentRock = nullptr;

    // Installed PMGameState.h:273; read-only current-data admission.
    UPROPERTY(BlueprintReadOnly, Category="OSPlusDebug")
    UPMPowerUpData* CurrentPowerUpData = nullptr;
};
