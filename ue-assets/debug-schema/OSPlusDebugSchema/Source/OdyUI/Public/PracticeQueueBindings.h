#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "PracticeQueueBindings.generated.h"
// Reflected names from the installed UHT dump. Editor stubs are not ABI
// replicas. Cooked graphs call native GetValue by reference; Lua never copies
// these bindings or reads InitialValue. Never distribute this module.
UCLASS(Abstract, Blueprintable)
class ODYUI_API UOdyUIData : public UObject { GENERATED_BODY() };
USTRUCT(BlueprintType)
struct ODYUI_API FOdyUINameBinding {
 GENERATED_BODY()
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FName InitialValue = NAME_None;
};
UCLASS()
class ODYUI_API UOdyUINameBindingFunctionLibrary : public UBlueprintFunctionLibrary {
 GENERATED_BODY()
public:
 UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
 static FName NameBinding_GetValue(UPARAM(Ref) FOdyUINameBinding& NameBinding) { return NameBinding.InitialValue; }
};
USTRUCT(BlueprintType)
struct ODYUI_API FOdyUITextBinding {
 GENERATED_BODY()
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") FText InitialValue = FText::GetEmpty();
};
UCLASS()
class ODYUI_API UOdyUITextBindingFunctionLibrary : public UBlueprintFunctionLibrary {
 GENERATED_BODY()
public:
 UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
 static FText TextBinding_GetValue(UPARAM(Ref) FOdyUITextBinding& TextBinding) { return TextBinding.InitialValue; }
};
USTRUCT(BlueprintType)
struct ODYUI_API FOdyUIIntBinding {
 GENERATED_BODY()
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") int32 InitialValue = 0;
};
UCLASS()
class ODYUI_API UOdyUIIntBindingFunctionLibrary : public UBlueprintFunctionLibrary {
 GENERATED_BODY()
public:
 UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
 static int32 IntBinding_GetValue(UPARAM(Ref) FOdyUIIntBinding& IntBinding) { return IntBinding.InitialValue; }
};
USTRUCT(BlueprintType)
struct ODYUI_API FOdyUIBoolBinding {
 GENERATED_BODY()
 UPROPERTY(BlueprintReadWrite, EditAnywhere, Category="OSPlusDebug") bool InitialValue = false;
};
UCLASS()
class ODYUI_API UOdyUIBoolBindingFunctionLibrary : public UBlueprintFunctionLibrary {
 GENERATED_BODY()
public:
 UFUNCTION(BlueprintCallable, BlueprintPure, Category="OSPlusDebug")
 static bool BoolBinding_GetValue(UPARAM(Ref) FOdyUIBoolBinding& BoolBinding) { return BoolBinding.InitialValue; }
};
