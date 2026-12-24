#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusSharedTargetingAuthoringLibrary.generated.h"

UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusSharedTargetingAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString UpgradeSharedTargeting();
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString TestSharedTargeting();
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString UpgradeTeamMaterials();
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString TestTeamMaterials();
};
