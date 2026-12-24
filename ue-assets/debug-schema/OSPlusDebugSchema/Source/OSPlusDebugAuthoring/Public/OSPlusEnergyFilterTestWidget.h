#pragma once

#include "CoreMinimal.h"
#include "PracticePresentationSchema.h"
#include "OSPlusEnergyFilterTestWidget.generated.h"

// Native editor fixture only; the saved helper references PMCharacterNameplate,
// never this class. Its two callbacks stand in for the unavailable game BP.
UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusEnergyFilterTestWidget : public UPMCharacterNameplate
{
    GENERATED_BODY()
public:
    UFUNCTION()
    void UpdateEnergy(float OldValue, float NewValue);

    UFUNCTION()
    void UpdateMaxEnergy(float OldValue, float NewValue);

    int32 EnergyCalls = 0;
    int32 MaxEnergyCalls = 0;
    float LastOld = 0;
    float LastNew = 0;
};
