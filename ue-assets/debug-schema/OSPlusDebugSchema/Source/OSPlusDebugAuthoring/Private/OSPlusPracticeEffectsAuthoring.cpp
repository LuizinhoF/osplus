#include "OSPlusDebugAuthoringLibrary.h"
#include "OSPlusPracticePresentationAuthoringLibrary.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "Components/SceneComponent.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Editor.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "K2Node_CallArrayFunction.h"
#include "K2Node_CallFunction.h"
#include "K2Node_DynamicCast.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_FunctionResult.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_MakeStruct.h"
#include "K2Node_BreakStruct.h"
#include "K2Node_Self.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetArrayLibrary.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet/KismetStringLibrary.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "LocalPracticeSchema.h"
#include "Misc/PackageName.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "PracticeEffectsSchema.h"
#include "UObject/StructOnScope.h"
#include "UObject/MetaData.h"
#include "UObject/UnrealType.h"
#include "UObject/UObjectGlobals.h"

namespace PracticeEffects
{
constexpr const TCHAR* PackagePath = TEXT("/Game/Mods/OSPlusDebugPracticeEffects/ModActor");
constexpr const TCHAR* ObjectPath = TEXT("/Game/Mods/OSPlusDebugPracticeEffects/ModActor.ModActor");
constexpr const TCHAR* ConfigureName = TEXT("OSPlusDebug_ConfigureEffects");
constexpr const TCHAR* StopName = TEXT("OSPlusDebug_StopEffects");
constexpr const TCHAR* RestoreName = TEXT("OSPlusDebug_RestoreFollowingEffect");
constexpr const TCHAR* StrikeClassPath = TEXT("/Game/Prometheus/Blueprints/Gameplay/HV_Sphere_Strike.HV_Sphere_Strike_C");
constexpr const TCHAR* VolleyClassPath = TEXT("/Game/Prometheus/Characters/TempoSniper/Abilities/Volley/Proj_Volley.Proj_Volley_C");
constexpr const TCHAR* BarrageClassPath = TEXT("/Game/Prometheus/Characters/StalwartProtector/Abilities/BarrageWall/Proj_BarrageWall.Proj_BarrageWall_C");

struct FFollowingPair { const TCHAR* ClassPath; const TCHAR* Id; };
// Verified shipped NiagaraId defaults and plain managed-following call sites.
// BigRocket and Thunderstruck intentionally share an ID, never a class guard.
constexpr FFollowingPair RosterFollowingPairs[] = {
    {TEXT("/Game/Prometheus/Blueprints/Gameplay/HV_Sphere_Strike_FlashySwordsman.HV_Sphere_Strike_FlashySwordsman_C"), TEXT("Strike")},
    {TEXT("/Game/Prometheus/Blueprints/Gameplay/HV_XBrawl_Sphere_Strike.HV_XBrawl_Sphere_Strike_C"), TEXT("Strike")},
    {TEXT("/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/HomingMissile/Proj_HomingMissile.Proj_HomingMissile_C"), TEXT("HomingMissileProj")},
    {TEXT("/Game/Prometheus/Characters/SpeedySkirmisher/Abilities/BigBlast/Proj_BigBlast.Proj_BigBlast_C"), TEXT("BigBlastProj")},
    {TEXT("/Game/Prometheus/Characters/SpeedySkirmisher/Abilities/Blast/Proj_Blast.Proj_Blast_C"), TEXT("BlastProj")},
    {TEXT("/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/BigRocket/Proj_BigRocket.Proj_BigRocket_C"), TEXT("BigRocketProj")},
    {TEXT("/Game/Prometheus/Characters/RockOni/Abilities/Secondary/Proj_Thunderstruck.Proj_Thunderstruck_C"), TEXT("BigRocketProj")},
    {TEXT("/Game/Prometheus/Characters/RockOni/Abilities/Primary/Proj_RockOniChainLightning.Proj_RockOniChainLightning_C"), TEXT("PrimaryProj")},
    // Octavia inherits the same excluded parent BeginPlay; direct-body-only
    // coverage missed this class despite its default skin referencing it.
    {TEXT("/Game/Prometheus/Characters/EDMOni/Abilities/Primary/Proj_EDMOniChainLightning.Proj_EDMOniChainLightning_C"), TEXT("SonicBoomProj")},
    // Both strike variants use the existing normalized-direction and positive
    // uniform VolumeSize.X/250 recipe; the exact class gate stays mandatory.
    {TEXT("/Game/Prometheus/Blueprints/Gameplay/HV_Clever_Summoner_Sphere_Strike.HV_Clever_Summoner_Sphere_Strike_C"), TEXT("Strike")},
    {TEXT("/Game/Prometheus/Characters/UmbrellaUser/Abilities/Strike_Umbrella_Closed/HV_Box_Strike.HV_Box_Strike_C"), TEXT("Strike")},
    {TEXT("/Game/Prometheus/Characters/FlashySwordsman/Abilities/EnergyStrike/Proj_StrikeProjectile.Proj_StrikeProjectile_C"), TEXT("StrikePassive")},
    {TEXT("/Game/Prometheus/Characters/MagicalPlaymaker/Abilities/CrystalCannon/Proj_CrystalCannon.Proj_CrystalCannon_C"), TEXT("CannonProj")},
    {TEXT("/Game/Prometheus/Characters/MagicalPlaymaker/Abilities/PowerOrb/Proj_PowerOrb.Proj_PowerOrb_C"), TEXT("PowerOrbProjectile")}
};

FEdGraphPinType ObjectType(UClass* Class)
{
    FEdGraphPinType Type;
    Type.PinCategory = UEdGraphSchema_K2::PC_Object;
    Type.PinSubCategoryObject = Class;
    return Type;
}

FEdGraphPinType StructType(UScriptStruct* Struct)
{
    FEdGraphPinType Type;
    Type.PinCategory = UEdGraphSchema_K2::PC_Struct;
    Type.PinSubCategoryObject = Struct;
    return Type;
}

bool AddVariable(UBlueprint* BP, const TCHAR* Name, const FEdGraphPinType& Type, const TCHAR* Default = TEXT(""))
{
    if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, Type, Default)) return false;
    BP->NewVariables.Last().PropertyFlags |= CPF_Transient;
    return true;
}

