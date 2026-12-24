#pragma once
#include "CoreMinimal.h"
#include "ErrorResponseV1.h"
#include "MatchmakingStatusV2Union.h"
#include "MatchmakingStatusV2RequestCompletedDelegate.generated.h"

UDELEGATE(BlueprintCallable) DECLARE_DYNAMIC_MULTICAST_DELEGATE_FourParams(FMatchmakingStatusV2RequestCompleted, bool, Succeeded, const FString&, RequestId, FMatchmakingStatusV2Union, MatchmakingStatus, FErrorResponseV1, ErrorResponse);
