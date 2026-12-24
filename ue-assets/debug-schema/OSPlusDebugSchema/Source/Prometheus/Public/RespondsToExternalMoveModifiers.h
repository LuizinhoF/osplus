#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "RespondsToExternalMoveModifiers.generated.h"

// Reflected authoring subset only. The installed game supplies the implementation.
UINTERFACE(Blueprintable)
class PROMETHEUS_API URespondsToExternalMoveModifiers : public UInterface
{
    GENERATED_BODY()
};

class PROMETHEUS_API IRespondsToExternalMoveModifiers
{
    GENERATED_BODY()
public:
    // UPARAM(ref) exposes the documented in/out vector as an input reference in
    // the editor. It is an authoring affordance, not a claim about dumped flags.
    UFUNCTION(BlueprintCallable, BlueprintNativeEvent, Category="OSPlusDebug")
    void ApplyModifiedMove(UPARAM(ref) FVector& CurrentMove);
};
