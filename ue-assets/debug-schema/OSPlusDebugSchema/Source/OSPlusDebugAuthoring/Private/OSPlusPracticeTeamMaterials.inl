#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/SkeletalMesh.h"

namespace PracticeTeamMaterials
{
using PracticeEffects::Builder;
constexpr const TCHAR* FunctionName=TEXT("OSPlus_RefreshTeamMaterials");
constexpr const TCHAR* Success=TEXT("TeamMaterialsSucceeded");
constexpr const TCHAR* Result=TEXT("TeamMaterialsResult");
constexpr const TCHAR* Count=TEXT("TeamMaterialsCount");
constexpr const TCHAR* Created=TEXT("TeamMaterialsCreated");
constexpr const TCHAR* Changed=TEXT("TeamMaterialsChanged");
constexpr const TCHAR* NativeArray=TEXT("DynamicMaterialInstances");
UEdGraphPin* Guard(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Condition,int32 Code,const TCHAR* Comment=nullptr)
{
    auto* B=G.Node<UK2Node_IfThenElse>();if(Comment)B->NodeComment=Comment;G.Link(Exec,B->GetExecPin());G.Link(Condition,B->GetConditionPin());
    G.Return(G.Set(B->GetElsePin(),Result,nullptr,*FString::FromInt(Code)));return B->GetThenPin();
}
UEdGraphPin* Valid(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Object,int32 Code,const TCHAR* Comment=nullptr)
{
    auto* C=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("IsValid"));G.Link(Object,G.Pin(C,TEXT("Object")));return Guard(G,Exec,C->GetReturnValuePin(),Code,Comment);
}
UEdGraphPin* LocalSet(Builder& G,UEdGraphPin* Exec,const FBPVariableDescription& V,UEdGraphPin* Value=nullptr,const TCHAR* Literal=nullptr)
{
    FGraphNodeCreator<UK2Node_VariableSet> C(*G.Graph);auto* N=C.CreateNode();N->VariableReference.SetLocalMember(V.VarName,G.Graph->GetName(),V.VarGuid);C.Finalize();
    G.Link(Exec,N->GetExecPin());if(Value)G.Link(Value,G.Pin(N,V.VarName));if(Literal)G.Default(N,*V.VarName.ToString(),Literal);return N->GetThenPin();
}
bool Build(UBlueprint* BP,FString& Error)
{
    if(!PracticeEffects::AddVariable(BP,Success,PracticeSharedTargeting::Simple(UEdGraphSchema_K2::PC_Boolean),TEXT("false")))return false;
    for(const TCHAR* N:{Result,Count,Created,Changed})if(!PracticeEffects::AddVariable(BP,N,PracticeSharedTargeting::Simple(UEdGraphSchema_K2::PC_Int),TEXT("0")))return false;
    UEdGraph* Graph=nullptr;auto* E=PracticeEffects::Function(BP,FunctionName,Graph);
    auto* Character=E->CreateUserDefinedPin(TEXT("Character"),PracticeEffects::ObjectType(APMCharacter::StaticClass()),EGPD_Output);
    auto Local=[&](const TCHAR* N,FEdGraphPinType T){FBPVariableDescription V;V.VarName=N;V.VarGuid=FGuid::NewGuid();V.VarType=T;V.PropertyFlags=CPF_BlueprintVisible;E->LocalVariables.Add(V);return V;};
    auto ArrayType=PracticeEffects::ObjectType(UMaterialInstanceDynamic::StaticClass());ArrayType.ContainerType=EPinContainerType::Array;
    const auto MIDs=Local(TEXT("CurrentMaterials"),ArrayType);const auto Index=Local(TEXT("Slot"),PracticeSharedTargeting::Simple(UEdGraphSchema_K2::PC_Int));
    const auto MID=Local(TEXT("CurrentMID"),PracticeEffects::ObjectType(UMaterialInstanceDynamic::StaticClass()));
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);Builder G{BP,Graph};G.Self=G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto Get=[&](const FBPVariableDescription& V){return PracticeSharedTargeting::LocalGet(G,V);};
    auto* Exec=G.Set(E->GetThenPin(),Success,nullptr,TEXT("false"));for(const TCHAR* N:{Result,Count,Created,Changed})Exec=G.Set(Exec,N,nullptr,TEXT("0"));
    Exec=Guard(G,Exec,G.Get(TEXT("EffectsActive")),1,TEXT("TEAM_MATERIALS_ADMISSION_START"));
    auto* LocalPC=G.Get(TEXT("ConfiguredController"));Exec=Valid(G,Exec,LocalPC,2);Exec=Valid(G,Exec,Character,3);
    auto* Current=G.Call(UGameplayStatics::StaticClass(),TEXT("GetPlayerController"));G.Default(Current,TEXT("PlayerIndex"),TEXT("0"));
    Exec=Guard(G,Exec,G.EqualObject(LocalPC,Current->GetReturnValuePin()),4);Exec=Guard(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),LocalPC)->GetReturnValuePin(),5);
    Exec=Guard(G,Exec,G.Call(AController::StaticClass(),TEXT("IsLocalController"),LocalPC)->GetReturnValuePin(),6);
    Exec=Guard(G,Exec,G.Call(APMPlayerControllerGame::StaticClass(),TEXT("IsInPracticeGameMode"),LocalPC)->GetReturnValuePin(),7);
    Exec=Guard(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),Character)->GetReturnValuePin(),8);
    Exec=Guard(G,Exec,G.Call(APMCharacter::StaticClass(),TEXT("IsFullyInitialized"),Character)->GetReturnValuePin(),9);
    Exec=Guard(G,Exec,G.Not(G.Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),Character)->GetReturnValuePin()),10);
    auto* PS=G.CastObject(G.Get(TEXT("PlayerState"),APawn::StaticClass(),Character),APMPlayerState::StaticClass());Exec=Valid(G,Exec,PS,11);
    auto* PC=G.CastObject(G.Call(APawn::StaticClass(),TEXT("GetController"),Character)->GetReturnValuePin(),APMPlayerControllerGame::StaticClass());Exec=Valid(G,Exec,PC,12);
    Exec=Guard(G,Exec,G.Not(G.Call(APlayerState::StaticClass(),TEXT("IsABot"),PS)->GetReturnValuePin()),13);
    Exec=Guard(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),PS)->GetReturnValuePin(),14);
    Exec=Guard(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),PC)->GetReturnValuePin(),15);
    Exec=Guard(G,Exec,G.EqualObject(PS,G.Get(TEXT("PlayerState"),AController::StaticClass(),PC)),16);
    Exec=Guard(G,Exec,G.EqualObject(PC,G.Call(AActor::StaticClass(),TEXT("GetOwner"),PS)->GetReturnValuePin()),17);
    auto* Pawn=G.Call(APlayerState::StaticClass(),TEXT("GetPawn"),PS);if(Pawn->GetExecPin())Exec=G.Chain(Exec,Pawn);
    Exec=Guard(G,Exec,G.EqualObject(Character,Pawn->GetReturnValuePin()),18);Exec=Guard(G,Exec,G.EqualObject(Character,G.Call(AController::StaticClass(),TEXT("K2_GetPawn"),PC)->GetReturnValuePin()),19);
    auto* Outer=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(G.Self,G.Pin(Outer,TEXT("Object")));
    for(auto* Object:{Character,PS,PC}){auto* O=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(Object,G.Pin(O,TEXT("Object")));Exec=Guard(G,Exec,G.EqualObject(Outer->GetReturnValuePin(),O->GetReturnValuePin()),20);}
    auto* Mesh=G.Get(TEXT("Mesh"),ACharacter::StaticClass(),Character);Exec=Valid(G,Exec,Mesh,21,TEXT("TEAM_MATERIALS_RENDER_START"));
    auto* Asset=G.Call(USkeletalMeshComponent::StaticClass(),TEXT("GetSkeletalMeshAsset"),Mesh);Exec=Valid(G,Exec,Asset->GetReturnValuePin(),22);
    auto* Num=G.Call(UMeshComponent::StaticClass(),TEXT("GetNumMaterials"),Mesh);Exec=Guard(G,Exec,G.Compare(Num->GetReturnValuePin(),TEXT("LessEqual_IntInt"),TEXT("64")),23);
    auto* Color=G.Call(APMPlayerState::StaticClass(),TEXT("GetTeamColor"),PS)->GetReturnValuePin();Exec=LocalSet(G,Exec,Index,nullptr,TEXT("0"));
    auto* Loop=G.Node<UK2Node_IfThenElse>();G.Link(Exec,Loop->GetExecPin());auto* Less=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Less_IntInt"));G.Link(Get(Index),G.Pin(Less,TEXT("A")));G.Link(Num->GetReturnValuePin(),G.Pin(Less,TEXT("B")));G.Link(Less->GetReturnValuePin(),Loop->GetConditionPin());
    auto* Material=G.Call(UPrimitiveComponent::StaticClass(),TEXT("GetMaterial"),Mesh);G.Link(Get(Index),G.Pin(Material,TEXT("ElementIndex")));
    auto* HasMaterial=G.Node<UK2Node_IfThenElse>();G.Link(Loop->GetThenPin(),HasMaterial->GetExecPin());auto* IsMaterial=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("IsValid"));G.Link(Material->GetReturnValuePin(),G.Pin(IsMaterial,TEXT("Object")));G.Link(IsMaterial->GetReturnValuePin(),HasMaterial->GetConditionPin());
    auto* Existing=G.CastObject(Material->GetReturnValuePin(),UMaterialInstanceDynamic::StaticClass());auto* HasMID=G.Node<UK2Node_IfThenElse>();G.Link(HasMaterial->GetThenPin(),HasMID->GetExecPin());auto* IsMID=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("IsValid"));G.Link(Existing,G.Pin(IsMID,TEXT("Object")));G.Link(IsMID->GetReturnValuePin(),HasMID->GetConditionPin());
    auto* Reuse=LocalSet(G,HasMID->GetThenPin(),MID,Existing);
    auto* Create=G.Call(UPrimitiveComponent::StaticClass(),TEXT("CreateDynamicMaterialInstance"),Mesh);G.Link(Get(Index),G.Pin(Create,TEXT("ElementIndex")));G.Link(Material->GetReturnValuePin(),G.Pin(Create,TEXT("SourceMaterial")));G.Default(Create,TEXT("OptionalName"),TEXT("None"));
    auto* Made=G.Chain(HasMID->GetElsePin(),Create);Made=Valid(G,Made,Create->GetReturnValuePin(),24);Made=LocalSet(G,G.Increment(Made,Created),MID,Create->GetReturnValuePin());
    auto* Different=G.Node<UK2Node_IfThenElse>();
    auto* Previous=G.Call(UMaterialInstanceDynamic::StaticClass(),TEXT("K2_GetVectorParameterValue"),Get(MID));G.Default(Previous,TEXT("ParameterName"),TEXT("Team Light Color"));
    G.Link(Reuse,Previous->GetExecPin());G.Link(Made,Previous->GetExecPin());G.Link(Previous->GetThenPin(),Different->GetExecPin());
    auto* Eq=G.Call(UKismetMathLibrary::StaticClass(),TEXT("NotEqual_LinearColorLinearColor"));G.Link(Previous->GetReturnValuePin(),G.Pin(Eq,TEXT("A")));G.Link(Color,G.Pin(Eq,TEXT("B")));G.Link(Eq->GetReturnValuePin(),Different->GetConditionPin());
    auto* Set=G.Call(UMaterialInstanceDynamic::StaticClass(),TEXT("SetVectorParameterValue"),Get(MID));G.Default(Set,TEXT("ParameterName"),TEXT("Team Light Color"));G.Link(Color,G.Pin(Set,TEXT("Value")));
    auto* Colored=G.Increment(G.Chain(Different->GetThenPin(),Set),Changed);
    auto* Append=G.Array(TEXT("Array_Add"),Get(MIDs));G.Link(Get(MID),G.Pin(Append,TEXT("NewItem")));G.Link(Colored,Append->GetExecPin());G.Link(Different->GetElsePin(),Append->GetExecPin());auto* Added=G.Increment(Append->GetThenPin(),Count);
    auto* AddIndex=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Link(Get(Index),G.Pin(AddIndex,TEXT("A")));G.Default(AddIndex,TEXT("B"),TEXT("1"));
    FGraphNodeCreator<UK2Node_VariableSet> SI(*Graph);auto* Inc=SI.CreateNode();Inc->VariableReference.SetLocalMember(Index.VarName,Graph->GetName(),Index.VarGuid);SI.Finalize();G.Link(AddIndex->GetReturnValuePin(),G.Pin(Inc,Index.VarName));G.Link(Added,Inc->GetExecPin());G.Link(HasMaterial->GetElsePin(),Inc->GetExecPin());G.Link(Inc->GetThenPin(),Loop->GetExecPin());
    FGraphNodeCreator<UK2Node_CallArrayFunction> CopyCreator(*Graph);auto* Copy=CopyCreator.CreateNode();Copy->SetFromFunction(UKismetArrayLibrary::StaticClass()->FindFunctionByName(TEXT("SetArrayPropertyByName")));CopyCreator.Finalize();
    G.Link(Character,G.Pin(Copy,TEXT("Object")));G.Default(Copy,TEXT("PropertyName"),NativeArray);G.Link(Get(MIDs),G.Pin(Copy,TEXT("Value")));
    Exec=G.Chain(Loop->GetElsePin(),Copy);Exec=G.Set(Exec,Success,nullptr,TEXT("true"));G.Return(G.Set(Exec,Result,nullptr,TEXT("1")));Error+=G.Errors;return G.OK;
}
bool Controls(UBlueprint* BP,FString& Detail);
}

