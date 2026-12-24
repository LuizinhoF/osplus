#include "OSPlusPracticeTargetingAuthoringLibrary.h"
#include "PracticeTargetingSchema.h"
#include "K2Node_MakeMap.h"
#include "Materials/Material.h"
#include <limits>

namespace PracticeVyceTargeting
{
using PracticeEffects::Builder;
constexpr const TCHAR* Name=TEXT("OSPlus_RestoreVyceTargeting");
constexpr const TCHAR* Succeeded=TEXT("VyceTargetingSucceeded");
constexpr const TCHAR* Returns=TEXT("VyceTargetingReturns");
constexpr const TCHAR* Result=TEXT("VyceTargetingResult");
constexpr const TCHAR* ActorPath=TEXT("/Game/Prometheus/Characters/RockOni/Abilities/Secondary/Proj_Thunderstruck.Proj_Thunderstruck_C");
constexpr const TCHAR* MaterialPath=TEXT("/Game/Prometheus/Materials/Shared/M_Circle_TransparentIndicator.M_Circle_TransparentIndicator");

UEdGraphPin* Guard(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Condition,int32 Code)
{
    auto* B=G.Node<UK2Node_IfThenElse>();G.Link(Exec,B->GetExecPin());G.Link(Condition,B->GetConditionPin());
    G.Return(G.Set(B->GetElsePin(),Result,nullptr,*FString::FromInt(Code)));return B->GetThenPin();
}
UEdGraphPin* Valid(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Object,int32 Code)
{
    auto* C=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("IsValid"));G.Link(Object,G.Pin(C,TEXT("Object")));
    return Guard(G,Exec,C->GetReturnValuePin(),Code);
}
UEdGraphPin* Path(Builder& G,UEdGraphPin* Object)
{
    auto* C=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetPathName"));G.Link(Object,G.Pin(C,TEXT("Object")));return C->GetReturnValuePin();
}
UEdGraphPin* Finite(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Value,int32 Code)
{
    auto* Abs=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Abs"));G.Link(Value,G.Pin(Abs,TEXT("A")));
    return Guard(G,Exec,G.Compare(Abs->GetReturnValuePin(),TEXT("Less_DoubleDouble"),TEXT("1000000")),Code);
}
bool Build(UBlueprint* BP,FString& Error)
{
    FEdGraphPinType Bool;Bool.PinCategory=UEdGraphSchema_K2::PC_Boolean;
    FEdGraphPinType Int;Int.PinCategory=UEdGraphSchema_K2::PC_Int;
    FEdGraphPinType Float;Float.PinCategory=UEdGraphSchema_K2::PC_Real;Float.PinSubCategory=UEdGraphSchema_K2::PC_Float;
    if (!PracticeEffects::AddVariable(BP,Succeeded,Bool,TEXT("false"))
        || !PracticeEffects::AddVariable(BP,Returns,Int,TEXT("0")) || !PracticeEffects::AddVariable(BP,Result,Int,TEXT("0"))) return false;
    UEdGraph* Graph=nullptr;auto* E=PracticeEffects::Function(BP,Name,Graph);if (!E) return false;
    auto* Actor=E->CreateUserDefinedPin(TEXT("Actor"),PracticeEffects::ObjectType(APMPredictedActor::StaticClass()),EGPD_Output);
    auto* PS=E->CreateUserDefinedPin(TEXT("PlayerState"),PracticeEffects::ObjectType(APMPlayerState::StaticClass()),EGPD_Output);
    auto* Location=E->CreateUserDefinedPin(TEXT("SpawnLocation"),PracticeEffects::StructType(TBaseStructure<FVector>::Get()),EGPD_Output);
    auto* Size=E->CreateUserDefinedPin(TEXT("TargetingSize"),PracticeEffects::StructType(TBaseStructure<FVector>::Get()),EGPD_Output);
    auto* Life=E->CreateUserDefinedPin(TEXT("Lifetime"),Float,EGPD_Output);
    auto* Material=E->CreateUserDefinedPin(TEXT("SourceMaterial"),PracticeEffects::ObjectType(UMaterialInterface::StaticClass()),EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Builder G{BP,Graph};G.Self=G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Exec=G.Set(E->GetThenPin(),Succeeded,nullptr,TEXT("false"));Exec=G.Set(Exec,Result,nullptr,TEXT("0"));
    Exec=Guard(G,Exec,G.Get(TEXT("EffectsActive")),10);
    auto* PC=G.Get(TEXT("ConfiguredController"));Exec=Valid(G,Exec,PC,11);
    auto* Current=G.Call(UGameplayStatics::StaticClass(),TEXT("GetPlayerController"));G.Default(Current,TEXT("PlayerIndex"),TEXT("0"));
    Exec=Guard(G,Exec,G.EqualObject(PC,Current->GetReturnValuePin()),12);
    Exec=Guard(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),PC)->GetReturnValuePin(),13);
    Exec=Guard(G,Exec,G.Call(AController::StaticClass(),TEXT("IsLocalController"),PC)->GetReturnValuePin(),14);
    Exec=Guard(G,Exec,G.Call(APMPlayerControllerGame::StaticClass(),TEXT("IsInPracticeGameMode"),PC)->GetReturnValuePin(),15);
    Exec=Valid(G,Exec,Actor,20);Exec=Valid(G,Exec,PS,21);Exec=Valid(G,Exec,Material,22);
    auto* Class=G.Call(UGameplayStatics::StaticClass(),TEXT("GetObjectClass"));G.Link(Actor,G.Pin(Class,TEXT("Object")));
    auto* SoftClass=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetSoftClassPath"));G.Link(Class->GetReturnValuePin(),G.Pin(SoftClass,TEXT("Class")));
    auto* ClassPath=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("BreakSoftClassPath"));G.Link(SoftClass->GetReturnValuePin(),G.Pin(ClassPath,TEXT("InSoftClassPath")));
    Exec=Guard(G,Exec,G.EqualString(G.Pin(ClassPath,TEXT("PathString")),ActorPath),23);
    Exec=Guard(G,Exec,G.EqualString(Path(G,Material),MaterialPath),24);
    for (auto* A:{Actor,PS}) Exec=Guard(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),A)->GetReturnValuePin(),25);
    Exec=Guard(G,Exec,G.Not(G.Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),Actor)->GetReturnValuePin()),26);
    Exec=Guard(G,Exec,G.Not(G.Call(APlayerState::StaticClass(),TEXT("IsABot"),PS)->GetReturnValuePin()),27);
    Exec=Guard(G,Exec,G.EqualObject(PS,G.Call(APMPredictedActor::StaticClass(),TEXT("GetOwnerPlayerState"),Actor)->GetReturnValuePin()),28);
    auto* Pawn=G.Call(APMPredictedActor::StaticClass(),TEXT("GetInstigatorCharacter"),Actor)->GetReturnValuePin();Exec=Valid(G,Exec,Pawn,30);
    Exec=Guard(G,Exec,G.Call(APMCharacter::StaticClass(),TEXT("IsFullyInitialized"),Pawn)->GetReturnValuePin(),31);
    Exec=Guard(G,Exec,G.Not(G.Call(APMCharacter::StaticClass(),TEXT("IsDead"),Pawn)->GetReturnValuePin()),32);
    Exec=Guard(G,Exec,G.Not(G.Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),Pawn)->GetReturnValuePin()),33);
    Exec=Guard(G,Exec,G.EqualObject(PS,G.Get(TEXT("PlayerState"),APawn::StaticClass(),Pawn)),34);
    auto* PSPawn=G.Call(APlayerState::StaticClass(),TEXT("GetPawn"),PS);
    if (PSPawn->GetExecPin()) Exec=G.Chain(Exec,PSPawn);
    Exec=Guard(G,Exec,G.EqualObject(Pawn,PSPawn->GetReturnValuePin()),35);
    auto* TargetPC=G.Call(AActor::StaticClass(),TEXT("GetOwner"),PS)->GetReturnValuePin();Exec=Valid(G,Exec,TargetPC,36);
    Exec=Guard(G,Exec,G.EqualObject(TargetPC,G.Call(APawn::StaticClass(),TEXT("GetController"),Pawn)->GetReturnValuePin()),37);
    auto* Outer=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(G.Self,G.Pin(Outer,TEXT("Object")));
    for (auto* A:{Actor,PS,Pawn,PC})
    {
        auto* TheirOuter=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(A,G.Pin(TheirOuter,TEXT("Object")));
        Exec=Guard(G,Exec,G.EqualObject(Outer->GetReturnValuePin(),TheirOuter->GetReturnValuePin()),38);
    }
    for (auto* V:{Location,Size})
    {
        auto* Break=G.Call(UKismetMathLibrary::StaticClass(),TEXT("BreakVector"));G.Link(V,G.Pin(Break,TEXT("InVec")));
        for (const TCHAR* Axis:{TEXT("X"),TEXT("Y"),TEXT("Z")})
        {
            auto* Number=G.Pin(Break,Axis);Exec=Finite(G,Exec,Number,40);
            if (V==Size) Exec=Guard(G,Exec,G.Compare(Number,TEXT("Greater_DoubleDouble"),TEXT("0")),41);
        }
    }
    Exec=Finite(G,Exec,Life,42);Exec=Guard(G,Exec,G.Compare(Life,TEXT("Greater_DoubleDouble"),TEXT("0")),43);
    Exec=Guard(G,Exec,G.Compare(Life,TEXT("LessEqual_DoubleDouble"),TEXT("30")),44);
    auto* Color=G.Call(APMPlayerState::StaticClass(),TEXT("GetHitIndicatorColor"),PS);G.Default(Color,TEXT("HitIndicatorType"),TEXT("Hit"));
    FGraphNodeCreator<UK2Node_MakeStruct> MC(*Graph);auto* Make=MC.CreateNode();Make->StructType=FMaterialOverrideInfo::StaticStruct();MC.Finalize();
    G.Link(Material,G.Pin(Make,TEXT("Material")));
    auto* Map=G.Node<UK2Node_MakeMap>();G.Link(Map->GetOutputPin(),G.Pin(Make,TEXT("ColorParameters")));
    TArray<UEdGraphPin*> Keys,Values;Map->GetKeyAndValuePins(Keys,Values);
    if (Keys.Num()!=1 || Values.Num()!=1) {Error=TEXT("Typed map needs exactly one pair");return false;}
    GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*Keys[0],TEXT("Color"));G.Link(Color->GetReturnValuePin(),Values[0]);
    auto* Render=G.Call(UPMGameplayStatics::StaticClass(),TEXT("SpawnHitIndicator"));
    G.Pin(Render,UEdGraphSchema_K2::PN_Self)->DefaultObject=GetMutableDefault<UPMGameplayStatics>();
    G.Link(Location,G.Pin(Render,TEXT("SpawnLocation")));G.Link(Size,G.Pin(Render,TEXT("TargetingSize")));
    G.Link(Life,G.Pin(Render,TEXT("Lifetime")));G.Link(PS,G.Pin(Render,TEXT("OwnerPlayerState")));
    G.Link(Make->FindPin(TEXT("MaterialOverrideInfo")),G.Pin(Render,TEXT("MaterialOverrideInfo")));
    G.Default(Render,TEXT("SpawnRotation"),TEXT("0,0,0"));G.Default(Render,TEXT("TargetingShape"),TEXT("Circle"));
    G.Default(Render,TEXT("HitIndicatorType"),TEXT("Hit"));G.Default(Render,TEXT("IndicatorReplicationType"),TEXT("LocalOnly"));
    G.Default(Render,TEXT("bShouldAttachToInstigator"),TEXT("false"));G.Default(Render,TEXT("bShouldKeepTransform"),TEXT("false"));
    Exec=G.Chain(Exec,Render);Exec=G.Increment(Exec,Returns);Exec=G.Set(Exec,Succeeded,nullptr,TEXT("true"));Exec=G.Set(Exec,Result,nullptr,TEXT("1"));G.Return(Exec);
    Error=G.Errors;return G.OK;
}

