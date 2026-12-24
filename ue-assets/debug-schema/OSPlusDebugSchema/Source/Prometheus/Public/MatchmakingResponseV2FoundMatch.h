#pragma once
#include "CoreMinimal.h"
#include "MatchmakingResponseV2FoundMatch.generated.h"

USTRUCT(BlueprintType)
struct PROMETHEUS_API FMatchmakingResponseV2FoundMatch {
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FString Timestamp;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FString State;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FString Queue;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FString GameId;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    bool PlayerIsReady;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    int32 TotalPlayersReady;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    int32 TotalPlayersNeeded;

    FMatchmakingResponseV2FoundMatch();
};
