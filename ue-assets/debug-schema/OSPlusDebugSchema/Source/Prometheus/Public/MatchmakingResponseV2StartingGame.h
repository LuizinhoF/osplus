#pragma once
#include "CoreMinimal.h"
#include "MatchmakingResponseV2StartingGame.generated.h"

USTRUCT(BlueprintType)
struct PROMETHEUS_API FMatchmakingResponseV2StartingGame {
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

    FMatchmakingResponseV2StartingGame();
};