bool Opcode(UBlueprint* BP)
{
    auto* F=BP->GeneratedClass->FindFunctionByName(Name);
    auto* Native=UPMGameplayStatics::StaticClass()->FindFunctionByName(TEXT("SpawnHitIndicator"));
    if (!F || !Native || Native->HasAnyFunctionFlags(FUNC_Static)) return false;
    int32 Matches=0;
    for (int32 I=1;I+int32(sizeof(Native))<=F->Script.Num();++I)
        if (FMemory::Memcmp(F->Script.GetData()+I,&Native,sizeof(Native))==0)
        { if (F->Script[I-1]!=EX_FinalFunction) return false;++Matches; }
    return Matches==1;
}

bool Controls(UBlueprint* BP,FString& Detail)
{
    auto* World=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    auto* F=BP&&BP->GeneratedClass?BP->GeneratedClass->FindFunctionByName(Name):nullptr;
    if (!World || !F || !Opcode(BP)) {Detail=TEXT("missing graph or ordinary native opcode");return false;}
    TGuardValue<bool> Script(GAllowActorScriptExecutionInEditor,true);
    FActorSpawnParameters Spawn;Spawn.ObjectFlags|=RF_Transient;
    auto* Helper=World->SpawnActor<AActor>(BP->GeneratedClass,Spawn);
    auto* Success=FindFProperty<FBoolProperty>(BP->GeneratedClass,Succeeded);
    auto* Calls=FindFProperty<FIntProperty>(BP->GeneratedClass,Returns);
    auto* Active=FindFProperty<FBoolProperty>(BP->GeneratedClass,TEXT("EffectsActive"));
    if (!Helper || !Success || !Calls || !Active) return false;
    FStructOnScope Args(F);UPMGameplayStatics::Capture={};Helper->ProcessEvent(F,Args.GetStructMemory());
    bool Passed=!Success->GetPropertyValue_InContainer(Helper) && Calls->GetPropertyValue_InContainer(Helper)==0 && UPMGameplayStatics::Capture.Calls==0;
    Active->SetPropertyValue_InContainer(Helper,true);Helper->ProcessEvent(F,Args.GetStructMemory());
    Passed&=!Success->GetPropertyValue_InContainer(Helper) && UPMGameplayStatics::Capture.Calls==0;
    World->DestroyActor(Helper);

    // Execute the exact saved render/data/validation tail in a transient copy.
    // Only environment/actor admission is bypassed here; full saved graph's
    // inactive/null checks above remain separate. Owning maps never enter Lua.
    auto* Package=CreatePackage(*FString::Printf(TEXT("/Temp/VyceTargeting_%s"),*FGuid::NewGuid().ToString(EGuidFormats::Digits)));
    Package->SetFlags(RF_Transient);auto* Copy=DuplicateObject<UBlueprint>(BP,Package,TEXT("Fixture"));
    UEdGraph* Graph=nullptr;for (const auto& G:Copy->FunctionGraphs) if (G->GetFName()==Name) Graph=G.Get();
    UK2Node_FunctionEntry* Entry=nullptr;UK2Node_IfThenElse* FirstScalar=nullptr;
    for (const auto& N:Graph->Nodes)
    {
        if (auto* E=Cast<UK2Node_FunctionEntry>(N.Get())) Entry=E;
        auto* Set=Cast<UK2Node_VariableSet>(N.Get());auto* P=Set?Set->FindPin(Result):nullptr;
        if (P && P->DefaultValue==TEXT("40") && !FirstScalar)
            FirstScalar=Cast<UK2Node_IfThenElse>(Set->GetExecPin()->LinkedTo[0]->GetOwningNode());
    }
    if (!Entry || !FirstScalar) return false;
    FirstScalar->GetExecPin()->BreakAllPinLinks();Entry->GetThenPin()->BreakAllPinLinks();
    GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Entry->GetThenPin(),FirstScalar->GetExecPin());
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Copy);FKismetEditorUtilities::CompileBlueprint(Copy);
    if (Copy->Status==BS_Error || !Opcode(Copy)) return false;
    Helper=World->SpawnActor<AActor>(Copy->GeneratedClass,Spawn);auto* PS=World->SpawnActor<APMPlayerState>(Spawn);
    auto* Material=NewObject<UMaterial>(GetTransientPackage());auto* Test=Helper->FindFunction(Name);FStructOnScope Params(Test);
    FindFProperty<FObjectPropertyBase>(Test,TEXT("PlayerState"))->SetObjectPropertyValue_InContainer(Params.GetStructMemory(),PS);
    FindFProperty<FObjectPropertyBase>(Test,TEXT("SourceMaterial"))->SetObjectPropertyValue_InContainer(Params.GetStructMemory(),Material);
    auto* L=FindFProperty<FStructProperty>(Test,TEXT("SpawnLocation"))->ContainerPtrToValuePtr<FVector>(Params.GetStructMemory());
    auto* S=FindFProperty<FStructProperty>(Test,TEXT("TargetingSize"))->ContainerPtrToValuePtr<FVector>(Params.GetStructMemory());
    auto* Life=FindFProperty<FFloatProperty>(Test,TEXT("Lifetime"));*L=FVector(50,60,72);*S=FVector(2,2,2);Life->SetPropertyValue_InContainer(Params.GetStructMemory(),0.75f);
    for (int32 I=0;I<3;++I)
    {
        UPMGameplayStatics::Capture={};Helper->ProcessEvent(Test,Params.GetStructMemory());const auto& C=UPMGameplayStatics::Capture;
        Passed&=C.Calls==1 && C.Location==*L && C.Size==*S && C.Rotation==FRotator::ZeroRotator && C.Lifetime==0.75f
            && C.Shape==ETargetingShape::Circle && C.Type==EHitIndicatorType::Hit && C.Replication==EHitIndicatorReplicationType::LocalOnly
            && C.Owner==PS && C.Material.Material==Material && C.Material.ColorParameters.Num()==1
            && C.Material.ColorParameters.FindRef(TEXT("Color")).Equals(FLinearColor(0.1f,0.3f,0.7f,0.9f))
            && C.Material.ScalarParameters.IsEmpty() && C.Material.VectorParameters.IsEmpty() && C.Material.TextureParameters.IsEmpty()
            && !C.Mesh && !C.Attach && !C.Keep;
    }
    for (float Value:{0.0f,-1.0f,31.0f,std::numeric_limits<float>::quiet_NaN()})
    {
        Life->SetPropertyValue_InContainer(Params.GetStructMemory(),Value);UPMGameplayStatics::Capture={};Helper->ProcessEvent(Test,Params.GetStructMemory());Passed&=UPMGameplayStatics::Capture.Calls==0;
    }
    Life->SetPropertyValue_InContainer(Params.GetStructMemory(),0.75f);S->X=0;UPMGameplayStatics::Capture={};Helper->ProcessEvent(Test,Params.GetStructMemory());Passed&=UPMGameplayStatics::Capture.Calls==0;
    *S=FVector(2);L->Y=std::numeric_limits<double>::infinity();UPMGameplayStatics::Capture={};Helper->ProcessEvent(Test,Params.GetStructMemory());Passed&=UPMGameplayStatics::Capture.Calls==0;
    UPMGameplayStatics::Capture={};World->DestroyActor(Helper);World->DestroyActor(PS);Package->SetDirtyFlag(false);
    Detail=Passed?TEXT("11 controls: full graph inactive/null; exact saved scalar/render tail repeated typed Color map + all flags, bad lifetime/size/location; ordinary FinalFunction verified"):TEXT("targeting control failed");return Passed;
}
}

