#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameplayPrediction.h"
#include "GameplayTagContainer.h"
#include "CoreHitSchema.generated.h"

class APMPlayerState;
class APMRockCharacter;

// Complete installed UHT schemas. GameplayPrediction.h is the source-built
// UE 5.1.0 definition, including its private predictive connection key.
UENUM(BlueprintType)
enum class EAbilitySlot : uint8 { None, Ability1, Ability2, Ability3, Ability4, Ability5 };

UENUM(BlueprintType)
enum class EKnockBackHitType : uint8 { DamagingOnly, Glancing, Light, Normal, Heavy, KnockBackHitTypeCount };

UENUM(BlueprintType)
enum class EKnockBackType : uint8 { Collide, Dribble, Redirect, Reflect, Yank };

UENUM(BlueprintType)
enum class ECoreInvulnerabilityType : uint8 { None, All, Allies, Enemies, Self, AllButSelf };

USTRUCT(BlueprintType)
struct PROMETHEUS_API FRawHitAmount
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float BaseAmount = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float PowerRatio = 0;
};

USTRUCT(BlueprintType)
struct PROMETHEUS_API FRawHitAmounts
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FRawHitAmount PlayerKnockback;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FRawHitAmount Damage;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FRawHitAmount RockKnockback;
};

USTRUCT(BlueprintType)
struct PROMETHEUS_API FHitData
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FVector NormalizedDirection = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FVector CastOrigin = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") EKnockBackHitType HitType = EKnockBackHitType::Normal;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float Amount = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float PlayerKnockbackPostMitAmount = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float DamagePostMitAmount = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float RockKnockbackPostMitAmount = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FRawHitAmounts RawHitTuning;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float StunPercent = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float DamageOverride = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float DurationOverride = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float KnockbackSpeedOverride = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float PlayerKnockBackAmountOverride = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float KnockBackToDamageMultiplier = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float RockKnockBackRatioMultiplier = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") float MinimumKnockbackStunTime = 0;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FGameplayTagContainer HitTags;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FName FXId;
    UPROPERTY(EditAnywhere, Category="OSPlusDebug") FPredictionKey PredictionKey;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") EAbilitySlot AbilitySlot = EAbilitySlot::None;
};

UDELEGATE(BlueprintCallable)
DECLARE_DYNAMIC_MULTICAST_DELEGATE_FiveParams(FOnRockKnockedBack, APMRockCharacter*, Core,
    FHitData, Data, APMPlayerState*, InstigatingPlayer, AActor*, InstigatingActor, EKnockBackType, KnockBackType);

UDELEGATE(BlueprintCallable)
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnCoreInvulnerabilityStateChanged,
    ECoreInvulnerabilityType, Type, const APMPlayerState*, InstigatingPlayer);

UDELEGATE(BlueprintCallable)
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FPMOnBeginTeleport, const FVector&, IntendedLocation,
    const FRotator&, IntendedRotation, const AActor*, TeleportInstigator);
UDELEGATE(BlueprintCallable)
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FPMOnTeleportFailed, const FVector&, IntendedLocation,
    const FRotator&, IntendedRotation, const AActor*, TeleportInstigator);
UDELEGATE(BlueprintCallable)
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FPMOnTeleportSucceeded, const AActor*, TeleportInstigator);

// Partial reflected class, deliberately not a native ABI replica. Never ship
// this authoring DLL. Cooked references resolve to the real game class.
UCLASS(Blueprintable)
class PROMETHEUS_API APMRockCharacter : public ACharacter
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintAssignable, Category="OSPlusDebug") FOnRockKnockedBack OnRockKnockedBack;
    UPROPERTY(BlueprintAssignable, Category="OSPlusDebug") FOnCoreInvulnerabilityStateChanged OnInvulnerabilityStateChanged;
    UPROPERTY(BlueprintAssignable, Category="OSPlusDebug") FPMOnBeginTeleport OnBeginTeleport;
    UPROPERTY(BlueprintAssignable, Category="OSPlusDebug") FPMOnTeleportFailed OnTeleportFailed;
    UPROPERTY(BlueprintAssignable, Category="OSPlusDebug") FPMOnTeleportSucceeded OnTeleportSucceeded;

    // Rock_Base.InvulnerabilityStateChanged is Blueprint-only. It must not be
    // declared here: a scalar helper event lets Lua call the actual BP method.

    UFUNCTION(BlueprintCallable, BlueprintNativeEvent, Category="OSPlusDebug")
    void SpawnHitEffects(const AActor* InstigatingActor, const FHitData& HitData, EKnockBackType KnockBackType);

    virtual void SpawnHitEffects_Implementation(const AActor* InstigatingActor, const FHitData& HitData,
        EKnockBackType KnockBackType);

    // Editor control only, not reflected and never referenced by cooked graphs.
    int32 DebugHitEffectsCount = 0;
    FHitData DebugLastHitData;
};
