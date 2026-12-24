#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OSPlusPracticePresentationAuthoringLibrary.generated.h"

// Editor-only tooling. Never reference this library from a cooked Blueprint.
UCLASS()
class OSPLUSDEBUGAUTHORING_API UOSPlusPracticePresentationAuthoringLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    // Add the same retirement event to the original and party energy helpers.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePartyPracticeEnergyRetirement();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPartyPracticeEnergyRetirement();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePartyPracticeLocalEnergy();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPartyPracticeLocalEnergy();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeUIQueue();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeUIQueue();
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString CreateLocalPracticePresentation();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestLocalPracticePresentation();

    // Add-only extension of the existing, inspected presentation asset.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString AddPracticeBotNameplateResolver();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeBotNameplateResolver();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString CreatePracticeEnergyFilter();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeEnergyFilter();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString AddPracticeReactions();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeReactions();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString AddPracticeOrbClassResolver();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeOrbClassResolver();

    // Additive stock UMG assets in /Game/Mods/OSPlusPracticeUI. The editor
    // authoring module is never referenced by the saved runtime graphs.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString CreatePracticeUI();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeUI();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString FixPracticeUIEmptySearch();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString AddPracticeUIFonts();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeUIFonts();

    // Guarded graph/tree extension. Preserves the saved picker and tile assets.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeUIInteraction();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeUIInteraction();

    // Adds the host-controlled map catalog without recreating the saved UI.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeUIMaps();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeUIMaps();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeUIDesktop();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeUIDesktop();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeUIOptions();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeUIOptions();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePracticeUICompletion();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPracticeUICompletion();

    // Copy accepted solo helpers without modifying their original packages.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString CreatePartyPracticePresentationHelpers();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPartyPracticePresentationHelpers();

    // Adds explicit host-local presentation admission; solo paths remain separate.
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePartyPracticeHostPresentation();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPartyPracticeHostPresentation();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString UpgradePartyPracticeGuestReactions();

    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    static FString TestPartyPracticeGuestReactions();
};
