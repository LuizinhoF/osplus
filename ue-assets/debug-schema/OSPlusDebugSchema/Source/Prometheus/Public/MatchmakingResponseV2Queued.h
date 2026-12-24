#pragma once
#include "CoreMinimal.h"
#include "MatchmakingResponseV2Queued.generated.h"

USTRUCT(BlueprintType)
struct PROMETHEUS_API FMatchmakingResponseV2Queued {
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FString Timestamp;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FString State;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FString Queue;

    FMatchmakingResponseV2Queued();
};
