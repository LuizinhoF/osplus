#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Engine/DataAsset.h"
#include "GameFramework/Controller.h"
#include "PracticeEnergySchema.h"
#include "CoreHitSchema.h"
#include "PracticePresentationSchema.generated.h"

// Only the native class identity is used for the bot-controller cast. Its real
// intermediate AAIController base contributes no referenced members here.
UCLASS(Blueprintable)
class PROMETHEUS_API APMAIController : public AController
{
    GENERATED_BODY()
};

// Reflected authoring subsets, never runtime ABI replacements. The real
// inheritance also contains OdyWidget and PMEntitlementBaseData.
// No members from those omitted intermediate classes are used by this slice.
UCLASS(Abstract, Blueprintable)
class PROMETHEUS_API UPMCharacterNameplate : public UPMBaseWidget
{
    GENERATED_BODY()
};

class UNiagaraSystem;
USTRUCT(BlueprintType)
struct PROMETHEUS_API FPerKnockBackHitTypeVFX
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug")
    TMap<EKnockBackHitType,TSoftObjectPtr<UNiagaraSystem>> PerKnockBackTypeVFX;
};

UCLASS(Blueprintable)
class PROMETHEUS_API UPMSkinData : public UPrimaryDataAsset
{
    GENERATED_BODY()
public:
    // Exact native member type/name from UHTHeaderDump/Prometheus/Public/PMSkinData.h.
    UPROPERTY(BlueprintReadOnly, Category="OSPlusDebug")
    TSoftClassPtr<UPMCharacterNameplate> CharacterNameplateClass;
    UPROPERTY(BlueprintReadOnly, Category="OSPlusDebug")
    TMap<FName,FPerKnockBackHitTypeVFX> HitFXTemplates;
};