bool AddState(UBlueprint* BP)
{
    FEdGraphPinType BoolType; BoolType.PinCategory = UEdGraphSchema_K2::PC_Boolean;
    FEdGraphPinType IntType; IntType.PinCategory = UEdGraphSchema_K2::PC_Int;
    return AddVariable(BP, TEXT("ConfiguredController"), ObjectType(APMPlayerControllerGame::StaticClass()))
        && AddVariable(BP, TEXT("EffectsActive"), BoolType, TEXT("false"))
        && AddVariable(BP, TEXT("LastSucceeded"), BoolType, TEXT("false"))
        && AddVariable(BP, TEXT("LastResult"), IntType, TEXT("0"))
        && AddVariable(BP, TEXT("AttemptCount"), IntType, TEXT("0"))
        && AddVariable(BP, TEXT("SuccessCount"), IntType, TEXT("0"));
}

UK2Node_FunctionEntry* Function(UBlueprint* BP, const TCHAR* Name, UEdGraph*& Graph)
{
    Graph = FBlueprintEditorUtils::CreateNewGraph(BP, Name, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP, Graph, true, static_cast<UFunction*>(nullptr));
    for (const auto& Node : Graph->Nodes)
    {
        if (auto* Entry = Cast<UK2Node_FunctionEntry>(Node.Get()))
        {
            Entry->AddExtraFlags(FUNC_Public | FUNC_BlueprintCallable);
            return Entry;
        }
    }
    return nullptr;
}

// This authoring builder emits stock engine nodes only. No editor-helper call,
// native replacement implementation, timer or Tick enters the saved Blueprint.
struct Builder
{
    UBlueprint* BP;
    UEdGraph* Graph;
    bool OK = true;
    FString Errors;
    int32 X = 250;
    int32 Y = 0;
    UEdGraphPin* Self = nullptr;

    template<class T> T* Node()
    {
        FGraphNodeCreator<T> Creator(*Graph);
        auto* Result = Creator.CreateNode();
        Result->NodePosX = X; Result->NodePosY = Y; X += 240;
        Creator.Finalize();
        return Result;
    }

    UEdGraphPin* Pin(UEdGraphNode* NodeValue, FName Name)
    {
        auto* Result = NodeValue ? NodeValue->FindPin(Name) : nullptr;
        OK &= Result != nullptr;
        if (!Result) Errors += FString::Printf(TEXT("Missing %s.%s; "), *GetNameSafe(NodeValue), *Name.ToString());
        return Result;
    }

    FString DescribePin(const UEdGraphPin* Value) const
    {
        if (!Value) return TEXT("null");
        const auto* OwnerNode = Value->GetOwningNodeUnchecked();
        FString FunctionName;
        if (const auto* CallNode = Cast<UK2Node_CallFunction>(OwnerNode))
        {
            const auto* Fn = CallNode->GetTargetFunction();
            FunctionName = Fn ? Fn->GetPathName() : CallNode->FunctionReference.GetMemberName().ToString();
        }
        return FString::Printf(TEXT("%s{%s}.%s[%s/%s type=%s container=%d ref=%d]"),
            *GetNameSafe(OwnerNode), *FunctionName, *Value->PinName.ToString(),
            *Value->PinType.PinCategory.ToString(), *Value->PinType.PinSubCategory.ToString(),
            *GetPathNameSafe(Value->PinType.PinSubCategoryObject.Get()),
            static_cast<int32>(Value->PinType.ContainerType), Value->PinType.bIsReference ? 1 : 0);
    }

