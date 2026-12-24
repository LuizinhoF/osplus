#include "OSPlusSharedTargetingAuthoringLibrary.h"
#include "Kismet/BlueprintMapLibrary.h"
#include "Engine/Texture2D.h"
#include "Engine/StaticMesh.h"

// Editor-only graph construction. All emitted calls use shipping Engine or
// Prometheus functions; owning material maps stay inside the BP VM throughout.
namespace PracticeSharedTargeting
{
using PracticeEffects::Builder;
constexpr const TCHAR* Prefix=TEXT("OSPlus_SharedMarker");
constexpr const TCHAR* Open=TEXT("SharedMarkerOpen");
constexpr const TCHAR* Serial=TEXT("SharedMarkerSerial");
constexpr const TCHAR* Owner=TEXT("SharedMarkerOwner");
constexpr const TCHAR* Success=TEXT("SharedMarkerSucceeded");
constexpr const TCHAR* Result=TEXT("SharedMarkerResult");
constexpr const TCHAR* Returns=TEXT("SharedMarkerReturns");
constexpr const TCHAR* Maps[]={TEXT("SharedMarkerColors"),TEXT("SharedMarkerScalars"),TEXT("SharedMarkerVectors"),TEXT("SharedMarkerTextures")};
constexpr const TCHAR* AddSuffix[]={TEXT("AddColor"),TEXT("AddScalar"),TEXT("AddVector"),TEXT("AddTexture")};
FEdGraphPinType Simple(FName Category) { FEdGraphPinType T;T.PinCategory=Category;return T; }
FEdGraphPinType FloatType() {auto T=Simple(UEdGraphSchema_K2::PC_Real);T.PinSubCategory=UEdGraphSchema_K2::PC_Float;return T;}
FEdGraphPinType EnumType(UEnum* E) {auto T=Simple(UEdGraphSchema_K2::PC_Byte);T.PinSubCategoryObject=E;return T;}
FEdGraphPinType ValueType(int32 I)
{
    if (I==0) return PracticeEffects::StructType(TBaseStructure<FLinearColor>::Get());
    if (I==1) return FloatType();
    if (I==2) return PracticeEffects::StructType(TBaseStructure<FVector>::Get());
    return PracticeEffects::ObjectType(UTexture2D::StaticClass());
}
FEdGraphPinType MapType(int32 I)
{
    auto T=Simple(UEdGraphSchema_K2::PC_Name);T.ContainerType=EPinContainerType::Map;auto V=ValueType(I);
    T.PinValueType.TerminalCategory=V.PinCategory;T.PinValueType.TerminalSubCategory=V.PinSubCategory;
    T.PinValueType.TerminalSubCategoryObject=V.PinSubCategoryObject;return T;
}
UK2Node_CallFunction* MapCall(Builder& G,const TCHAR* Name,int32 I)
{
    auto* C=G.Call(UBlueprintMapLibrary::StaticClass(),Name);G.Link(G.Get(Maps[I]),G.Pin(C,TEXT("TargetMap")));return C;
}
UEdGraphPin* Clear(Builder& G,UEdGraphPin* Exec)
{
    Exec=G.Set(Exec,Open,nullptr,TEXT("false"));Exec=G.Set(Exec,Owner);
    for (int32 I=0;I<4;++I) Exec=G.Chain(Exec,MapCall(G,TEXT("Map_Clear"),I));return Exec;
}
UEdGraphPin* Guard(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Condition,int32 Code,const TCHAR* Comment=nullptr)
{
    auto* B=G.Node<UK2Node_IfThenElse>();if (Comment) B->NodeComment=Comment;
    G.Link(Exec,B->GetExecPin());G.Link(Condition,B->GetConditionPin());
    auto* Fail=Clear(G,B->GetElsePin());Fail=G.Set(Fail,Success,nullptr,TEXT("false"));
    G.Return(G.Set(Fail,Result,nullptr,*FString::FromInt(Code)));return B->GetThenPin();
}
UEdGraphPin* Valid(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Obj,int32 Code)
{
    auto* C=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("IsValid"));G.Link(Obj,G.Pin(C,TEXT("Object")));
    return Guard(G,Exec,C->GetReturnValuePin(),Code);
}
UEdGraphPin* Finite(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Value,int32 Code,const TCHAR* Comment=nullptr)
{
    auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Abs"));G.Link(Value,G.Pin(C,TEXT("A")));
    return Guard(G,Exec,G.Compare(C->GetReturnValuePin(),TEXT("Less_DoubleDouble"),TEXT("1000000")),Code,Comment);
}
UEdGraphPin* Finish(Builder& G,UEdGraphPin* Exec)
{
    Exec=G.Set(Exec,Success,nullptr,TEXT("true"));return G.Set(Exec,Result,nullptr,TEXT("1"));
}
UEdGraphPin* Token(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Input)
{
    Exec=G.Set(Exec,Success,nullptr,TEXT("false"));
    // A stale caller must never clear a newer transaction.
    auto* Eq=G.Call(UKismetMathLibrary::StaticClass(),TEXT("EqualEqual_IntInt"));G.Link(Input,G.Pin(Eq,TEXT("A")));G.Link(G.Get(Serial),G.Pin(Eq,TEXT("B")));
    auto* B=G.Node<UK2Node_IfThenElse>();G.Link(Exec,B->GetExecPin());G.Link(Eq->GetReturnValuePin(),B->GetConditionPin());
    G.Return(G.Set(B->GetElsePin(),Result,nullptr,TEXT("2")));return B->GetThenPin();
}
UEdGraphPin* Admission(Builder& G,UEdGraphPin* Exec,UEdGraphPin* PS)
{
    Exec=Guard(G,Exec,G.Get(TEXT("EffectsActive")),100,TEXT("SHARED_MARKER_ADMISSION_START"));
    auto* PC=G.Get(TEXT("ConfiguredController"));Exec=Valid(G,Exec,PC,101);Exec=Valid(G,Exec,PS,102);
    auto* Current=G.Call(UGameplayStatics::StaticClass(),TEXT("GetPlayerController"));G.Default(Current,TEXT("PlayerIndex"),TEXT("0"));
    Exec=Guard(G,Exec,G.EqualObject(PC,Current->GetReturnValuePin()),103);
    Exec=Guard(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),PC)->GetReturnValuePin(),104);
    Exec=Guard(G,Exec,G.Call(AController::StaticClass(),TEXT("IsLocalController"),PC)->GetReturnValuePin(),105);
    Exec=Guard(G,Exec,G.Call(APMPlayerControllerGame::StaticClass(),TEXT("IsInPracticeGameMode"),PC)->GetReturnValuePin(),106);
    Exec=Guard(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),PS)->GetReturnValuePin(),107);
    Exec=Guard(G,Exec,G.Call(APMPlayerState::StaticClass(),TEXT("IsLocalPlayer"),PS)->GetReturnValuePin(),108);
    Exec=Guard(G,Exec,G.Not(G.Call(APlayerState::StaticClass(),TEXT("IsABot"),PS)->GetReturnValuePin()),109);
    Exec=Guard(G,Exec,G.EqualObject(PS,G.Get(TEXT("PlayerState"),AController::StaticClass(),PC)),110);
    Exec=Guard(G,Exec,G.EqualObject(PC,G.Call(AActor::StaticClass(),TEXT("GetOwner"),PS)->GetReturnValuePin()),111);
    auto* Pawn=G.Call(APlayerState::StaticClass(),TEXT("GetPawn"),PS);if (Pawn->GetExecPin()) Exec=G.Chain(Exec,Pawn);
    auto* Character=G.CastObject(Pawn->GetReturnValuePin(),APMCharacter::StaticClass());Exec=Valid(G,Exec,Character,112);
    Exec=Guard(G,Exec,G.Call(APMCharacter::StaticClass(),TEXT("IsFullyInitialized"),Character)->GetReturnValuePin(),113);
    Exec=Guard(G,Exec,G.Not(G.Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),Character)->GetReturnValuePin()),114);
    Exec=Guard(G,Exec,G.EqualObject(PS,G.Get(TEXT("PlayerState"),APawn::StaticClass(),Character)),115);
    Exec=Guard(G,Exec,G.EqualObject(PC,G.Call(APawn::StaticClass(),TEXT("GetController"),Character)->GetReturnValuePin()),116);
    auto* Outer=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(G.Self,G.Pin(Outer,TEXT("Object")));
    for (auto* A:{PS,PC,Character})
    {
        auto* Their=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(A,G.Pin(Their,TEXT("Object")));
        Exec=Guard(G,Exec,G.EqualObject(Outer->GetReturnValuePin(),Their->GetReturnValuePin()),117);
    }
    return Exec;
}
bool BuildBegin(UBlueprint* BP,FString& Error)
{
    UEdGraph* Graph=nullptr;auto* E=PracticeEffects::Function(BP,TEXT("OSPlus_SharedMarkerBegin"),Graph);
    auto* PS=E->CreateUserDefinedPin(TEXT("PlayerState"),PracticeEffects::ObjectType(APMPlayerState::StaticClass()),EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);Builder G{BP,Graph};G.Self=G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Exec=Clear(G,G.Set(E->GetThenPin(),Success,nullptr,TEXT("false")));
    // Wrap before overflow; the immediately previous token is invalidated even
    // when new admission fails. No asynchronous work or timer holds tokens.
    auto* B=G.Node<UK2Node_IfThenElse>();G.Link(Exec,B->GetExecPin());G.Link(G.Compare(G.Get(Serial),TEXT("GreaterEqual_IntInt"),TEXT("2000000000")),B->GetConditionPin());
    auto* Reset=G.Set(B->GetThenPin(),Serial,nullptr,TEXT("0"));auto* Inc=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Link(G.Get(Serial),G.Pin(Inc,TEXT("A")));G.Default(Inc,TEXT("B"),TEXT("1"));
    auto* Set=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,G.Y),Graph,Serial,BP->SkeletonGeneratedClass);
    G.Link(Reset,Set->GetExecPin());G.Link(B->GetElsePin(),Set->GetExecPin());G.Link(Inc->GetReturnValuePin(),G.Pin(Set,Serial));
    Exec=Admission(G,Set->GetThenPin(),PS);Exec=G.Set(Exec,Owner,PS);Exec=G.Set(Exec,Open,nullptr,TEXT("true"));G.Return(Finish(G,Exec));Error+=G.Errors;return G.OK;
}
bool BuildAdd(UBlueprint* BP,int32 I,FString& Error)
{
    UEdGraph* Graph=nullptr;auto* E=PracticeEffects::Function(BP,*(FString(Prefix)+AddSuffix[I]),Graph);
    auto* S=E->CreateUserDefinedPin(TEXT("Serial"),Simple(UEdGraphSchema_K2::PC_Int),EGPD_Output);
    auto* Key=E->CreateUserDefinedPin(TEXT("Key"),Simple(UEdGraphSchema_K2::PC_Name),EGPD_Output);
    auto* Value=E->CreateUserDefinedPin(TEXT("Value"),ValueType(I),EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);Builder G{BP,Graph};G.Self=G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Exec=Guard(G,Token(G,E->GetThenPin(),S),G.Get(Open),3);
    Exec=Guard(G,Exec,G.Get(TEXT("EffectsActive")),4);
    Exec=Guard(G,Exec,G.Compare(MapCall(G,TEXT("Map_Length"),I)->GetReturnValuePin(),TEXT("Less_IntInt"),TEXT("64")),5);
    if (I==1) Exec=Finite(G,Exec,Value,6);
    if (I==0 || I==2)
    {
        auto* C=G.Call(UKismetMathLibrary::StaticClass(),I==0?TEXT("BreakColor"):TEXT("BreakVector"));G.Link(Value,G.Pin(C,I==0?TEXT("InColor"):TEXT("InVec")));
        const TArray<FString> Axes=I==0?TArray<FString>{TEXT("R"),TEXT("G"),TEXT("B"),TEXT("A")}:TArray<FString>{TEXT("X"),TEXT("Y"),TEXT("Z")};
        for (const auto& Axis:Axes) Exec=Finite(G,Exec,G.Pin(C,*Axis),6);
    }
    auto* Add=MapCall(G,TEXT("Map_Add"),I);G.Link(Key,G.Pin(Add,TEXT("Key")));G.Link(Value,G.Pin(Add,TEXT("Value")));
    Exec=G.Chain(Exec,Add);G.Return(Finish(G,Exec));Error+=G.Errors;return G.OK;
}
UEdGraphPin* LocalGet(Builder& G,const FBPVariableDescription& V)
{
    FGraphNodeCreator<UK2Node_VariableGet> C(*G.Graph);auto* N=C.CreateNode();N->VariableReference.SetLocalMember(V.VarName,G.Graph->GetName(),V.VarGuid);C.Finalize();return N->GetValuePin();
}
bool BuildCommit(UBlueprint* BP,FString& Error)
{
    UEdGraph* Graph=nullptr;auto* E=PracticeEffects::Function(BP,TEXT("OSPlus_SharedMarkerCommit"),Graph);
    auto Add=[&](const TCHAR* N,const FEdGraphPinType& T){return E->CreateUserDefinedPin(N,T,EGPD_Output);};
    auto* S=Add(TEXT("Serial"),Simple(UEdGraphSchema_K2::PC_Int));
    auto* Location=Add(TEXT("SpawnLocation"),PracticeEffects::StructType(TBaseStructure<FVector>::Get()));
    auto* Rotation=Add(TEXT("SpawnRotation"),PracticeEffects::StructType(TBaseStructure<FRotator>::Get()));
    auto* Shape=Add(TEXT("TargetingShape"),EnumType(StaticEnum<ETargetingShape>()));
    auto* Size=Add(TEXT("TargetingSize"),PracticeEffects::StructType(TBaseStructure<FVector>::Get()));
    auto* Life=Add(TEXT("Lifetime"),FloatType());auto* Hit=Add(TEXT("HitIndicatorType"),EnumType(StaticEnum<EHitIndicatorType>()));
    auto* Material=Add(TEXT("SourceMaterial"),PracticeEffects::ObjectType(UMaterialInterface::StaticClass()));
    auto* PS=Add(TEXT("OwnerPlayerState"),PracticeEffects::ObjectType(APMPlayerState::StaticClass()));
    auto* Mesh=Add(TEXT("MeshOverride"),PracticeEffects::ObjectType(UStaticMesh::StaticClass()));
    auto* Attach=Add(TEXT("bShouldAttachToInstigator"),Simple(UEdGraphSchema_K2::PC_Boolean));
    auto* Keep=Add(TEXT("bShouldKeepTransform"),Simple(UEdGraphSchema_K2::PC_Boolean));
    FBPVariableDescription Local;Local.VarName=TEXT("MaterialSnapshot");Local.VarGuid=FGuid::NewGuid();Local.VarType=PracticeEffects::StructType(FMaterialOverrideInfo::StaticStruct());Local.PropertyFlags=CPF_BlueprintVisible;E->LocalVariables.Add(Local);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);Builder G{BP,Graph};G.Self=G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Exec=Guard(G,Token(G,E->GetThenPin(),S),G.Get(Open),3);Exec=Guard(G,Exec,G.EqualObject(PS,G.Get(Owner)),7);Exec=Admission(G,Exec,PS);
    Exec=Finite(G,Exec,Life,40,TEXT("SHARED_MARKER_SCALAR_START"));
    for (auto* V:{Location,Size,Rotation})
    {
        const bool Rot=V==Rotation;auto* C=G.Call(UKismetMathLibrary::StaticClass(),Rot?TEXT("BreakRotator"):TEXT("BreakVector"));G.Link(V,G.Pin(C,Rot?TEXT("InRot"):TEXT("InVec")));
        const TArray<FString> Axes=Rot?TArray<FString>{TEXT("Roll"),TEXT("Pitch"),TEXT("Yaw")}:TArray<FString>{TEXT("X"),TEXT("Y"),TEXT("Z")};
        for (const auto& Axis:Axes) Exec=Finite(G,Exec,G.Pin(C,*Axis),41);
    }
    for (auto* V:{Shape,Hit}) Exec=Guard(G,Exec,G.Compare(V,TEXT("LessEqual_ByteByte"),TEXT("2")),42);
    FGraphNodeCreator<UK2Node_MakeStruct> MC(*Graph);auto* Make=MC.CreateNode();Make->StructType=FMaterialOverrideInfo::StaticStruct();MC.Finalize();
    G.Link(Material,G.Pin(Make,TEXT("Material")));const TCHAR* Fields[]={TEXT("ColorParameters"),TEXT("ScalarParameters"),TEXT("VectorParameters"),TEXT("TextureParameters")};
    for (int32 I=0;I<4;++I) G.Link(G.Get(Maps[I]),G.Pin(Make,Fields[I]));
    FGraphNodeCreator<UK2Node_VariableSet> SC(*Graph);auto* Save=SC.CreateNode();Save->VariableReference.SetLocalMember(Local.VarName,Graph->GetName(),Local.VarGuid);SC.Finalize();
    G.Link(Exec,Save->GetExecPin());G.Link(G.Pin(Make,TEXT("MaterialOverrideInfo")),G.Pin(Save,Local.VarName));
    // Copy into a native local before clearing every retained staging entry.
    // Any nested hook now sees a closed transaction and cannot emit it twice.
    Exec=Clear(G,Save->GetThenPin());
    auto* Render=G.Call(UPMGameplayStatics::StaticClass(),TEXT("SpawnHitIndicator"));G.Pin(Render,UEdGraphSchema_K2::PN_Self)->DefaultObject=GetMutableDefault<UPMGameplayStatics>();
    G.Link(Location,G.Pin(Render,TEXT("SpawnLocation")));G.Link(Rotation,G.Pin(Render,TEXT("SpawnRotation")));G.Link(Shape,G.Pin(Render,TEXT("TargetingShape")));
    G.Link(Size,G.Pin(Render,TEXT("TargetingSize")));G.Link(Life,G.Pin(Render,TEXT("Lifetime")));G.Link(Hit,G.Pin(Render,TEXT("HitIndicatorType")));
    G.Link(LocalGet(G,Local),G.Pin(Render,TEXT("MaterialOverrideInfo")));G.Link(PS,G.Pin(Render,TEXT("OwnerPlayerState")));G.Link(Mesh,G.Pin(Render,TEXT("MeshOverride")));
    G.Link(Attach,G.Pin(Render,TEXT("bShouldAttachToInstigator")));G.Link(Keep,G.Pin(Render,TEXT("bShouldKeepTransform")));G.Default(Render,TEXT("IndicatorReplicationType"),TEXT("LocalOnly"));
    Exec=G.Chain(Exec,Render);Exec=G.Increment(Exec,Returns);G.Return(Finish(G,Exec));Error+=G.Errors;return G.OK;
}
bool Build(UBlueprint* BP,FString& Error)
{
    if (!PracticeEffects::AddVariable(BP,Open,Simple(UEdGraphSchema_K2::PC_Boolean),TEXT("false"))
        || !PracticeEffects::AddVariable(BP,Success,Simple(UEdGraphSchema_K2::PC_Boolean),TEXT("false"))
        || !PracticeEffects::AddVariable(BP,Serial,Simple(UEdGraphSchema_K2::PC_Int),TEXT("0"))
        || !PracticeEffects::AddVariable(BP,Result,Simple(UEdGraphSchema_K2::PC_Int),TEXT("0"))
        || !PracticeEffects::AddVariable(BP,Returns,Simple(UEdGraphSchema_K2::PC_Int),TEXT("0"))
        || !PracticeEffects::AddVariable(BP,Owner,PracticeEffects::ObjectType(APMPlayerState::StaticClass()))) return false;
    for (int32 I=0;I<4;++I) if (!PracticeEffects::AddVariable(BP,Maps[I],MapType(I))) return false;
    if (!BuildBegin(BP,Error)) return false;for (int32 I=0;I<4;++I) if (!BuildAdd(BP,I,Error)) return false;
    if (!BuildCommit(BP,Error)) return false;
    UEdGraph* Graph=nullptr;auto* E=PracticeEffects::Function(BP,TEXT("OSPlus_SharedMarkerAbort"),Graph);
    auto* S=E->CreateUserDefinedPin(TEXT("Serial"),Simple(UEdGraphSchema_K2::PC_Int),EGPD_Output);FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Builder G{BP,Graph};G.Self=G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    G.Return(Finish(G,Clear(G,Token(G,E->GetThenPin(),S))));Error+=G.Errors;return G.OK;
}
bool Opcode(UBlueprint* BP)
{
    auto* F=BP->GeneratedClass->FindFunctionByName(TEXT("OSPlus_SharedMarkerCommit"));
    auto* Native=UPMGameplayStatics::StaticClass()->FindFunctionByName(TEXT("SpawnHitIndicator"));if (!F || !Native || Native->HasAnyFunctionFlags(FUNC_Static)) return false;
    int32 Count=0;for (int32 I=1;I+int32(sizeof(Native))<=F->Script.Num();++I) if (FMemory::Memcmp(F->Script.GetData()+I,&Native,sizeof(Native))==0)
        {if (F->Script[I-1]!=EX_FinalFunction) return false;++Count;}return Count==1;
}
bool Controls(UBlueprint* BP,FString& Detail);
}

