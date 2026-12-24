#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusPracticeBotUIAuthoringLibrary.generated.h"
UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusPracticeBotUIAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString AddPracticeBotUI();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString TestPracticeBotUI();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString AddPracticeScenarioUI();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString TestPracticeScenarioUI();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString AddPracticeOverlayUI();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString TestPracticeOverlayUI();
};