    bool Link(UEdGraphPin* Out, UEdGraphPin* In)
    {
        const bool Result = Out && In && GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Out, In);
        OK &= Result;
        if (!Result) Errors += FString::Printf(TEXT("Graph %s link %s -> %s; "),
            *Graph->GetName(), *DescribePin(Out), *DescribePin(In));
        return Result;
    }

    void Default(UEdGraphNode* NodeValue, const TCHAR* Name, const TCHAR* Value)
    {
        if (auto* P = Pin(NodeValue, Name))
        {
            const auto* Schema = GetDefault<UEdGraphSchema_K2>();
            const FString Error = Schema->IsPinDefaultValid(P, Value, nullptr, FText::GetEmpty());
            if (!Error.IsEmpty()) { OK = false; Errors += Error + TEXT("; "); }
            else Schema->TrySetDefaultValue(*P, Value);
        }
    }

    UK2Node_CallFunction* Call(UClass* Owner, const TCHAR* Name, UEdGraphPin* Target = nullptr,
        UEdGraphPin* WorldContext = nullptr)
    {
        FGraphNodeCreator<UK2Node_CallFunction> Creator(*Graph);
        auto* Result = Creator.CreateNode();
        auto* Fn = Owner->FindFunctionByName(Name);
        if (Fn) Result->SetFromFunction(Fn);
        else { OK = false; Errors += FString::Printf(TEXT("Missing function %s.%s; "), *Owner->GetName(), Name); }
        Result->NodePosX = X; Result->NodePosY = Y; X += 240;
        Creator.Finalize();
        if (Target) Link(Target, Pin(Result, UEdGraphSchema_K2::PN_Self));
        if (auto* World = Result->FindPin(TEXT("WorldContextObject"))) Link(WorldContext ? WorldContext : Self, World);
        return Result;
    }

    UK2Node_CallArrayFunction* Array(const TCHAR* Name, UEdGraphPin* Target)
    {
        FGraphNodeCreator<UK2Node_CallArrayFunction> Creator(*Graph);
        auto* Result = Creator.CreateNode();
        Result->SetFromFunction(UKismetArrayLibrary::StaticClass()->FindFunctionByName(Name));
        Result->NodePosX = X; Result->NodePosY = Y; X += 240;
        Creator.Finalize();
        Link(Target, Pin(Result, TEXT("TargetArray")));
        return Result;
    }

    UEdGraphPin* Get(const TCHAR* Name, UClass* Owner = nullptr, UEdGraphPin* Target = nullptr)
    {
        auto* Result = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(
            FVector2D(X, Y+180), Graph, Name, Owner ? Owner : BP->SkeletonGeneratedClass);
        X += 240;
        if (Target) Link(Target, Pin(Result, UEdGraphSchema_K2::PN_Self));
        return Result->GetValuePin();
    }

    UEdGraphPin* Set(UEdGraphPin* Exec, const TCHAR* Name, UEdGraphPin* Value = nullptr, const TCHAR* Literal = nullptr)
    {
        auto* Result = GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(
            FVector2D(X, Y), Graph, Name, BP->SkeletonGeneratedClass);
        X += 240;
        Link(Exec, Result->GetExecPin());
        if (Value) Link(Value, Pin(Result, Name));
        if (Literal) Default(Result, Name, Literal);
        return Result->GetThenPin();
    }

    UEdGraphPin* Chain(UEdGraphPin* Exec, UK2Node_CallFunction* CallNode)
    {
        Link(Exec, CallNode->GetExecPin());
        return CallNode->GetThenPin();
    }

    UEdGraphPin* CastObject(UEdGraphPin* Value, UClass* Class)
    {
        FGraphNodeCreator<UK2Node_DynamicCast> Creator(*Graph);
        auto* Result = Creator.CreateNode();
        Result->TargetType = Class;
        Result->NodePosX = X; Result->NodePosY = Y+180; X += 240;
        Creator.Finalize();
        // Finalize calls PostPlacedNewNode, which applies the editor's cast
        // preference. Set purity afterward, before retaining any cast pins.
        Result->SetPurity(true);
        Link(Value, Result->GetCastSourcePin());
        return Result->GetCastResultPin();
    }

    void Return(UEdGraphPin* Exec)
    {
        FGraphNodeCreator<UK2Node_FunctionResult> Creator(*Graph);
        auto* Result = Creator.CreateNode();
        Result->FunctionReference.SetSelfMember(Graph->GetFName());
        Result->NodePosX = X; Result->NodePosY = Y; X += 240;
        Creator.Finalize();
        Link(Exec, Pin(Result, UEdGraphSchema_K2::PN_Execute));
    }

    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Condition, int32 FailureCode, bool Disarm = true)
    {
        auto* Branch = Node<UK2Node_IfThenElse>();
        Link(Exec, Branch->GetExecPin());
        Link(Condition, Branch->GetConditionPin());
        auto* Failed = Set(Branch->GetElsePin(), TEXT("LastResult"), nullptr, *FString::FromInt(FailureCode));
        if (Disarm) Failed = Set(Failed, TEXT("EffectsActive"), nullptr, TEXT("false"));
        Return(Failed);
        return Branch->GetThenPin();
    }

    UEdGraphPin* Valid(UEdGraphPin* Exec, UEdGraphPin* Object, int32 Code)
    {
        auto* Fn = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid"));
        Link(Object, Pin(Fn, TEXT("Object")));
        return Guard(Exec, Fn->GetReturnValuePin(), Code);
    }

    UEdGraphPin* EqualObject(UEdGraphPin* A, UEdGraphPin* B)
    {
        auto* Fn = Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_ObjectObject"));
        Link(A, Pin(Fn, TEXT("A"))); Link(B, Pin(Fn, TEXT("B")));
        return Fn->GetReturnValuePin();
    }

    UEdGraphPin* Not(UEdGraphPin* Value)
    {
        auto* Fn = Call(UKismetMathLibrary::StaticClass(), TEXT("Not_PreBool"));
        Link(Value, Pin(Fn, TEXT("A")));
        return Fn->GetReturnValuePin();
    }

    UEdGraphPin* Boolean(const TCHAR* Name, UEdGraphPin* A, UEdGraphPin* B)
    {
        auto* Fn = Call(UKismetMathLibrary::StaticClass(), Name);
        Link(A, Pin(Fn, TEXT("A"))); Link(B, Pin(Fn, TEXT("B")));
        return Fn->GetReturnValuePin();
    }

    UEdGraphPin* EqualString(UEdGraphPin* Value, const TCHAR* Expected)
    {
        auto* Fn = Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
        Link(Value, Pin(Fn, TEXT("A"))); Default(Fn, TEXT("B"), Expected);
        return Fn->GetReturnValuePin();
    }

    UEdGraphPin* EqualName(UEdGraphPin* Value, const TCHAR* Expected)
    {
        auto* Fn = Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_NameName"));
        Link(Value, Pin(Fn, TEXT("A"))); Default(Fn, TEXT("B"), Expected);
        return Fn->GetReturnValuePin();
    }

    UEdGraphPin* Compare(UEdGraphPin* Value, const TCHAR* Name, const TCHAR* Bound)
    {
        auto* Fn = Call(UKismetMathLibrary::StaticClass(), Name);
        Link(Value, Pin(Fn, TEXT("A"))); Default(Fn, TEXT("B"), Bound);
        return Fn->GetReturnValuePin();
    }

    UEdGraphPin* Finite(UEdGraphPin* Exec, UEdGraphPin* Number, int32 Code)
    {
        auto* Abs = Call(UKismetMathLibrary::StaticClass(), TEXT("Abs"));
        Link(Number, Pin(Abs, TEXT("A")));
        // NaN and infinity both fail this native ordered comparison.
        return Guard(Exec, Compare(Abs->GetReturnValuePin(), TEXT("Less_DoubleDouble"), TEXT("1.7976931348623157e308")), Code);
    }

    UEdGraphPin* Increment(UEdGraphPin* Exec, const TCHAR* Name)
    {
        auto* Add = Call(UKismetMathLibrary::StaticClass(), TEXT("Add_IntInt"));
        Link(Get(Name), Pin(Add, TEXT("A"))); Default(Add, TEXT("B"), TEXT("1"));
        return Set(Exec, Name, Add->GetReturnValuePin());
    }

    UEdGraphPin* Empty(UEdGraphPin* Exec, UEdGraphPin* Actor, int32 Code, bool Disarm)
    {
        auto* Len = Array(TEXT("Array_Length"), Get(TEXT("FollowingNiagaraComponents"), APMPredictedActor::StaticClass(), Actor));
        auto* Equals = Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_IntInt"));
        Link(Len->GetReturnValuePin(), Pin(Equals, TEXT("A"))); Default(Equals, TEXT("B"), TEXT("0"));
        return Guard(Exec, Equals->GetReturnValuePin(), Code, Disarm);
    }

    UEdGraphPin* LocalContext(UEdGraphPin* Exec, UEdGraphPin* Controller)
    {
        Exec = Valid(Exec, Controller, 20);
        auto* Current = Call(UGameplayStatics::StaticClass(), TEXT("GetPlayerController"));
        Default(Current, TEXT("PlayerIndex"), TEXT("0"));
        Exec = Guard(Exec, EqualObject(Controller, Current->GetReturnValuePin()), 21);
        Exec = Guard(Exec, Call(UKismetSystemLibrary::StaticClass(), TEXT("IsStandalone"))->GetReturnValuePin(), 22);
        auto* Level = Call(UGameplayStatics::StaticClass(), TEXT("GetCurrentLevelName"));
        Default(Level, TEXT("bRemovePrefixString"), TEXT("true"));
        Exec = Chain(Exec, Level); // BlueprintCallable, not a pure getter.
        Exec = Guard(Exec, EqualString(Level->GetReturnValuePin(), TEXT("GameMapPractice")), 23);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), Controller)->GetReturnValuePin(), 24);
        return Guard(Exec, Call(AController::StaticClass(), TEXT("IsLocalController"), Controller)->GetReturnValuePin(), 25);
    }
};

