#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "PracticeUISchema.generated.h"

class UTexture2D;

// PMGameTerrainData is not an entitlement: these display fields belong to
// the native terrain asset itself. Only the UI-consumed fields are declared.
UCLASS(Blueprintable)
class PROMETHEUS_API UPMGameTerrainData : public UPrimaryDataAsset
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug")
    FText Name;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug")
    TSoftObjectPtr<UTexture2D> Image;
};

// Narrow reflected schema from the installed Prometheus UHTHeaderDump.
// Native property owner/name, not these editor-only layouts, is the contract.
// Never distribute this DLL or call game C++ through these declarations.
UCLASS(Abstract, Blueprintable)
class PROMETHEUS_API UPMEntitlementBaseData : public UPrimaryDataAsset
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug")
    FText InGameName;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug")
    FText Description;
};

UCLASS(Blueprintable)
class PROMETHEUS_API UPMCharacterData : public UPMEntitlementBaseData
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug")
    TSoftObjectPtr<UTexture2D> CharacterIcon;
};

UCLASS(Blueprintable)
class PROMETHEUS_API UPMTrainingData : public UPMEntitlementBaseData
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug")
    FText TrainingShortDescription;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug")
    TSoftObjectPtr<UTexture2D> TrainingIcon;
};
