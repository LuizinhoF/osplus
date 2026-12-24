#pragma once

#include "CoreMinimal.h"
#include "OnAttributeChangedDelegate.generated.h"

// Exact native Prometheus signature. Authoring schema only; never ship DLLs.
UDELEGATE(BlueprintCallable)
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnAttributeChanged, float, OldValue, float, NewValue);
