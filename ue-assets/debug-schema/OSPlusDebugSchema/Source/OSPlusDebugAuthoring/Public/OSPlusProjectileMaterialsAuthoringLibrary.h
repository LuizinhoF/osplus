#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusProjectileMaterialsAuthoringLibrary.generated.h"

UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusProjectileMaterialsAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString UpgradeProjectileMaterials();
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString TestProjectileMaterials();
};
