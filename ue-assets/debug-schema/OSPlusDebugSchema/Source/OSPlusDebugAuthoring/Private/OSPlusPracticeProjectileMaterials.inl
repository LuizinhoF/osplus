#include "OSPlusProjectileMaterialsAuthoringLibrary.h"
#include "Components/StaticMeshComponent.h"

// Source: Projectile_Base.SetTeamColor and Proj_CrystalCannon.SetTeamColor.
// The owning GetComponentsByTag array never crosses the UE4SS Lua boundary.
namespace PracticeProjectileMaterials
{
using PracticeEffects::Builder;
using PracticeTeamMaterials::Guard;
constexpr const TCHAR* FunctionName=TEXT("OSPlus_SetProjectileTeamColor");
constexpr const TCHAR* Success=TEXT("ProjectileMaterialsSucceeded");
constexpr const TCHAR* Result=TEXT("ProjectileMaterialsResult");
constexpr const TCHAR* Count=TEXT("ProjectileMaterialsCount");
UEdGraphPin* Check(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Condition,int32 Code,const TCHAR* Comment=nullptr)
{
    auto* B=G.Node<UK2Node_IfThenElse>();if(Comment)B->NodeComment=Comment;G.Link(Exec,B->GetExecPin());G.Link(Condition,B->GetConditionPin());
    G.Return(G.Set(B->GetElsePin(),Result,nullptr,*FString::FromInt(Code)));return B->GetThenPin();
}
UEdGraphPin* Valid(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Object,int32 Code,const TCHAR* Comment=nullptr)
{
    auto* C=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("IsValid"));G.Link(Object,G.Pin(C,TEXT("Object")));return Check(G,Exec,C->GetReturnValuePin(),Code,Comment);
}
bool Build(UBlueprint* BP,FString& Error)
{
    if(!PracticeEffects::AddVariable(BP,Success,PracticeSharedTargeting::Simple(UEdGraphSchema_K2::PC_Boolean),TEXT("false")))return false;
    for(const TCHAR* N:{Result,Count})if(!PracticeEffects::AddVariable(BP,N,PracticeSharedTargeting::Simple(UEdGraphSchema_K2::PC_Int),TEXT("0")))return false;
    UEdGraph* Graph=nullptr;auto* E=PracticeEffects::Function(BP,FunctionName,Graph);
    auto Add=[&](const TCHAR* N,FEdGraphPinType T){return E->CreateUserDefinedPin(N,T,EGPD_Output);};
    auto* Actor=Add(TEXT("Actor"),PracticeEffects::ObjectType(APMPredictedActor::StaticClass()));
    auto* PS=Add(TEXT("PlayerState"),PracticeEffects::ObjectType(APMPlayerState::StaticClass()));
    auto* Material=Add(TEXT("SourceMaterial"),PracticeEffects::ObjectType(UMaterialInterface::StaticClass()));
    FEdGraphPinType Real;Real.PinCategory=UEdGraphSchema_K2::PC_Real;Real.PinSubCategory=UEdGraphSchema_K2::PC_Double;
    auto* Alpha=Add(TEXT("AlphaAmount"),Real);
    auto Local=[&](const TCHAR* N,FEdGraphPinType T){FBPVariableDescription V;V.VarName=N;V.VarGuid=FGuid::NewGuid();V.VarType=T;V.PropertyFlags=CPF_BlueprintVisible;E->LocalVariables.Add(V);return V;};
    auto ArrayType=PracticeEffects::ObjectType(UActorComponent::StaticClass());ArrayType.ContainerType=EPinContainerType::Array;
    const auto Components=Local(TEXT("ColoredComponents"),ArrayType);const auto Index=Local(TEXT("Slot"),PracticeSharedTargeting::Simple(UEdGraphSchema_K2::PC_Int));
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);Builder G{BP,Graph};G.Self=G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto Get=[&](const FBPVariableDescription& V){return PracticeSharedTargeting::LocalGet(G,V);};
    auto* Exec=G.Set(E->GetThenPin(),Success,nullptr,TEXT("false"));for(const TCHAR* N:{Result,Count})Exec=G.Set(Exec,N,nullptr,TEXT("0"));
    Exec=Check(G,Exec,G.Get(TEXT("EffectsActive")),1,TEXT("PROJECTILE_MATERIALS_ADMISSION_START"));
    auto* PC=G.Get(TEXT("ConfiguredController"));Exec=Valid(G,Exec,PC,2);Exec=Valid(G,Exec,Actor,3);Exec=Valid(G,Exec,PS,4);
    auto* Current=G.Call(UGameplayStatics::StaticClass(),TEXT("GetPlayerController"));G.Default(Current,TEXT("PlayerIndex"),TEXT("0"));
    Exec=Check(G,Exec,G.EqualObject(PC,Current->GetReturnValuePin()),5);Exec=Check(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),PC)->GetReturnValuePin(),6);
    Exec=Check(G,Exec,G.Call(AController::StaticClass(),TEXT("IsLocalController"),PC)->GetReturnValuePin(),7);
    Exec=Check(G,Exec,G.Call(APMPlayerControllerGame::StaticClass(),TEXT("IsInPracticeGameMode"),PC)->GetReturnValuePin(),8);
    for(auto* A:{Actor,PS})Exec=Check(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),A)->GetReturnValuePin(),9);
    Exec=Check(G,Exec,G.Not(G.Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),Actor)->GetReturnValuePin()),10);
    Exec=Check(G,Exec,G.Not(G.Get(TEXT("bDisabledAndMarkedForDestruction"),APMPredictedActor::StaticClass(),Actor)),11);
    Exec=Check(G,Exec,G.Not(G.Call(APlayerState::StaticClass(),TEXT("IsABot"),PS)->GetReturnValuePin()),12);
    Exec=Check(G,Exec,G.EqualObject(PS,G.Call(APMPredictedActor::StaticClass(),TEXT("GetOwnerPlayerState"),Actor)->GetReturnValuePin()),13);
    auto* Pawn=G.Call(APMPredictedActor::StaticClass(),TEXT("GetInstigatorCharacter"),Actor)->GetReturnValuePin();Exec=Valid(G,Exec,Pawn,14);
    Exec=Check(G,Exec,G.Call(APMCharacter::StaticClass(),TEXT("IsFullyInitialized"),Pawn)->GetReturnValuePin(),15);
    Exec=Check(G,Exec,G.Not(G.Call(APMCharacter::StaticClass(),TEXT("IsDead"),Pawn)->GetReturnValuePin()),16);
    Exec=Check(G,Exec,G.Not(G.Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),Pawn)->GetReturnValuePin()),17);
    Exec=Check(G,Exec,G.EqualObject(PS,G.Get(TEXT("PlayerState"),APawn::StaticClass(),Pawn)),18);
    auto* PSPawn=G.Call(APlayerState::StaticClass(),TEXT("GetPawn"),PS);if(PSPawn->GetExecPin())Exec=G.Chain(Exec,PSPawn);
    Exec=Check(G,Exec,G.EqualObject(Pawn,PSPawn->GetReturnValuePin()),19);
    auto* TargetPC=G.Call(AActor::StaticClass(),TEXT("GetOwner"),PS)->GetReturnValuePin();Exec=Valid(G,Exec,TargetPC,20);
    Exec=Check(G,Exec,G.EqualObject(TargetPC,G.Call(APawn::StaticClass(),TEXT("GetController"),Pawn)->GetReturnValuePin()),21);
    auto* Outer=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(G.Self,G.Pin(Outer,TEXT("Object")));
    for(auto* A:{Actor,PS,Pawn,PC}){auto* O=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(A,G.Pin(O,TEXT("Object")));Exec=Check(G,Exec,G.EqualObject(Outer->GetReturnValuePin(),O->GetReturnValuePin()),22);}
    Exec=Valid(G,Exec,Material,30,TEXT("PROJECTILE_MATERIALS_RENDER_START"));
    auto* Abs=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Abs"));G.Link(Alpha,G.Pin(Abs,TEXT("A")));
    Exec=Check(G,Exec,G.Compare(Abs->GetReturnValuePin(),TEXT("Less_DoubleDouble"),TEXT("1000000")),31);
    auto* Tagged=G.Call(AActor::StaticClass(),TEXT("GetComponentsByTag"),Actor);G.Pin(Tagged,TEXT("ComponentClass"))->DefaultObject=UPrimitiveComponent::StaticClass();G.Default(Tagged,TEXT("Tag"),TEXT("ColoredMesh"));
    Exec=PracticeTeamMaterials::LocalSet(G,Exec,Components,Tagged->GetReturnValuePin());
    auto* Num=G.Array(TEXT("Array_Length"),Get(Components));Exec=Check(G,Exec,G.Compare(Num->GetReturnValuePin(),TEXT("LessEqual_IntInt"),TEXT("64")),32);
    auto* Color=G.Call(APMPlayerState::StaticClass(),TEXT("GetHitIndicatorColor"),PS);G.Default(Color,TEXT("HitIndicatorType"),TEXT("Hit"));
    auto* Lerp=G.Call(UKismetMathLibrary::StaticClass(),TEXT("LinearColorLerp"));G.Default(Lerp,TEXT("A"),TEXT("(R=0,G=0,B=0,A=0)"));G.Link(Color->GetReturnValuePin(),G.Pin(Lerp,TEXT("B")));G.Link(Alpha,G.Pin(Lerp,TEXT("Alpha")));
    Exec=PracticeTeamMaterials::LocalSet(G,Exec,Index,nullptr,TEXT("0"));
    auto* Loop=G.Node<UK2Node_IfThenElse>();G.Link(Exec,Loop->GetExecPin());auto* Less=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Less_IntInt"));G.Link(Get(Index),G.Pin(Less,TEXT("A")));G.Link(Num->GetReturnValuePin(),G.Pin(Less,TEXT("B")));G.Link(Less->GetReturnValuePin(),Loop->GetConditionPin());
    auto* At=G.Array(TEXT("Array_Get"),Get(Components));G.Link(Get(Index),G.Pin(At,TEXT("Index")));auto* Mesh=G.CastObject(G.Pin(At,TEXT("Item")),UPrimitiveComponent::StaticClass());
    Exec=Valid(G,Loop->GetThenPin(),Mesh,33);Exec=Check(G,Exec,G.EqualObject(Actor,G.Call(UActorComponent::StaticClass(),TEXT("GetOwner"),Mesh)->GetReturnValuePin()),34);
    auto* Create=G.Call(UPrimitiveComponent::StaticClass(),TEXT("CreateDynamicMaterialInstance"),Mesh);G.Default(Create,TEXT("ElementIndex"),TEXT("0"));G.Link(Material,G.Pin(Create,TEXT("SourceMaterial")));G.Default(Create,TEXT("OptionalName"),TEXT("None"));
    Exec=G.Chain(Exec,Create);Exec=Valid(G,Exec,Create->GetReturnValuePin(),35);
    auto* Apply=G.Call(UPrimitiveComponent::StaticClass(),TEXT("SetMaterial"),Mesh);G.Default(Apply,TEXT("ElementIndex"),TEXT("0"));G.Link(Create->GetReturnValuePin(),G.Pin(Apply,TEXT("Material")));Exec=G.Chain(Exec,Apply);
    auto* Set=G.Call(UMaterialInstanceDynamic::StaticClass(),TEXT("SetVectorParameterValue"),Create->GetReturnValuePin());G.Default(Set,TEXT("ParameterName"),TEXT("Color"));G.Link(Lerp->GetReturnValuePin(),G.Pin(Set,TEXT("Value")));Exec=G.Increment(G.Chain(Exec,Set),Count);
    auto* AddIndex=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Link(Get(Index),G.Pin(AddIndex,TEXT("A")));G.Default(AddIndex,TEXT("B"),TEXT("1"));
    G.Link(PracticeTeamMaterials::LocalSet(G,Exec,Index,AddIndex->GetReturnValuePin()),Loop->GetExecPin());
    Exec=G.Set(Loop->GetElsePin(),Success,nullptr,TEXT("true"));G.Return(G.Set(Exec,Result,nullptr,TEXT("1")));Error+=G.Errors;return G.OK;
}
bool Controls(UBlueprint* BP,FString& Detail)
{
    auto* World=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    if(!World||!BP||!BP->GeneratedClass||!BP->GeneratedClass->FindFunctionByName(FunctionName)){Detail=TEXT("projectile material function unavailable");return false;}
    TGuardValue<bool> Script(GAllowActorScriptExecutionInEditor,true);FActorSpawnParameters Spawn;Spawn.ObjectFlags|=RF_Transient;
    auto* Package=CreatePackage(*FString::Printf(TEXT("/Temp/ProjectileMaterials_%s"),*FGuid::NewGuid().ToString(EGuidFormats::Digits)));Package->SetFlags(RF_Transient);
    auto* Actor=World->SpawnActor<APMPredictedActor>(Spawn);auto* PS=World->SpawnActor<APMPlayerState>(Spawn);auto* Material=UMaterial::GetDefaultMaterial(MD_Surface);
    TArray<UStaticMeshComponent*> Meshes;for(int32 I=0;I<3;++I){auto* Mesh=NewObject<UStaticMeshComponent>(Actor);Actor->AddInstanceComponent(Mesh);Mesh->RegisterComponent();Mesh->SetMaterial(0,Material);if(I<2)Mesh->ComponentTags.Add(TEXT("ColoredMesh"));Meshes.Add(Mesh);}
    auto* Helper=World->SpawnActor<AActor>(BP->GeneratedClass,Spawn);
    auto GetBool=[&](){return FindFProperty<FBoolProperty>(Helper->GetClass(),Success)->GetPropertyValue_InContainer(Helper);};
    auto GetInt=[&](const TCHAR* N){return FindFProperty<FIntProperty>(Helper->GetClass(),N)->GetPropertyValue_InContainer(Helper);};
    auto Invoke=[&](double Alpha,UMaterialInterface* Source){auto* F=Helper->FindFunction(FunctionName);FStructOnScope P(F);FindFProperty<FObjectPropertyBase>(F,TEXT("Actor"))->SetObjectPropertyValue_InContainer(P.GetStructMemory(),Actor);FindFProperty<FObjectPropertyBase>(F,TEXT("PlayerState"))->SetObjectPropertyValue_InContainer(P.GetStructMemory(),PS);FindFProperty<FObjectPropertyBase>(F,TEXT("SourceMaterial"))->SetObjectPropertyValue_InContainer(P.GetStructMemory(),Source);FindFProperty<FDoubleProperty>(F,TEXT("AlphaAmount"))->SetPropertyValue_InContainer(P.GetStructMemory(),Alpha);Helper->ProcessEvent(F,P.GetStructMemory());};
    int32 Cases=0;bool Passed=true;FString Failure;auto CheckCase=[&](bool V,const TCHAR* Label){++Cases;if(!V){Passed=false;Failure+=FString(Label)+TEXT("; ");}};
    Invoke(1,Material);CheckCase(!GetBool()&&Meshes[0]->GetMaterial(0)==Material,TEXT("inactive helper rejects without material mutation"));World->DestroyActor(Helper);
    auto* Copy=DuplicateObject<UBlueprint>(BP,Package,TEXT("ProjectileMaterialHelper"));UEdGraph* Graph=nullptr;for(const auto& G:Copy->FunctionGraphs)if(G->GetFName()==FunctionName)Graph=G.Get();UK2Node_IfThenElse *Start=nullptr,*Render=nullptr;
    for(const auto& N:Graph->Nodes)if(auto* B=Cast<UK2Node_IfThenElse>(N.Get())){if(B->NodeComment==TEXT("PROJECTILE_MATERIALS_ADMISSION_START"))Start=B;if(B->NodeComment==TEXT("PROJECTILE_MATERIALS_RENDER_START"))Render=B;}
    if(!Start||!Render||Start->GetExecPin()->LinkedTo.Num()!=1){Detail=TEXT("projectile fixture boundary unavailable");return false;}
    auto* Prev=Start->GetExecPin()->LinkedTo[0];Start->GetExecPin()->BreakAllPinLinks();Render->GetExecPin()->BreakAllPinLinks();GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Prev,Render->GetExecPin());FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Copy);FKismetEditorUtilities::CompileBlueprint(Copy);
    if(Copy->Status==BS_Error){Detail=TEXT("projectile material fixture compile failed");return false;}Helper=World->SpawnActor<AActor>(Copy->GeneratedClass,Spawn);
    Invoke(0.5,Material);auto* First=Cast<UMaterialInstanceDynamic>(Meshes[0]->GetMaterial(0));auto* Second=Cast<UMaterialInstanceDynamic>(Meshes[1]->GetMaterial(0));
    CheckCase(GetBool()&&GetInt(Count)==2&&First&&Second&&First!=Second&&Meshes[2]->GetMaterial(0)==Material,TEXT("exact tagged primitive set updated with distinct MIDs"));
    const auto Expected=PS->GetHitIndicatorColor(EHitIndicatorType::Hit)*0.5f;CheckCase(First&&Second&&First->K2_GetVectorParameterValue(TEXT("Color"))==Expected&&Second->K2_GetVectorParameterValue(TEXT("Color"))==Expected,TEXT("native hit color and all-channel alpha scaling preserved"));
    Invoke(1,nullptr);CheckCase(!GetBool()&&GetInt(Result)==30&&Meshes[0]->GetMaterial(0)==First,TEXT("missing material is rejected before writes"));
    Invoke(std::numeric_limits<double>::quiet_NaN(),Material);CheckCase(!GetBool()&&GetInt(Result)==31&&Meshes[0]->GetMaterial(0)==First,TEXT("non-finite alpha rejected before writes"));
    auto* Alternate=UMaterial::GetDefaultMaterial(MD_DeferredDecal);Invoke(1,Alternate);auto* Changed=Cast<UMaterialInstanceDynamic>(Meshes[0]->GetMaterial(0));CheckCase(GetBool()&&Changed&&Changed->Parent==Alternate&&Changed->K2_GetVectorParameterValue(TEXT("Color"))==PS->GetHitIndicatorColor(EHitIndicatorType::Hit),TEXT("alternate/checkered source and new event alpha honored"));
    for(int32 I=0;I<63;++I){auto* Mesh=NewObject<UStaticMeshComponent>(Actor);Actor->AddInstanceComponent(Mesh);Mesh->RegisterComponent();Mesh->ComponentTags.Add(TEXT("ColoredMesh"));}Invoke(1,Material);CheckCase(!GetBool()&&GetInt(Result)==32&&Meshes[0]->GetMaterial(0)==Changed,TEXT("oversized native tag array rejected before mutation"));
    World->DestroyActor(Helper);World->DestroyActor(Actor);World->DestroyActor(PS);Package->SetDirtyFlag(false);Detail=Passed?FString::Printf(TEXT("%d controls: admission, native tag array ownership, alpha/color, alternate material, invalid payloads and array bound"),Cases):Failure;return Passed;
}
}
FString UOSPlusProjectileMaterialsAuthoringLibrary::UpgradeProjectileMaterials()
{
    using namespace PracticeProjectileMaterials;using namespace PracticeEffectsDubu;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);if(!Source||!Party)return TEXT("FAIL: effects assets missing");
    if(Source->GeneratedClass->FindFunctionByName(FunctionName)&&Party->GeneratedClass->FindFunctionByName(FunctionName))return TestProjectileMaterials();
    if(Source->GetOutermost()->IsDirty()||Party->GetOutermost()->IsDirty())return TEXT("FAIL: expected clean effects assets");
    TSet<const UEdGraphPin*> Allowed;const auto BeforeS=Snapshot(Source,Allowed),BeforeP=Snapshot(Party,Allowed);
    for(auto* BP:{Source,Party}){if(BP->GeneratedClass->FindFunctionByName(FunctionName))return TEXT("FAIL: partial projectile material upgrade");FString Error;if(!Build(BP,Error))return TEXT("FAIL: build ")+Error;FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);if(BP->Status==BS_Error)return TEXT("FAIL: projectile material graph compile");FString Detail;if(!Controls(BP,Detail))return TEXT("FAIL: ")+Detail;}
    for(const auto& Item:BeforeS)if(Snapshot(Source,Allowed).FindRef(Item.Key)!=Item.Value)return TEXT("FAIL: original source graph changed");for(const auto& Item:BeforeP)if(Snapshot(Party,Allowed).FindRef(Item.Key)!=Item.Value)return TEXT("FAIL: original party graph changed");
    Source->MarkPackageDirty();if(!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()},true))return TEXT("FAIL: save source");Party->GetOutermost()->GetMetaData()->SetValue(Party,TEXT("OSPlusSoloSourceSHA1"),*PartyPresentation::DiskHash(TEXT("/Game/Mods/OSPlusDebugPracticeEffects")));Party->MarkPackageDirty();if(!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()},true))return TEXT("FAIL: save party");return TestProjectileMaterials();
}
FString UOSPlusProjectileMaterialsAuthoringLibrary::TestProjectileMaterials()
{
    FString Report;for(const TCHAR* Path:{PracticeEffects::ObjectPath,PracticeEffectsDubu::PartyPath}){auto* BP=LoadObject<UBlueprint>(nullptr,Path);FString Detail;if(!PracticeProjectileMaterials::Controls(BP,Detail))return FString(TEXT("FAIL: "))+Path+TEXT(" ")+Detail;Report+=Detail+TEXT("; ");}return TEXT("PASS: ")+Report;
}
