#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusPracticeTargetingAuthoringLibrary.generated.h"
UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusPracticeTargetingAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString UpgradePracticeVyceTargeting();
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString TestPracticeVyceTargeting();
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString UpgradePracticeProjectileCosmetics();
};
