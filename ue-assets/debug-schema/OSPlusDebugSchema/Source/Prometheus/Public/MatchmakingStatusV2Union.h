#pragma once
#include "CoreMinimal.h"
#include "EMatchmakingStateV2.h"
#include "MatchmakingResponseV2FoundMatch.h"
#include "MatchmakingResponseV2Idle.h"
#include "MatchmakingResponseV2InGame.h"
#include "MatchmakingResponseV2Queued.h"
#include "MatchmakingResponseV2StartingGame.h"
#include "MatchmakingStatusV2Union.generated.h"

USTRUCT(BlueprintType)
struct FMatchmakingStatusV2Union {
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    EMatchmakingStateV2 State;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FMatchmakingResponseV2Idle Idle;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FMatchmakingResponseV2Queued Queued;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FMatchmakingResponseV2FoundMatch FoundMatch;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FMatchmakingResponseV2StartingGame StartingGame;

    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug", meta=(AllowPrivateAccess=true))
    FMatchmakingResponseV2InGame InGame;

    PROMETHEUS_API FMatchmakingStatusV2Union();
};
