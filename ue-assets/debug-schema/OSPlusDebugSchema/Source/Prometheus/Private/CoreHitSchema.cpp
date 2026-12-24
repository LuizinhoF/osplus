#include "CoreHitSchema.h"

// Installed object dump, HitData lines65068-65088. FName carries an extra
// display index in editor builds; cooked graphs use reflected property paths,
// never serialized editor offsets or a hand-padded native struct.
static_assert(sizeof(FVector) == 0x18, "Requires UE 5.1 double FVector");
static_assert(sizeof(FRawHitAmount) == 8 && sizeof(FRawHitAmounts) == 0x18, "Raw hit schema changed");
static_assert(sizeof(FPredictionKey) == 0x18, "Requires complete UE 5.1 prediction key");
static_assert(STRUCT_OFFSET(FHitData, HitType) == 0x30, "HitType offset changed");
static_assert(STRUCT_OFFSET(FHitData, RawHitTuning) == 0x44, "RawHitTuning offset changed");
static_assert(STRUCT_OFFSET(FHitData, HitTags) == 0x80, "HitTags offset changed");
static_assert(STRUCT_OFFSET(FHitData, FXId) == 0xA0, "FXId offset changed");
#if WITH_CASE_PRESERVING_NAME
static_assert(STRUCT_OFFSET(FHitData, PredictionKey) == 0xB0 && sizeof(FHitData) == 0xD0,
    "Editor FName layout changed");
#else
static_assert(STRUCT_OFFSET(FHitData, PredictionKey) == 0xA8, "Native PredictionKey offset changed");
static_assert(STRUCT_OFFSET(FHitData, AbilitySlot) == 0xC0 && sizeof(FHitData) == 0xC8,
    "Shipping HitData layout changed");
#endif

void APMRockCharacter::SpawnHitEffects_Implementation(const AActor*, const FHitData& HitData, EKnockBackType)
{
    ++DebugHitEffectsCount;
    DebugLastHitData = HitData;
}
