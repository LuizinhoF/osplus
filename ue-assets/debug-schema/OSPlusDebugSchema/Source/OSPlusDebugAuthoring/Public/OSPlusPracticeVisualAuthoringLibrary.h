#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusPracticeVisualAuthoringLibrary.generated.h"

// Editor authoring only; saved drivers use stock Engine nodes exclusively.
UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusPracticeVisualAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString BuildPracticeVisualScaleDrivers();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeVisualScaleDrivers();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeVisualMotionDrivers();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeVisualMotionDrivers();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeExpansePulseDrivers();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeExpansePulseDrivers();
};