namespace PracticeTeamMaterials
{
bool Controls(UBlueprint* BP,FString& Detail)
{
    auto* World=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    if(!World || !BP || !BP->GeneratedClass || !BP->GeneratedClass->FindFunctionByName(FunctionName)){Detail=TEXT("team material function unavailable");return false;}
    TGuardValue<bool> Script(GAllowActorScriptExecutionInEditor,true);FActorSpawnParameters Spawn;Spawn.ObjectFlags|=RF_Transient;
    auto* Package=CreatePackage(*FString::Printf(TEXT("/Temp/TeamMaterials_%s"),*FGuid::NewGuid().ToString(EGuidFormats::Digits)));Package->SetFlags(RF_Transient);
    auto* PawnBP=FKismetEditorUtilities::CreateBlueprint(APMCharacter::StaticClass(),Package,TEXT("MaterialPawn"),BPTYPE_Normal,UBlueprint::StaticClass(),UBlueprintGeneratedClass::StaticClass());
    auto Type=PracticeEffects::ObjectType(UMaterialInstanceDynamic::StaticClass());Type.ContainerType=EPinContainerType::Array;
    PracticeEffects::AddVariable(PawnBP,NativeArray,Type);FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(PawnBP);FKismetEditorUtilities::CompileBlueprint(PawnBP);
    if(PawnBP->Status==BS_Error){Detail=TEXT("fixture pawn compile failed");return false;}
    auto* Pawn=World->SpawnActor<APMCharacter>(PawnBP->GeneratedClass,Spawn);auto* PS=World->SpawnActor<APMPlayerState>(Spawn);
    auto* Mesh=Pawn->GetMesh();auto* Material=UMaterial::GetDefaultMaterial(MD_Surface);
    auto* FixtureMesh=LoadObject<USkeletalMesh>(nullptr,TEXT("/Engine/EditorMeshes/SkeletalMesh/DefaultSkeletalMesh.DefaultSkeletalMesh"));
    if(!FixtureMesh || !Material){Detail=TEXT("valid engine fixture resources unavailable");return false;}
    // Duplicate a valid mesh so rendering owns real skeleton/LOD data; never
    // mutate or save the engine fixture asset itself.
    auto* Asset=DuplicateObject<USkeletalMesh>(FixtureMesh,Package,TEXT("FixtureMesh"));
    Asset->GetMaterials().Reset();Asset->GetMaterials().Add(FSkeletalMaterial(Material));Asset->GetMaterials().Add(FSkeletalMaterial(Material));Asset->GetMaterials().Add(FSkeletalMaterial(nullptr));Mesh->SetSkeletalMesh(Asset);
    auto* Foreign=UMaterialInstanceDynamic::Create(Material,Package);Mesh->SetMaterial(0,Foreign);
    FindFProperty<FObjectPropertyBase>(APawn::StaticClass(),TEXT("PlayerState"))->SetObjectPropertyValue_InContainer(Pawn,PS);
    auto* Helper=World->SpawnActor<AActor>(BP->GeneratedClass,Spawn);
    auto GetBool=[&](const TCHAR* N){return FindFProperty<FBoolProperty>(Helper->GetClass(),N)->GetPropertyValue_InContainer(Helper);};
    auto GetInt=[&](const TCHAR* N){return FindFProperty<FIntProperty>(Helper->GetClass(),N)->GetPropertyValue_InContainer(Helper);};
    auto Invoke=[&](){auto* F=Helper->FindFunction(FunctionName);FStructOnScope P(F);FindFProperty<FObjectPropertyBase>(F,TEXT("Character"))->SetObjectPropertyValue_InContainer(P.GetStructMemory(),Pawn);Helper->ProcessEvent(F,P.GetStructMemory());};
    int32 Cases=0;bool Passed=true;FString Failure;auto Check=[&](bool V,const TCHAR* Label){++Cases;if(!V){Passed=false;Failure+=FString(Label)+TEXT("; ");}};
    Invoke();Check(!GetBool(Success) && Mesh->GetMaterial(0)==Foreign && Mesh->GetMaterial(1)==Material,TEXT("inactive helper rejects without material mutation"));World->DestroyActor(Helper);
    auto* Copy=DuplicateObject<UBlueprint>(BP,Package,TEXT("MaterialHelper"));UEdGraph* Graph=nullptr;
    for(const auto& G:Copy->FunctionGraphs)if(G->GetFName()==FunctionName)Graph=G.Get();UK2Node_IfThenElse *Start=nullptr,*Render=nullptr;
    for(const auto& N:Graph->Nodes)if(auto* B=Cast<UK2Node_IfThenElse>(N.Get())){if(B->NodeComment==TEXT("TEAM_MATERIALS_ADMISSION_START"))Start=B;if(B->NodeComment==TEXT("TEAM_MATERIALS_RENDER_START"))Render=B;}
    if(!Start || !Render || Start->GetExecPin()->LinkedTo.Num()!=1){Detail=TEXT("team fixture boundary unavailable");return false;}
    auto* Prev=Start->GetExecPin()->LinkedTo[0];Start->GetExecPin()->BreakAllPinLinks();Render->GetExecPin()->BreakAllPinLinks();GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Prev,Render->GetExecPin());
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Copy);FKismetEditorUtilities::CompileBlueprint(Copy);if(Copy->Status==BS_Error){Detail=TEXT("team fixture compile failed");return false;}
    Helper=World->SpawnActor<AActor>(Copy->GeneratedClass,Spawn);
    auto ReadArray=[&](){auto* P=FindFProperty<FArrayProperty>(Pawn->GetClass(),NativeArray);FScriptArrayHelper A(P,P->ContainerPtrToValuePtr<void>(Pawn));TArray<UObject*> Out;auto* Inner=CastField<FObjectPropertyBase>(P->Inner);for(int32 I=0;I<A.Num();++I)Out.Add(Inner->GetObjectPropertyValue(A.GetRawPtr(I)));return Out;};
    Invoke();auto First=ReadArray();auto* Second=Cast<UMaterialInstanceDynamic>(Mesh->GetMaterial(1));
    Check(GetBool(Success)&&GetInt(Count)==2&&GetInt(Created)==1&&GetInt(Changed)==2&&First.Num()==2&&First[0]==Foreign&&First[1]==Second&&Second&&Second!=Foreign,TEXT("exact current slots populate typed array; foreign MID reused and plain material converted"));
    Check(Foreign->K2_GetVectorParameterValue(TEXT("Team Light Color"))==PS->DebugTeamColor&&Second&&Second->K2_GetVectorParameterValue(TEXT("Team Light Color"))==PS->DebugTeamColor,TEXT("native team color preserved on all valid materials"));
    Invoke();Check(GetBool(Success)&&GetInt(Created)==0&&GetInt(Changed)==0&&ReadArray()==First,TEXT("repeat is idempotent without MID or array growth"));
    PS->DebugTeamColor=FLinearColor(0.7f,0.2f,0.4f,1.f);Invoke();Check(GetBool(Success)&&GetInt(Created)==0&&GetInt(Changed)==2&&ReadArray()==First&&Foreign->K2_GetVectorParameterValue(TEXT("Team Light Color"))==PS->DebugTeamColor,TEXT("team change updates existing MIDs"));
    Mesh->SetMaterial(1,Material);Invoke();auto Replaced=ReadArray();Check(GetBool(Success)&&GetInt(Created)==1&&GetInt(Changed)==1&&Replaced.Num()==2&&Replaced[0]==Foreign&&Replaced[1]!=First[1]&&Replaced[1]==Mesh->GetMaterial(1),TEXT("skin material replacement rebuilds only its slot"));
    while(Asset->GetMaterials().Num()<65)Asset->GetMaterials().Add(FSkeletalMaterial(Material));Invoke();Check(!GetBool(Success)&&GetInt(Result)==23&&ReadArray()==Replaced,TEXT("oversized slot array rejected without changing native array"));
    World->DestroyActor(Helper);World->DestroyActor(Pawn);World->DestroyActor(PS);Package->SetDirtyFlag(false);
    Detail=Passed?FString::Printf(TEXT("%d controls: rejection, exact native owning array copy, existing foreign MID preservation, creation, team color, idempotence, skin replacement and slot bound"),Cases):Failure;return Passed;
}
}