namespace PracticeSharedTargeting
{
bool Controls(UBlueprint* BP,FString& Detail)
{
    auto* World=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    if (!World || !BP || !BP->GeneratedClass || !Opcode(BP)) {Detail=TEXT("world or opcode unavailable");return false;}
    TGuardValue<bool> Script(GAllowActorScriptExecutionInEditor,true);FActorSpawnParameters Spawn;Spawn.ObjectFlags|=RF_Transient;
    auto* Helper=World->SpawnActor<AActor>(BP->GeneratedClass,Spawn);auto* PS=World->SpawnActor<APMPlayerState>(Spawn);
    if (!Helper || !PS) return false;
    int32 Cases=0;bool Passed=true;FString Failures;
    auto Check=[&](bool Condition,const TCHAR* Label){++Cases;if (!Condition){Passed=false;Failures+=FString(Label)+TEXT("; ");}};
    auto SetBool=[&](const TCHAR* Name,bool Value){FindFProperty<FBoolProperty>(Helper->GetClass(),Name)->SetPropertyValue_InContainer(Helper,Value);};
    auto GetBool=[&](const TCHAR* Name){return FindFProperty<FBoolProperty>(Helper->GetClass(),Name)->GetPropertyValue_InContainer(Helper);};
    auto SetInt=[&](const TCHAR* Name,int32 Value){FindFProperty<FIntProperty>(Helper->GetClass(),Name)->SetPropertyValue_InContainer(Helper,Value);};
    auto GetInt=[&](const TCHAR* Name){return FindFProperty<FIntProperty>(Helper->GetClass(),Name)->GetPropertyValue_InContainer(Helper);};
    auto SetOwner=[&](APMPlayerState* Value){FindFProperty<FObjectPropertyBase>(Helper->GetClass(),Owner)->SetObjectPropertyValue_InContainer(Helper,Value);};
    auto MapCount=[&](int32 I){auto* P=FindFProperty<FMapProperty>(Helper->GetClass(),Maps[I]);FScriptMapHelper M(P,P->ContainerPtrToValuePtr<void>(Helper));return M.Num();};
    auto Empty=[&](){return !GetBool(Open) && MapCount(0)==0 && MapCount(1)==0 && MapCount(2)==0 && MapCount(3)==0
        && !FindFProperty<FObjectPropertyBase>(Helper->GetClass(),Owner)->GetObjectPropertyValue_InContainer(Helper);};
    auto Seed=[&](int32 Value){SetInt(Serial,Value);SetBool(Open,true);SetBool(TEXT("EffectsActive"),true);SetOwner(PS);};
    auto* Begin=Helper->FindFunction(TEXT("OSPlus_SharedMarkerBegin"));FStructOnScope BArgs(Begin);
    FindFProperty<FObjectPropertyBase>(Begin,TEXT("PlayerState"))->SetObjectPropertyValue_InContainer(BArgs.GetStructMemory(),PS);
    UPMGameplayStatics::Capture={};Helper->ProcessEvent(Begin,BArgs.GetStructMemory());
    Check(!GetBool(Success) && Empty() && GetInt(Serial)==1 && UPMGameplayStatics::Capture.Calls==0,TEXT("inactive Begin rejects and invalidates token"));
    SetBool(TEXT("EffectsActive"),true);Helper->ProcessEvent(Begin,BArgs.GetStructMemory());
    Check(!GetBool(Success) && Empty() && GetInt(Serial)==2 && UPMGameplayStatics::Capture.Calls==0,TEXT("missing PC rejects"));
    World->DestroyActor(Helper);

    // Preserve token/owner/scalar/map controls; bypass only scene admission in
    // a transient copy so the exact compiled transaction can run in Editor.
    auto* Package=CreatePackage(*FString::Printf(TEXT("/Temp/SharedMarker_%s"),*FGuid::NewGuid().ToString(EGuidFormats::Digits)));Package->SetFlags(RF_Transient);
    auto* Copy=DuplicateObject<UBlueprint>(BP,Package,TEXT("Fixture"));UEdGraph* Graph=nullptr;
    for (const auto& G:Copy->FunctionGraphs) if (G->GetFName()==TEXT("OSPlus_SharedMarkerCommit")) Graph=G.Get();
    UK2Node_IfThenElse* AdmissionStart=nullptr;UK2Node_IfThenElse* ScalarStart=nullptr;
    for (const auto& N:Graph->Nodes) if (auto* B=Cast<UK2Node_IfThenElse>(N.Get()))
    {
        if (B->NodeComment==TEXT("SHARED_MARKER_ADMISSION_START")) AdmissionStart=B;
        if (B->NodeComment==TEXT("SHARED_MARKER_SCALAR_START")) ScalarStart=B;
    }
    if (!AdmissionStart || !ScalarStart || AdmissionStart->GetExecPin()->LinkedTo.Num()!=1) {Detail=TEXT("control boundary missing");World->DestroyActor(PS);return false;}
    auto* Pre=AdmissionStart->GetExecPin()->LinkedTo[0];AdmissionStart->GetExecPin()->BreakAllPinLinks();ScalarStart->GetExecPin()->BreakAllPinLinks();
    GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Pre,ScalarStart->GetExecPin());FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Copy);FKismetEditorUtilities::CompileBlueprint(Copy);
    if (Copy->Status==BS_Error || !Opcode(Copy)) {Detail=TEXT("transaction control compile failed");World->DestroyActor(PS);return false;}
    Helper=World->SpawnActor<AActor>(Copy->GeneratedClass,Spawn);auto* Material=NewObject<UMaterial>();auto* Texture=NewObject<UTexture2D>();auto* Mesh=NewObject<UStaticMesh>();
    auto Add=[&](int32 I,int32 TokenValue,FName Key,const void* Value)
    {
        auto* F=Helper->FindFunction(*(FString(Prefix)+AddSuffix[I]));FStructOnScope P(F);
        FindFProperty<FIntProperty>(F,TEXT("Serial"))->SetPropertyValue_InContainer(P.GetStructMemory(),TokenValue);
        FindFProperty<FNameProperty>(F,TEXT("Key"))->SetPropertyValue_InContainer(P.GetStructMemory(),Key);
        auto* V=FindFProperty<FProperty>(F,TEXT("Value"));V->CopyCompleteValue(V->ContainerPtrToValuePtr<void>(P.GetStructMemory()),Value);Helper->ProcessEvent(F,P.GetStructMemory());
    };
    auto Abort=[&](int32 Value){auto* F=Helper->FindFunction(TEXT("OSPlus_SharedMarkerAbort"));FStructOnScope P(F);FindFProperty<FIntProperty>(F,TEXT("Serial"))->SetPropertyValue_InContainer(P.GetStructMemory(),Value);Helper->ProcessEvent(F,P.GetStructMemory());};
    auto* Commit=Helper->FindFunction(TEXT("OSPlus_SharedMarkerCommit"));FStructOnScope Args(Commit);auto* Params=Args.GetStructMemory();
    auto SetParamInt=[&](const TCHAR* N,int32 V){FindFProperty<FIntProperty>(Commit,N)->SetPropertyValue_InContainer(Params,V);};
    auto SetParamObject=[&](const TCHAR* N,UObject* V){FindFProperty<FObjectPropertyBase>(Commit,N)->SetObjectPropertyValue_InContainer(Params,V);};
    auto SetParamEnum=[&](const TCHAR* N,uint8 V){auto* P=FindFProperty<FEnumProperty>(Commit,N);if(P) P->GetUnderlyingProperty()->SetIntPropertyValue(P->ContainerPtrToValuePtr<void>(Params),uint64(V));else FindFProperty<FByteProperty>(Commit,N)->SetPropertyValue_InContainer(Params,V);};
    auto* Location=FindFProperty<FStructProperty>(Commit,TEXT("SpawnLocation"))->ContainerPtrToValuePtr<FVector>(Params);
    auto* Rotation=FindFProperty<FStructProperty>(Commit,TEXT("SpawnRotation"))->ContainerPtrToValuePtr<FRotator>(Params);
    auto* Size=FindFProperty<FStructProperty>(Commit,TEXT("TargetingSize"))->ContainerPtrToValuePtr<FVector>(Params);
    auto* Life=FindFProperty<FFloatProperty>(Commit,TEXT("Lifetime"));
    *Location=FVector(25,-60,2);*Rotation=FRotator(15,45,90);*Size=FVector(0,-1,2);Life->SetPropertyValue_InContainer(Params,-1);
    SetParamObject(TEXT("SourceMaterial"),Material);SetParamObject(TEXT("OwnerPlayerState"),PS);SetParamObject(TEXT("MeshOverride"),Mesh);
    FindFProperty<FBoolProperty>(Commit,TEXT("bShouldAttachToInstigator"))->SetPropertyValue_InContainer(Params,true);
    FindFProperty<FBoolProperty>(Commit,TEXT("bShouldKeepTransform"))->SetPropertyValue_InContainer(Params,true);
    SetParamEnum(TEXT("TargetingShape"),2);SetParamEnum(TEXT("HitIndicatorType"),2);
    for (int32 Repeat=0;Repeat<3;++Repeat)
    {
        const int32 T=100+Repeat;Seed(T);SetParamInt(TEXT("Serial"),T);
        const FLinearColor Color(0.2f,0.4f,0.6f,0.8f);const FVector Vector(1,2,3);float Scalar=7.5f+Repeat;
        Add(0,T,TEXT("UnusualTint"),&Color);Check(GetBool(Success)&&MapCount(0)==1,TEXT("add color"));
        Add(1,T,TEXT("RadiusScale"),&Scalar);Check(GetBool(Success)&&MapCount(1)==1,TEXT("add scalar"));
        Add(2,T,TEXT("AuthoredDirection"),&Vector);Check(GetBool(Success)&&MapCount(2)==1,TEXT("add vector"));
        Add(3,T,TEXT("AuthoredTexture"),&Texture);Check(GetBool(Success)&&MapCount(3)==1,TEXT("add texture"));
        UPMGameplayStatics::Capture={};Helper->ProcessEvent(Commit,Params);const auto& C=UPMGameplayStatics::Capture;
        Check(GetBool(Success)&&Empty()&&C.Calls==1&&C.Location==*Location&&C.Rotation==*Rotation&&C.Size==*Size&&C.Lifetime==-1
            &&C.Shape==ETargetingShape::Arc&&C.Type==EHitIndicatorType::AllyOnly&&C.Owner==PS&&C.Mesh==Mesh&&C.Attach&&C.Keep
            &&C.Replication==EHitIndicatorReplicationType::LocalOnly&&C.Material.Material==Material
            &&C.Material.ColorParameters.Num()==1&&C.Material.ColorParameters.FindRef(TEXT("UnusualTint"))==Color
            &&C.Material.ScalarParameters.Num()==1&&C.Material.ScalarParameters.FindRef(TEXT("RadiusScale"))==Scalar
            &&C.Material.VectorParameters.Num()==1&&C.Material.VectorParameters.FindRef(TEXT("AuthoredDirection"))==Vector
            &&C.Material.TextureParameters.Num()==1&&C.Material.TextureParameters.FindRef(TEXT("AuthoredTexture"))==Texture,TEXT("exact full payload copied; staging cleared"));
        Helper->ProcessEvent(Commit,Params);Check(!GetBool(Success)&&Empty()&&UPMGameplayStatics::Capture.Calls==1,TEXT("double commit rejected"));
    }
    Seed(200);float Scalar=2;Add(1,200,TEXT("Held"),&Scalar);Add(1,199,TEXT("Stale"),&Scalar);
    Check(!GetBool(Success)&&GetBool(Open)&&MapCount(1)==1,TEXT("stale add preserves newer transaction"));Abort(199);
    Check(!GetBool(Success)&&GetBool(Open)&&MapCount(1)==1,TEXT("stale abort preserves newer transaction"));Abort(200);Check(GetBool(Success)&&Empty(),TEXT("matching abort clears"));
    Seed(201);for (int32 I=0;I<64;++I) Add(1,201,FName(*FString::FromInt(I)),&Scalar);
    Check(GetBool(Success)&&MapCount(1)==64,TEXT("64 entries accepted"));Add(1,201,TEXT("Overflow"),&Scalar);Check(!GetBool(Success)&&Empty(),TEXT("65th rejects and clears"));
    Seed(202);Scalar=std::numeric_limits<float>::quiet_NaN();Add(1,202,TEXT("NaN"),&Scalar);Check(!GetBool(Success)&&Empty(),TEXT("NaN map entry rejected"));
    Seed(203);SetParamInt(TEXT("Serial"),203);SetParamObject(TEXT("OwnerPlayerState"),nullptr);UPMGameplayStatics::Capture={};Helper->ProcessEvent(Commit,Params);
    Check(!GetBool(Success)&&Empty()&&UPMGameplayStatics::Capture.Calls==0,TEXT("owner mismatch rejected"));SetParamObject(TEXT("OwnerPlayerState"),PS);
    Seed(204);SetParamInt(TEXT("Serial"),204);SetParamEnum(TEXT("TargetingShape"),3);Helper->ProcessEvent(Commit,Params);
    Check(!GetBool(Success)&&Empty()&&UPMGameplayStatics::Capture.Calls==0,TEXT("bad enum rejected"));SetParamEnum(TEXT("TargetingShape"),0);
    Seed(205);SetParamInt(TEXT("Serial"),205);Life->SetPropertyValue_InContainer(Params,std::numeric_limits<float>::infinity());Helper->ProcessEvent(Commit,Params);
    Check(!GetBool(Success)&&Empty()&&UPMGameplayStatics::Capture.Calls==0,TEXT("nonfinite lifetime rejected"));Life->SetPropertyValue_InContainer(Params,0);
    Seed(206);SetParamInt(TEXT("Serial"),206);SetParamObject(TEXT("SourceMaterial"),nullptr);SetParamObject(TEXT("MeshOverride"),nullptr);Helper->ProcessEvent(Commit,Params);
    Check(GetBool(Success)&&Empty()&&UPMGameplayStatics::Capture.Calls==1&&!UPMGameplayStatics::Capture.Material.Material&&!UPMGameplayStatics::Capture.Mesh
        &&UPMGameplayStatics::Capture.Material.ColorParameters.IsEmpty()&&UPMGameplayStatics::Capture.Material.ScalarParameters.IsEmpty()
        &&UPMGameplayStatics::Capture.Material.VectorParameters.IsEmpty()&&UPMGameplayStatics::Capture.Material.TextureParameters.IsEmpty(),TEXT("null overrides and empty maps preserved"));
    UPMGameplayStatics::Capture={};World->DestroyActor(Helper);World->DestroyActor(PS);Package->SetDirtyFlag(false);
    Detail=Passed?FString::Printf(TEXT("%d controls: full inactive/missing-PC admission; exact saved transaction/render tail with all four native maps, flags, tokens, bounds, abort, failure cleanup and safe opcode"),Cases):Failures;return Passed;
}
}