UEdGraphPin* AddDubuPair(Builder& G, UEdGraphPin* Existing, UEdGraphPin* Id, UEdGraphPin* ClassPath)
{
    auto* IdMatch = G.EqualName(Id, TEXT("WallProjectile"));
    auto* ClassMatch = G.EqualString(ClassPath, BarrageClassPath);
    auto* Pair = G.Boolean(TEXT("BooleanAND"), IdMatch, ClassMatch);
    auto* Allowed = G.Boolean(TEXT("BooleanOR"), Existing, Pair);
    const TCHAR* Names[] = {TEXT("OSPlus_DubuFollowing_Id"), TEXT("OSPlus_DubuFollowing_Class"),
        TEXT("OSPlus_DubuFollowing_Pair"), TEXT("OSPlus_DubuFollowing_Allowed")};
    UEdGraphPin* Pins[] = {IdMatch, ClassMatch, Pair, Allowed};
    for (int32 I=0; I<UE_ARRAY_COUNT(Pins); ++I)
        G.OK &= Pins[I] && Pins[I]->GetOwningNode()->Rename(Names[I], G.Graph, REN_DontCreateRedirectors | REN_NonTransactional);
    return Allowed;
}

UEdGraphPin* AddRosterPairs(Builder& G, UEdGraphPin* Existing, UEdGraphPin* Id, UEdGraphPin* ClassPath,
    const TMap<FString,FString>* ExistingPairs = nullptr)
{
    for (int32 I=0; I<UE_ARRAY_COUNT(RosterFollowingPairs); ++I)
    {
        const auto& Spec=RosterFollowingPairs[I];
        if (ExistingPairs && ExistingPairs->Contains(Spec.ClassPath)) continue;
        auto* IdMatch=G.EqualName(Id,Spec.Id);
        auto* ClassMatch=G.EqualString(ClassPath,Spec.ClassPath);
        auto* Pair=G.Boolean(TEXT("BooleanAND"),IdMatch,ClassMatch);
        Existing=G.Boolean(TEXT("BooleanOR"),Existing,Pair);
        UEdGraphPin* Pins[]={IdMatch,ClassMatch,Pair,Existing};
        const TCHAR* Suffixes[]={TEXT("Id"),TEXT("Class"),TEXT("Pair"),TEXT("Allowed")};
        for (int32 J=0; J<UE_ARRAY_COUNT(Pins); ++J)
        {
            // A saved graph retains earlier numeric node names. New whitelist
            // entries can be inserted anywhere without colliding with them.
            const FString Name=FString::Printf(TEXT("OSPlus_RosterFollowing_%s_%s"),
                *FPackageName::ObjectPathToObjectName(FString(Spec.ClassPath)),Suffixes[J]);
            G.OK &= Pins[J] && Pins[J]->GetOwningNode()->Rename(*Name,G.Graph,REN_DontCreateRedirectors | REN_NonTransactional);
        }
    }
    return Existing;
}

// Shared by the runtime graph and a transient editor-only graph control.
// All copying is Blueprint/native FStructProperty/FArrayProperty copying.
UEdGraphPin* AppendFollowing(Builder& G, UEdGraphPin* Exec, UEdGraphPin* Actor, UEdGraphPin* Component,
    bool ExistingIsBenign = false)
{
    Exec = G.Valid(Exec, Actor, 80);
    Exec = G.Valid(Exec, Component, 81);
    // An existing entry before creation is benign. An unexpected entry after
    // creation must stop the control; continuing could accumulate orphan VFX.
    Exec = G.Empty(Exec, Actor, ExistingIsBenign ? 2 : 86, !ExistingIsBenign);
    FGraphNodeCreator<UK2Node_MakeStruct> Creator(*G.Graph);
    auto* Make = Creator.CreateNode();
    Make->StructType = FFollowingNiagaraComponentInfo::StaticStruct();
    Make->NodePosX = G.X; Make->NodePosY = G.Y+180; G.X += 240;
    Creator.Finalize();
    G.Link(Component, G.Pin(Make, TEXT("NiagaraComponent")));
    G.Default(Make, TEXT("bManageLifeSpan"), TEXT("true"));
    UEdGraphPin* StructOutput = nullptr;
    for (auto* Pin : Make->Pins) if (Pin->Direction == EGPD_Output && Pin->PinType.PinCategory == UEdGraphSchema_K2::PC_Struct) StructOutput = Pin;
    auto* Add = G.Array(TEXT("Array_Add"), G.Get(TEXT("FollowingNiagaraComponents"), APMPredictedActor::StaticClass(), Actor));
    G.Link(StructOutput, G.Pin(Add, TEXT("NewItem")));
    Exec = G.Chain(Exec, Add);
    auto* IndexZero = G.Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_IntInt"));
    G.Link(Add->GetReturnValuePin(), G.Pin(IndexZero, TEXT("A"))); G.Default(IndexZero, TEXT("B"), TEXT("0"));
    Exec = G.Guard(Exec, IndexZero->GetReturnValuePin(), 82);
    auto* Len = G.Array(TEXT("Array_Length"), G.Get(TEXT("FollowingNiagaraComponents"), APMPredictedActor::StaticClass(), Actor));
    auto* One = G.Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_IntInt"));
    G.Link(Len->GetReturnValuePin(), G.Pin(One, TEXT("A"))); G.Default(One, TEXT("B"), TEXT("1"));
    Exec = G.Guard(Exec, One->GetReturnValuePin(), 83);
    auto* Read = G.Array(TEXT("Array_Get"), G.Get(TEXT("FollowingNiagaraComponents"), APMPredictedActor::StaticClass(), Actor));
    G.Default(Read, TEXT("Index"), TEXT("0"));
    FGraphNodeCreator<UK2Node_BreakStruct> BreakCreator(*G.Graph);
    auto* Break = BreakCreator.CreateNode();
    Break->StructType = FFollowingNiagaraComponentInfo::StaticStruct();
    Break->NodePosX = G.X; Break->NodePosY = G.Y+180; G.X += 240;
    BreakCreator.Finalize();
    UEdGraphPin* StructInput = nullptr;
    for (auto* Pin : Break->Pins) if (Pin->Direction == EGPD_Input && Pin->PinType.PinCategory == UEdGraphSchema_K2::PC_Struct) StructInput = Pin;
    G.Link(G.Pin(Read, TEXT("Item")), StructInput);
    Exec = G.Guard(Exec, G.EqualObject(G.Pin(Break, TEXT("NiagaraComponent")), Component), 84);
    Exec = G.Guard(Exec, G.Pin(Break, TEXT("bManageLifeSpan")), 85);
    Exec = G.Increment(Exec, TEXT("SuccessCount"));
    Exec = G.Set(Exec, TEXT("LastResult"), nullptr, TEXT("1"));
    return G.Set(Exec, TEXT("LastSucceeded"), nullptr, TEXT("true"));
}
}

