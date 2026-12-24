#pragma once
#include "CoreMinimal.h"
#include "EMatchmakingStateV2.generated.h"

UENUM(BlueprintType)
enum class EMatchmakingStateV2 : uint8 {
    Unknown,
    Idle,
    Queued,
    FoundMatch,
    StartingGame,
    InGame,
};
