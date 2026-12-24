#pragma once
#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "PracticeTargetingSchema.generated.h"

class APMPlayerState;
class UMaterialInterface;
class UTexture2D;
class UStaticMesh;
class UNiagaraSystem;
class UNiagaraComponent;

// Complete installed Prometheus types, including every owning map field.
UENUM(BlueprintType)
enum class ETargetingShape : uint8 { Rectangle, Circle, Arc };
UENUM(BlueprintType)
enum class EHitIndicatorType : uint8 { IncomingHit, Hit, AllyOnly };
UENUM(BlueprintType)
enum class EHitIndicatorReplicationType : uint8 { LocalOnly, LocalAndReplicated, Replicated };
USTRUCT(BlueprintType)
struct PROMETHEUS_API FMaterialOverrideInfo
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") UMaterialInterface* Material=nullptr;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") TMap<FName,FLinearColor> ColorParameters;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") TMap<FName,float> ScalarParameters;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") TMap<FName,FVector> VectorParameters;
    UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") TMap<FName,UTexture2D*> TextureParameters;
};

struct FOSPlusTargetingCapture
{
    int32 Calls=0;
    FVector Location=FVector::ZeroVector,Size=FVector::ZeroVector;
    FRotator Rotation=FRotator::ZeroRotator;
    float Lifetime=0;
    ETargetingShape Shape=ETargetingShape::Rectangle;
    EHitIndicatorType Type=EHitIndicatorType::IncomingHit;
    EHitIndicatorReplicationType Replication=EHitIndicatorReplicationType::Replicated;
    FMaterialOverrideInfo Material;
    APMPlayerState* Owner=nullptr;
    UStaticMesh* Mesh=nullptr;
    bool Attach=true,Keep=true;
};

struct FOSPlusCharacterHitCapture
{
    int32 Calls=0;
    APMPlayerState* Owner=nullptr;
    UNiagaraSystem* Template=nullptr;
    FVector Location=FVector::ZeroVector,Scale=FVector::ZeroVector;
    FRotator Rotation=FRotator::ZeroRotator;
    bool TeamColors=false,Activate=false,Destroy=false,PreCull=true;
    UNiagaraComponent* ReturnComponent=nullptr;
};

// Deliberately INSTANCE-form editor schema for this one existing static native
// function. The saved caller targets /Script/Prometheus.Default__PMGameplayStatics
// with EX_FinalFunction, whose UFunction::Invoke installs CurrentNativeFunction.
// EX_CallMath omits that guard in UE5.1.0 and misroutes UE4SS's installed hook
// when entered from a Lua ProcessEvent. No runtime flags/code are modified.
UCLASS()
class PROMETHEUS_API UPMGameplayStatics : public UObject
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    void SpawnHitIndicator(FVector SpawnLocation,FRotator SpawnRotation,ETargetingShape TargetingShape,
        FVector TargetingSize,float Lifetime,EHitIndicatorType HitIndicatorType,
        FMaterialOverrideInfo MaterialOverrideInfo,APMPlayerState* OwnerPlayerState,
        EHitIndicatorReplicationType IndicatorReplicationType,UStaticMesh* MeshOverride,
        bool bShouldAttachToInstigator,bool bShouldKeepTransform);
    static FOSPlusTargetingCapture Capture;
    UFUNCTION(BlueprintCallable, Category="OSPlusDebug")
    UNiagaraComponent* CreateSystemAttached(const APMPlayerState* OwnerPlayerState,UNiagaraSystem* SystemTemplate,
        FVector WorldLocation,FRotator WorldRotation,FVector WorldScale,
        bool bApplyTeamColors,bool bAutoActivate,bool bAutoDestroy,bool bPreCullCheck);
    static FOSPlusCharacterHitCapture CharacterHitCapture;
};