FString UOSPlusDebugAuthoringLibrary::CreatePracticeEffectsBridge()
{
    if (FPackageName::DoesPackageExist(PracticeEffects::PackagePath) || FindObject<UObject>(nullptr, PracticeEffects::ObjectPath))
        return TEXT("ERROR: Practice effects bridge already exists; inspect before replacing it");
    auto* Package = CreatePackage(PracticeEffects::PackagePath);
    auto* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, TEXT("ModActor"),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    if (!BP || !PracticeEffects::AddState(BP)) return TEXT("ERROR: Practice effects bridge/state creation failed");
    BP->BlueprintDescription = TEXT("DEV ONLY. Explicit local Practice following-effect adapter. No Tick or automatic effects. The game's local renderer and native managed array lifecycle own each effect. Lua supplies reviewed Strike/Volley orientation and scale; only scalar result/counters cross back.");

    UEdGraph *ConfigureGraph = nullptr, *StopGraph = nullptr, *RestoreGraph = nullptr;
    auto* Configure = PracticeEffects::Function(BP, PracticeEffects::ConfigureName, ConfigureGraph);
    auto* Stop = PracticeEffects::Function(BP, PracticeEffects::StopName, StopGraph);
    auto* Restore = PracticeEffects::Function(BP, PracticeEffects::RestoreName, RestoreGraph);
    if (!Configure || !Stop || !Restore) return TEXT("ERROR: effects function entries missing");
    Configure->CreateUserDefinedPin(TEXT("Controller"), PracticeEffects::ObjectType(APMPlayerControllerGame::StaticClass()), EGPD_Output);
    Restore->CreateUserDefinedPin(TEXT("Actor"), PracticeEffects::ObjectType(APMPredictedActor::StaticClass()), EGPD_Output);
    Restore->CreateUserDefinedPin(TEXT("PlayerState"), PracticeEffects::ObjectType(APMPlayerState::StaticClass()), EGPD_Output);
    FEdGraphPinType NameType; NameType.PinCategory = UEdGraphSchema_K2::PC_Name;
    Restore->CreateUserDefinedPin(TEXT("SystemId"), NameType, EGPD_Output);
    Restore->CreateUserDefinedPin(TEXT("InitialRotation"), PracticeEffects::StructType(TBaseStructure<FRotator>::Get()), EGPD_Output);
    Restore->CreateUserDefinedPin(TEXT("Scale"), PracticeEffects::StructType(TBaseStructure<FVector>::Get()), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);

    PracticeEffects::Builder C{BP, ConfigureGraph}; C.Self = C.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Exec = C.Set(Configure->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("EffectsActive"), nullptr, TEXT("false"));
    Exec = C.Set(Exec, TEXT("ConfiguredController"));
    Exec = C.Set(Exec, TEXT("LastSucceeded"), nullptr, TEXT("false"));
    auto* PC = Configure->FindPin(TEXT("Controller"));
    Exec = C.LocalContext(Exec, PC);
    Exec = C.Set(Exec, TEXT("ConfiguredController"), PC);
    Exec = C.Set(Exec, TEXT("EffectsActive"), nullptr, TEXT("true"));
    C.Return(C.Set(Exec, TEXT("LastResult"), nullptr, TEXT("0")));

    PracticeEffects::Builder S{BP, StopGraph}; S.Self = S.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    Exec = S.Set(Stop->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("EffectsActive"), nullptr, TEXT("false"));
    Exec = S.Set(Exec, TEXT("LastSucceeded"), nullptr, TEXT("false"));
    S.Return(S.Set(Exec, TEXT("ConfiguredController")));

    PracticeEffects::Builder G{BP, RestoreGraph}; G.Self = G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    Exec = G.Set(Restore->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("LastSucceeded"), nullptr, TEXT("false"));
    Exec = G.Guard(Exec, G.Get(TEXT("EffectsActive")), 10, false);
    PC = G.Get(TEXT("ConfiguredController"));
    Exec = G.LocalContext(Exec, PC);
    auto* Actor = Restore->FindPin(TEXT("Actor"));
    auto* PS = Restore->FindPin(TEXT("PlayerState"));
    auto* Id = Restore->FindPin(TEXT("SystemId"));
    auto* Rotation = Restore->FindPin(TEXT("InitialRotation"));
    auto* Scale = Restore->FindPin(TEXT("Scale"));
    Exec = G.Valid(Exec, Actor, 30); Exec = G.Valid(Exec, PS, 31);
    Exec = G.Guard(Exec, G.EqualObject(PS, G.Get(TEXT("PlayerState"), AController::StaticClass(), PC)), 32);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin(), 33);
    Exec = G.Guard(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin(), 34);
    auto* Pawn = G.CastObject(G.Call(AController::StaticClass(), TEXT("K2_GetPawn"), PC)->GetReturnValuePin(), APMCharacter::StaticClass());
    Exec = G.Valid(Exec, Pawn, 35);
    Exec = G.Guard(Exec, G.EqualObject(PS, G.Get(TEXT("PlayerState"), APawn::StaticClass(), Pawn)), 36);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Pawn)->GetReturnValuePin(), 37);
    Exec = G.Guard(Exec, G.Call(APawn::StaticClass(), TEXT("IsLocallyControlled"), Pawn)->GetReturnValuePin(), 38);
    Exec = G.Guard(Exec, G.Not(G.Call(APMCharacter::StaticClass(), TEXT("IsDead"), Pawn)->GetReturnValuePin()), 39);
    Exec = G.Guard(Exec, G.EqualObject(G.Call(AActor::StaticClass(), TEXT("GetOwner"), Actor)->GetReturnValuePin(), PS), 40);
    Exec = G.Guard(Exec, G.EqualObject(G.Call(AActor::StaticClass(), TEXT("GetInstigator"), Actor)->GetReturnValuePin(), Pawn), 41);
    Exec = G.Guard(Exec, G.EqualObject(G.Call(APMPredictedActor::StaticClass(), TEXT("GetInstigatorCharacter"), Actor)->GetReturnValuePin(), Pawn), 42);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Actor)->GetReturnValuePin(), 43);
    Exec = G.Guard(Exec, G.Not(G.Get(TEXT("bDisabledAndMarkedForDestruction"), APMPredictedActor::StaticClass(), Actor)), 44);
    Exec = G.Guard(Exec, G.Not(G.Call(AActor::StaticClass(), TEXT("IsActorBeingDestroyed"), Actor)->GetReturnValuePin()), 45);
    auto* Root = G.Call(AActor::StaticClass(), TEXT("K2_GetRootComponent"), Actor)->GetReturnValuePin();
    Exec = G.Valid(Exec, Root, 46);
    Exec = G.Guard(Exec, G.EqualObject(G.Call(UActorComponent::StaticClass(), TEXT("GetOwner"), Root)->GetReturnValuePin(), Actor), 47);
    auto* GS = G.CastObject(G.Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"))->GetReturnValuePin(), APMGameState::StaticClass());
    Exec = G.Valid(Exec, GS, 48);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), GS)->GetReturnValuePin(), 65);
    Exec = G.Guard(Exec, G.EqualObject(G.Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"), nullptr, Actor)->GetReturnValuePin(), GS), 49);
    auto* Keeper = G.Get(TEXT("NiagaraKeeper"), APMGameState::StaticClass(), GS);
    Exec = G.Valid(Exec, Keeper, 50);
    Exec = G.Guard(Exec, G.EqualObject(G.Call(AActor::StaticClass(), TEXT("GetOwner"), Keeper)->GetReturnValuePin(), GS), 51);
    Exec = G.Guard(Exec, G.EqualObject(G.Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"), nullptr, Keeper)->GetReturnValuePin(), GS), 52);
    auto* Attacher = G.Get(TEXT("AttacherComponent"), APMNiagaraKeeper::StaticClass(), Keeper);
    Exec = G.Valid(Exec, Attacher, 53);
    Exec = G.Guard(Exec, G.EqualObject(Attacher, G.Call(AActor::StaticClass(), TEXT("K2_GetRootComponent"), Keeper)->GetReturnValuePin()), 54);
    auto* ClassFn = G.Call(UGameplayStatics::StaticClass(), TEXT("GetObjectClass")); G.Link(Actor, G.Pin(ClassFn, TEXT("Object")));
    // Blueprint's class pin cannot connect to GetPathName's object-instance
    // pin even though UClass derives from UObject in C++. Preserve the exact
    // generated-class path with the stock class-path conversion instead.
    auto* ClassPath = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("GetSoftClassPath"));
    G.Link(ClassFn->GetReturnValuePin(), G.Pin(ClassPath, TEXT("Class")));
    auto* PathFn = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("BreakSoftClassPath"));
    G.Link(ClassPath->GetReturnValuePin(), G.Pin(PathFn, TEXT("InSoftClassPath")));
    auto* IsStrike = G.EqualName(Id, TEXT("Strike"));
    auto* IsVolley = G.EqualName(Id, TEXT("VolleyProjectile"));
    auto* StrikePair = G.Boolean(TEXT("BooleanAND"), IsStrike, G.EqualString(G.Pin(PathFn, TEXT("PathString")), PracticeEffects::StrikeClassPath));
    auto* VolleyPair = G.Boolean(TEXT("BooleanAND"), IsVolley, G.EqualString(G.Pin(PathFn, TEXT("PathString")), PracticeEffects::VolleyClassPath));
    Exec = G.Guard(Exec, PracticeEffects::AddRosterPairs(G, PracticeEffects::AddDubuPair(G,
        G.Boolean(TEXT("BooleanOR"), StrikePair, VolleyPair), Id, G.Pin(PathFn, TEXT("PathString"))),
        Id, G.Pin(PathFn, TEXT("PathString"))), 55);
    Exec = G.Empty(Exec, Actor, 2, false); // Native parent/child getters can both fire; never append duplicates.
    auto* Template = G.Call(APMCharacter::StaticClass(), TEXT("GetNiagaraTemplate"), Pawn); G.Link(Id, G.Pin(Template, TEXT("TemplateId")));
    Exec = G.Guard(Exec, Template->GetReturnValuePin(), 56);
    auto* ExpectedAsset = G.Pin(Template, TEXT("OutTemplate")); Exec = G.Valid(Exec, ExpectedAsset, 57);
    auto* Location = G.Call(AActor::StaticClass(), TEXT("K2_GetActorLocation"), Actor)->GetReturnValuePin();
    auto* SplitLocation = G.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakVector")); G.Link(Location, G.Pin(SplitLocation, TEXT("InVec")));
    auto* SplitScale = G.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakVector")); G.Link(Scale, G.Pin(SplitScale, TEXT("InVec")));
    for (const TCHAR* Axis : {TEXT("X"), TEXT("Y"), TEXT("Z")})
    {
        Exec = G.Finite(Exec, G.Pin(SplitLocation, Axis), 58);
        Exec = G.Finite(Exec, G.Pin(SplitScale, Axis), 59);
        Exec = G.Guard(Exec, G.Compare(G.Pin(SplitScale, Axis), TEXT("Greater_DoubleDouble"), TEXT("0")), 60);
    }
    auto* Uniform = G.Call(UKismetMathLibrary::StaticClass(), TEXT("Vector_IsUniform")); G.Link(Scale, G.Pin(Uniform, TEXT("A")));
    G.Default(Uniform, TEXT("Tolerance"), TEXT("0.000001")); Exec = G.Guard(Exec, Uniform->GetReturnValuePin(), 61);
    auto* UnitScale = G.Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_VectorVector")); G.Link(Scale, G.Pin(UnitScale, TEXT("A")));
    G.Default(UnitScale, TEXT("B"), TEXT("1.0,1.0,1.0"));
    Exec = G.Guard(Exec, G.Boolean(TEXT("BooleanOR"), IsStrike, UnitScale->GetReturnValuePin()), 62);
    auto* SplitRotation = G.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakRotator")); G.Link(Rotation, G.Pin(SplitRotation, TEXT("InRot")));
    for (const TCHAR* Axis : {TEXT("Roll"), TEXT("Pitch"), TEXT("Yaw")}) Exec = G.Finite(Exec, G.Pin(SplitRotation, Axis), 63);
    auto* SpawnRotation = G.Call(AActor::StaticClass(), TEXT("K2_GetActorRotation"), Actor)->GetReturnValuePin();
    auto* SplitSpawnRotation = G.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakRotator")); G.Link(SpawnRotation, G.Pin(SplitSpawnRotation, TEXT("InRot")));
    for (const TCHAR* Axis : {TEXT("Roll"), TEXT("Pitch"), TEXT("Yaw")}) Exec = G.Finite(Exec, G.Pin(SplitSpawnRotation, Axis), 66);
    auto* InitialLife = G.Get(TEXT("InitialLifeSpan"), AActor::StaticClass(), Actor);
    Exec = G.Finite(Exec, InitialLife, 64);
    auto* Life = G.Call(UKismetMathLibrary::StaticClass(), TEXT("SelectFloat"));
    G.Link(InitialLife, G.Pin(Life, TEXT("A"))); G.Default(Life, TEXT("B"), TEXT("1.0"));
    G.Link(G.Compare(InitialLife, TEXT("Greater_DoubleDouble"), TEXT("0")), G.Pin(Life, TEXT("bPickA")));
    Exec = G.Increment(Exec, TEXT("AttemptCount"));
    Exec = G.Set(Exec, TEXT("LastResult"), nullptr, TEXT("70"));
    auto* Renderer = G.Call(APMPlayerState::StaticClass(), TEXT("SpawnNiagaraSystemWithId_Implementation"), PS);
    G.Link(Id, G.Pin(Renderer, TEXT("SystemId"))); G.Link(Location, G.Pin(Renderer, TEXT("SpawnLocation")));
    G.Link(SpawnRotation, G.Pin(Renderer, TEXT("SpawnRotation")));
    G.Default(Renderer, TEXT("Scale"), TEXT("1.0,1.0,1.0"));
    // Preserve the native helper's sequence: renderer, initial rotation, managed
    // LifeSpan, native array registration, authored final scale. Zero tells the
    // reviewed local renderer to skip its optional lifetime-override write.
    G.Default(Renderer, TEXT("LifeTimeOverride"), TEXT("0.0"));
    G.Default(Renderer, TEXT("bAttachToPlayersCharacter"), TEXT("false"));
    G.Default(Renderer, TEXT("bApplyTeamColors"), TEXT("true"));
    G.Default(Renderer, TEXT("bAutoDestroy"), TEXT("false"));
    G.Default(Renderer, TEXT("bAutoActivate"), TEXT("true"));
    G.Default(Renderer, TEXT("bPreCullCheck"), TEXT("false"));
    Exec = G.Chain(Exec, Renderer);
    auto* Component = Renderer->GetReturnValuePin(); Exec = G.Valid(Exec, Component, 71);
    Exec = G.Guard(Exec, G.EqualObject(G.Call(UActorComponent::StaticClass(), TEXT("GetOwner"), Component)->GetReturnValuePin(), Keeper), 72);
    Exec = G.Guard(Exec, G.EqualObject(G.Call(UNiagaraComponent::StaticClass(), TEXT("GetAsset"), Component)->GetReturnValuePin(), ExpectedAsset), 73);
    Exec = G.Guard(Exec, G.EqualObject(G.Call(USceneComponent::StaticClass(), TEXT("GetAttachParent"), Component)->GetReturnValuePin(), Attacher), 74);
    Exec = G.Valid(Exec, Actor, 75);
    Exec = G.Guard(Exec, G.Not(G.Get(TEXT("bDisabledAndMarkedForDestruction"), APMPredictedActor::StaticClass(), Actor)), 76);
    Exec = G.Guard(Exec, G.Not(G.Call(AActor::StaticClass(), TEXT("IsActorBeingDestroyed"), Actor)->GetReturnValuePin()), 77);
    auto* SetRotation = G.Call(USceneComponent::StaticClass(), TEXT("K2_SetWorldRotation"), Component);
    G.Link(Rotation, G.Pin(SetRotation, TEXT("NewRotation"))); G.Default(SetRotation, TEXT("bSweep"), TEXT("false"));
    G.Default(SetRotation, TEXT("bTeleport"), TEXT("false")); Exec = G.Chain(Exec, SetRotation);
    auto* SetLife = G.Call(UNiagaraComponent::StaticClass(), TEXT("SetVariableFloat"), Component);
    G.Default(SetLife, TEXT("InVariableName"), TEXT("LifeSpan")); G.Link(Life->GetReturnValuePin(), G.Pin(SetLife, TEXT("InValue")));
    Exec = G.Chain(Exec, SetLife);
    Exec = PracticeEffects::AppendFollowing(G, Exec, Actor, Component);
    auto* SetScale = G.Call(USceneComponent::StaticClass(), TEXT("SetWorldScale3D"), Component);
    G.Link(Scale, G.Pin(SetScale, TEXT("NewScale"))); Exec = G.Chain(Exec, SetScale);
    G.Return(Exec);

    if (!C.OK || !S.OK || !G.OK) return TEXT("ERROR: Practice effects graph wiring: ") + C.Errors + S.Errors + G.Errors;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error) return TEXT("ERROR: Practice effects graph compilation failed");
    auto* CDO = Cast<AActor>(BP->GeneratedClass->GetDefaultObject());
    CDO->PrimaryActorTick.bCanEverTick = false;
    CDO->PrimaryActorTick.bStartWithTickEnabled = false;
    CDO->SetReplicates(false);
    FAssetRegistryModule::AssetCreated(BP); BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Package}, true)) return TEXT("ERROR: Practice effects bridge save failed");
    return TEXT("OK: created /Game/Mods/OSPlusDebugPracticeEffects/ModActor; default inactive; native managed lifecycle; no Niagara output to Lua; live parity untested");
}

