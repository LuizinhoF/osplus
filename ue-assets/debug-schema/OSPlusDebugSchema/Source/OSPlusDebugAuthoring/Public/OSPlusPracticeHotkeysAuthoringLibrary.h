#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusPracticeHotkeysAuthoringLibrary.generated.h"
UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusPracticeHotkeysAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString CreatePracticeHotkeys();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString TestPracticeHotkeys();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString UpgradePracticeBotHotkeys();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug") static FString UpgradePracticeHotkeySettings();
};
