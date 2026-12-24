#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusCharacterHitAuthoringLibrary.generated.h"
UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusCharacterHitAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString UpgradeCharacterHit();
    UFUNCTION(BlueprintCallable,Category="OSPlusDebug") static FString TestCharacterHit();
};