FString UOSPlusDebugAuthoringLibrary::TestPracticeEffectsBridge()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticeEffects::ObjectPath);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!BP || !BP->GeneratedClass || !World) return TEXT("ERROR: effects Blueprint/editor world missing");
    auto* Configure = BP->GeneratedClass->FindFunctionByName(PracticeEffects::ConfigureName);
    auto* Stop = BP->GeneratedClass->FindFunctionByName(PracticeEffects::StopName);
    auto* Restore = BP->GeneratedClass->FindFunctionByName(PracticeEffects::RestoreName);
    auto* Active = FindFProperty<FBoolProperty>(BP->GeneratedClass, TEXT("EffectsActive"));
    auto* Success = FindFProperty<FBoolProperty>(BP->GeneratedClass, TEXT("LastSucceeded"));
    auto* Attempts = FindFProperty<FIntProperty>(BP->GeneratedClass, TEXT("AttemptCount"));
    auto* Result = FindFProperty<FIntProperty>(BP->GeneratedClass, TEXT("LastResult"));
    auto* Array = FindFProperty<FArrayProperty>(APMPredictedActor::StaticClass(), TEXT("FollowingNiagaraComponents"));
    auto* Inner = Array ? CastField<FStructProperty>(Array->Inner) : nullptr;
    if (!Configure || !Stop || !Restore || !Active || !Success || !Attempts || !Result || !Inner)
        return TEXT("ERROR: effects reflected contract incomplete");
    bool Passed = Inner->Struct == FFollowingNiagaraComponentInfo::StaticStruct()
        && Inner->ElementSize == 16 && Inner->Struct->GetMinAlignment() == 8;
    // Never construct native parameter buffers with hand-assumed FName/FVector
    // editor sizes. FStructOnScope initializes the reflected function's buffer.
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    if (!Actor) return TEXT("ERROR: transient effects actor unavailable");
    TGuardValue<bool> Guard(GAllowActorScriptExecutionInEditor, true);
    Passed &= !Active->GetPropertyValue_InContainer(Actor) && !Actor->IsActorTickEnabled();
    FStructOnScope RestoreParams(Restore);
    Actor->ProcessEvent(Restore, RestoreParams.GetStructMemory());
    Passed &= !Success->GetPropertyValue_InContainer(Actor) && Attempts->GetPropertyValue_InContainer(Actor) == 0
        && Result->GetPropertyValue_InContainer(Actor) == 10;
    FStructOnScope ConfigureParams(Configure);
    Actor->ProcessEvent(Configure, ConfigureParams.GetStructMemory());
    Passed &= !Active->GetPropertyValue_InContainer(Actor) && Attempts->GetPropertyValue_InContainer(Actor) == 0;
    Actor->ProcessEvent(Stop, nullptr); Actor->ProcessEvent(Stop, nullptr);
    Passed &= !Active->GetPropertyValue_InContainer(Actor) && !Actor->IsActorTickEnabled();
    World->DestroyActor(Actor);

    // Exercise the very same MakeStruct/Add/readback graph fragment on a
    // transient editor-only Blueprint. This fixture is not saved or cooked and
    // has no world-admission bypass in the delivered helper.
    auto* FixturePackage = CreatePackage(*FString::Printf(TEXT("/Temp/OSPlusEffectsArray_%s"), *FGuid::NewGuid().ToString(EGuidFormats::Digits)));
    FixturePackage->SetFlags(RF_Transient);
    auto* Fixture = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), FixturePackage, TEXT("ArrayFixture"),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    if (!Fixture || !PracticeEffects::AddState(Fixture)) return TEXT("ERROR: transient array fixture creation failed");
    UEdGraph* Graph = nullptr; auto* Entry = PracticeEffects::Function(Fixture, TEXT("CheckAppend"), Graph);
    if (!Entry) return TEXT("ERROR: transient array fixture function missing");
    Entry->CreateUserDefinedPin(TEXT("Actor"), PracticeEffects::ObjectType(APMPredictedActor::StaticClass()), EGPD_Output);
    Entry->CreateUserDefinedPin(TEXT("Component"), PracticeEffects::ObjectType(UNiagaraComponent::StaticClass()), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Fixture);
    PracticeEffects::Builder G{Fixture, Graph}; G.Self = G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Exec = G.Set(Entry->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("LastSucceeded"), nullptr, TEXT("false"));
    G.Return(PracticeEffects::AppendFollowing(G, Exec, Entry->FindPin(TEXT("Actor")), Entry->FindPin(TEXT("Component")), true));
    if (!G.OK) return TEXT("ERROR: transient typed-array graph wiring: ") + G.Errors;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Fixture); FKismetEditorUtilities::CompileBlueprint(Fixture);
    if (Fixture->Status == BS_Error) return TEXT("ERROR: transient typed-array graph compilation failed");
    auto* FixtureActor = World->SpawnActor<AActor>(Fixture->GeneratedClass, Spawn);
    auto* Target = World->SpawnActor<APMPredictedActor>(APMPredictedActor::StaticClass(), Spawn);
    if (!FixtureActor || !Target)
    {
        if (FixtureActor) World->DestroyActor(FixtureActor);
        if (Target) World->DestroyActor(Target);
        return TEXT("ERROR: transient typed-array actors unavailable");
    }
    auto* Component = NewObject<UNiagaraComponent>(Target, NAME_None, RF_Transient);
    auto* Append = FixtureActor->FindFunction(TEXT("CheckAppend"));
    auto* ActorParam = Append ? FindFProperty<FObjectPropertyBase>(Append, TEXT("Actor")) : nullptr;
    auto* ComponentParam = Append ? FindFProperty<FObjectPropertyBase>(Append, TEXT("Component")) : nullptr;
    auto* FixtureResult = FindFProperty<FIntProperty>(Fixture->GeneratedClass, TEXT("LastResult"));
    if (!Append || !ActorParam || !ComponentParam || !FixtureResult || !Component)
    {
        World->DestroyActor(FixtureActor); World->DestroyActor(Target);
        return TEXT("ERROR: transient typed-array reflected function incomplete");
    }
    FStructOnScope Params(Append);
    ActorParam->SetObjectPropertyValue_InContainer(Params.GetStructMemory(), Target);
    ComponentParam->SetObjectPropertyValue_InContainer(Params.GetStructMemory(), Component);
    FixtureActor->ProcessEvent(Append, Params.GetStructMemory());
    Passed &= Target->FollowingNiagaraComponents.Num() == 1;
    if (Target->FollowingNiagaraComponents.Num() == 1)
        Passed &= Target->FollowingNiagaraComponents[0].NiagaraComponent == Component && Target->FollowingNiagaraComponents[0].bManageLifeSpan;
    FixtureActor->ProcessEvent(Append, Params.GetStructMemory());
    Passed &= Target->FollowingNiagaraComponents.Num() == 1
        && FixtureResult->GetPropertyValue_InContainer(FixtureActor) == 2;
    Target->FollowingNiagaraComponents.Reset();
    World->DestroyActor(FixtureActor); World->DestroyActor(Target);
    FixturePackage->SetDirtyFlag(false);
    return Passed
        ? TEXT("PASS: inactive/null/repeat-stop guards and native typed managed-array append/readback/duplicate controls; synthetic editor test only, no renderer/lifetime/runtime parity claim")
        : TEXT("FAIL: effects admission or native typed-array control differed");
}

#include "OSPlusPracticeEffectsDubu.inl"
#include "OSPlusPracticeEffectsRetention.inl"
#include "OSPlusPracticeEffectsFollowingReceipt.inl"
#include "OSPlusPracticeVyceTargeting.inl"
#include "OSPlusPracticeProjectileCosmetics.inl"
#include "OSPlusPracticeSharedTargeting.inl"
#include "OSPlusPracticeTeamMaterials.inl"
#include "OSPlusPracticeProjectileMaterials.inl"
#include "OSPlusPracticeCharacterHit.inl"
#include "OSPlusPracticeEffectsBotFollowing.inl"