FString UOSPlusPracticeTargetingAuthoringLibrary::UpgradePracticeVyceTargeting()
{
    using namespace PracticeVyceTargeting;using namespace PracticeEffectsDubu;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);
    if (!Source || !Party) return TEXT("FAIL: Effects assets missing");
    if (Source->GeneratedClass->FindFunctionByName(Name) && Party->GeneratedClass->FindFunctionByName(Name)) return TestPracticeVyceTargeting();
    if (Source->GetOutermost()->IsDirty() || Party->GetOutermost()->IsDirty()) return TEXT("FAIL: expected clean Effects assets");
    TSet<const UEdGraphPin*> Allowed;const auto BeforeS=Snapshot(Source,Allowed),BeforeP=Snapshot(Party,Allowed);
    for (auto* BP:{Source,Party})
    {
        if (BP->GeneratedClass->FindFunctionByName(Name)) return TEXT("FAIL: partial targeting upgrade");
        FString Error;if (!Build(BP,Error)) return TEXT("FAIL: targeting graph: ")+Error;
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if (BP->Status==BS_Error) return TEXT("FAIL: targeting compile; unsaved");
        FString Detail;if (!Controls(BP,Detail)) return TEXT("FAIL: ")+Detail;
    }
    for (const auto& Item:BeforeS) if (Snapshot(Source,Allowed).FindRef(Item.Key)!=Item.Value) return TEXT("FAIL: source baseline graph changed");
    for (const auto& Item:BeforeP) if (Snapshot(Party,Allowed).FindRef(Item.Key)!=Item.Value) return TEXT("FAIL: party baseline graph changed");
    Source->MarkPackageDirty();if (!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()},true)) return TEXT("FAIL: source save");
    const auto Hash=PartyPresentation::DiskHash(TEXT("/Game/Mods/OSPlusDebugPracticeEffects"));
    Party->GetOutermost()->GetMetaData()->SetValue(Party,TEXT("OSPlusSoloSourceSHA1"),*Hash);Party->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()},true)) return TEXT("FAIL: party save");
    return TestPracticeVyceTargeting();
}
FString UOSPlusPracticeTargetingAuthoringLibrary::TestPracticeVyceTargeting()
{
    FString Result;
    for (const TCHAR* Path:{PracticeEffects::ObjectPath,PracticeEffectsDubu::PartyPath})
    {
        auto* BP=LoadObject<UBlueprint>(nullptr,Path);FString Detail;
        if (!PracticeVyceTargeting::Controls(BP,Detail)) return TEXT("FAIL: ")+FString(Path)+TEXT(" ")+Detail;
        Result+=FString(Path)+TEXT(" ")+Detail+TEXT("; ");
    }
    return TEXT("PASS: ")+Result;
}
