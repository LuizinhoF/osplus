#pragma once
#include "CoreMinimal.h"
#include "MatchmakingResponseV2Idle.generated.h"

USTRUCT(BlueprintType)
struct PROMETHEUS_API FMatchmakingResponseV2Idle {
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FString Timestamp;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FString State;

    FMatchmakingResponseV2Idle();
};
