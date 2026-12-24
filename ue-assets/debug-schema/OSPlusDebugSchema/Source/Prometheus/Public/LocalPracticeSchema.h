#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "RespondsToExternalMoveModifiers.h"
#include "OnAttributeChangedDelegate.h"
#include "PracticeTargetingSchema.h"
#include "PracticeBotRulesSchema.h"
#include "LocalPracticeSchema.generated.h"

class UNiagaraComponent;
class UNiagaraSystem;
class UPMSkinData;

// Narrow reflected declarations from the installed UHTHeaderDump/Prometheus.
// These layouts are deliberately not an ABI replica. Never ship this module.
// The intermediate game-specific controller base is unnecessary for the one
// declared property: cooked bytecode resolves its full native owner/name.
UCLASS(Blueprintable)
class PROMETHEUS_API APMPlayerControllerGame : public APlayerController
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadOnly, Category="OSPlusDebug")
    FVector CurrentMoveVector = FVector::ZeroVector;

    // Installed PMPlayerControllerGame.h:637; the party helper additionally
    // requires the real Practice format predicate in its admitted world.
    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    bool IsInPracticeGameMode() const;
    bool DebugInPractice=false;
};

UCLASS(Blueprintable)
class PROMETHEUS_API APMCharacter : public ACharacter, public IRespondsToExternalMoveModifiers
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    bool IsDead() const;

    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    bool IsFullyInitialized() const;

    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    bool GetNiagaraTemplate(const FName& TemplateId, UNiagaraSystem*& OutTemplate) const;

    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    UPMSkinData* GetSkinData() const;
    // Non-reflected synthetic fixture state; never emitted into cooked graphs.
    UPMSkinData* DebugSkinData=nullptr;

    // Installed PMCharacter.h:605. Only the saved BP invokes the game's
    // existing native function; this schema module is never distributed.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    bool AITryToActivateAbilityInSlot(EAbilitySlot Slot, const FPMAbilityCastTargetData& CastData, UObject* SelectedTarget);
    FOSPlusBotCastCapture DebugBotCast;

    virtual void ApplyModifiedMove_Implementation(FVector& CurrentMove) override;
};

UCLASS(Blueprintable)
class PROMETHEUS_API APMPlayerState : public APlayerState
{
    GENERATED_BODY()
public:
    // Installed PMPlayerState.h:470 and :766. Editor-only visibility permits
    // stock BP assignment; runtime lookup resolves the real native property.
    UPROPERTY(BlueprintReadWrite, Category="OSPlusDebug")
    TArray<FPrimaryAssetId> EquippedReactions;

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    void OnOwnerOnlyRep_EquippedReactions();

    int32 DebugReactionsNotifyCount = 0;

    UPROPERTY(BlueprintAssignable, BlueprintCallable, Category="OSPlusDebug")
    FOnAttributeChanged OnEnergyChanged;

    UPROPERTY(BlueprintAssignable, BlueprintCallable, Category="OSPlusDebug")
    FOnAttributeChanged OnMaxEnergyChanged;

    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    bool IsLocalPlayer() const;

    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    FLinearColor GetHitIndicatorColor(EHitIndicatorType HitIndicatorType) const;

    // Shipping Character_Base.UpdateMaterialsForTeam calls this exact native
    // zero-argument function; the synthetic value is for editor controls only.
    UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
    FLinearColor GetTeamColor() const;
    FLinearColor DebugTeamColor=FLinearColor(0.1f,0.6f,0.3f,1.f);

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    UNiagaraComponent* SpawnNiagaraSystemWithId_Implementation(FName SystemId, FVector SpawnLocation,
        FRotator SpawnRotation, FVector Scale, float LifeTimeOverride, bool bAttachToPlayersCharacter,
        bool bApplyTeamColors, bool bAutoDestroy, bool bAutoActivate, bool bPreCullCheck);

    // Explicitly impure for the authoring graph: these const native functions
    // broadcast existing data and must execute even though they return nothing.
    UFUNCTION(BlueprintCallable, BlueprintPure=false, Category="OSPlusDebug")
    void OnRep_AbilityLocalUIInfos() const;

    UFUNCTION(BlueprintCallable, BlueprintPure=false, Category="OSPlusDebug")
    void OnRep_AbilityChargesInfos() const;

    mutable int32 DebugLocalUICount = 0;
    mutable int32 DebugChargesCount = 0;
};
