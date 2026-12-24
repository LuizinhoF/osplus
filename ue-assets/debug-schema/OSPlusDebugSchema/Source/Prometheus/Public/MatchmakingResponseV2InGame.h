#pragma once
#include "CoreMinimal.h"
#include "MatchmakingResponseV2InGame.generated.h"

USTRUCT(BlueprintType)
struct PROMETHEUS_API FMatchmakingResponseV2InGame {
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
    FString PlayerSessionId;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FString GameServerAddress;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    int32 GameServerPort;

    FMatchmakingResponseV2InGame();
};
