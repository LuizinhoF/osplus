#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusDebugAuthoringLibrary.generated.h"

// Editor tooling only. No node calling this library may be placed in a cooked mod.
UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusDebugAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString CreateMatchmakingObserver();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestMatchmakingObserver();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString CreateLocalPracticeBridge();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestLocalPracticeBridge();

    // Separate create-only listen-host movement control; never changes the
    // saved standalone bridge or installs a runtime native module.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString CreatePartyPracticeBridge();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPartyPracticeBridge();

    // Add the missing authority-local ability HUD notifications to the saved
    // party bridge; preserve existing Configure/Stop and movement graphs.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePartyPracticeAbilityUI();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPartyPracticeAbilityUI();

    // Owned, replicated engine-only request mailbox. Lua validates and applies
    // Practice operations; this asset never changes gameplay state itself.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString CreatePracticeControls();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeControls();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString CreatePracticeEffectsBridge();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeEffectsBridge();

    // Add Dubu's exact moving-wall following effect to existing source/party graphs.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeEffectsDubu();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeEffectsDubu();

    // Extend only the saved exact class/ID whitelist; retain all renderer logic.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeEffectsRoster();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeEffectsRoster();

    // Retain the lazily loaded visual driver through a native Actor Class property.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeEffectsVisualDriverRetention();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeEffectsVisualDriverRetention();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeEffectsFollowingReceipt();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeEffectsFollowingReceipt();

    // Add the bot-only following renderer to the saved Party helper.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeBotFollowing();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeBotFollowing();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString AddPracticeCoreBridge();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeCoreBridge();
};