FString UOSPlusSharedTargetingAuthoringLibrary::UpgradeSharedTargeting()
{
    using namespace PracticeSharedTargeting;using namespace PracticeEffectsDubu;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);
    if (!Source || !Party) return TEXT("FAIL: effects assets missing");
    if (Source->GeneratedClass->FindFunctionByName(TEXT("OSPlus_SharedMarkerCommit")) && Party->GeneratedClass->FindFunctionByName(TEXT("OSPlus_SharedMarkerCommit"))) return TestSharedTargeting();
    if (Source->GetOutermost()->IsDirty() || Party->GetOutermost()->IsDirty()) return TEXT("FAIL: expected clean assets");
    TSet<const UEdGraphPin*> Allowed;const auto BeforeS=Snapshot(Source,Allowed),BeforeP=Snapshot(Party,Allowed);
    for (auto* BP:{Source,Party})
    {
        if (BP->GeneratedClass->FindFunctionByName(TEXT("OSPlus_SharedMarkerCommit"))) return TEXT("FAIL: partial upgrade");
        FString Error;if (!Build(BP,Error)) return TEXT("FAIL: build ")+Error;
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if (BP->Status==BS_Error || !Opcode(BP)) return TEXT("FAIL: graph compile or native opcode");
        FString Detail;if (!Controls(BP,Detail)) return TEXT("FAIL: ")+Detail;
    }
    for (const auto& Item:BeforeS) if (Snapshot(Source,Allowed).FindRef(Item.Key)!=Item.Value) return TEXT("FAIL: original source graph changed");
    for (const auto& Item:BeforeP) if (Snapshot(Party,Allowed).FindRef(Item.Key)!=Item.Value) return TEXT("FAIL: original party graph changed");
    Source->MarkPackageDirty();if (!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()},true)) return TEXT("FAIL: save source");
    const auto Hash=PartyPresentation::DiskHash(TEXT("/Game/Mods/OSPlusDebugPracticeEffects"));Party->GetOutermost()->GetMetaData()->SetValue(Party,TEXT("OSPlusSoloSourceSHA1"),*Hash);
    Party->MarkPackageDirty();if (!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()},true)) return TEXT("FAIL: save party");return TestSharedTargeting();
}
FString UOSPlusSharedTargetingAuthoringLibrary::TestSharedTargeting()
{
    FString Report;for (const TCHAR* Path:{PracticeEffects::ObjectPath,PracticeEffectsDubu::PartyPath})
    {
        auto* BP=LoadObject<UBlueprint>(nullptr,Path);FString Detail;if (!PracticeSharedTargeting::Controls(BP,Detail)) return FString(TEXT("FAIL: "))+Path+TEXT(" ")+Detail;
        Report+=FString(Path)+TEXT(" ")+Detail+TEXT("; ");
    }
    return TEXT("PASS: ")+Report;
}
