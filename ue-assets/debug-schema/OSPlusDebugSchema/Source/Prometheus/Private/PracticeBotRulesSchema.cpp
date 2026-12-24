#include "PracticeBotRulesSchema.h"

// Source-derived Win64 UE 5.1.0 checks: GameplayAbilityTargetData has only its
// virtual table; the installed PMAbilityCastTargetData header preserves this
// exact inherited field order. Runtime reflected offsets must still be checked
// before treating native casts as accepted gameplay evidence.
static_assert(sizeof(FGameplayAbilityTargetData) == 0x08, "Expected UE5.1 target data base layout");
static_assert(sizeof(FVector) == 0x18, "Expected UE5.1 LWC FVector layout");
static_assert(sizeof(FPMAbilityCastTargetData) == 0x60, "Bot cast target data size mismatch");
static_assert(STRUCT_OFFSET(FPMAbilityCastTargetData, NormalizedCastDirection) == 0x08, "Bot cast direction offset mismatch");
static_assert(STRUCT_OFFSET(FPMAbilityCastTargetData, GlobalCastPosition) == 0x20, "Bot cast position offset mismatch");
static_assert(STRUCT_OFFSET(FPMAbilityCastTargetData, CastOrigin) == 0x38, "Bot cast origin offset mismatch");
static_assert(STRUCT_OFFSET(FPMAbilityCastTargetData, bIsRecast) == 0x50, "Bot cast recast offset mismatch");
static_assert(STRUCT_OFFSET(FPMAbilityCastTargetData, CurrentComboCount) == 0x54, "Bot cast combo offset mismatch");
static_assert(STRUCT_OFFSET(FPMAbilityCastTargetData, AbilitySlot) == 0x58, "Bot cast slot offset mismatch");
static_assert(STRUCT_OFFSET(FPMAbilityCastTargetData, InputEvent) == 0x59, "Bot cast input event offset mismatch");
