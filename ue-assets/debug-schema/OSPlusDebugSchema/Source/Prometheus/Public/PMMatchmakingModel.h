#pragma once

#include "CoreMinimal.h"
#include "PMBaseServiceModel.h"
#include "MatchmakingStatusV2RequestCompletedDelegate.h"
#include "PMMatchmakingModel.generated.h"

// Only the three reflected members needed to author this diagnostic observer.
// There are deliberately no request functions or runtime implementations.
UCLASS(Blueprintable)
class PROMETHEUS_API UPMMatchmakingModel : public UPMBaseServiceModel
{
    GENERATED_BODY()

public:
    UPROPERTY(BlueprintAssignable, BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FMatchmakingStatusV2RequestCompleted StartMatchmakingV2RequestCompleted;

    UPROPERTY(BlueprintAssignable, BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FMatchmakingStatusV2RequestCompleted StopMatchmakingV2RequestCompleted;

    UPROPERTY(BlueprintAssignable, BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FMatchmakingStatusV2RequestCompleted GetMatchmakingStatusV2RequestCompleted;
};
