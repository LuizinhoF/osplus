#pragma once
#include "CoreMinimal.h"
#include "PracticeQueueBindings.h"
#include "PracticeQueueSchema.generated.h"
UCLASS(Blueprintable)
class PROMETHEUS_API UPMGameModeUIData : public UOdyUIData {
 GENERATED_BODY()
public:
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FOdyUINameBinding ID;
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FOdyUITextBinding Title;
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FOdyUITextBinding Subtitle;
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FOdyUIIntBinding DisplayOrder;
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FOdyUIIntBinding MatchmakingPolicy;
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FOdyUIBoolBinding IsSpectating;
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FOdyUIBoolBinding IsLocked;
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FOdyUITextBinding LockReason;
};