FString UOSPlusSharedTargetingAuthoringLibrary::UpgradeTeamMaterials()
{
    using namespace PracticeTeamMaterials;using namespace PracticeEffectsDubu;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);
    if(!Source || !Party)return TEXT("FAIL: effects assets missing");
    if(Source->GeneratedClass->FindFunctionByName(FunctionName)&&Party->GeneratedClass->FindFunctionByName(FunctionName))return TestTeamMaterials();
    if(Source->GetOutermost()->IsDirty()||Party->GetOutermost()->IsDirty())return TEXT("FAIL: expected clean assets");
    TSet<const UEdGraphPin*> Allowed;const auto BeforeS=Snapshot(Source,Allowed),BeforeP=Snapshot(Party,Allowed);
    for(auto* BP:{Source,Party})
    {
        if(BP->GeneratedClass->FindFunctionByName(FunctionName))return TEXT("FAIL: partial team material upgrade");
        FString Error;if(!Build(BP,Error))return TEXT("FAIL: build ")+Error;FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if(BP->Status==BS_Error)return TEXT("FAIL: team material graph compile");FString Detail;if(!Controls(BP,Detail))return TEXT("FAIL: ")+Detail;
    }
    for(const auto& Item:BeforeS)if(Snapshot(Source,Allowed).FindRef(Item.Key)!=Item.Value)return TEXT("FAIL: original source graph changed");
    for(const auto& Item:BeforeP)if(Snapshot(Party,Allowed).FindRef(Item.Key)!=Item.Value)return TEXT("FAIL: original party graph changed");
    Source->MarkPackageDirty();if(!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()},true))return TEXT("FAIL: save source");
    Party->GetOutermost()->GetMetaData()->SetValue(Party,TEXT("OSPlusSoloSourceSHA1"),*PartyPresentation::DiskHash(TEXT("/Game/Mods/OSPlusDebugPracticeEffects")));Party->MarkPackageDirty();
    if(!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()},true))return TEXT("FAIL: save party");return TestTeamMaterials();
}
FString UOSPlusSharedTargetingAuthoringLibrary::TestTeamMaterials()
{
    FString Report;for(const TCHAR* Path:{PracticeEffects::ObjectPath,PracticeEffectsDubu::PartyPath}){auto* BP=LoadObject<UBlueprint>(nullptr,Path);FString Detail;if(!PracticeTeamMaterials::Controls(BP,Detail))return FString(TEXT("FAIL: "))+Path+TEXT(" ")+Detail;Report+=Detail+TEXT("; ");}return TEXT("PASS: ")+Report;
}
