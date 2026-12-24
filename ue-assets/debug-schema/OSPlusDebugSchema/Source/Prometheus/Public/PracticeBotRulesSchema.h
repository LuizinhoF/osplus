#pragma once

#include "CoreMinimal.h"
#include "Abilities/GameplayAbilityTargetTypes.h"
#include "CoreHitSchema.h"
#include "PracticeBotRulesSchema.generated.h"

// Exact installed UHTHeaderDump/Prometheus schemas. The inheritance and all
// fields matter for MakeStruct bytecode; this is editor authoring only.
UENUM(BlueprintType)
enum class EAbilityInputEvent : uint8 { None, Press, Release, Hold };

USTRUCT(BlueprintType)
struct PROMETHEUS_API FPMAbilityCastTargetData : public FGameplayAbilityTargetData
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FVector NormalizedCastDirection = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FVector GlobalCastPosition = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FVector CastOrigin = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") bool bIsRecast = false;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") int32 CurrentComboCount = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") EAbilitySlot AbilitySlot = EAbilitySlot::None;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") EAbilityInputEvent InputEvent = EAbilityInputEvent::None;
};

// Unreflected synthetic fixture capture, never emitted into a cooked graph.
struct FOSPlusBotCastCapture
{
    int32 Calls = 0;
    EAbilitySlot Slot = EAbilitySlot::None;
    FPMAbilityCastTargetData Data;
    UObject* Target = nullptr;
    bool Accept = true;
};
