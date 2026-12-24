#include "PracticePresentationSchema.h"
#include "LocalPracticeSchema.h"

// Editor linkage only. Cooked graphs resolve the installed game's existing
// /Script/Prometheus.PMCharacter:GetSkinData implementation.
UPMSkinData* APMCharacter::GetSkinData() const
{
    return DebugSkinData;
}
