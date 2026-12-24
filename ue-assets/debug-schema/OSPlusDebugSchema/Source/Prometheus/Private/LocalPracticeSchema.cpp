#include "LocalPracticeSchema.h"

// These no-op/synthetic bodies exist only to link the editor schema. Runtime
// cooked graphs must resolve the game's existing /Script/Prometheus functions.
bool APMPlayerControllerGame::IsInPracticeGameMode() const { return DebugInPractice; }
bool APMCharacter::IsDead() const { return false; }
bool APMCharacter::IsFullyInitialized() const { return true; }
bool APMCharacter::AITryToActivateAbilityInSlot(EAbilitySlot Slot, const FPMAbilityCastTargetData& CastData, UObject* SelectedTarget)
{
    ++DebugBotCast.Calls; DebugBotCast.Slot = Slot; DebugBotCast.Data = CastData;
    DebugBotCast.Target = SelectedTarget; return DebugBotCast.Accept;
}
FLinearColor APMPlayerState::GetHitIndicatorColor(EHitIndicatorType HitIndicatorType) const
{ return HitIndicatorType==EHitIndicatorType::Hit?FLinearColor(0.1f,0.3f,0.7f,0.9f):FLinearColor::Black; }
bool APMCharacter::GetNiagaraTemplate(const FName& TemplateId, UNiagaraSystem*& OutTemplate) const
{
    OutTemplate = nullptr;
    return false;
}
void APMCharacter::ApplyModifiedMove_Implementation(FVector& CurrentMove)
{
    // A distinctive state-free transform for the editor in/out ABI control.
    CurrentMove *= 2.0;
}
bool APMPlayerState::IsLocalPlayer() const { return true; }
FLinearColor APMPlayerState::GetTeamColor() const { return DebugTeamColor; }
UNiagaraComponent* APMPlayerState::SpawnNiagaraSystemWithId_Implementation(FName SystemId,
    FVector SpawnLocation, FRotator SpawnRotation, FVector Scale, float LifeTimeOverride,
    bool bAttachToPlayersCharacter, bool bApplyTeamColors, bool bAutoDestroy,
    bool bAutoActivate, bool bPreCullCheck)
{
    // No editor renderer substitute. A null return cannot be mistaken for a
    // game-runtime rendering pass by the authoring test.
    return nullptr;
}
void APMPlayerState::OnRep_AbilityLocalUIInfos() const { ++DebugLocalUICount; }
void APMPlayerState::OnRep_AbilityChargesInfos() const { ++DebugChargesCount; }
void APMPlayerState::OnOwnerOnlyRep_EquippedReactions() { ++DebugReactionsNotifyCount; }
