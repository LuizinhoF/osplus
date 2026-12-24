#include "PracticeEnergySchema.h"
#include "LocalPracticeSchema.h"

APMPlayerState* UPMBaseWidget::GetNetOwnerPMPlayerState() const
{
    return DebugEnergyOwnerState.Get();
}
