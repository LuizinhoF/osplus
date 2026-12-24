#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusPracticeAssetWarmupAuthoringLibrary.generated.h"

// Editor-only graph authoring. Cooked assets depend on Engine classes only.
UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusPracticeAssetWarmupAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString CreatePracticeAssetWarmup();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeAssetWarmup();
};
