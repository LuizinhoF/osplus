#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusPracticeBotRulesAuthoringLibrary.generated.h"

// Editor-only authoring; no native runtime module or call to this library ships.
UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusPracticeBotRulesAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString CreatePracticeBotRules();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString TestPracticeBotRules();
};
