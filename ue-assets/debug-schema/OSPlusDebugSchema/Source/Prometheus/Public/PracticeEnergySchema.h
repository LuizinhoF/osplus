#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "PracticeEnergySchema.generated.h"

class APMPlayerState;

// The real intermediate OdyWidget base has no referenced members here.
// GetNetOwnerPMPlayerState belongs to this native class, not the nameplate BP.
UCLASS(Abstract, Blueprintable)
class PROMETHEUS_API UPMBaseWidget : public UUserWidget
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    APMPlayerState* GetNetOwnerPMPlayerState() const;

    // Unreflected editor fixture only. Never appears in cooked bytecode.
    TWeakObjectPtr<APMPlayerState> DebugEnergyOwnerState;
};
