#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GameFramework/Actor.h"
#include "PracticeOrbSchema.generated.h"

// Exact native class identities and only the reflected field used by the
// resolver. These editor declarations are not runtime layout replacements.
UCLASS(Blueprintable)
class PROMETHEUS_API APMPowerUp : public AActor
{
    GENERATED_BODY()
};

UCLASS(Blueprintable)
class PROMETHEUS_API UPMPowerUpData : public UPrimaryDataAsset
{
    GENERATED_BODY()
public:
    // Installed Prometheus/Public/PMPowerUpData.h:24.
    UPROPERTY(BlueprintReadOnly, Category="OSPlusDebug")
    TSoftClassPtr<APMPowerUp> PowerUpClass;
};
